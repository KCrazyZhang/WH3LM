"""Dark bronze desktop theme; clam for consistent Windows/Linux colors."""
def apply(root,ttk):
    bg='#171313'; panel='#211a19'; field='#120f0f'; edge='#594233'; text='#eee3d6'; muted='#b5a598'; gold='#d7ad70'; selected='#55372b'
    style=ttk.Style(root);style.theme_use('clam');root.configure(background=bg)
    import sys
    ui='Microsoft YaHei UI' if sys.platform=='win32' else 'Noto Sans CJK SC'
    root.option_add('*Font',(ui,10))
    for key,value in {'*Text.background':field,'*Text.foreground':text,'*Text.insertBackground':text,'*Text.selectBackground':selected,'*Listbox.background':field,'*Listbox.foreground':text,'*Listbox.selectBackground':selected,'*Menu.background':panel,'*Menu.foreground':text,'*Menu.activeBackground':selected,'*TCombobox*Listbox.background':field,'*TCombobox*Listbox.foreground':text,'*TCombobox*Listbox.selectBackground':selected}.items():root.option_add(key,value)
    style.configure('.',background=bg,foreground=text,fieldbackground=field,bordercolor=edge,lightcolor=edge,darkcolor=edge,troughcolor=field,selectbackground=selected,selectforeground=text,font=(ui,10))
    style.configure('TFrame',background=bg);style.configure('Header.TFrame',background='#261b18');style.configure('Panel.TFrame',background=panel,relief='solid',borderwidth=1)
    style.configure('TLabel',background=bg,foreground=text);style.configure('Header.TLabel',background='#261b18',foreground=text);style.configure('Brand.TLabel',background='#261b18',foreground=gold,font=('Georgia',21,'bold'));style.configure('Section.TLabel',background=panel,foreground=gold,font=(ui,13,'bold'));style.configure('Title.TLabel',foreground=gold,font=(ui,14,'bold'));style.configure('Muted.TLabel',foreground=muted,font=(ui,9))
    style.configure('TButton',background='#302420',foreground=text,padding=(7,5),borderwidth=1);style.map('TButton',background=[('active','#4b3529'),('disabled','#201b19')],foreground=[('disabled','#73665c')]);style.configure('Accent.TButton',background='#624628',foreground='#fff2d5',font=(ui,10,'bold'));style.configure('Generate.TButton',background='#8d302d',foreground='#fff5e9',font=(ui,11,'bold'),padding=(18,8));style.map('Generate.TButton',background=[('active','#a83e36'),('disabled','#412725')])
    style.configure('TEntry',fieldbackground=field,foreground=text,insertcolor=text,padding=5);style.configure('TCombobox',fieldbackground=field,foreground=text,arrowcolor=gold,padding=4);style.map('TCombobox',fieldbackground=[('readonly',field)],foreground=[('readonly',text)],selectbackground=[('readonly',field)])
    style.configure('TCheckbutton',background=bg,foreground=text,indicatorcolor=field);style.configure('Header.TCheckbutton',background='#261b18',foreground=text);style.map('TCheckbutton',indicatorcolor=[('selected',gold),('!selected',field)],background=[('active',bg)])
    style.configure('Treeview',background=field,fieldbackground=field,foreground=text,rowheight=39,borderwidth=1);style.map('Treeview',background=[('selected',selected)],foreground=[('selected','#fff1dc')]);style.configure('Treeview.Heading',background='#302420',foreground=gold,padding=5,font=(ui,10,'bold'));style.map('Treeview.Heading',background=[('active','#493427')]);style.configure('Vertical.TScrollbar',background='#49382d',troughcolor=field,arrowcolor=gold);style.configure('Horizontal.TScrollbar',background='#49382d',troughcolor=field,arrowcolor=gold);style.configure('TProgressbar',background=gold,troughcolor=field,borderwidth=0);style.configure('TPanedwindow',background=bg);style.configure('TNotebook.Tab',background=panel,foreground=text,padding=6);style.map('TNotebook.Tab',background=[('selected',selected)])
    style.configure('PanelFlat.TFrame',background=panel);style.configure('Source.Treeview',rowheight=25);style.configure('Source.Treeview.Heading',padding=3)
    for orient in ('Vertical','Horizontal'):
        name=orient+'.TScrollbar';style.configure(name,background='#594236',troughcolor='#171313',bordercolor='#211a19',lightcolor='#594236',darkcolor='#594236',arrowcolor=gold);style.map(name,background=[('active','#75563e'),('pressed','#896344')])
    style.configure('FooterCompact.TButton',padding=(5,5))
    style.configure('DropReady.TFrame',background=panel,relief='solid',borderwidth=2,bordercolor='#b49360')
    style.configure('DropHover.TFrame',background='#392b20',relief='solid',borderwidth=2,bordercolor='#e4bc7b')
    style.configure('DropHover.Treeview',background='#2e251a',fieldbackground='#2e251a',bordercolor='#e4bc7b')
    return style
