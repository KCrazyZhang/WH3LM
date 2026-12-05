"""Exercise DEBUG visibility and selected-item workshop dispatch without opening Steam."""
import os,tempfile,time
from unittest.mock import patch
import tkinter as tk
from tkinter import ttk
import main,collection
from cache import Preferences
from test_generator import ExportTests

def walk(w):
    yield w
    for c in w.winfo_children():yield from walk(c)
def wait(root,cond):
    end=time.monotonic()+8
    while time.monotonic()<end:
        root.update()
        if cond():return
        time.sleep(.02)
    raise AssertionError('timeout')
with tempfile.TemporaryDirectory() as tmp:
    os.environ['LOCALAPPDATA']=tmp
    t=ExportTests();t.setUp()
    try:
        t.add('A',[('a','English',0)],wid='1234567890')
        t.add('B',[('b','English',0)])
        t.add('P',[('a','甲',0),('b','乙',0)],translation=True,active=False,wid='1234567891')
        r=t.report();r.update(cache={'hits':0,'misses':3},cache_warning='');r['game']=r['workshop']=str(t.root)
        for m in r['mods']:m.setdefault('alias','')
        collection.set_choices(Preferences(),'test',{'A':'P','B':'P'})
        state={'game':r['game'],'workshop':r['workshop'],'sets':[{'name':'Test','id':'test'}],'orders':{'test':['A','B']},'current':'test','items':{}}
        calls=[]
        def test(root):
            root.update();nb=next(w for w in walk(root) if isinstance(w,ttk.Notebook));lib,personal=[nb.nametowidget(x) for x in nb.tabs()]
            def button(label,scope=root):return next(w for w in walk(scope) if isinstance(w,ttk.Button) and w['text']==label)
            client=button('跳转到客户端页面',lib);browser=button('跳转到浏览器页面',lib)
            assert client.instate(['disabled']) and browser.instate(['disabled'])
            debug=next(w for w in walk(root) if isinstance(w,ttk.Checkbutton) and str(w['text']).startswith('DEBUG'))
            inspect=button('扫描明细',lib);export=button('导出报告',lib)
            extra=next(w for w in walk(lib) if isinstance(w,ttk.Checkbutton) and str(w['text']).startswith('额外提取'))
            assert not inspect.winfo_ismapped() and not export.winfo_ismapped() and not extra.winfo_ismapped()
            debug.invoke();root.update();assert inspect.winfo_ismapped() and export.winfo_ismapped() and extra.winfo_ismapped();extra.invoke();debug.invoke();root.update();assert not extra.winfo_ismapped() and not extra.instate(['selected'])
            button('读取 Wyccc').invoke();button('开始扫描').invoke()
            tree=next(w for w in walk(lib) if isinstance(w,ttk.Treeview) and 'choice' in w['columns']);sources=next(w for w in walk(lib) if isinstance(w,ttk.Treeview) and 'evidence' in w['columns'])
            wait(root,lambda:len(tree.get_children())==2)
            tree.selection_set('0');root.update();assert client.instate(['!disabled']);client.invoke();browser.invoke();assert calls[-2:]==[('1234567890',True),('1234567890',False)],calls
            sources.selection_set('0');root.update();client.invoke();browser.invoke();assert calls[-2:]==[('1234567891',True),('1234567891',False)],calls
            # Clicking same original row must switch back to original even without selection change.
            x,y,w,h=tree.bbox('0');tree.event_generate('<ButtonRelease-1>',x=x+5,y=y+5);root.update();client.invoke();assert calls[-1]==('1234567890',True),calls
            tree.selection_set('1');root.update();assert client.instate(['disabled']);n=len(calls);client.invoke();assert len(calls)==n
            sources.selection_set('0');root.update();assert client.instate(['!disabled']);client.invoke();assert calls[-1]==('1234567891',True)
            nb.select(personal);root.update();ct=next(w for w in walk(personal) if isinstance(w,ttk.Treeview));pc=button('跳转到客户端页面',personal);pb=button('跳转到浏览器页面',personal)
            ct.selection_set('A');root.update();pc.invoke();pb.invoke();assert calls[-2:]==[('1234567890',True),('1234567890',False)]
            ct.selection_set('A','B');root.update();assert pc.instate(['disabled']);ct.selection_set('B');root.update();assert pc.instate(['disabled'])
            root.destroy();print('GUI V0.4.5: debug visibility, original/source switching, local/multiple selection guards passed')
        with patch.object(main,'default_data',return_value=''),patch.object(main.engine,'load_state',return_value=state),patch.object(main,'run_scan',return_value=r),patch.object(tk.Tk,'mainloop',test),patch.object(main.steam_links,'open_item',side_effect=lambda wid,client:calls.append((wid,client))):main.gui()
    finally:t.tearDown()
