import sys, tempfile, os, json
from pathlib import Path
from unittest.mock import patch
import tkinter as tk
from tkinter import ttk
import main

def walk(w):
    yield w
    for c in w.winfo_children():yield from walk(c)
with tempfile.TemporaryDirectory() as tmp:
    os.environ['LOCALAPPDATA']=tmp
    p=Path(tmp)/'WH3LM'/'exports'/'WH3LM_export_20261203_test';p.mkdir(parents=True)
    (p/'WH3LM_Manifest.json').write_text(json.dumps({'generated_keys':1,'targets':[{'id':'a','name':'A'}],'skipped':[{'target':'a','source':'b','key':'test_key','reason':'conflict','files':['text/db/b.loc']}],'missing_or_partial':[{'id':'m','name':'Missing','reason':'not found'}]}))
    def test(root):
        root.update();ws=list(walk(root));tree=next(w for w in ws if isinstance(w,ttk.Treeview) and 'fallback' in w['columns']);assert str(tree['selectmode'])=='extended'
        nb=next(w for w in ws if isinstance(w,ttk.Notebook));nb.select(1);root.update()
        for i in range(5):tree.insert('','end',iid=str(i),values=(str(i),))
        root.update()
        def click(i,state=0):
            x,y,w,h=tree.bbox(str(i));tree.event_generate('<ButtonPress-1>',x=x+10,y=y+h//2,state=state);tree.event_generate('<ButtonRelease-1>',x=x+10,y=y+h//2,state=state);root.update()
        click(0);click(2,4);assert set(tree.selection())=={'0','2'},tree.selection()
        click(0);click(3,1);assert set(tree.selection())=={'0','1','2','3'},tree.selection()
        next(w for w in ws if isinstance(w,ttk.Button) and w['text']=='全选').invoke();assert len(tree.selection())==5
        next(w for w in ws if isinstance(w,ttk.Button) and w['text']=='查看缺失/部分读取').invoke();root.update()
        win=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel));n=next(w for w in walk(win) if isinstance(w,ttk.Notebook));assert n.index('current')==1
        t=next(w for w in walk(n.nametowidget(n.select())) if isinstance(w,ttk.Treeview));assert t.item(t.get_children()[0])['values'][0]=='Missing'
        win.destroy();root.destroy();print('GUI: Ctrl, Shift, Select all, report tabs passed')
    with patch.object(tk.Tk,'mainloop',test),patch.object(main,'default_data',return_value=''):main.gui()
