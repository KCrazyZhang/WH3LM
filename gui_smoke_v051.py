"""Three-pane GUI integration tests using real synthetic PACKs, no game changes."""
import os,tempfile,time
from unittest.mock import patch
import tkinter as tk
from tkinter import ttk
from pathlib import Path
import main,collection
from cache import Preferences
from test_generator import ExportTests

def walk(w):
    yield w
    for c in w.winfo_children():yield from walk(c)
def wait(root,cond):
    end=time.monotonic()+5
    while time.monotonic()<end:
        root.update()
        if cond():return
        time.sleep(.02)
    raise AssertionError('timeout')
with tempfile.TemporaryDirectory() as tmp:
    os.environ['LOCALAPPDATA']=tmp
    t=ExportTests();t.setUp()
    try:
        t.add('A',[(k,'English',0) for k in ('a','a2','a3','a4')],wid='1234567890')
        t.add('B',[('b','English',0)])
        t.add('C',[('c','English',0)])
        t.add('P',[('a','甲',0),('a2','甲二',0),('a3','甲三',0),('a4','甲四',0),('b','乙',0),('c','丙',0)],translation=True,active=False,wid='1234567891')
        for name,n in [('Q',3),('R',2),('S',1)]:t.add(name,[(k,'另译',0) for k in ('a','a2','a3','a4')[:n]],translation=True,active=False)
        from PIL import Image,ImageDraw
        im=Image.new('RGB',(720,400),'#233441');d=ImageDraw.Draw(im);d.ellipse((220,40,500,320),fill='#89613a',outline='#dbc795',width=5);d.text((315,175),'TEST COVER',fill='white');im.save(t.root/'A.png')
        r=t.report();r.update(cache={'hits':0,'misses':7},cache_warning='');r['game']=r['workshop']=str(t.root)
        for m,name in zip(r['mods'],['妙影魔法重做 | Miaoying Magic Overhaul','Landmarks of Legend','Cathay Expanded Waterways','震旦汉化示例']):m.update(name=name,alias='',description='模拟测试数据：这里只用于检验三栏交互，不代表实际工坊内容。')
        for m in r['mods']:m.setdefault('alias','');m.setdefault('description','')
        r['mods'][0].update(author='示例作者',created_time='2026-11-19 22:13 UTC',updated_time='2026-12-03 12:47 UTC',description='模拟测试数据：这里只用于检验三栏交互，不代表实际工坊内容。\n\n示例简介：用于展示独立滚动的简介区域。')
        collection.set_choices(Preferences(),'test',{'B':'P'})
        state={'game':r['game'],'workshop':r['workshop'],'sets':[{'name':'1203 Test','id':'test'}],'orders':{'test':['A','B','C']},'current':'test','items':{}}
        calls=[]
        def test(root):
            root.update();root.geometry('1450x840');root.update();time.sleep(.25);root.update()
            def button(label,scope=root):return next(w for w in walk(scope) if isinstance(w,ttk.Button) and w['text']==label)
            pane=next(w for w in walk(root) if isinstance(w,ttk.Panedwindow));left,mid,right=[root.nametowidget(x) for x in pane.panes()]
            assert all(p.winfo_ismapped() for p in (left,mid,right))
            tree=next(w for w in walk(mid) if isinstance(w,ttk.Treeview));sources=next(w for w in walk(left) if isinstance(w,ttk.Treeview));ct=next(w for w in walk(right) if isinstance(w,ttk.Treeview));box=next(w for w in walk(left) if isinstance(w,tk.Text));cover=next(w for w in walk(left) if isinstance(w,tk.Canvas))
            def labels():return ' '.join(str(root.getvar(w['textvariable'])) for w in walk(left) if isinstance(w,ttk.Label) and str(w['textvariable']))
            debug=next(w for w in walk(root) if isinstance(w,ttk.Checkbutton) and str(w['text'])=='DEBUG');inspect=button('扫描明细');export=button('导出报告')
            assert not inspect.winfo_ismapped() and not export.winfo_ismapped()
            debug.invoke();root.update();assert inspect.winfo_ismapped() and export.winfo_ismapped();debug.invoke();root.update();assert not inspect.winfo_ismapped() and not export.winfo_ismapped()
            settings=next(w for w in walk(root) if isinstance(w,tk.Toplevel) and w.title().startswith('设置'));assert not settings.winfo_ismapped();button('设置').invoke();root.update();assert settings.winfo_ismapped();assert len([w for w in walk(settings) if isinstance(w,ttk.Entry)])==3;button('完成',settings).invoke();root.update();assert not settings.winfo_ismapped();button('读取MOD目录').invoke();button('开始扫描').invoke();wait(root,lambda:len(tree.get_children())==2 and ct.exists('B'))
            tree.selection_set('0');root.update();assert 'Miaoying' in str(tree.set('0','name')) and '1234567890' in labels();assert len(sources.get_children())==3;assert [sources.set(i,'coverage') for i in sources.get_children()]==['100.0%','75.0%','50.0%'];assert '模拟测试数据' in box.get('1.0','end');wait(root,lambda:any(cover.type(i)=='image' for i in cover.find_all()));assert cover.winfo_height()>125;assert box.winfo_height()>=80
            button('全部来源',left).invoke();root.update();dialog=next(w for w in walk(root) if isinstance(w,tk.Toplevel) and w.title()=='选择汉化来源');all_sources=next(w for w in walk(dialog) if isinstance(w,ttk.Treeview));assert len(all_sources.get_children())==5;dialog.destroy();root.update()
            client=button('跳转到客户端页面',left);client.invoke();assert calls[-1]==('1234567890',True)
            sources.selection_set('0');root.update();client.invoke();assert calls[-1]==('1234567891',True)
            button('自动加入',mid).invoke();root.update();assert ct.exists('A') and not tree.exists('0');assert Preferences().selections('test')['A']=='auto'
            ct.selection_set('A');root.update();assert '1234567890' in labels()
            ct.selection_set('B');root.update();assert 'B.pack' in labels()
            button('移除选中项',right).invoke();root.update();assert not ct.exists('B') and tree.exists('1');assert 'B' not in Preferences().selections('test')
            # Test actual inline + and minus click targets.
            tree.see('1');root.update();x,y,w,h=tree.bbox('1','#3');tree.selection_set('1');root.update();tree.event_generate('<ButtonRelease-1>',x=x+w//2,y=y+h//2);root.update();assert ct.exists('B') and not tree.exists('1')
            ct.see('B');root.update();x,y,w,h=ct.bbox('B','#4');ct.event_generate('<ButtonRelease-1>',x=x+w//2,y=y+h//2);root.update();assert not ct.exists('B') and tree.exists('1')
            # Keep source selected and demonstrate real window with sample fixture.
            tree.selection_set('2');root.update();assert 'C.pack' in labels();ct.selection_set('A');root.update()
            if os.environ.get('WH3LM_SCREENSHOT'):
                time.sleep(.2);root.update()
                from PIL import ImageGrab; ImageGrab.grab(bbox=(root.winfo_rootx(),root.winfo_rooty(),root.winfo_rootx()+root.winfo_width(),root.winfo_rooty()+root.winfo_height())).save(os.environ['WH3LM_SCREENSHOT'])
            root.destroy();print('V0.5.1 GUI: settings, cover, top 3 and full source list, three panes, details, source navigation, DEBUG, automatic add/remove, inline +/−, persisted preferences passed')
        with patch.object(main,'default_data',return_value=''),patch.object(main.engine,'load_state',return_value=state),patch.object(main,'run_scan',return_value=r),patch.object(tk.Tk,'mainloop',test),patch.object(main.steam_links,'open_item',side_effect=lambda wid,client:calls.append((wid,client))):main.gui()
    finally:t.tearDown()
