from __future__ import annotations
import argparse, json, queue, threading, webbrowser, traceback, sys
from pathlib import Path
import engine
import generator
import deployment, resources, manual, steam_links, collection, dark_theme, report_details, dragdrop, ui_helpers, rich_description
from cache import ScanCache, Preferences, data_dir

VERSION='0.5.5'

def default_data():
    import os
    candidates=[Path.cwd()/'data',Path(__file__).resolve().parent/'data']
    if os.environ.get('APPDATA'): candidates.append(Path(os.environ['APPDATA'])/'WycccModManager'/'data');candidates.append(Path(os.environ['APPDATA'])/'WycccModManager')
    for drive in 'CDEFGHIJKLMNOPQRSTUVWXYZ':
        if sys.platform=='win32': candidates.append(Path(f'{drive}:/Steam/steamapps/common/Total War WARHAMMER III/WH3MM/data'))
    return next((str(p) for p in candidates if (p/'state.db').is_file() and (p/'settings.json').is_file()),'')

def run_scan(root,playset=None,all_workshop=True,extra=(),game=None,workshop=None,progress=lambda *_:None,cache_enabled=True):
    state=engine.load_state(root)
    if game: state['game']=game
    if workshop: state['workshop']=workshop
    playset=playset or state['current']
    mods=engine.discover(state,playset,all_workshop,extra)
    cache=None; warning=''; pref=Preferences()
    if cache_enabled:
        try:cache=ScanCache()
        except Exception as e:warning='缓存无法打开：'+str(e)
    try:
        engine.match(mods,progress,cache,pref.roles())
        stats={'hits':cache.hits,'misses':cache.misses} if cache else {'hits':0,'misses':0}
    finally:
        if cache:cache.close()
    return {'version':VERSION,'playset':playset,'game':state['game'],'workshop':state['workshop'],'mods':mods,'cache':stats,'cache_warning':warning,'preferences':pref.selections(playset),'fallbacks':pref.fallbacks(playset)}

def gui():
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    root=tk.Tk();root.title('KCrazyZ的汉化MOD管理器  |  V0.5.5');root.geometry(f'{min(1660,root.winfo_screenwidth()-40)}x{min(900,root.winfo_screenheight()-80)}');root.minsize(1160,690)
    dark_theme.apply(root,ttk)
    root.columnconfigure(0,weight=1);root.rowconfigure(3,weight=1)
    header=ttk.Frame(root,padding=(14,8),style='Header.TFrame');header.grid(row=0,column=0,sticky='ew');header.columnconfigure(2,weight=1)
    ttk.Label(header,text='WH3LM',style='Brand.TLabel').grid(row=0,column=0,sticky='w',padx=(0,12));ttk.Label(header,text='KCrazyZ的汉化MOD管理器  ·  V0.5.5',style='Header.TLabel').grid(row=0,column=1,sticky='w')
    settings_win=tk.Toplevel(root);settings_win.withdraw();settings_win.title('设置 · WH3LM');settings_win.geometry('940x580');settings_win.minsize(760,430);settings_win.transient(root);settings_win.protocol('WM_DELETE_WINDOW',settings_win.withdraw)
    settings_shell=ttk.Frame(settings_win,padding=16);settings_shell.pack(fill='both',expand=True)
    ttk.Label(settings_shell,text='管理器设置',style='Title.TLabel').pack(anchor='w',pady=(0,12))
    settings_body=ttk.Frame(settings_shell);settings_body.pack(fill='both',expand=True);settings_body.columnconfigure(1,weight=1);settings_body.rowconfigure(0,weight=1)
    settings_nav=ttk.Frame(settings_body,padding=8,style='Panel.TFrame');settings_nav.grid(row=0,column=0,sticky='ns',padx=(0,12))
    settings=ttk.Frame(settings_body,padding=16);settings_debug=ttk.Frame(settings_body,padding=16);settings_about=ttk.Frame(settings_body,padding=16)
    settings.columnconfigure(1,weight=1)
    def settings_page(page):
        for frame in (settings,settings_debug,settings_about):frame.grid_remove()
        page.grid(row=0,column=1,sticky='nsew')
    for label,page in [('基础设置',settings),('DEBUG 模式',settings_debug),('关于项目',settings_about)]:ttk.Button(settings_nav,text=label,command=lambda p=page:settings_page(p),width=15).pack(fill='x',pady=5)
    settings_page(settings)
    ui_config=ui_helpers.load_settings()
    rpfm_path=tk.StringVar(value=ui_config.get('rpfm',''));remote_images=tk.BooleanVar(value=ui_config.get('remote_images',True))
    ttk.Label(settings_about,text='KCrazyZ的汉化MOD管理器 V'+VERSION,style='Title.TLabel').pack(anchor='w');ttk.Label(settings_about,text='独立汉化合集管理工具；不会修改 Wyccc 的播放集。',wraplength=480).pack(anchor='w',pady=12)
    def toggle_settings():
        settings_win.deiconify();settings_win.lift();settings_win.focus_set()
    ttk.Button(header,text='设置',command=toggle_settings).grid(row=0,column=7,padx=(3,0))
    folder=tk.StringVar(value=ui_config.get('folder') or default_data());game=tk.StringVar(value=ui_config.get('game',''));workshop=tk.StringVar(value=ui_config.get('workshop',''));playset=tk.StringVar();allmods=tk.BooleanVar(value=True);query=tk.StringVar();onlyactive=tk.BooleanVar(value=True);flt=tk.StringVar(value='全部'); status=tk.StringVar(value='请选择 Wyccc data 文件夹，读取播放集后开始扫描。'); q=queue.Queue(); state=None; report=None; extras=[]; busy=False; selection={}; playset_ids={}; prefs=Preferences(); usecache=tk.BooleanVar(value=True); tagged_extra=tk.BooleanVar(value=False);debug=tk.BooleanVar(value=False);approvals=[]; complete_independent=tk.BooleanVar(value=False);review_nonloc=tk.BooleanVar(value=False);gen_label=tk.StringVar(value="生成汉化合集");last_generated=None
    def choose(var):
        p=filedialog.askdirectory(initialdir=var.get() or str(Path.home()));
        if p: var.set(p)
    for row,label,var in [(0,'Wyccc 数据目录',folder),(1,'游戏目录',game),(2,'工坊目录',workshop)]:
        ttk.Label(settings,text=label).grid(row=row,column=0,sticky='w',padx=4,pady=3);ttk.Entry(settings,textvariable=var).grid(row=row,column=1,sticky='ew',padx=4);ttk.Button(settings,text='浏览',command=lambda v=var:choose(v)).grid(row=row,column=2,padx=4)
    def choose_rpfm():
        p=filedialog.askopenfilename(parent=settings_win,filetypes=[('RPFM executable','*.exe'),('All files','*')]);
        if p:rpfm_path.set(p)
    ttk.Label(settings,text='RPFM 可执行文件').grid(row=3,column=0,sticky='w',padx=4,pady=8);ttk.Entry(settings,textvariable=rpfm_path).grid(row=3,column=1,sticky='ew',padx=4);ttk.Button(settings,text='浏览',command=choose_rpfm).grid(row=3,column=2,padx=4)
    def load():
        nonlocal state,playset_ids
        if busy:return
        try:
            state=engine.load_state(folder.get());game.set(ui_config.get('game') or state['game']);workshop.set(ui_config.get('workshop') or state['workshop']);playset_ids={f"{p['name']} [{len(state['orders'][p['id']])}] · {p['id'][:8]}":p['id'] for p in state['sets']}; combo['values']=list(playset_ids);playset.set(next((k for k,v in playset_ids.items() if v==state['current']),next(iter(playset_ids),'')));status.set(f"读取成功：{len(state['sets'])} 个播放集，{len(state['items'])} 条工坊缓存。");settings_win.withdraw()
        except Exception as e: messagebox.showerror('读取失败',str(e))
    ttk.Button(header,text='读取MOD目录',command=load).grid(row=0,column=4,padx=3)
    ttk.Label(header,text='播放集',style='Header.TLabel').grid(row=0,column=2,sticky='e',padx=6);combo=ttk.Combobox(header,textvariable=playset,state='readonly',width=24);combo.grid(row=0,column=3,sticky='ew',padx=4);combo.bind('<<ComboboxSelected>>',lambda e:status.set('播放集已切换，请重新扫描后设置或生成汉化。'))
    def extra():
        extras.extend(x for x in filedialog.askopenfilenames(filetypes=[('PACK','*.pack')]) if x not in extras);status.set(f'已额外添加 {len(extras)} 个 PACK，仅用于扫描。')
    ttk.Button(settings,text='额外 PACK',command=extra).grid(row=6,column=2,padx=4)
    def scan():
        nonlocal busy
        if busy:return
        if not state or playset.get() not in playset_ids:messagebox.showinfo('提示','请先读取MOD目录（Wyccc data）。');return
        if not Path(workshop.get()).is_dir() and not Path(game.get()).is_dir() and not extras:
            if not messagebox.askyesno('路径不存在','本机路径不可用，只读取播放集及缓存信息？'):return
        params=(folder.get(),playset_ids[playset.get()],allmods.get(),list(extras),game.get(),workshop.get());busy=True;scanbtn.config(state='disabled');bar.start(12);cache_enabled=usecache.get()
        def work():
            try:q.put(('done',run_scan(*params,progress=lambda n,t,s:q.put(('progress',n,t,s)),cache_enabled=cache_enabled)))
            except Exception as e:q.put(('error',str(e)))
        threading.Thread(target=work,daemon=True).start()
    scanbtn=ttk.Button(header,text='开始扫描',command=scan,style='Accent.TButton');scanbtn.grid(row=0,column=5,padx=3)
    ttk.Checkbutton(settings,text='扫描全部已下载工坊 PACK（未启用汉化也可作为候选）',variable=allmods).grid(row=4,column=1,sticky='w',pady=4)
    ttk.Checkbutton(settings,text='使用扫描缓存',variable=usecache).grid(row=4,column=2,columnspan=2,sticky='w')
    ttk.Checkbutton(header,text='DEBUG',variable=debug,style='Header.TCheckbutton').grid(row=0,column=6,padx=5)
    debug.trace_add('write',lambda *_:gen_label.set('预览并生成 PACK' if debug.get() else '生成汉化合集'))
    ttk.Checkbutton(settings,text='加载创意工坊简介中的网络图片',variable=remote_images).grid(row=5,column=1,sticky='w',pady=4)
    ttk.Label(settings_debug,text='DEBUG 模式',style='Title.TLabel').pack(anchor='w',pady=(0,10))
    ttk.Checkbutton(settings_debug,text='启用 DEBUG 模式',variable=debug).pack(anchor='w',pady=5)
    ttk.Checkbutton(settings_debug,text='审核并迁移非LOC资源（可选，默认跳过）',variable=review_nonloc).pack(anchor='w',pady=5)
    extra_toggle=ttk.Checkbutton(settings_debug,text='额外提取已验证工坊ID文件内未归属文本（实验性）',variable=tagged_extra);extra_toggle.pack(anchor='w',pady=5)
    ttk.Label(settings_debug,text='独立纯LOC额外词条默认保留。开启 DEBUG 后，四个调试工具与常用按钮在主界面底部同一行显示。',wraplength=480).pack(anchor='w',pady=8)
    def save_ui_settings():
        ui_config.update(folder=folder.get(),game=game.get(),workshop=workshop.get(),rpfm=rpfm_path.get(),remote_images=remote_images.get())
        try:ui_helpers.save_settings(ui_config)
        except OSError as e:messagebox.showerror('设置保存失败',str(e),parent=settings_win);return
        settings_win.withdraw();render_info(nav_item());status.set('设置已保存。路径变化后请重新读取并扫描。')
    ttk.Button(settings_shell,text='完成',command=save_ui_settings,style='Accent.TButton').pack(anchor='e',pady=(12,0))
    if not folder.get():status.set('请通过右上角设置指定 MOD 目录（Wyccc data），再读取播放集。')
    bar=ttk.Progressbar(root,mode='indeterminate',length=100);bar.grid(row=2,column=0,sticky='ew',padx=12,pady=(0,5))
    workspace=ttk.Panedwindow(root,orient='horizontal');workspace.grid(row=3,column=0,sticky='nsew',padx=10,pady=(0,6))
    bottom=ttk.Frame(workspace,padding=10,style='Panel.TFrame',width=365);scanpage=ttk.Frame(workspace,padding=10,style='Panel.TFrame',width=440);configpage=ttk.Frame(workspace,padding=10,style='Panel.TFrame',width=440)
    for panel,w in [(bottom,3),(scanpage,4),(configpage,4)]:workspace.add(panel,weight=w)
    for panel in (bottom,scanpage,configpage):panel.columnconfigure(0,weight=1)
    def initial_sashes():
        root.update_idletasks();w=workspace.winfo_width()
        if w>100:workspace.sashpos(0,int(w*.29));workspace.sashpos(1,int(w*.645))
    root.after(150,initial_sashes)
    bottom.rowconfigure(4,weight=3);bottom.rowconfigure(6,weight=1);scanpage.rowconfigure(2,weight=1)
    ttk.Label(bottom,text='MOD 详情',style='Section.TLabel').grid(row=0,column=0,sticky='w',pady=(0,5))
    cover=tk.Canvas(bottom,height=210,background='#120f0f',highlightthickness=1,highlightbackground='#594233');cover.grid(row=1,column=0,sticky='ew')
    detail_title=tk.StringVar(value='请选择 MOD')
    meta_id=tk.StringVar(value='')
    meta_author=tk.StringVar(value='')
    meta_created=tk.StringVar(value='')
    meta_updated=tk.StringVar(value='')
    meta_file=tk.StringVar(value='')
    detailframe=ttk.Frame(bottom,style='PanelFlat.TFrame',padding=(8,6));detailframe.grid(row=2,column=0,sticky='ew')
    detailframe.columnconfigure(0,weight=1);detailframe.columnconfigure(1,weight=1)
    title_label=ttk.Label(detailframe,textvariable=detail_title,style='Title.TLabel',wraplength=340,justify='left')
    title_label.grid(row=0,column=0,columnspan=2,sticky='ew',pady=(0,4))
    ttk.Label(detailframe,textvariable=meta_file,style='Muted.TLabel',justify='left',wraplength=340).grid(row=1,column=0,columnspan=2,sticky='ew',pady=(0,4))
    ttk.Label(detailframe,textvariable=meta_id,style='Muted.TLabel',justify='left').grid(row=2,column=0,sticky='w',pady=1)
    ttk.Label(detailframe,textvariable=meta_author,style='Muted.TLabel',justify='left').grid(row=2,column=1,sticky='w',pady=1,padx=(10,0))
    ttk.Label(detailframe,textvariable=meta_created,style='Muted.TLabel',justify='left').grid(row=3,column=0,sticky='w',pady=1)
    ttk.Label(detailframe,textvariable=meta_updated,style='Muted.TLabel',justify='left').grid(row=3,column=1,sticky='w',pady=1,padx=(10,0))
    def wrap_meta(e):
        title_label.configure(wraplength=max(180,e.width-18))
    detailframe.bind('<Configure>',wrap_meta)
    ttk.Label(bottom,text='简介',style='Section.TLabel').grid(row=3,column=0,sticky='w',pady=(7,3))
    descframe=ttk.Frame(bottom);descframe.grid(row=4,column=0,sticky='nsew');descframe.columnconfigure(0,weight=1);descframe.rowconfigure(0,weight=1)
    detailbox=tk.Text(descframe,wrap='word',height=10,borderwidth=0,padx=8,pady=6,state='disabled');detailbox.grid(row=0,column=0,sticky='nsew');ds=ttk.Scrollbar(descframe,command=detailbox.yview);ds.grid(row=0,column=1,sticky='ns');detailbox.configure(yscrollcommand=ds.set);rich=rich_description.RichDescription(detailbox,remote_images.get)
    detail=tk.StringVar(value='选择一个 MOD 查看汉化来源');source_count=tk.StringVar(value='默认显示 3 行，可滚动查看全部来源')
    sourcehead=ttk.Frame(bottom,style='PanelFlat.TFrame');sourcehead.grid(row=5,column=0,sticky='ew',pady=(8,3));ttk.Label(sourcehead,text='可用汉化来源',style='Section.TLabel').pack(side='left');ttk.Label(sourcehead,textvariable=source_count,style='Muted.TLabel').pack(side='right')
    sourceframe=ttk.Frame(bottom);sourceframe.grid(row=6,column=0,sticky='nsew');sourceframe.columnconfigure(0,weight=1);sourceframe.rowconfigure(0,weight=1)
    s_cols=('name','state','author','created','updated','match','coverage','evidence');sources=ttk.Treeview(sourceframe,columns=s_cols,displaycolumns=('name','coverage'),show='headings',selectmode='browse',height=3,style='Source.Treeview');sources.grid(row=0,column=0,sticky='nsew')
    source_scroll=ttk.Scrollbar(sourceframe,orient='vertical',command=sources.yview);source_scroll.grid(row=0,column=1,sticky='ns');sources.configure(yscrollcommand=source_scroll.set)
    for c,l,w in zip(s_cols,['汉化来源','已启用','作者','上传日期','更新日期','匹配/歧义','估算覆盖','证据'],[260,65,100,100,100,100,90,250]):sources.heading(c,text=l);sources.column(c,width=w,stretch=c=='name',minwidth=50,anchor='w' if c=='name' else 'center')
    resource_count=tk.StringVar(value='0 项');resourcehead=ttk.Frame(scanpage,style='PanelFlat.TFrame');resourcehead.grid(row=0,column=0,sticky='ew',pady=(0,8));ttk.Label(resourcehead,text='汉化资源',style='Section.TLabel').pack(side='left');ttk.Label(resourcehead,textvariable=resource_count,style='Muted.TLabel').pack(side='right')
    toolbar=ttk.Frame(scanpage,style='PanelFlat.TFrame');toolbar.grid(row=1,column=0,sticky='ew',pady=(0,8));toolbar.columnconfigure(0,weight=1)
    ttk.Entry(toolbar,textvariable=query).grid(row=0,column=0,sticky='ew',padx=(0,4));ttk.Combobox(toolbar,textvariable=flt,values=['全部','有KEY匹配','部分汉化（待补）','缺少LOC汉化','汉化候选包','含中文原MOD','有冲突','读取异常'],state='readonly',width=12).grid(row=0,column=1)
    show_added=tk.BooleanVar(value=False);ttk.Checkbutton(toolbar,text='仅启用',variable=onlyactive).grid(row=1,column=0,sticky='w');ttk.Checkbutton(toolbar,text='显示已加入',variable=show_added).grid(row=1,column=1,sticky='w')
    frame=ttk.Frame(scanpage);frame.grid(row=2,column=0,sticky='nsew');frame.columnconfigure(0,weight=1);frame.rowconfigure(0,weight=1)
    cols=('active','name','status','keys','sources','updated','choice','add');tree=ttk.Treeview(frame,columns=cols,displaycolumns=('name','sources','add'),show='tree headings',selectmode='browse');tree.grid(row=0,column=0,sticky='nsew');scroll=ttk.Scrollbar(frame,orient='vertical',command=tree.yview);scroll.grid(row=0,column=1,sticky='ns');tree.configure(yscrollcommand=scroll.set);xs=ttk.Scrollbar(frame,orient='horizontal',command=tree.xview);xs.grid(row=1,column=0,sticky='ew');tree.configure(xscrollcommand=xs.set)
    tree.heading('#0',text='#');tree.column('#0',width=76,minwidth=54,stretch=False,anchor='center')
    for c,l,w in zip(cols,['启用','MOD / 工坊名称','分类 / 状态','待匹配KEY','来源','最近更新 (UTC)','汉化选择','添加'],[55,260,95,55,55,115,170,45]):tree.heading(c,text=l);tree.column(c,width=w,stretch=c=='name',minwidth=35,anchor='w' if c=='name' else 'center')
    detail_index=None
    resource_sort=tk.StringVar(value='默认顺序');resource_desc=tk.BooleanVar(value=False);config_sort=tk.StringVar(value='默认顺序');config_desc=tk.BooleanVar(value=False)
    def sort_menu(parent,field,desc,callback,fields):
        b=ttk.Menubutton(parent,text='排序');menu=tk.Menu(b,tearoff=False);b.configure(menu=menu)
        for label in fields:menu.add_radiobutton(label=label,variable=field,value=label,command=callback)
        menu.add_separator();menu.add_checkbutton(label='降序',variable=desc,command=callback);return b
    def best_coverage(m):
        h=engine.suggested_source(m) or {};return h.get('coverage')
    def suggested_count(m):
        return sum(1 for s in m.get('sources',[]) if s.get('matched')) + sum(1 for s in m.get('metadata_candidates',[]) if s.get('matched'))
    def can_add(m):
        if not report:return False
        saved=prefs.selections(report['playset']).get(m['id'])
        return bool(m.get('active') and not m.get('translation_candidate') and collection.candidates(m) and saved in (None,'none'))
    thumb_cache={}
    tree_images=[]
    ct_images=[]
    def _find_preview_file(m):
        try:
            path=Path(m.get('path') or '')
            if not path:return None
            exts=('.png','.jpg','.jpeg','.webp')
            files=[path.with_suffix(ext) for ext in exts]
            if m.get('wid'):
                files += [path.parent/(name+ext) for name in ('preview','thumbnail','image','cover') for ext in exts]
                if path.parent.is_dir():
                    imgs=[f for f in path.parent.iterdir() if f.is_file() and f.suffix.lower() in exts]
                    if len(imgs)==1:files += imgs
            for f in files:
                if f.is_file() and f.stat().st_size < 20*1024*1024:
                    return f
        except Exception:
            return None
        return None
    def thumb_for(m,size=(56,56)):
        key=(m.get('id'),size)
        if key in thumb_cache:return thumb_cache[key]
        try:
            from PIL import Image,ImageTk,ImageOps
            f=_find_preview_file(m)
            if f:
                with Image.open(f) as im:
                    im=ImageOps.exif_transpose(im).convert('RGB')
                    im.thumbnail(size)
                    photo=ImageTk.PhotoImage(im,master=root)
                    thumb_cache[key]=photo
                    return photo
        except Exception:
            pass
        thumb_cache[key]=''
        return ''
    def active_order_map():
        if not report or not report.get('playset'):return {}
        order={};n=0
        for m in report['mods']:
            if m.get('active'):
                n+=1;order[m['id']]=n
        return order
    def selected():
        if not report or detail_index is None:return None
        return report['mods'][detail_index] if 0<=detail_index<len(report['mods']) else None
    def source_selected():
        m=selected();items=displayed_sources(m) if m else [];ids=sources.selection();return items[int(ids[0])] if ids and int(ids[0])<len(items) else None
    def displayed_sources(m):
        # Display ranking only: do not alter automatic source selection or candidate eligibility.
        return sorted(m['sources']+m.get('metadata_candidates',[]),key=lambda h:(h.get('coverage') is not None,h.get('coverage') or 0,h.get('matched',0)),reverse=True)
    def choice_text(m):
        saved=prefs.selections(report['playset']).get(m['id'])
        if m.get('translation_candidate') or not m.get('eligible_keys'):return '—'
        if saved is None or saved=='none':return '未加入'
        if saved=='auto':
            suggestion=engine.suggested_source(m)
            return '已加入 · 自动：'+suggestion['name'] if suggestion else '已加入 · 待重选'
        if saved=='none':return '关闭（待导出）'
        h=next((s for s in collection.candidates(m) if s['id']==saved),None)
        return '已加入 · '+h['name'] if h else '已加入 · 来源失效'
    def refresh(*_):
        nonlocal detail_index
        if not report:return
        prev=tree.selection();tree.delete(*tree.get_children());tree_images.clear();f=flt.get();kw=query.get().casefold();order_map=active_order_map();rows=[]
        for i in ui_helpers.order_rows(range(len(report['mods'])),resource_sort.get(),resource_desc.get(),lambda i:report['mods'][i],lambda i:best_coverage(report['mods'][i])):
            m=report['mods'][i];matched=any(s['matched'] for s in m['sources']);name=m['alias'] or m['name']
            if onlyactive.get() and not m['active']:continue
            if not show_added.get() and prefs.selections(report['playset']).get(m['id']) not in (None,'none'):continue
            if kw not in (name+' '+m['name']+' '+m['filename']+' '+m['wid']).casefold():continue
            if f=='部分汉化（待补）' and not (0<m.get('union_matched',0)<m.get('eligible_keys',0)) or f=='有KEY匹配' and not matched or f=='缺少LOC汉化' and (matched or not m.get('eligible_keys')) or f=='汉化候选包' and not m.get('translation_candidate') or f=='含中文原MOD' and not m.get('native_candidate') or f=='有冲突' and not m.get('distinct_conflicts') or f=='读取异常' and m['status']=='已扫描':continue
            rows.append(i)
        def default_rank(i):
            m=report['mods'][i]
            return (0 if can_add(m) else 1, -(suggested_count(m)), (m.get('alias') or m.get('name') or '').casefold())
        if resource_sort.get()=='默认顺序':
            rows=sorted(rows,key=default_rank,reverse=resource_desc.get())
        for i in rows:
            m=report['mods'][i];st=m['status'];name=m['alias'] or m['name']
            if st=='已扫描':st=m.get('role','')
            addable='+' if can_add(m) else '—'
            img=thumb_for(m); order=str(order_map.get(m['id'],''))
            if img: tree_images.append(img)
            tree.insert('','end',iid=str(i),text=order,image=img,values=('是' if m['active'] else '否',name,st,m.get('eligible_keys',0),sum(s['matched']>0 for s in m['sources']),m['updated'],choice_text(m),addable))
        if prev and tree.exists(prev[0]) and int(prev[0])==detail_index:tree.selection_set(prev[0]);tree.see(prev[0])
        if _ and prev and not tree.exists(prev[0]):detail_index=None
        resource_count.set(f'{len(tree.get_children())} 项');show();refresh_collection()
    sort_menu(toolbar,resource_sort,resource_desc,refresh,ui_helpers.SORTS).grid(row=0,column=2,padx=(4,0))
    nav_source=False
    cover_original=None;cover_photo=None;cover_key=None;cover_job=None
    def draw_cover():
        nonlocal cover_photo,cover_job
        cover_job=None;cover.delete('all');w=max(1,cover.winfo_width());h=max(1,cover.winfo_height())
        if cover_original is not None:
            try:
                from PIL import Image, ImageTk, ImageOps
                # Preserve the full artwork, with a dark letterbox instead of cropping.
                im=ImageOps.contain(cover_original,(max(1,w-4),max(1,h-4)),Image.Resampling.LANCZOS);cover_photo=ImageTk.PhotoImage(im,master=root);cover.create_image(w//2,h//2,image=cover_photo,anchor='center');return
            except Exception:pass
        cover_photo=None;cover.create_text(w//2,h//2,text='暂无本地封面' if nav_item() else '选择 MOD 查看封面',fill='#8d7765',font=('Microsoft YaHei UI' if sys.platform=='win32' else 'Noto Sans CJK SC',10))
    def schedule_cover(event=None):
        nonlocal cover_job
        if cover_job is not None:root.after_cancel(cover_job)
        cover_job=root.after(60,draw_cover)
    cover.bind('<Configure>',schedule_cover)
    def resize_cover(event=None):
        if bottom.winfo_height()<100:return
        # Reserve an independent description viewport, including when DEBUG expands the footer.
        fixed=sum(w.winfo_reqheight() for w in bottom.grid_slaves() if w not in (cover,descframe))
        min_desc=95 if root.winfo_height()>=800 else 65
        height=max(58,min(245,bottom.winfo_height()-fixed-min_desc-49))
        if int(cover.cget('height'))!=height:cover.configure(height=height)
    def fit_left(event=None):root.after_idle(resize_cover)
    bottom.bind('<Configure>',fit_left,add='+');detailframe.bind('<Configure>',fit_left,add='+')
    def show_preview(m):
        nonlocal cover_original,cover_key
        key=m.get('path') if m else None
        if key!=cover_key:
            cover_key=key;cover_original=None
            if key:
                try:
                    from PIL import Image, ImageOps
                    path=Path(key);exts=('.png','.jpg','.jpeg','.webp');files=[path.with_suffix(ext) for ext in exts]
                    if m.get('wid'):
                        files += [path.parent/(name+ext) for name in ('preview','thumbnail','image','cover') for ext in exts]
                        if path.parent.is_dir():
                            images=[f for f in path.parent.iterdir() if f.is_file() and f.suffix.lower() in exts]
                            if len(images)==1:files+=images
                    file=next((x for x in files if x.is_file() and x.stat().st_size<20*1024*1024),None)
                    if file:
                        with Image.open(file) as im:
                            cover_original=ImageOps.exif_transpose(im).convert('RGB');cover_original.thumbnail((1200,1200))
                except Exception:cover_original=None
        schedule_cover()
    def full_mod(item):
        if not item or not report:return item
        return next((x for x in report['mods'] if x['id']==item['id']),item)
    def render_info(item):
        m=full_mod(item);detail_title.set(m.get('name','请选择 MOD') if m else '请选择 MOD');show_preview(m)
        if not m:
            meta_file.set('');meta_id.set('');meta_author.set('');meta_created.set('');meta_updated.set('')
            rich.render('扫描后，在中间或右侧选择 MOD。',None);fit_left();return
        meta_file.set(m.get('filename',''))
        meta_id.set('创意工坊 ID\n'+str(m.get('wid') or '本地'))
        meta_author.set('作者\n'+str(m.get('author') or '未知'))
        meta_created.set('创建时间\n'+str(m.get('created_time') or m.get('created') or '未知'))
        meta_updated.set('更新时间\n'+str(m.get('updated_time') or m.get('updated') or '未知'))
        rich.render(m.get('description') or '暂无本地缓存简介',m.get('id'));fit_left()
    def show(*_):
        nonlocal nav_source,detail_index
        if _ and tree.selection():
            detail_index=int(tree.selection()[0]);ct.selection_remove(*ct.selection())
        nav_source=False
        sources.delete(*sources.get_children());m=selected();update_nav();render_info(m)
        if not m:source_count.set('默认显示 3 行，可滚动查看全部来源');detail.set('选择一个 MOD 查看汉化来源');return
        total=len(m['sources'])+len(m.get('metadata_candidates',[]));source_count.set(f'显示 3 行 / 共 {total} 项，可滚动查看全部')
        s=m['scan'];detail.set(f"{m['name']}  |  ID: {m['wid'] or '本地'}  |  作者: {m['author'] or '未知'}  |  上传: {m['created'] or '未知'}  |  LOC: {s.get('loc_files','—')}  |  汉字KEY: {s.get('han_keys','—')}  |  读取错误: {len(s.get('errors',[]))}  |  合并覆盖估算: {m.get('union_coverage') if m.get('union_coverage') is not None else '—'}  |  估算缺失: {max(0,m.get('eligible_keys',0)-m.get('union_matched',0)) if m.get('union_matched',0) else '—'}  |  冲突: {m.get('distinct_conflicts',0)}  {m.get('path_note','')}")
        for i,h in enumerate(displayed_sources(m)):sources.insert('','end',iid=str(i),values=(h['name']+(f" [额外 {h['extra_count']} KEY]" if h.get('extra_count') else '')+(' [仅线索/歧义]' if not h['matched'] else ' [需确认]' if h['partial'] else ''),'是' if h['active'] else '否',h['author'],h['created'],h['updated'],f"{h['matched']} / {h['ambiguous']}",f"{h['coverage']}%" if h['coverage'] is not None else '未验证',' / '.join(h['evidence'])))
    def save_choice(value=None):
        m=selected()
        if not m or busy:return
        if value=='none':
            commit_choices({m['id']:None});return
        if value=='auto':
            if prefs.selections(report['playset']).get(m['id']) not in (None,'none'):
                status.set('此 MOD 已加入，保留现有汉化来源。');return
            try:updates=collection.auto_add(report,m)
            except ValueError as e:status.set(str(e));return
            if commit_choices(updates):
                best=engine.suggested_source(m) or {};extra=best.get('extra_count',0)
                status.set('已自动加入：'+m['name']+ (f'；独立汉化含 {extra} 条额外词条，将一并保留（详见报告）' if extra else '；可继续选择其他MOD。'))
            return
        h=source_selected() if value is None else None
        open_detail(m, h['id'] if h and h.get('matched') else value)
    def open_detail(m,initial=None):
        if busy or not report:return
        if playset_ids.get(playset.get())!=report['playset']:messagebox.showerror('请重新扫描','当前播放集已变化。');return
        if m not in collection.targets(report):messagebox.showinfo('提示','请选择当前播放集内含待匹配文本的原MOD。');return
        choices=collection.candidates(m)
        if not choices:messagebox.showinfo('暂无汉化','没有可用本地汉化来源；请自行订阅汉化并重新扫描。');return
        mid=m['id']; saved=prefs.selections(report['playset']).get(mid)
        win=tk.Toplevel(root);win.title('选择汉化来源');win.geometry('980x520');win.minsize(760,400);win.transient(root);win.grab_set();win.columnconfigure(0,weight=1);win.rowconfigure(2,weight=1)
        ttk.Button(win,text='← 返回（不保存）',command=win.destroy).grid(row=0,column=0,sticky='w',padx=12,pady=8)
        ttk.Label(win,text=m['name'],style='Title.TLabel',wraplength=900).grid(row=1,column=0,sticky='w',padx=12,pady=6)
        f=ttk.Frame(win,padding=12);f.grid(row=2,column=0,sticky='nsew');f.columnconfigure(0,weight=1);f.rowconfigure(0,weight=1)
        tv=ttk.Treeview(f,columns=('name','author','created','updated','coverage'),show='headings',selectmode='browse');tv.grid(row=0,column=0,sticky='nsew');sb=ttk.Scrollbar(f,command=tv.yview);sb.grid(row=0,column=1,sticky='ns');tv.configure(yscrollcommand=sb.set)
        for c,label,w in [('name','汉化来源',360),('author','作者',140),('created','上传日期',110),('updated','更新日期',110),('coverage','估算覆盖',90)]:tv.heading(c,text=label);tv.column(c,width=w,stretch=c=='name')
        lookup={'auto':None};best=choices[0];tv.insert('','end',iid='auto',values=('系统自动选择（推荐：'+best['name']+'）'+(f" [额外 {best['extra_count']} KEY]" if best.get('extra_count') else ''),'','',best.get('updated',''),str(best.get('coverage','—'))+'%'))
        for h in choices:
            lookup[h['id']]=h;tv.insert('','end',iid=h['id'],values=(h['name']+(f" [额外 {h['extra_count']} KEY]" if h.get('extra_count') else ''),h.get('author',''),h.get('created',''),h.get('updated',''),str(h.get('coverage','—'))+'%'))
        pick=initial or saved or 'auto';tv.selection_set(pick if pick in lookup else 'auto');tv.see(tv.selection()[0]);fb=tk.BooleanVar(value=prefs.fallbacks(report['playset']).get(mid,True))
        ttk.Checkbutton(win,text='允许其他来源补充缺失词条（不覆盖所选译文）',variable=fb).grid(row=3,column=0,sticky='w',padx=12,pady=6)
        foot=ttk.Frame(win,padding=12);foot.grid(row=4,column=0,sticky='ew')
        def detail_item():return lookup.get(tv.selection()[0]) if tv.selection() else None
        def steam(client):
            item=detail_item()
            if not item or not item.get('wid'):return
            try:steam_links.open_item(item['wid'],client)
            except Exception as e:messagebox.showerror('跳转失败',str(e),parent=win)
        detail_nav=[ttk.Button(foot,text=label,command=lambda c=client:steam(c)) for label,client in [('跳转到客户端页面',True),('跳转到浏览器页面',False)]]
        for b in detail_nav:b.pack(side='left',padx=4)
        def detail_nav_state(*_):
            item=detail_item()
            for b in detail_nav:b.configure(state='normal' if item and item.get('wid') else 'disabled')
        tv.bind('<<TreeviewSelect>>',detail_nav_state);detail_nav_state()
        def confirm():
            if not tv.selection():return
            v=tv.selection()[0]
            if commit_choices({mid:v},{mid:fb.get()}):
                item=best if v=='auto' else lookup[v]; extra=item.get('extra_count',0)
                win.destroy();status.set('已保存：'+m['name']+(f'；独立汉化含 {extra} 条额外KEY，将保留。' if extra else '。'))
                if extra and v!='auto':messagebox.showinfo('额外词条提示',f'此独立汉化包包含 {extra} 个未在已扫描原MOD中找到归属的额外KEY，将一并提取；可能是旧文本或原版覆盖。可在生成报告中查看。')
        ttk.Button(foot,text='保存修改' if saved else '加入我的汉化合集',command=confirm,style='Accent.TButton').pack(side='right')
    def set_role():
        m=selected()
        if not m or busy:return
        win=tk.Toplevel(root);win.title('修正分类');win.transient(root);win.grab_set();r=tk.StringVar(value=prefs.roles().get(m['id'],'自动'))
        ttk.Label(win,text=m['name'],wraplength=500,padding=10).pack()
        for v in ('自动','原MOD','文本汉化','混合汉化（需确认）'):ttk.Radiobutton(win,text=v,value=v,variable=r).pack(anchor='w',padx=12,pady=3)
        def apply():
            if r.get()=='自动':prefs.roles().pop(m['id'],None)
            else:prefs.roles()[m['id']]=r.get()
            try:prefs.save()
            except Exception as e:messagebox.showerror('保存失败',str(e));return
            win.destroy();status.set('分类已保存，请重新扫描以更新匹配结果。')
        ttk.Button(win,text='保存（下次扫描生效）',command=apply).pack(pady=12)
    def show_conflicts():
        m=selected()
        if not m:return
        win=tk.Toplevel(root);win.title('译文冲突对比');win.geometry('900x600');t=tk.Text(win,wrap='word');t.pack(fill='both',expand=True)
        t.insert('end',f"独立冲突 KEY：{m.get('distinct_conflicts',0)}（最多展示100条）\n\n")
        for item in m.get('conflict_examples',[]):
            t.insert('end',item['key']+'\n')
            for v in item['variants']:t.insert('end','  '+v['source']+'：'+v['text']+'\n')
            t.insert('end','\n')
        t.config(state='disabled')
    def open_item(source=False,client=False):
        m=source_selected() if source else selected()
        if not m or not m['wid']:messagebox.showinfo('提示','该项没有工坊ID。');return
        try:steam_links.open_item(m['wid'],client)
        except Exception as e:messagebox.showerror('跳转失败',str(e))
    def open_workshop(item):
        if not item or not item.get('wid'):return
        try:steam_links.open_item(item['wid'],True)
        except Exception as e:messagebox.showerror('跳转失败',str(e))
    def main_source(m):
        if not m:return None
        v=prefs.selections(report['playset']).get(m['id'])
        return engine.suggested_source(m) if v in (None,'none','auto') else next((h for h in collection.candidates(m) if h['id']==v),None)
    def file_menu(menu,item,enabled=True):
        item=full_mod(item);path=item.get('path','') if item else '';valid=enabled and bool(path)
        def run(fn):
            try:fn()
            except Exception as e:messagebox.showerror('操作失败',str(e))
        def copy():root.clipboard_clear();root.clipboard_append(path);status.set('已复制 MOD 文件路径。')
        menu.add_separator()
        menu.add_command(label='复制MOD文件路径',command=copy,state='normal' if valid else 'disabled')
        menu.add_command(label='打开MOD文件目录',command=lambda:run(lambda:ui_helpers.open_folder(path)),state='normal' if valid else 'disabled')
        menu.add_command(label='用RPFM打开',command=lambda:run(lambda:ui_helpers.open_rpfm(path,rpfm_path.get())),state='normal' if valid else 'disabled')
    def context_menu(event,source=False):
        view=sources if source else tree;item=view.identify_row(event.y)
        if not item:return
        view.selection_set(item)
        if source:source_nav()
        else:show(event)
        m=source_selected() if source else selected()
        if not m:return
        menu=tk.Menu(root,tearoff=False)
        menu.add_command(label='创意工坊页面',command=lambda:open_workshop(m),state='normal' if m.get('wid') else 'disabled')
        h=m if source else main_source(m)
        if not source:menu.add_command(label='汉化资源创意工坊页面',command=lambda:open_workshop(h),state='normal' if h and h.get('wid') else 'disabled')
        menu.add_command(label='创意工坊页面（浏览器）',command=lambda:open_item(source),state='normal' if m.get('wid') else 'disabled')
        file_menu(menu,m)
        if source and debug.get():menu.add_command(label='高级：审核此来源非LOC资源',command=lambda:approve_resources(m),state='normal' if m.get('matched') else 'disabled')
        try:menu.tk_popup(event.x_root,event.y_root)
        finally:menu.grab_release()
    tree.bind('<Button-3>',lambda e:context_menu(e));sources.bind('<Button-3>',lambda e:context_menu(e,True))
    def manual_action(importing=False):
        nonlocal busy
        if busy:return
        if not report:
            messagebox.showinfo('人工补译','请先扫描并将原MOD加入个人汉化合集。');return
        ids=ct.selection()
        if len(ids)!=1:
            messagebox.showinfo('人工补译','请在我的汉化合集中选中一个原MOD，再导出或导入译文。');return
        m=config_map.get(ids[0])
        if not m:
            messagebox.showinfo('人工补译','所选原MOD当前不可用，请重新扫描。');return
        if not m['active'] or m.get('translation_candidate') or not any(h.get('matched',0)>0 for h in m.get('sources',[])):
            messagebox.showinfo('人工补译','仅支持已有实际汉化来源的启用原MOD；没有现成汉化的MOD请自行寻找汉化。');return
        if playset_ids.get(playset.get())!=report['playset'] or game.get()!=report['game'] or workshop.get()!=report['workshop']:
            messagebox.showerror('请重新扫描','播放集或路径已变化。');return
        selection=dict(prefs.selections(report['playset']))
        if selection.get(m['id']) in (None,'none'):messagebox.showinfo('人工补译','请先将该MOD加入个人汉化合集。');return
        if importing:path=filedialog.askopenfilename(title='导入已补译TSV',filetypes=[('TSV','*.tsv'),('文本','*.txt')])
        else:path=filedialog.asksaveasfilename(title='导出未汉化词条',defaultextension='.tsv',initialfile='WH3LM_missing_'+(m['wid'] or 'local')+'.tsv',filetypes=[('TSV','*.tsv')])
        if not path:return
        # Exports must never overwrite any source PACK or files in game/Workshop/Wyccc.
        dest=Path(path).resolve()
        if not importing and (dest.suffix.lower()!='.tsv' or any(p and (Path(p).resolve()==dest or Path(p).resolve() in dest.parents) for p in (report['game'],report['workshop'],folder.get()))):
            messagebox.showerror('无效目录','请选择游戏、工坊和Wyccc目录以外的TSV。');return
        busy=True;scanbtn.config(state='disabled');genbtn.config(state='disabled');bar.start(12);snapshot=report;mid=m['id'];fallbacks=dict(prefs.fallbacks(report['playset']));cache_enabled=usecache.get();use_extra=tagged_extra.get();use_complete=complete_independent.get();status.set('正在核验所选MOD的可用来源及缺失词条…')
        def work():
            try:
                store=manual.Store();saved=store.read();p=generator.plan(snapshot,selection,lambda n,t,s:q.put(('genprogress',n,t,s)),fallback=fallbacks,manual_entries={} if importing else saved,use_scan_cache=cache_enabled,tagged_extra=use_extra,complete_independent=use_complete)
                rows=[r for r in p['missing_rows'] if r['mod_id']==mid]
                if importing:
                    n,blank=store.import_table(path,rows);q.put(('manualdone',f'已保存 {n} 条人工译文，忽略 {blank} 条空译文。下次生成PACK时自动补充。'))
                else:
                    manual.export_table(path,rows);q.put(('manualdone',f'已导出 {len(rows)} 条缺失词条。只填写 translation 列，保存为UTF-8 TSV，再导入。'))
            except Exception as e:q.put(('manualerror',str(e)))
        threading.Thread(target=work,daemon=True).start()
    def inspect():
        m=selected();h=source_selected()
        if not m:return
        win=tk.Toplevel(root);win.title('扫描明细（只读）');win.geometry('900x520');t=tk.Text(win,wrap='word');t.pack(fill='both',expand=True);t.insert('1.0',json.dumps(h if h else {k:v for k,v in m.items() if k!='description'},ensure_ascii=False,indent=2));t.config(state='disabled')
    def export():
        if not report or busy:return
        p=filedialog.asksaveasfilename(defaultextension='.json',initialfile='WH3LM_scan_report.json',filetypes=[('JSON','*.json')]);
        if p:Path(p).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');status.set('扫描报告已导出。')
    buttons=ttk.Frame(bottom);buttons.grid(row=7,column=0,sticky='ew',pady=(5,0))
    def nav_item():return source_selected() if nav_source else selected()
    def jump(client):
        item=nav_item()
        if item and item.get('wid'):open_item(nav_source,client)
    nav_buttons=[ttk.Button(buttons,text=label,command=lambda c=client:jump(c),state='disabled') for label,client in [('跳转到客户端页面',True),('跳转到浏览器页面',False)]]
    for b in nav_buttons:b.pack(side='left',padx=4)
    ttk.Button(buttons,text='全部来源',command=lambda:save_choice()).pack(side='right',padx=2)
    def update_nav():
        item=nav_item();valid=bool(item and item.get('wid'))
        for b in nav_buttons:b.configure(state='normal' if valid else 'disabled')
    def source_nav(*_):
        nonlocal nav_source
        # Replace the existing cover/title/metadata/description in place.
        # Keep the original MOD and its candidate list as the matching context.
        h=source_selected()
        nav_source=h is not None
        update_nav()
        render_info(h if h else selected())
        if h:
            status.set(f"来源：{h['name']} · 作者 {h.get('author') or '未知'} · 匹配 {h.get('matched',0)} KEY · 更新 {h.get('updated') or '未知'}")
    def original_nav(event):
        nonlocal nav_source
        if tree.identify_row(event.y):
            show(event);nav_source=False;sources.selection_remove(*sources.selection());update_nav();render_info(selected())
            if tree.identify_column(event.x)==f"#{list(tree['displaycolumns']).index('add')+1}" and tree.set(tree.identify_row(event.y),'add')=='+':save_choice('auto')
    sources.bind('<<TreeviewSelect>>',source_nav)
    sources.bind('<Double-1>',lambda e:save_choice() if source_selected() else None)
    sources.bind('<ButtonRelease-1>',lambda e:source_nav() if sources.identify_row(e.y) else None,add='+')
    picks=ttk.Frame(scanpage);picks.grid(row=3,column=0,sticky='ew',pady=6);picks.columnconfigure((0,1),weight=1)
    def resource_action(value=None):
        if not tree.selection():status.set('请在汉化资源列表中选择一个原MOD。');return
        save_choice(value)
    for i,(name,fn) in enumerate([('选择来源 / 加入',resource_action),('自动加入',lambda:resource_action('auto'))]):ttk.Button(picks,text=name,command=fn).grid(row=0,column=i,sticky='ew',padx=3,pady=3)
    def batch(current=False):
        if not report or busy:return
        ids=[report['mods'][int(i)]['id'] for i in tree.get_children()] if current else None
        updates=collection.fill_unconfigured(report,prefs.selections(report['playset']),ids)
        if not updates:messagebox.showinfo('提示','没有可新增且具有有效来源的项目。');return
        if messagebox.askyesno('批量添加',f'将 {len(updates)} 个尚未加入的原MOD以自动来源加入合集？已有选择保持不变。'):commit_choices(updates)
    ttk.Button(picks,text='批量添加搜索结果',command=lambda:batch(True)).grid(row=1,column=0,sticky='ew',padx=3,pady=3)
    ttk.Button(picks,text='自动添加全部',command=batch).grid(row=1,column=1,sticky='ew',padx=3,pady=3)
    def approve_resources(h=None):
        h=h or source_selected()
        if not report or busy:return
        if not h:status.set('请先选中一个汉化来源，再审核非LOC资源。');return
        m=next((x for x in report['mods'] if x['id']==h['id']),None)
        if not m or not h['matched'] or not m.get('translation_candidate'):messagebox.showinfo('提示','请选择有KEY匹配的汉化来源。');return
        try:entries=resources.inventory(m)
        except Exception as e:messagebox.showerror('资源读取失败',str(e));return
        if not entries:messagebox.showinfo('提示','没有可审核的非LOC文件。');return
        win=tk.Toplevel(root);win.title('人工确认非LOC资源迁移');win.geometry('1000x550');ttk.Label(win,text='仅勾选确定属于所需汉化的文件。脚本、UI、DB可能影响功能；不自动推断依赖。压缩资源暂不支持。',wraplength=950).pack(pady=8)
        lf=ttk.Frame(win);lf.pack(fill='both',expand=True,padx=8);lf.columnconfigure(0,weight=1);lf.rowconfigure(0,weight=1)
        lb=tk.Listbox(lf,selectmode='extended',exportselection=False);lb.grid(row=0,column=0,sticky='nsew');ly=ttk.Scrollbar(lf,command=lb.yview);ly.grid(row=0,column=1,sticky='ns');lx=ttk.Scrollbar(lf,orient='horizontal',command=lb.xview);lx.grid(row=1,column=0,sticky='ew');lb.configure(yscrollcommand=ly.set,xscrollcommand=lx.set);existing={a['path'] for a in approvals if a['source']==m['id']}
        for i,e in enumerate(entries):
            lb.insert('end',('【压缩/超限】 ' if e.compressed or e.size>resources.MAX_FILE else '')+e.name)
            if e.name in existing:lb.selection_set(i)
        def save():
            chosen=[entries[i] for i in lb.curselection()]
            if any(e.compressed or e.size>resources.MAX_FILE for e in chosen):messagebox.showerror('不支持','请取消压缩或超限文件。');return
            approvals[:]=[a for a in approvals if a['source']!=m['id']]+[dict(source=m['id'],path=e.name,stamp=m['file_stamp']) for e in chosen];review_nonloc.set(True);status.set(f'本次会话已批准 {len(approvals)} 个非LOC文件。');win.destroy()
        controls=ttk.Frame(win);controls.pack(pady=8)
        def select_supported():
            lb.selection_clear(0,'end')
            for i,e in enumerate(entries):
                if not e.compressed and e.size<=resources.MAX_FILE:lb.selection_set(i)
        ttk.Button(controls,text='全选可迁移资源',command=select_supported).pack(side='left',padx=5)
        ttk.Button(controls,text='取消全选',command=lambda:lb.selection_clear(0,'end')).pack(side='left',padx=5)
        ttk.Button(controls,text='保存选中资源',command=save).pack(side='left',padx=5)
        ttk.Label(win,text='全选包含来源中可能与当前MOD无关的文件；请核对后保存。').pack(pady=(0,5))
    def generate(approved_preview=None):
        nonlocal busy
        if busy:return
        if not report:messagebox.showinfo('提示','请先扫描当前播放集。');return
        if playset_ids.get(playset.get())!=report['playset'] or game.get()!=report['game'] or workshop.get()!=report['workshop']:
            messagebox.showerror('请重新扫描','播放集或路径已变化。');return
        try:
            latest=engine.load_state(folder.get())
            if list(dict.fromkeys(latest['orders'][report['playset']]))!=[m['id'] for m in report['mods'] if m['active']]:raise ValueError('Wyccc 播放集已变化，请重新扫描。')
            latest['game']=game.get();latest['workshop']=workshop.get()
            found=engine.discover(latest,report['playset'],allmods.get(),extras)
            if {(m['id'],m['path'],m['active']) for m in found}!={(m['id'],m['path'],m['active']) for m in report['mods']}:raise ValueError('扫描范围或PACK路径变化，请重新扫描。')
            if any(m.get('role')!='WH3LM生成包（勿作来源）' and prefs.roles().get(m['id'],m.get('auto_role'))!=m.get('role') for m in report['mods'] if m.get('auto_role')):raise ValueError('分类已变化，请重新扫描。')
        except Exception as e:messagebox.showerror('请重新扫描',str(e));return
        is_debug=debug.get()
        if is_debug and approved_preview is None:
            preview();return
        if is_debug:
            try:
                if approved_preview!=preview_signature():raise ValueError('配置已变化，请重新预览后生成。')
            except Exception as e:messagebox.showerror('预览失效',str(e));return
        try:target='自选独立目录（DEBUG）' if is_debug else str(deployment.destination(report['game']))
        except Exception as e:messagebox.showerror('路径错误',str(e));return
        p=filedialog.askdirectory(title='DEBUG：选择游戏/工坊之外的输出目录',initialdir=str(Path.home())) if is_debug else None
        if is_debug and not p:return
        selected_prefs=dict(prefs.selections(report['playset']));snapshot=report;forbidden=(folder.get(),);use_fallback=dict(prefs.fallbacks(report['playset']));use_extra=tagged_extra.get();approved=list(approvals) if review_nonloc.get() else [];use_complete=complete_independent.get();cache_enabled=usecache.get();review_mode=review_nonloc.get()
        busy=True;scanbtn.config(state='disabled');genbtn.config(state='disabled');bar.start(12);status.set('生成前正在重新核验PACK…')
        def work():
            try:
                args=(snapshot,selected_prefs);progress=lambda n,t,s:q.put(('genprogress',n,t,s));opts=dict(forbidden=forbidden,fallback=use_fallback,tagged_extra=use_extra,approvals=approved,manual_entries=manual.Store().read(),complete_independent=use_complete,use_scan_cache=cache_enabled,review_nonloc=review_mode)
                out=generator.export_bundle(*args,p,progress,**opts) if is_debug else deployment.export_install(*args,progress,**opts)
                q.put(('generated',*out,is_debug))
            except Exception as e:q.put(('generror',str(e)))
        threading.Thread(target=work,daemon=True).start()
    footer=ttk.Frame(root,padding=(10,6),style='Header.TFrame');footer.grid(row=6,column=0,sticky='ew');genbtn=ttk.Button(footer,textvariable=gen_label,command=generate,style='Generate.TButton');genbtn.pack(side='right',padx=4)
    ttk.Label(footer,text='请退出游戏后生成',style='Header.TLabel').pack(side='right',padx=8)
    def commit_choices(updates,fall=None):
        if busy or not report:return False
        if playset_ids.get(playset.get())!=report['playset']:messagebox.showerror('请重新扫描','当前播放集已变化。');return False
        try:report['preferences']=collection.set_choices(prefs,report['playset'],updates,fall)
        except Exception as e:messagebox.showerror('保存失败',str(e));return False
        report['fallbacks']=dict(prefs.fallbacks(report['playset']))
        refresh();status.set(f'已更新 {len(updates)} 项个人汉化配置；未修改游戏。');return True
    cq=tk.StringVar();cs=tk.StringVar(value='尚未扫描 · 0 个项目');config_map={}
    configpage.columnconfigure(0,weight=1);configpage.rowconfigure(2,weight=1)
    head=ttk.Frame(configpage);head.grid(row=0,column=0,sticky='ew');ttk.Label(head,text='我的汉化合集',style='Section.TLabel').pack(side='left');ttk.Label(head,textvariable=cs,style='Muted.TLabel').pack(side='right')
    filters=ttk.Frame(configpage);filters.grid(row=1,column=0,sticky='ew',pady=8);filters.columnconfigure(1,weight=1);ttk.Label(filters,text='搜索').grid(row=0,column=0,padx=4);ttk.Entry(filters,textvariable=cq).grid(row=0,column=1,sticky='ew',padx=5)
    def back_library():tree.focus_set()
    ttk.Button(filters,text='清除筛选',command=lambda:cq.set('')).grid(row=0,column=2,padx=4)
    wrap=ttk.Frame(configpage);wrap.grid(row=2,column=0,sticky='nsew');wrap.columnconfigure(0,weight=1);wrap.rowconfigure(0,weight=1)
    ct=ttk.Treeview(wrap,columns=('name','mode','source','coverage','fallback','remove'),displaycolumns=('name','mode','coverage','remove'),show='tree headings',selectmode='extended');ct.grid(row=0,column=0,sticky='nsew');sb2=ttk.Scrollbar(wrap,command=ct.yview);sb2.grid(row=0,column=1,sticky='ns');ct.configure(yscrollcommand=sb2.set);xc=ttk.Scrollbar(wrap,orient='horizontal',command=ct.xview);xc.grid(row=1,column=0,sticky='ew');ct.configure(xscrollcommand=xc.set)
    ct.heading('#0',text='#');ct.column('#0',width=76,minwidth=54,stretch=False,anchor='center')
    for c,label,width in [('name','原 MOD',250),('mode','方式',55),('source','主要汉化来源',250),('coverage','覆盖',65),('fallback','补充来源',85),('remove','移除',45)]:ct.heading(c,text=label);ct.column(c,width=width,stretch=c in ('name','source'),anchor='w' if c in ('name','source') else 'center')
    def config_selected():
        ids=ct.selection()
        if len(ids)>1:
            status.set('此操作仅支持单个MOD，请选中一项。');return None
        return ids[0] if ids else None
    def edit_config():
        mid=config_selected();m=config_map.get(mid)
        if m:open_detail(m)
        elif mid:messagebox.showinfo('提示','原MOD当前不可用，可移除或重新扫描。')
    def remove_config():
        ids=ct.selection()
        if ids:commit_choices({mid:None for mid in ids})
    def clear_collection():
        if not report or busy:return
        sel=prefs.selections(report['playset'])
        if sel and messagebox.askyesno('清空个人合集','移除全部已添加项目？不会修改游戏；重新生成时才应用。'):commit_choices({k:None for k in sel})
    def refresh_collection(*_):
        if not report:return
        prev=ct.selection();ct.delete(*ct.get_children());ct_images.clear();config_map.clear();lookup={m['id']:m for m in collection.targets(report)};rows=collection.configuration(report,prefs.selections(report['playset']));kw=cq.get().casefold();order_map=active_order_map()
        for r in ui_helpers.order_rows(rows,config_sort.get(),config_desc.get(),lambda r:lookup.get(r['id']) or r,lambda r:r.get('coverage')):
            if kw not in (r['name']+' '+r['source']).casefold():continue
            key=r['id'];m=lookup.get(key);config_map[key]=m;img=thumb_for(m or {});order=str(order_map.get(key,''))
            if img: ct_images.append(img)
            ct.insert('','end',iid=key,text=order,image=img,values=(r['name'],r['mode'],r['source'] or '—',f"{r['coverage']}%" if r['coverage'] is not None else '—','开启' if prefs.fallbacks(report['playset']).get(key,True) else '关闭','−'))
        keep_selection=report_details.visible_selection(prev,ct.exists)
        if keep_selection and not tree.selection():ct.selection_set(*keep_selection)
        cs.set(f'{len(rows)} 项 · 手动 {sum(r["mode"]=="手动" for r in rows)}')
    sort_menu(filters,config_sort,config_desc,refresh_collection,ui_helpers.SORTS).grid(row=0,column=3,padx=4)
    cq.trace_add('write',refresh_collection)
    def select_all_collection(event=None):
        ct.selection_set(*ct.get_children());return 'break'
    ct.bind('<Control-a>',select_all_collection);ct.bind('<Control-A>',select_all_collection)
    ct.bind('<Delete>',lambda e:remove_config())
    def config_open(source=False,client=True):
        mid=config_selected();m=config_map.get(mid)
        if not m:return
        if source:
            v=prefs.selections(report['playset']).get(mid);m=engine.suggested_source(m) if v=='auto' else next((h for h in collection.candidates(m) if h['id']==v),None)
        if not m or not m.get('wid'):messagebox.showinfo('提示','没有可用工坊ID。');return
        try:steam_links.open_item(m['wid'],client)
        except Exception as e:messagebox.showerror('跳转失败',str(e))
    def advanced_details():
        mid=config_selected()
        if not mid or not report:return
        row=next((r for r in collection.configuration(report,prefs.selections(report['playset'])) if r['id']==mid),None)
        if not row:return
        m=config_map.get(mid);h=next((x for x in collection.candidates(m) if x['id']==row['source_id']),None) if m else None
        win=tk.Toplevel(root);win.title('高级详情 · '+row['name']);win.geometry('760x370');win.transient(root)
        text=f"原MOD：{row['name']}\n主要来源：{row['source'] or '—'}\n迁移状态：{row['state']}\n预计主来源覆盖率：{row['coverage']}%\n\n非LOC资源：默认跳过；如需迁移，请人工选择确认为此汉化所需的文件。跳过不代表原包可完整替代。\n所选来源及补充来源的完整风险清单，请查看生成报告。"
        ttk.Label(win,text=text,wraplength=700,justify='left',padding=16).pack(fill='x')
        ttk.Button(win,text='审核主来源非LOC资源',command=lambda:approve_resources(h),state='normal' if h and h.get('partial') else 'disabled').pack(pady=8)
        ttk.Button(win,text='查看生成报告（共享/冲突/额外词条）',command=lambda:show_generation_report('shared',mid)).pack(pady=4)
        ttk.Button(win,text='查看生成报告（该MOD的跳过词条）',command=lambda:show_generation_report('skipped',mid)).pack(pady=6)
        ttk.Button(win,text='清空全部非LOC资源批准',command=lambda:(approvals.clear(),status.set('已清空资源批准'))).pack(pady=4)
        ttk.Button(win,text='关闭',command=win.destroy).pack(pady=8)
    def config_context(e):
        i=ct.identify_row(e.y)
        if not i:return
        if i not in ct.selection():ct.selection_set(i)
        menu=tk.Menu(root,tearoff=False);single='normal' if len(ct.selection())==1 else 'disabled'
        menu.add_command(label='修改来源',command=edit_config,state=single);menu.add_command(label='高级详情',command=advanced_details,state=single);menu.add_command(label=f'移除选中项（{len(ct.selection())}）',command=remove_config);m=config_map.get(i);h=main_source(m);menu.add_command(label='创意工坊页面',command=lambda:open_workshop(m),state='normal' if single=='normal' and m and m.get('wid') else 'disabled');menu.add_command(label='汉化资源创意工坊页面',command=lambda:open_workshop(h),state='normal' if single=='normal' and h and h.get('wid') else 'disabled');file_menu(menu,m,single=='normal')
        try:menu.tk_popup(e.x_root,e.y_root)
        finally:menu.grab_release()
    ct.bind('<Button-3>',config_context)
    actions=ttk.Frame(configpage);actions.grid(row=3,column=0,sticky='ew',pady=6)
    for i,(label,cmd) in enumerate([('修改来源',edit_config),('高级详情',advanced_details),('移除选中项',remove_config),('全选',select_all_collection),('清空合集',clear_collection)]):ttk.Button(actions,text=label,command=cmd).grid(row=i//3,column=i%3,sticky='ew',padx=3,pady=3)
    for i in range(3):actions.columnconfigure(i,weight=1)
    def update_config_nav(*_):
        nonlocal detail_index
        ids=ct.selection()
        if len(ids)==1 and report:
            tree.selection_remove(*tree.selection());detail_index=next((i for i,x in enumerate(report['mods']) if x['id']==ids[0]),None);show()
    ct.bind('<<TreeviewSelect>>',update_config_nav,add='+')
    def collection_click(event):
        item=ct.identify_row(event.y)
        if item and ct.identify_column(event.x)=='#4':commit_choices({item:None})
        elif item:update_config_nav()
    def drag_prepare(side,row):
        if busy or not report or playset_ids.get(playset.get())!=report['playset']:return None,()
        saved=prefs.selections(report['playset'])
        if side=='resource':
            m=report['mods'][int(row)]
            ids=tuple(collection.fill_unconfigured(report,saved,[m['id']]))
        else:
            ids=tuple(i for i in (ct.selection() if row in ct.selection() else (row,)) if i in saved and ct.exists(i))
        return (id(report),report['playset']),ids
    def drag_transfer(token,side,ids):
        nonlocal detail_index
        if busy or not report or token!=(id(report),report['playset']) or playset_ids.get(playset.get())!=report['playset']:
            status.set('拖拽未应用：请等待当前操作完成或重新扫描。');return
        saved=prefs.selections(report['playset'])
        updates=collection.fill_unconfigured(report,saved,ids) if side=='resource' else {i:None for i in ids if i in saved}
        if not updates:status.set('没有可变更的项目；已有来源保持不变。');return
        if not commit_choices(updates):return
        if side=='resource':
            tree.selection_remove(*tree.selection());visible=[i for i in updates if ct.exists(i)]
            if visible:ct.selection_set(*visible);ct.see(visible[0]);ct.focus_set();update_config_nav()
            extra=sum((engine.suggested_source(m) or {}).get('extra_count',0) for m in report['mods'] if m['id'] in updates)
            status.set(f'拖拽加入 {len(updates)} 项 · 自动匹配来源'+(f'；独立汉化额外 {extra} KEY 将保留（详见报告）' if extra else '')+' · 未修改游戏')
        else:
            ct.selection_remove(*ct.selection());visible=[i for i in tree.get_children() if report['mods'][int(i)]['id'] in updates]
            if visible:tree.selection_set(visible[0]);tree.see(visible[0]);tree.focus_set();show(True)
            else:detail_index=None;show()
            status.set(f'拖拽移出 {len(updates)} 项 · 未删除 MOD 文件，未修改游戏')
    dragdrop.CollectionDrag(root,tree,ct,{'resource':scanpage,'collection':configpage},status,drag_prepare,drag_transfer,{'resource':original_nav,'collection':collection_click},{'resource':lambda e:open_detail(selected()) if selected() else None,'collection':lambda e:edit_config()})
    supplement_bar=ttk.Frame(configpage);supplement_bar.grid(row=4,column=0,sticky='ew',pady=(2,4))
    # 已加入项可执行人工补译。
    ttk.Button(supplement_bar,text='导出缺失 TSV',command=manual_action).pack(side='left',padx=4)
    ttk.Button(supplement_bar,text='导入译文 TSV',command=lambda:manual_action(True)).pack(side='left',padx=4)
    # 人工补译操作仅在选中合集项目时执行。
    ttk.Label(configpage,text='仅生成已加入项目；配置按播放集保存。原汉化来源须手动停用；请退出游戏后生成。详细风险见生成报告。',style='Muted.TLabel',wraplength=350).grid(row=5,column=0,sticky='w',pady=4)
    def preview_signature():
        return (id(report),folder.get(),playset.get(),game.get(),workshop.get(),allmods.get(),tuple(extras),dict(prefs.selections(report['playset'])),dict(prefs.roles()),dict(prefs.fallbacks(report['playset'])),tagged_extra.get(),complete_independent.get(),debug.get(),list(approvals) if review_nonloc.get() else [],manual.Store().read(),usecache.get(),review_nonloc.get())
    def preview():
        nonlocal busy
        if busy or not report:return
        try:sig=preview_signature()
        except Exception as e:messagebox.showerror('预览失败',str(e));return
        busy=True;scanbtn.config(state='disabled');genbtn.config(state='disabled');bar.start(12);status.set('正在计算实际生成覆盖率及停用风险…');snapshot=report
        def work():
            try:
                r=generator.plan(snapshot,sig[7],lambda n,t,s:q.put(('genprogress',n,t,s)),fallback=sig[9],tagged_extra=sig[10],complete_independent=sig[11],manual_entries=sig[14],use_scan_cache=sig[15]);_,audit=resources.collect(snapshot,r,sig[13]);r['resource_migration']=audit;q.put(('previewdone',r,sig))
            except Exception as e:q.put(('generror',str(e)))
        threading.Thread(target=work,daemon=True).start()
    def preview_window(r,sig):
        win=tk.Toplevel(root);win.title('个人汉化合集 · 实际生成预览（未写入）');win.geometry('1160x650');win.transient(root);win.grab_set();win.columnconfigure(0,weight=1);win.rowconfigure(2,weight=1)
        summary=collection.preview_summary(r);ttk.Label(win,text=f"预计写入 {summary['keys']:,} KEY · {summary['included']} 个原MOD · 未加入/关闭 {summary['closed']} 项",style='Title.TLabel',padding=10).grid(row=0,column=0,sticky='w');ttk.Label(win,text=f"跳过 {summary['skipped']} KEY · 缺失/部分读取 {summary['missing']} 包 · 停用审核 {summary['review']} 包 · 需保留 {summary['keep']} 包 · 混合来源 {summary['protected']} 包。不得批量停用未审核来源。"+(' 无译文时可能保留旧生成包，请查看安装状态。' if not r['rows'] else ''),wraplength=1100,padding=10).grid(row=1,column=0,sticky='w')
        nb=ttk.Notebook(win);nb.grid(row=2,column=0,sticky='nsew',padx=10)
        def table_page(name,cols,rows,widths):
            f=ttk.Frame(nb);nb.add(f,text=name);f.rowconfigure(0,weight=1);f.columnconfigure(0,weight=1);tv=ttk.Treeview(f,columns=tuple(range(len(cols))),show='headings');tv.grid(row=0,column=0,sticky='nsew');sb=ttk.Scrollbar(f,command=tv.yview);sb.grid(row=0,column=1,sticky='ns');tv.configure(yscrollcommand=sb.set)
            for i,(label,width) in enumerate(zip(cols,widths)):tv.heading(i,text=label);tv.column(i,width=width,stretch=i==0,anchor='w')
            for row in rows:tv.insert('','end',values=row)
        names={m['id']:m['name'] for m in report['mods']}
        table_page('已加入原MOD', ['原MOD','模式','主来源','生成 / 总待译','覆盖','补充','备注'],[(t['name'],'自动' if t['preference']=='auto' else '关闭' if t['preference']=='none' else '手动',names.get(t['source'],'—'),f"{t['generated']} / {t['eligible']}",f"{t['coverage']}%",t['fallback_generated']+t['manual_generated'],t['reason'] or f"跳过 {t['skipped']}；额外 {t['extra_generated']}") for t in r['targets'] if t['preference']!='none'],[220,65,230,110,70,65,270])
        table_page('停用审核', ['原汉化包','审核结果','已替代','主动关闭','未归属'],[(x['name'],x['status'],x['replaced_keys'],x['intentionally_closed_keys'],x['unaccounted_keys']) for x in r['disable_review']],[350,290,100,100,100])
        table_page('保留与混合资源', ['来源','原因','非LOC文件','未迁移文件'],[(x['name'],x['reason'],len(x.get('nonloc_files',[])),len(x.get('remaining_nonloc_files',x.get('nonloc_files',[])))) for x in r['keep']+r['selected_protected_sources']],[300,440,120,120])
        table_page('缺失 / 跳过', ['原MOD或KEY','原因','来源'],[(x['name'],x['reason'],'') for x in r['missing_or_partial']]+[(x['key'],x['reason'],names.get(x.get('source'),'')) for x in r['skipped']],[420,330,230])
        foot=ttk.Frame(win,padding=10);foot.grid(row=3,column=0,sticky='ew');ttk.Button(foot,text='返回修改',command=win.destroy).pack(side='right',padx=5)
        def proceed():win.destroy();generate(sig)
        ttk.Button(foot,text='确认导出（DEBUG）',command=proceed,style='Accent.TButton').pack(side='right',padx=5);ttk.Label(foot,text='DEBUG：仅导出至自选目录，不修改游戏或 Wyccc。').pack(side='left')
    def open_report_folder(p=None):
        import os
        p=Path(p or data_dir()/'exports');p.mkdir(parents=True,exist_ok=True)
        if sys.platform=='win32':os.startfile(str(p))
        else:webbrowser.open(p.resolve().as_uri())
    def show_generation_report(kind='skipped',target=None):
        record=last_generated or report_details.latest_manifest(data_dir()/'exports')
        if not record:
            messagebox.showinfo('生成报告','尚无生成报告，请先生成汉化合集。');return
        dest,r=record
        win=tk.Toplevel(root);win.title('最近一次生成报告 · '+Path(dest).name);win.geometry('1160x660');win.transient(root);win.columnconfigure(0,weight=1);win.rowconfigure(2,weight=1)
        ttk.Label(win,text=f"生成 {r.get('generated_keys',0):,} KEY · 跳过 {len(r['skipped'])} · 缺失/部分读取 {len(r['missing_or_partial'])}",style='Title.TLabel',padding=8).grid(row=0,column=0,sticky='w')
        ttk.Label(win,text='跳过是未写入的词条记录；新版共享KEY全局保留一次，冲突按所选来源处理，详见共享/冲突分页；旧报告仍保留原记录。缺失/部分读取是文件记录（含全库其他项目），不是未汉化词条数。',wraplength=1100,padding=8).grid(row=1,column=0,sticky='w')
        nb=ttk.Notebook(win);nb.grid(row=2,column=0,sticky='nsew',padx=8)
        def page(k,title,cols,widths):
            f=ttk.Frame(nb);nb.add(f,text=title);f.columnconfigure(0,weight=1);f.rowconfigure(1,weight=1)
            search=tk.StringVar();ttk.Entry(f,textvariable=search).grid(row=0,column=0,sticky='ew',padx=4,pady=5)
            tv=ttk.Treeview(f,columns=tuple(range(len(cols))),show='headings',selectmode='browse');tv.grid(row=1,column=0,sticky='nsew')
            sy=ttk.Scrollbar(f,command=tv.yview);sy.grid(row=1,column=1,sticky='ns');sx=ttk.Scrollbar(f,orient='horizontal',command=tv.xview);sx.grid(row=2,column=0,sticky='ew');tv.configure(yscrollcommand=sy.set,xscrollcommand=sx.set)
            for i,(label,width) in enumerate(zip(cols,widths)):tv.heading(i,text=label);tv.column(i,width=width,stretch=False,anchor='w')
            detailbox=tk.Text(f,height=6,wrap='word');detailbox.grid(row=3,column=0,sticky='ew',padx=4,pady=5);detailbox.configure(state='disabled')
            rows=report_details.diagnostic_rows(r,k,target)
            def select(*_):
                detailbox.configure(state='normal');detailbox.delete('1.0','end')
                if tv.selection():
                    row=rows[int(tv.selection()[0])];detailbox.insert('1.0','\n'.join(f'{a}: {b}' for a,b in zip(cols,row)))
                detailbox.configure(state='disabled')
            def refill(*_):
                tv.delete(*tv.get_children());kw=search.get().casefold()
                for i,row in enumerate(rows):
                    if kw in ' '.join(map(str,row)).casefold():tv.insert('','end',iid=str(i),values=tuple(str(v).replace('\n',' | ') for v in row))
                select()
            search.trace_add('write',refill);tv.bind('<<TreeviewSelect>>',select);refill();return f
        a=page('skipped','跳过词条'+('（所选MOD）' if target else ''),['原MOD','KEY','原因','汉化来源','来源PACK路径','内部LOC文件'],[220,360,260,220,360,360])
        b=page('missing','缺失 / 部分读取（全库）',['MOD','关联范围','原因','PACK路径/文件名','读取错误'],[260,140,240,440,420]);c=page('shared','共享 / 冲突 / 额外词条',['KEY','类型','采用来源','最终译文','关联原MOD','未加入但受影响的MOD','候选译文及来源'],[300,170,200,360,300,280,500]);nb.select(b if kind=='missing' else c if kind=='shared' else a)
        foot=ttk.Frame(win,padding=8);foot.grid(row=3,column=0,sticky='ew');ttk.Button(foot,text='打开本次报告文件夹',command=lambda:open_report_folder(dest)).pack(side='left');ttk.Button(foot,text='关闭',command=win.destroy).pack(side='right')
        if target:ttk.Button(foot,text='查看全部跳过词条',command=lambda:show_generation_report('skipped')).pack(side='left',padx=6)
    ttk.Button(footer,text='打开生成报告',command=show_generation_report,width=0).pack(side='left',padx=3)
    ttk.Button(footer,text='报告目录',command=open_report_folder,width=0).pack(side='left',padx=3)
    for name,fn in [('冲突对比',show_conflicts),('修正分类',set_role)]:ttk.Button(footer,text=name,command=fn,width=0).pack(side='left',padx=3)
    # DEBUG actions share the same physical footer and horizontal alignment.
    debug_buttons=[ttk.Button(footer,text=label,command=fn,style='FooterCompact.TButton',width=0) for label,fn in [
        ('审核所选来源资源',approve_resources),('清空资源批准',lambda:(approvals.clear(),status.set('已清空资源批准'))),('扫描明细',inspect),('导出报告',export)]]
    def debug_visibility(*_):
        if debug.get():
            for b in debug_buttons:b.pack(side='left',padx=2)
            extra_toggle.configure(state='normal')
        else:
            for b in debug_buttons:b.pack_forget()
            extra_toggle.configure(state='disabled')
            tagged_extra.set(False);complete_independent.set(False)
    debug.trace_add('write',debug_visibility);debug_visibility()
    statusbar=ttk.Frame(root);statusbar.grid(row=4,column=0,sticky='ew');ttk.Label(statusbar,textvariable=status,padding=(10,4),wraplength=850).pack(side='left',fill='x',expand=True)
    skip_button=ttk.Button(statusbar,text='查看跳过词条',command=lambda:show_generation_report('skipped'));skip_button.pack(side='right',padx=4)
    shared_button=ttk.Button(statusbar,text='查看共享/冲突/额外词条',command=lambda:show_generation_report('shared'));shared_button.pack(side='right',padx=4)
    missing_button=ttk.Button(statusbar,text='查看缺失/部分读取',command=lambda:show_generation_report('missing'));missing_button.pack(side='right',padx=4)
    tree.bind('<<TreeviewSelect>>',show)
    show()
    for v in (query,flt,onlyactive,show_added):v.trace_add('write',refresh)
    def poll():
        nonlocal report,busy,last_generated,detail_index
        try:
            while True:
                event=q.get_nowait()
                if event[0]=='progress':status.set(f'扫描 {event[1]}/{event[2]}：{event[3]}')
                elif event[0]=='genprogress':status.set(f'生成前核验 {event[1]}/{event[2]}：{event[3]}')
                elif event[0]=='previewdone':
                    busy=False;bar.stop();scanbtn.config(state='normal');genbtn.config(state='normal');status.set('生成预览完成，尚未修改游戏。');preview_window(event[1],event[2])
                elif event[0]=='generated':
                    busy=False;bar.stop();scanbtn.config(state='normal');genbtn.config(state='normal');dest,r,was_debug=event[1:];last_generated=(dest,r);shared_button.config(text=f"共享/冲突/额外 ({len(r.get('shared_conflicts',[]))})");skip_button.config(text=f"查看跳过 ({len(r['skipped'])})");missing_button.config(text=f"查看缺失/部分读取 ({len(r['missing_or_partial'])})");status.set(f"生成：{r['generated_keys']} KEY；安装状态：{r.get('installation',{}).get('status','DEBUG仅导出')}。再次生成前建议重新扫描。")
                    if was_debug:messagebox.showinfo('导出完成',f"报告：{dest}\n安装：{r.get('installation',{}).get('status','DEBUG仅导出')}\n目标：{r.get('installation',{}).get('target',str(dest))}\n生成KEY：{r['generated_keys']}；人工补译：{sum(t.get('manual_generated',0) for t in r['targets'])}；待补译：{r.get('missing_manual_count',0)}\n关闭候选KEY：{r['closed_keys']}\n跳过：{len(r['skipped'])}；缺失/部分读取：{len(r['missing_or_partial'])}\n停用审核候选：{len(r['disable_review'])}；保留汉化包：{len(r['keep'])}\n"+('PACK 已回读校验。' if r['pack'] else '没有可导出的KEY；请检查安装状态，若旧包被保留请手动禁用。')+'\n请阅读停用审核清单；不要直接批量禁用原包。')
                    else:
                        install=r.get('installation',{}).get('status');label={'installed':'已写入游戏 DATA','removed_all_closed':'已备份移除旧生成包','old_retained_no_rows':'无可生成译文，旧包保留','report_only':'仅生成报告'}.get(install,install);status.set(f"生成完成：{r['generated_keys']:,} KEY · {label}。"+(f" 已保留 {sum('独立包额外词条' in d.get('kind','') for d in r.get('shared_conflicts',[]))} 个额外KEY，详见报告。" if any('独立包额外词条' in d.get('kind','') for d in r.get('shared_conflicts',[])) else '')+(' 请手动禁用旧包。' if install=='old_retained_no_rows' else ''))
                elif event[0] in ('manualdone','manualerror'):
                    busy=False;bar.stop();scanbtn.config(state='normal');genbtn.config(state='normal');status.set(event[1]);(messagebox.showinfo if event[0]=='manualdone' else messagebox.showerror)('人工补译',event[1])
                elif event[0]=='generror':
                    busy=False;bar.stop();scanbtn.config(state='normal');genbtn.config(state='normal');messagebox.showerror('生成失败',event[1]);status.set('生成失败，请检查提示及报告目录；不要直接禁用原包。')
                elif event[0]=='done':
                    tree.selection_remove(*tree.selection());detail_index=None;report=event[1];report['preferences']=dict(prefs.selections(report['playset']));busy=False;bar.stop();scanbtn.config(state='normal');refresh();m=report['mods'];status.set(f"完成：{len(m)} 项，{sum(x['active'] for x in m)} 项启用，{sum(x['status'] in ('已扫描','部分读取') for x in m)} 项已读，{sum(any(s['matched'] for s in x['sources']) for x in m)} 项有KEY匹配，{sum(0<x.get('union_matched',0)<x.get('eligible_keys',0) and x['active'] for x in m)} 项估算部分汉化。缓存命中 {report['cache']['hits']}，重读 {report['cache']['misses']}。未修改游戏。"+(' '+report['cache_warning'] if report['cache_warning'] else ''))
                else:busy=False;bar.stop();scanbtn.config(state='normal');messagebox.showerror('扫描失败',event[1]);status.set('扫描失败。')
        except queue.Empty:pass
        root.after(100,poll)
    root.after(100,poll)
    if folder.get():root.after(250,load)
    root.mainloop()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--fallback',action='store_true',help='允许其他来源补充缺失词条');p.add_argument('--tagged-extra',action='store_true',help='实验性提取已验证ID文件内未归属词条');p.add_argument('--install',action='store_true',help='扫描后生成并安装到游戏data（请退出游戏）');p.add_argument('--generate-to',help='扫描后导出个人汉化包到独立目录');p.add_argument('--data');p.add_argument('--playset');p.add_argument('--game');p.add_argument('--workshop');p.add_argument('--active-only',action='store_true');p.add_argument('--extra',action='append',default=[]);p.add_argument('--output',default='WH3LM_scan_report.json');p.add_argument('--inspect-pack');p.add_argument('--no-cache',action='store_true');a=p.parse_args()
    if a.inspect_pack:
        _,info=engine.scan_pack(a.inspect_pack);print(json.dumps(info,ensure_ascii=False,indent=2))
    elif a.data:
        r=run_scan(a.data,a.playset,not a.active_only,a.extra,a.game,a.workshop,lambda n,t,s:print(f'{n}/{t} {s}',file=sys.stderr),cache_enabled=not a.no_cache);Path(a.output).write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8');print('Report:',a.output)
        if a.install and a.generate_to:p.error('--install 与 --generate-to 不能同时使用')
        if a.install:
            dest,result=deployment.export_install(r,r['preferences'],forbidden=(a.data,),fallback=True if a.fallback else r['fallbacks'],tagged_extra=a.tagged_extra,manual_entries=manual.Store().read());print('Install:',dest,result['installation'])
        if a.generate_to:
            dest,result=generator.export_bundle(r,r['preferences'],a.generate_to,forbidden=(a.data,),fallback=True if a.fallback else r['fallbacks'],tagged_extra=a.tagged_extra,manual_entries=manual.Store().read());print('Export:',dest,'KEYs:',result['generated_keys'])
    else:gui()
