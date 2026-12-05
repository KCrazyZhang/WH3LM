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
        t.add('D',[('d','English',0)])
        t.add('P',[('a','甲',0),('a2','甲二',0),('a3','甲三',0),('a4','甲四',0),('b','乙',0),('c','丙',0)],translation=True,active=False,wid='1234567891')
        for name,n in [('Q',3),('R',2),('S',1)]:t.add(name,[(k,'另译',0) for k in ('a','a2','a3','a4')[:n]],translation=True,active=False)
        from PIL import Image,ImageDraw
        im=Image.new('RGB',(720,400),'#233441');d=ImageDraw.Draw(im);d.ellipse((220,40,500,320),fill='#89613a',outline='#dbc795',width=5);d.text((315,175),'TEST COVER',fill='white');im.save(t.root/'A.png')
        r=t.report();r.update(cache={'hits':0,'misses':7},cache_warning='');r['game']=r['workshop']=str(t.root)
        for m,name in zip(r['mods'],['妙影魔法重做 | Miaoying Magic Overhaul','Landmarks of Legend','Cathay Expanded Waterways','震旦汉化示例']):m.update(name=name,alias='',description='模拟测试数据：这里只用于检验三栏交互，不代表实际工坊内容。')
        for m in r['mods']:m.setdefault('alias','');m.setdefault('description','')
        r['mods'][0].update(author='示例作者',created_time='2026-11-19 22:13 UTC',updated_time='2026-12-03 12:47 UTC',description='[h1]示例标题[/h1][b]加粗文字[/b]\n[img]https://example.com/test.png[/img]\n[url=https://example.com]测试链接[/url]')
        next(m for m in r['mods'] if m['id']=='P').update(name='测试汉化来源 P',author='汉化作者',description='[h2]来源介绍[/h2]独立汉化简介')
        collection.set_choices(Preferences(),'test',{'B':'P'})
        state={'game':r['game'],'workshop':r['workshop'],'sets':[{'name':'1203 Test','id':'test'}],'orders':{'test':['A','B','C','D']},'current':'test','items':{}}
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
            settings=next(w for w in walk(root) if isinstance(w,tk.Toplevel) and w.title().startswith('设置'));assert not settings.winfo_ismapped();button('设置').invoke();root.update();assert settings.winfo_ismapped();assert len([w for w in walk(settings) if isinstance(w,ttk.Entry)])==4;button('完成',settings).invoke();root.update();assert not settings.winfo_ismapped();button('读取MOD目录').invoke();button('开始扫描').invoke();wait(root,lambda:len(tree.get_children())==3 and ct.exists('B'))
            # New settings pages, source metadata and rich-text rendering.
            button('设置').invoke();root.update();button('DEBUG 模式',settings).invoke();root.update();assert any(w.winfo_ismapped() and isinstance(w,ttk.Checkbutton) and w['text']=='启用 DEBUG 模式' for w in walk(settings));button('基础设置',settings).invoke();root.update();
            if os.environ.get('WH3LM_SETTINGS_SCREENSHOT'):
                from PIL import ImageGrab
                ImageGrab.grab(bbox=(settings.winfo_rootx(),settings.winfo_rooty(),settings.winfo_rootx()+settings.winfo_width(),settings.winfo_rooty()+settings.winfo_height())).save(os.environ['WH3LM_SETTINGS_SCREENSHOT'])
            button('DEBUG 模式',settings).invoke();root.update()
            setting_debug=next(w for w in walk(settings) if isinstance(w,ttk.Checkbutton) and w['text']=='启用 DEBUG 模式')
            setting_debug.invoke();root.update();assert debug.instate(['selected'])
            tools=[button(v) for v in ('打开生成报告','报告目录','冲突对比','修正分类','审核所选来源资源','清空资源批准','扫描明细','导出报告')]
            assert len({str(w.master) for w in tools})==1
            assert len({w.winfo_rooty()+w.winfo_height()//2 for w in tools})<=2
            assert all(w.winfo_ismapped() for w in tools)
            setting_debug.invoke();root.update();assert not any(w.winfo_ismapped() for w in tools[4:])
            assert all(w.winfo_ismapped() for w in tools[:4])
            button('完成',settings).invoke();root.update()
            root.geometry('1160x690');root.update();debug.invoke();root.update()
            print('MIN width:',[(w['text'],w.winfo_width(),w.winfo_ismapped(),w.winfo_rooty()) for w in tools]);assert all(w.winfo_ismapped() and w.winfo_width()>=w.winfo_reqwidth() for w in tools)
            debug.invoke();root.geometry('1450x840');root.update()
            tree.selection_set('0');root.update();wait(root,lambda:bool(box.image_names()))
            assert '示例标题' in box.get('1.0','end') and '[h1]' not in box.get('1.0','end') and box.tag_ranges('h1') and box.tag_ranges('b')
            assert box.tag_ranges('link')
            left_widgets=tuple(str(w) for w in walk(left));before=Preferences().selections('test').copy();sources.selection_set('0');root.update();assert tuple(str(w) for w in walk(left))==left_widgets;assert Preferences().selections('test')==before;assert '1234567891' in labels(),labels();assert '汉化作者' in labels();assert '独立汉化简介' in box.get('1.0','end');assert len(sources.get_children())==3
            button('跳转到客户端页面',left).invoke();assert calls[-1]==('1234567891',True)
            x,y,w,h=tree.bbox('0','#1');tree.event_generate('<ButtonPress-1>',x=x+10,y=y+h//2);tree.event_generate('<ButtonRelease-1>',x=x+10,y=y+h//2);root.update();assert '1234567890' in labels();assert not sources.selection();assert Preferences().selections('test')==before;tree.selection_set('2');root.update();tree.selection_set('0');root.update();assert '1234567890' in labels();assert '独立汉化简介' not in box.get('1.0','end')
            # Both list sorting menus preserve identity and config.
            for parent,view in [(mid,tree),(right,ct)]:
                sort=next(w for w in walk(parent) if isinstance(w,ttk.Menubutton) and w['text']=='排序');menu=root.nametowidget(sort['menu']);before=set(view.get_children());menu.invoke(1);root.update();assert set(view.get_children())==before;menu.invoke(menu.index('end'));root.update();assert set(view.get_children())==before;menu.invoke(menu.index('end'));menu.invoke(0);root.update()
            # Verify context menu text without starting external software.
            for view,i in [(tree,'0'),(ct,'B')]:
                view.see(i);root.update();x,y,w,h=view.bbox(i,'#1');view.selection_set(i);root.update();captured=[]
                def popup(menu,*a):captured.extend(menu.entrycget(j,'label') for j in range(menu.index('end')+1) if menu.type(j)!='separator')
                with patch.object(tk.Menu,'tk_popup',popup):view.event_generate('<Button-3>',x=x+5,y=y+h//2);root.update()
                assert all(v in captured for v in ['创意工坊页面','汉化资源创意工坊页面','复制MOD文件路径','打开MOD文件目录','用RPFM打开']),captured
            # Only the left pane keeps workshop buttons.
            assert not [w for w in walk(right) if isinstance(w,ttk.Button) and '页面' in w['text']]
            def drag(src,i,dest,*,cancel=False,hover_check=True):
                src.see(i);root.update();x,y,w,h=src.bbox(i,'#1');x+=min(30,w//2);y+=h//2
                sx,sy=src.winfo_rootx(),src.winfo_rooty();tx,ty=dest.winfo_rootx()+dest.winfo_width()//2,dest.winfo_rooty()+dest.winfo_height()//2
                src.event_generate('<ButtonPress-1>',x=x,y=y,rootx=sx+x,rooty=sy+y);root.update()
                src.event_generate('<B1-Motion>',x=tx-sx,y=ty-sy,rootx=tx,rooty=ty,state=256);root.update()
                if hover_check:
                    assert dest['style']=='DropHover.TFrame',dest['style']
                    assert any(isinstance(w,tk.Toplevel) and w.overrideredirect() and w.winfo_ismapped() for w in root.winfo_children()),'floating drag card missing'
                if cancel:src.event_generate('<Escape>');root.update()
                if os.environ.get('WH3LM_DRAG_SCREENSHOT') and hover_check and not cancel and src==tree:
                    from PIL import ImageGrab
                    ImageGrab.grab(bbox=(root.winfo_rootx(),root.winfo_rooty(),root.winfo_rootx()+root.winfo_width(),root.winfo_rooty()+root.winfo_height())).save(os.environ['WH3LM_DRAG_SCREENSHOT'])
                src.event_generate('<ButtonRelease-1>',x=tx-sx,y=ty-sy,rootx=tx,rooty=ty);root.update()
                assert mid['style']=='Panel.TFrame' and right['style']=='Panel.TFrame'
            def saved():return Preferences().selections('test')
            # Resource to collection: actual GUI events and persisted auto config.
            drag(tree,'0',right);assert saved()=={'A':'auto','B':'P'} and ct.exists('A') and not tree.exists('0'),saved()
            assert '1234567890' in labels();button('跳转到客户端页面',left).invoke();assert calls[-1]==('1234567890',True)
            # A manually configured source must survive duplicate add, even with show-added enabled.
            showadded=next(w for w in walk(mid) if isinstance(w,ttk.Checkbutton) and w['text']=='显示已加入');showadded.invoke();root.update()
            drag(tree,'1',right,hover_check=False);assert saved()['B']=='P'
            tree.selection_set('1');root.update();button('自动加入',mid).invoke();root.update();assert saved()['B']=='P'
            showadded.invoke();root.update()
            # No candidate, drop onto own pane, and cancelled drag cannot modify configuration.
            drag(tree,'3',right,hover_check=False);assert saved()=={'A':'auto','B':'P'}
            drag(tree,'2',left,hover_check=False);assert saved()=={'A':'auto','B':'P'}
            drag(tree,'2',right,cancel=True);assert saved()=={'A':'auto','B':'P'}
            # Reverse drag removes exactly selected item; all pack files remain intact.
            ct.selection_set('A');root.update();drag(ct,'A',mid);assert saved()=={'B':'P'} and tree.exists('0') and not ct.exists('A')
            assert all(Path(m['path']).is_file() for m in r['mods'])
            drag(tree,'0',right);drag(tree,'2',right);assert saved()=={'A':'auto','B':'P','C':'auto'}
            # Multi-selection uses pre-press selection instead of collapsing to clicked row.
            ct.selection_set('A','C');root.update();drag(ct,'C',mid);assert saved()=={'B':'P'},saved()
            drag(tree,'0',right);button('全选',right).invoke();root.update();drag(ct,'B',mid);assert saved()=={} and not ct.get_children()
            # Existing inline actions still work after drag.
            tree.see('1');root.update();x,y,w,h=tree.bbox('1','#3');tree.selection_set('1');root.update();tree.event_generate('<ButtonRelease-1>',x=x+w//2,y=y+h//2);root.update();assert ct.exists('B')
            ct.see('B');root.update();x,y,w,h=ct.bbox('B','#4');ct.event_generate('<ButtonRelease-1>',x=x+w//2,y=y+h//2);root.update();assert not ct.exists('B')
            # Real application preview with two populated panels.
            drag(tree,'0',right);drag(tree,'1',right);ct.selection_set('A');root.update()
            if os.environ.get('WH3LM_SCREENSHOT'):
                time.sleep(.2);root.update()
                from PIL import ImageGrab; ImageGrab.grab(bbox=(root.winfo_rootx(),root.winfo_rooty(),root.winfo_rootx()+root.winfo_width(),root.winfo_rooty()+root.winfo_height())).save(os.environ['WH3LM_SCREENSHOT'])
            if os.environ.get('WH3LM_DEBUG_SCREENSHOT'):
                debug.invoke();root.update();time.sleep(.2);root.update();from PIL import ImageGrab;ImageGrab.grab(bbox=(root.winfo_rootx(),root.winfo_rooty(),root.winfo_rootx()+root.winfo_width(),root.winfo_rooty()+root.winfo_height())).save(os.environ['WH3LM_DEBUG_SCREENSHOT'])
            root.destroy();print('V0.5.4 GUI: two-way drag, highlight, multi-select, cancel, no-source, duplicate/manual protection, persistence, left navigation and inline actions passed')
        with patch.object(main,'default_data',return_value=''),patch.object(main.engine,'load_state',return_value=state),patch.object(main,'run_scan',return_value=r),patch.object(tk.Tk,'mainloop',test),patch.object(main.rich_description,'fetch_image',return_value=im),patch.object(main.steam_links,'open_item',side_effect=lambda wid,client:calls.append((wid,client))):main.gui()
    finally:t.tearDown()
