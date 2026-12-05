"""In-process Tk tree drag/drop. No OS file drag, dependencies or game writes."""
class CollectionDrag:
    def __init__(self, root, resource, configured, panels, status, prepare, transfer, click, double_click):
        self.root=root; self.views={'resource':resource,'collection':configured}; self.panels=panels
        self.status=status; self.prepare=prepare; self.transfer=transfer; self.click=click; self.double_click=double_click
        self.pending=None; self.hover=None; self.ghost=None
        for side,view in self.views.items():
            view.bind('<ButtonPress-1>',lambda e,s=side:self.press(e,s),add='+')
            view.bind('<Double-Button-1>',lambda e,s=side:self.press(e,s,double=True))
            view.bind('<B1-Motion>',lambda e,s=side:self.motion(e,s))
            view.bind('<ButtonRelease-1>',lambda e,s=side:self.release(e,s))
            view.bind('<Escape>',self.cancel,add='+')
        root.bind('<Escape>',self.cancel,add='+')

    def press(self,e,side,double=False):
        if self.pending: self.reset()
        view=self.views[side]; row=view.identify_row(e.y)
        if not row or view.identify_region(e.x,e.y)!='cell':return
        # Inline + / - remains a click, not a drag handle. Ctrl/Shift retain native selection.
        if view.identify_column(e.x)==('#3' if side=='resource' else '#4') or e.state & 5:return
        token,ids=self.prepare(side,row)
        preserve=bool(ids) and side=='collection' and row in view.selection() and len(view.selection())>1
        self.pending=dict(side=side,row=row,ids=tuple(ids),token=token,x=e.x_root,y=e.y_root,active=False,preserve=preserve,double=double,old_status=self.status.get())
        if preserve:
            view.focus_set();view.focus(row)
            return 'break'

    def target(self,x,y):
        for side,panel in self.panels.items():
            px,py=panel.winfo_rootx(),panel.winfo_rooty()
            if px<=x<px+panel.winfo_width() and py<=y<py+panel.winfo_height():return side
        return None

    def float_card(self,p,x,y):
        import tkinter as tk
        if self.ghost is None:
            try:
                g=tk.Toplevel(self.root);self.ghost=g;g.overrideredirect(True);g.attributes('-topmost',True)
                try:g.attributes('-alpha',.82)
                except tk.TclError:pass
                view=self.views[p['side']];name=view.set(p['row'],'name')
                card=tk.Frame(g,bg='#30241e',highlightbackground='#b49360',highlightthickness=1);card.pack(fill='both',expand=True)
                tk.Label(card,text=name,bg='#30241e',fg='#fff0db',wraplength=310,justify='left',anchor='w',padx=10,pady=6).pack(fill='x')
                tk.Label(card,text=f"{'加入合集' if p['side']=='resource' else '移出合集'} · {len(p['ids'])} 项",bg='#30241e',fg='#d7ad70',anchor='w',padx=10,pady=4).pack(fill='x')
            except Exception:
                if self.ghost:self.ghost.destroy();self.ghost=None
                return
        try:
            self.ghost.update_idletasks();w=self.ghost.winfo_reqwidth();h=self.ghost.winfo_reqheight();gx=x+16;gy=y+18
            if gx+w>self.root.winfo_screenwidth():gx=x-w-16
            if gy+h>self.root.winfo_screenheight():gy=y-h-16
            self.ghost.geometry(f'+{max(0,gx)}+{max(0,gy)}')
        except Exception:pass

    def highlight(self,side,hover=False):
        for key,panel in self.panels.items():
            panel.configure(style='DropHover.TFrame' if key==side and hover else 'DropReady.TFrame' if key==side else 'Panel.TFrame')
            self.views[key].configure(style='DropHover.Treeview' if key==side and hover else 'Treeview')

    def motion(self,e,side):
        p=self.pending
        if not p or p['side']!=side:return
        if not p['active'] and max(abs(e.x_root-p['x']),abs(e.y_root-p['y']))<7:return 'break'
        p['active']=True
        if not p['ids']:return 'break'
        self.float_card(p,e.x_root,e.y_root)
        dest='collection' if side=='resource' else 'resource'; over=self.target(e.x_root,e.y_root)==dest
        if self.hover!=over:
            self.highlight(dest,over);self.hover=over
            try:self.views[side].configure(cursor='hand2' if over else 'fleur')
            except Exception:pass
            action='自动加入合集' if side=='resource' else '移出合集'
            self.status.set(f"松开鼠标 · {action} {len(p['ids'])} 项" if over else f"拖至{'右侧' if side=='resource' else '中间'} · {action} {len(p['ids'])} 项（Esc 取消）")
        return 'break'

    def reset(self):
        if self.ghost is not None:
            self.ghost.destroy();self.ghost=None
        self.highlight(None);self.hover=None;self.pending=None
        for view in self.views.values():view.configure(cursor='')

    def cancel(self,e=None):
        if self.pending:
            active=self.pending['active'];old=self.pending['old_status'];self.reset()
            # Suppress the following release, including release over inline buttons.
            if active:
                self.pending={'side':None,'active':False,'cancelled':True,'old_status':old}
                self.status.set('拖拽已取消 · 合集未修改');return 'break'

    def release(self,e,side):
        p=self.pending
        if p and p.get('cancelled'):
            self.reset();return 'break'
        if p and p['side']==side:
            if p['active']:
                dest='collection' if side=='resource' else 'resource';valid=self.target(e.x_root,e.y_root)==dest
                self.reset()
                if valid and p['ids']:self.transfer(p['token'],side,p['ids'])
                else:self.status.set('拖拽已取消 · 合集未修改')
                return 'break'
            if p['preserve'] and self.views[side].exists(p['row']):self.views[side].selection_set(p['row'])
            self.reset()
            if p['double'] and self.views[side].identify_row(e.y)==p['row']:
                self.double_click[side](e);return 'break'
        return self.click[side](e)
