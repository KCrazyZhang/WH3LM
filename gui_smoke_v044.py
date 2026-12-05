"""Linux Tk integration: collection selection drives actual TSV export/import."""
import os,tempfile,time,csv
from pathlib import Path
from unittest.mock import patch
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import main, manual, collection, generator
from cache import Preferences
from test_generator import ExportTests

def walk(w):
    yield w
    for c in w.winfo_children():yield from walk(c)

def wait(root,condition):
    deadline=time.monotonic()+8
    while time.monotonic()<deadline:
        root.update()
        if condition():return
        time.sleep(.02)
    raise AssertionError('GUI operation timed out')

with tempfile.TemporaryDirectory() as tmp:
    os.environ['LOCALAPPDATA']=tmp
    t=ExportTests();t.setUp()
    try:
        t.add('A',[('a','English',0),('a_missing','Missing A',0)])
        t.add('B',[('b','English',0),('b_missing','Missing B',0)])
        t.add('P',[('a','甲',0),('b','乙',0)],translation=True,active=False)
        r=t.report();r.update(cache={'hits':0,'misses':3},cache_warning='')
        r['game']=r['workshop']=str(t.root)
        for m in r['mods']:m.setdefault('alias','')
        p=Preferences();collection.set_choices(p,'test',{'A':'P','B':'P'},{'A':False,'B':True})
        state={'game':r['game'],'workshop':r['workshop'],'sets':[{'name':'Test','id':'test'}],'orders':{'test':['A','B']},'current':'test','items':{}}
        path=Path(tmp)/'missing.tsv';notices=[];errors=[]
        def test(root):
            root.update();ws=list(walk(root));nb=next(w for w in ws if isinstance(w,ttk.Notebook));library,personal=[nb.nametowidget(x) for x in nb.tabs()]
            def button(label,scope=root):return next(w for w in walk(scope) if isinstance(w,ttk.Button) and w['text']==label)
            assert not any(isinstance(w,ttk.Button) and w['text'] in ('导出缺失词条 TSV','导入人工译文 TSV') for w in walk(library))
            exp=button('导出缺失词条 TSV',personal);imp=button('导入人工译文 TSV',personal)
            button('读取 Wyccc').invoke();button('开始扫描').invoke()
            ct=next(w for w in walk(personal) if isinstance(w,ttk.Treeview));tree=next(w for w in walk(library) if isinstance(w,ttk.Treeview) and 'choice' in w['columns'])
            wait(root,lambda:len(ct.get_children())==2)
            tree.selection_set('1');root.update();nb.select(personal);root.update()
            ct.selection_set('A','B');exp.invoke();assert '选中一个' in notices[-1][1] and not path.exists()
            ct.selection_set('A');exp.invoke();wait(root,lambda:path.exists() and '已导出' in notices[-1][1]);assert not errors,errors
            with path.open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f,delimiter='\t'))
            assert [(x['mod_id'],x['key']) for x in rows]==[('A','a_missing')],rows
            rows[0]['translation']='缺失甲';manual.export_table(path,rows)
            imp.invoke();wait(root,lambda:'A' in manual.Store().read() and '已保存' in notices[-1][1]);assert not errors,errors
            result=generator.plan(r,{'A':'P','B':'P'},fallback={'A':False,'B':True},manual_entries=manual.Store().read());assert {x['key']:x['text'] for x in result['rows']}=={'a':'甲','a_missing':'缺失甲','b':'乙'}
            assert nb.select()==str(personal)
            root.destroy();print('GUI: manual buttons only in collection, multi-select guard, A TSV export/import while B selected in library, regenerated translation passed')
        with patch.object(main,'default_data',return_value=''),patch.object(main.engine,'load_state',return_value=state),patch.object(main,'run_scan',return_value=r),patch.object(tk.Tk,'mainloop',test),patch.object(filedialog,'asksaveasfilename',return_value=str(path)),patch.object(filedialog,'askopenfilename',return_value=str(path)),patch.object(messagebox,'showinfo',side_effect=lambda *a:notices.append(a)),patch.object(messagebox,'showerror',side_effect=lambda *a:errors.append(a)):
            main.gui()
    finally:t.tearDown()
