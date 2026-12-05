"""Desktop-only helpers: display ordering, file actions and UI settings."""
import json,os,sys,subprocess
from pathlib import Path
from cache import data_dir
SORTS={'默认顺序':None,'MOD名称':'name','文件名':'filename','作者':'author','更新时间':'updated','创建时间':'created','来源数量':'sources','估算覆盖率':'coverage'}
def order_rows(rows,field,descending,mod_of,coverage_of=lambda r:None):
    rows=list(rows)
    if field=='默认顺序':return list(reversed(rows)) if descending else rows
    def key(r):
        m=mod_of(r) or {}
        if field=='来源数量':return sum(s.get('matched',0)>0 for s in m.get('sources',[]))
        if field=='估算覆盖率':return coverage_of(r)
        k=SORTS[field];v=(m.get(k+'_time') or m.get(k)) if k in ('updated','created') else m.get(k)
        if k=='name':v=m.get('alias') or v
        return str(v).casefold() if v else None
    known=[];unknown=[]
    for r in rows:
        v=key(r);(known if v is not None else unknown).append((v,r))
    return [r for _,r in sorted(known,key=lambda x:x[0],reverse=descending)+unknown]
def load_settings():
    try:
        d=json.loads((data_dir()/'ui_settings.json').read_text(encoding='utf-8'));return d if isinstance(d,dict) else {}
    except (OSError,ValueError):return {}
def save_settings(d):
    p=data_dir()/'ui_settings.json';p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(p)
def open_folder(path):
    p=Path(path)
    if not p.is_file():raise FileNotFoundError('MOD 文件不存在：'+str(p))
    if sys.platform=='win32':os.startfile(str(p.parent))
    else:subprocess.Popen(['xdg-open',str(p.parent)])
def open_rpfm(path,exe=''):
    p=Path(path)
    if not p.is_file():raise FileNotFoundError('MOD 文件不存在：'+str(p))
    if exe:
        e=Path(exe)
        if not e.is_file():raise FileNotFoundError('RPFM 路径无效，请在设置中选择 rpfm_ui.exe')
        subprocess.Popen([str(e),str(p)],cwd=str(e.parent))
    elif sys.platform=='win32':os.startfile(str(p))
    else:raise ValueError('请先在设置中配置 RPFM 可执行文件')
