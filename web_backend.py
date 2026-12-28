"""WH3LM WebView bridge. All paths for MOD actions resolve from scan IDs, not HTML."""
import json, threading, webbrowser, os
import image_cache, playset_sources, updater
from functools import wraps
from pathlib import Path
from urllib.parse import urlsplit
import engine, generator, collection, deployment, manual, resources, report_details, ui_helpers, steam_links, output_names
from cache import Preferences, data_dir, ScanCache
from main import default_data

VERSION='0.7.1'

def endpoint(fn):
    @wraps(fn)
    def wrapped(self,*a,**kw):
        try:
            with self.lock:return {'ok':True,'value':fn(self,*a,**kw)}
        except Exception as e:return {'ok':False,'error':str(e)}
    return wrapped

class API:
    def __init__(self):
        self.lock=threading.RLock(); self.config=ui_helpers.load_settings(); self.config.setdefault('folder',default_data()); self.config.setdefault('game',''); self.config.setdefault('workshop',''); self.config.setdefault('rpfm',''); self.config.setdefault('remote_images',True); self.config.setdefault('usecache',True); self.config.setdefault('allmods',True); self.config.setdefault('debug',False); self.config.setdefault('tagged_extra',False); self.config.setdefault('review_nonloc',False)
        self.config.setdefault('playset_source','wyccc');self.config.setdefault('whmm_path',playset_sources.default_whmm());self.config.setdefault('official_path',playset_sources.default_official());self.state=None;self.report=None;self.prefs=Preferences();self.window=None;self.busy=False;self.status='就绪';self.progress=[0,0];self.preview_sig=None;self.preview_result=None;self.approvals=[];self.last=None;self.extra=[];self.job=0
        self.config.setdefault('per_playset_output',False)
        if not isinstance(self.config.get('output_labels'),dict):self.config['output_labels']={}
        self.updates=updater.UpdateService(VERSION)
    def _idle(self):
        if self.busy:raise ValueError('正在处理，请稍后操作。')
    def _ready(self):
        self._idle()
        if not self.report:raise ValueError('请先读取目录并扫描。')
    def _mod(self,mid):
        if not self.report:raise ValueError('请先扫描。')
        m=next((m for m in self.report['mods'] if m['id']==mid),None)
        if not m:raise ValueError('MOD 不存在或已失效。')
        return m
    def _output_name(self):
        r=self.report
        key=str(r.get('playset_source','wyccc'))+':'+str(r['playset'])
        return output_names.for_report(r,'playset' if self.config['per_playset_output'] else 'fixed',self.config['output_labels'].get(key,''))
    def _snapshot(self):
        if not self.report:return {'mods':[],'collection':[],'playset':None}
        p=self.report['playset']; sel=self.prefs.selections(p);order={mid:i+1 for i,mid in enumerate(dict.fromkeys(self.report.get('order',[])))};targets={m['id'] for m in collection.targets(self.report)}
        rows=[]
        for m in self.report['mods']:
            cand=collection.candidates(m);best=cand[0] if cand else {};saved=sel.get(m['id']);chosen=best if saved in (None,'none','auto') else next((s for s in cand if s['id']==saved),{})
            rows.append({k:m.get(k,'') for k in ('id','name','alias','filename','author','wid','created','updated','active','role','status','translation_candidate','native_candidate','eligible_keys','union_matched','distinct_conflicts')}|dict(order=order.get(m['id']),source_count=sum(s.get('matched',0)>0 for s in m.get('sources',[])),can_add=m['id'] in targets and bool(cand) and saved in (None,'none'),coverage=best.get('coverage'),chosen=chosen.get('id'),saved=saved))
        return dict(mods=rows,collection=collection.configuration(self.report,sel),playset=p,output_name=self._output_name())
    @endpoint
    def bootstrap(self):return dict(config=self.config,version=VERSION)
    @endpoint
    def update_status(self):return self.updates.snapshot()
    @endpoint
    def update_check(self,manual=True):return self.updates.check(bool(manual))
    @endpoint
    def update_configure(self,auto,beta):return self.updates.configure(auto,beta)
    @endpoint
    def update_ignore(self):return self.updates.ignore()
    @endpoint
    def update_download(self):return self.updates.download()
    @endpoint
    def update_ready(self):
        updater.mark_ready(VERSION);return True
    @endpoint
    def update_install(self):
        self._idle()
        if not self.window or not updater.onefile():raise ValueError('仅单文件 Windows EXE 支持安装')
        if self.updates.snapshot()['state']!='ready':raise ValueError('请先完成下载和校验')
        name=self.updates.snapshot()['release']['name']
        if not self.window.create_confirmation_dialog('WH3LM 更新','确认退出应用、备份旧 EXE 并安装已校验的新版本？\n新文件名：'+name):return False
        self.updates.install();self.busy=True
        threading.Thread(target=self.window.destroy,daemon=True).start();return True
    @endpoint
    def save_settings(self,config):
        self._idle();old=dict(self.config)
        if config.get('playset_source',old.get('playset_source')) not in ('wyccc','whmm','official'):raise ValueError('未知播放集来源')
        labels=config.get('output_labels',old['output_labels'])
        if not isinstance(labels,dict) or len(labels)>5000 or any(not isinstance(k,str) or len(k)>512 or not isinstance(v,str) or len(v)>100 for k,v in labels.items()):raise ValueError('无效的播放集命名配置')
        self.config['output_labels']=dict(labels)
        for k in ('folder','game','workshop','rpfm','playset_source','whmm_path','official_path'): self.config[k]=str(config.get(k,old.get(k,'')))
        for k in ('remote_images','usecache','allmods','debug','tagged_extra','review_nonloc','per_playset_output'): self.config[k]=bool(config.get(k,old.get(k)))
        if not self.config['debug']:self.config['tagged_extra']=False;self.config['review_nonloc']=False;self.approvals=[]
        ui_helpers.save_settings(self.config);self.preview_sig=None
        if any(old.get(k)!=self.config[k] for k in ('folder','game','workshop','allmods','playset_source','whmm_path','official_path')):self.report=None;self.state=None
        return dict(config=self.config,**self._snapshot())
    @endpoint
    def load(self):
        self._idle();s=playset_sources.load(self.config);self.state=s;self.report=None;self.approvals=[];self.preview_sig=None
        for k in ('game','workshop'):
            if not self.config.get(k):self.config[k]=s[k]
        return dict(sets=[dict(p,count=len(s['orders'][p['id']])) for p in s['sets']],current=s['current'],config=self.config,warnings=s.get('warnings',[]))
    def _progress(self,n,t,s):
        with self.lock:self.progress=[n,t];self.status=str(s)
    def _start(self,fn):
        self._idle();self.busy=True;self.job+=1;self.progress=[0,0];self.status='处理中…';self.error='';job=self.job
        def run():
            try: result=fn();
            except Exception as e:
                with self.lock:self.error=str(e);self.status='失败：'+str(e);self.busy=False
            else:
                with self.lock:self.result=result;self.status='完成';self.busy=False
        self.result=None;threading.Thread(target=run,daemon=True).start();return job
    @endpoint
    def poll(self):return dict(busy=self.busy,job=self.job,status=self.status,progress=self.progress,error=getattr(self,'error',''),result=getattr(self,'result',None))
    @endpoint
    def invalidate_scan(self):
        self._idle();self.report=None;self.preview_sig=None;self.approvals=[]
    @endpoint
    def scan(self,pid):
        self._idle()
        if not self.state or pid not in self.state['orders']:raise ValueError('请先读取有效播放集。')
        config=dict(self.config);self.report=None;self.approvals=[];self.preview_sig=None
        def work():
            s=playset_sources.load(config);
            if pid not in s['orders']:raise ValueError('播放集已变化，请重新读取MOD目录')
            s['game']=config['game'] or s['game'];s['workshop']=config['workshop'] or s['workshop'];mods=engine.discover(s,pid,config['allmods'],self.extra);cache=ScanCache() if config['usecache'] else None
            try:engine.match(mods,self._progress,cache,self.prefs.roles())
            finally:
                if cache:cache.close()
            with self.lock:self.report=dict(version=VERSION,playset=pid,playset_name=next(p['name'] for p in s['sets'] if p['id']==pid),playset_source=config['playset_source'],game=s['game'],workshop=s['workshop'],mods=mods,order=s['orders'][pid]);return {'kind':'scan','warnings':s.get('warnings',[]),**self._snapshot()}
        return self._start(work)
    @endpoint
    def detail(self,mid):
        m=self._mod(mid);p=self.report['playset'];ss=sorted(m.get('sources',[])+m.get('metadata_candidates',[]),key=lambda s:(s.get('coverage') is not None,s.get('coverage') or 0,s.get('matched',0)),reverse=True);valid={s['id'] for s in collection.candidates(m)}
        return dict(mod={k:m.get(k,'') for k in ('id','name','alias','filename','path','wid','author','created_time','updated_time','description','role')},sources=[dict(s,selectable=s['id'] in valid) for s in ss],fallback=self.prefs.fallbacks(p).get(mid,True),saved=self.prefs.selections(p).get(mid),recommended=next(iter(collection.candidates(m)),{}).get('id'))
    def thumbnail(self,mid,kind='cover'):
        # Resolve the permitted scan ID under lock, then release it before disk I/O.
        # Artwork requests must never block detail/configuration calls on the main API lock.
        try:
            with self.lock:
                m=self._mod(mid); item={k:m.get(k) for k in ('path','wid')}
            return {'ok':True,'value':image_cache.artwork(item,kind)}
        except Exception as e:return {'ok':False,'error':str(e)}
    @endpoint
    def add(self,ids=None):
        self._ready();p=self.report['playset'];updates=collection.fill_unconfigured(self.report,self.prefs.selections(p),ids);collection.set_choices(self.prefs,p,updates);self.preview_sig=None;return self._snapshot()|{'message':f'新增 {len(updates)} 项，保留已有选择'}
    @endpoint
    def choose(self,mid,value,fallback=True):
        self._ready();m=self._mod(mid);valid={s['id'] for s in collection.candidates(m)}
        if m not in collection.targets(self.report) or not valid or value not in valid|{'auto'}:raise ValueError('没有有效汉化来源。')
        collection.set_choices(self.prefs,self.report['playset'],{mid:value},{mid:bool(fallback)});self.preview_sig=None;return self._snapshot()
    @endpoint
    def remove(self,ids):
        self._ready();p=self.report['playset'];sel=self.prefs.selections(p);collection.set_choices(self.prefs,p,{mid:None for mid in ids if mid in sel});self.preview_sig=None;return self._snapshot()
    @endpoint
    def file_action(self,mid,action):
        m=self._mod(mid)
        if action=='path':return m['path']
        if action=='folder':ui_helpers.open_folder(m['path'])
        elif action=='rpfm':ui_helpers.open_rpfm(m['path'],self.config.get('rpfm',''))
        elif action in ('steam','browser'):steam_links.open_item(m['wid'],action=='steam')
        else:raise ValueError('未知操作')
    @endpoint
    def open_url(self,url):
        p=urlsplit(url)
        if p.scheme not in ('https','http') or not p.hostname or p.username or p.password:raise ValueError('链接不合法')
        webbrowser.open(url)
    def _dialog(self,kind,types=()):
        if not self.window:raise ValueError('此操作需要桌面窗口')
        import webview
        names={'folder':'FOLDER','file':'OPEN','save':'SAVE'};mode=getattr(webview.FileDialog,names[kind]);kw={'allow_multiple':False}
        if types:kw['file_types']=types
        r=self.window.create_file_dialog(mode,**kw);return str(r[0] if isinstance(r,(list,tuple)) else r) if r else ''
    @endpoint
    def browse(self,kind):
        if kind=='rpfm':return self._dialog('file',('RPFM (*.exe)',))
        if kind=='whmm_path':return self._dialog('file',('WHMM config (*.json)',))
        return self._dialog('folder')
    @endpoint
    def extra_pack(self):
        self._idle();p=self._dialog('file',('PACK (*.pack)',));
        if p and p not in self.extra:self.extra.append(p);self.report=None
        return len(self.extra)
    def _opts(self,importing=False):
        p=self.report['playset'];return dict(fallback=dict(self.prefs.fallbacks(p)),tagged_extra=bool(self.config['debug'] and self.config['tagged_extra']),manual_entries={} if importing else manual.Store().read(),use_scan_cache=self.config['usecache'])
    def _signature(self):return json.dumps([self.report['playset'],self.config,self.prefs.selections(self.report['playset']),self.prefs.roles(),self._opts(),self.approvals],sort_keys=True,ensure_ascii=False)
    @endpoint
    def preview(self):
        self._ready();sig=self._signature();sel=dict(self.prefs.selections(self.report['playset']));opts=self._opts()
        def work():
            r=generator.plan(self.report,sel,self._progress,**opts);_,audit=resources.collect(self.report,r,self.approvals if self.config['review_nonloc'] else []);r['resource_migration']=audit
            r['output_name']=self._output_name()
            self.preview_sig=sig;self.preview_result=r;return dict(kind='preview',summary=collection.preview_summary(r)|{'output_name':r['output_name']},review=r['disable_review'],warnings=r['warnings'])
        return self._start(work)
    @endpoint
    def generate(self):
        self._ready();debug=self.config['debug'];sel=dict(self.prefs.selections(self.report['playset']));opts=self._opts();opts.update(approvals=list(self.approvals) if debug and self.config['review_nonloc'] else [],review_nonloc=bool(debug and self.config['review_nonloc']));forbidden=(self.config['folder'],)
        if debug and self.preview_sig!=self._signature():raise ValueError('DEBUG 模式请先预览，配置变化需重新预览。')
        opts['pack_name']=self._output_name()
        parent=self._dialog('folder') if debug else None
        if debug and not parent:return None
        def work():
            d,r=generator.export_bundle(self.report,sel,parent,self._progress,forbidden,**opts) if debug else deployment.export_install(self.report,sel,self._progress,forbidden,**opts);self.last=(d,r);self.preview_sig=None;return dict(kind='generated',path=str(d),keys=r['generated_keys'],installation=r.get('installation',{}),pack=bool(r['pack']),pack_name=r['pack']['name'] if r['pack'] else opts['pack_name'])
        return self._start(work)
    @endpoint
    def manual_action(self,mid,importing=False):
        self._ready();m=self._mod(mid);sel=dict(self.prefs.selections(self.report['playset']));
        if mid not in sel or m not in collection.targets(self.report) or not collection.candidates(m):raise ValueError('请选择已加入且有有效来源的原MOD。')
        path=self._dialog('file' if importing else 'save',('TSV (*.tsv)',));
        if not path:return None
        if not importing:
            dest=Path(path).resolve()
            if dest.suffix.lower()!='.tsv' or any(p and (Path(p).resolve()==dest or Path(p).resolve() in dest.parents) for p in (self.report['game'],self.report['workshop'],self.config['folder'])):raise ValueError('请选择游戏、工坊、Wyccc 之外的 TSV 文件。')
        opts=self._opts(importing)
        def work():
            p=generator.plan(self.report,sel,self._progress,**opts);rows=[r for r in p['missing_rows'] if r['mod_id']==mid]
            if importing:n,b=manual.Store().import_table(path,rows);msg=f'已导入 {n} 条，忽略 {b} 条空译文'
            else:manual.export_table(path,rows);msg=f'已导出 {len(rows)} 条缺失词条'
            self.preview_sig=None;return dict(kind='message',message=msg)
        return self._start(work)
    @endpoint
    def diagnostics(self,kind,mid=None):
        if kind=='conflicts':return self._mod(mid).get('conflict_examples',[])
        if kind=='scan':
            if not self.config['debug']:raise ValueError('请启用 DEBUG')
            return {k:v for k,v in self._mod(mid).items() if k!='description'}
        record=self.last or report_details.latest_manifest(data_dir()/'exports')
        if not record:raise ValueError('尚无生成报告。')
        return report_details.diagnostic_rows(record[1],kind,mid)
    @endpoint
    def report_folder(self):
        p=self.last[0] if self.last else data_dir()/'exports';p.mkdir(parents=True,exist_ok=True)
        if os.name=='nt':os.startfile(str(p))
        else:webbrowser.open(p.resolve().as_uri())
    @endpoint
    def role(self,mid,value):
        self._ready();self._mod(mid)
        if value not in ('自动','原MOD','文本汉化','混合汉化（需确认）'):raise ValueError('无效分类')
        roles=self.prefs.roles();old=dict(roles)
        if value=='自动':roles.pop(mid,None)
        else:roles[mid]=value
        try:self.prefs.save()
        except Exception:roles.clear();roles.update(old);raise
        self.report=None;self.preview_sig=None;return self._snapshot()
    @endpoint
    def inventory(self,mid):
        self._ready();m=self._mod(mid)
        if not self.config['debug'] or not m.get('translation_candidate'):raise ValueError('仅 DEBUG 汉化来源可审核')
        return [dict(name=e.name,size=e.size,allowed=not e.compressed and e.size<=resources.MAX_FILE,checked=any(a['source']==mid and a['path']==e.name for a in self.approvals)) for e in resources.inventory(m)]
    @endpoint
    def approve(self,mid,names):
        self._ready();m=self._mod(mid)
        if not self.config['debug'] or not m.get('translation_candidate'):raise ValueError('仅 DEBUG 汉化来源可审核')
        allowed={e.name for e in resources.inventory(m) if not e.compressed and e.size<=resources.MAX_FILE}
        if not set(names)<=allowed:raise ValueError('含无效资源')
        self.approvals=[a for a in self.approvals if a['source']!=mid]+[dict(source=mid,path=n,stamp=m['file_stamp']) for n in dict.fromkeys(names)];self.config['review_nonloc']=True;self.preview_sig=None;return len(self.approvals)
    @endpoint
    def clear_approvals(self):self._idle();self.approvals=[];self.preview_sig=None
    @endpoint
    def export_scan(self):
        self._ready()
        if not self.config['debug']:raise ValueError('请启用 DEBUG')
        path=self._dialog('save',('JSON (*.json)',));
        if path:
            p=Path(path).resolve()
            if p.suffix.lower()!='.json' or any(r and (Path(r).resolve()==p or Path(r).resolve() in p.parents) for r in (self.report['game'],self.report['workshop'],self.config['folder'])):raise ValueError('请选择游戏、工坊及 Wyccc 之外的 JSON 文件。')
            p.write_text(json.dumps(self.report,ensure_ascii=False,indent=2),encoding='utf-8')
        return path
