"""Verify shared/conflict report entry point and selected final translation."""
import tempfile,os,json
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
    p=Path(tmp)/'WH3LM'/'exports'/'WH3LM_export_test';p.mkdir(parents=True)
    manifest={'generated_keys':1,'targets':[{'id':'A','name':'Original A'},{'id':'B','name':'Original B'}],'skipped':[],'missing_or_partial':[],'shared_conflicts':[{'key':'shared','target':'A','source':'P','text':'甲译','kind':'共享KEY / 译文冲突','owners':['A','B'],'affected_unselected':['B'],'variants':[{'target':'A','source':'P','text':'甲译','files':['a.loc']},{'target':'B','source':'Q','text':'乙译','files':['b.loc']}]}]}
    (p/'WH3LM_Manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
    def test(root):
        root.update();next(w for w in walk(root) if isinstance(w,ttk.Button) and w['text']=='查看共享/冲突/额外词条').invoke();root.update()
        win=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel) and w.winfo_ismapped());n=next(w for w in walk(win) if isinstance(w,ttk.Notebook));assert n.index('current')==2
        t=next(w for w in walk(n.nametowidget(n.select())) if isinstance(w,ttk.Treeview));row=t.item(t.get_children()[0])['values'];assert row[0]=='shared' and row[3]=='甲译' and 'Original B' in row[5] and '乙译' in row[6],row
        win.destroy();root.destroy();print('GUI V0.4.6: shared report button, final translation, alternative and affected MOD passed')
    with patch.object(tk.Tk,'mainloop',test),patch.object(main,'default_data',return_value=''):main.gui()
