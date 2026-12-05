"""Official GitHub release updater. No user-supplied download URLs or shell commands."""
import hashlib, json, os, re, shutil, subprocess, sys, threading, time, uuid
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener
from cache import data_dir

REPO='https://github.com/KCrazyZhang/WH3LM'
API='https://api.github.com/repos/KCrazyZhang/WH3LM/releases?per_page=100'
LIMIT=150*1024*1024
TAG=re.compile(r'v(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-(alpha|beta|rc)\.(0|[1-9]\d*))?\Z')
TOKEN=re.compile(r'[0-9a-f]{32}\Z')

def version(tag):
    m=TAG.fullmatch(tag if tag.startswith('v') else 'v'+tag)
    if not m:raise ValueError('不支持的版本号')
    a,b,c,p,n=m.groups();return int(a),int(b),int(c),{None:3,'rc':2,'beta':1,'alpha':0}[p],int(n or 0)

def allowed(url):
    u=urlsplit(url)
    return u.scheme=='https' and not u.username and not u.password and u.port in (None,443) and u.hostname in ('github.com','api.github.com','release-assets.githubusercontent.com','objects.githubusercontent.com','github-releases.githubusercontent.com')

class Redirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not allowed(newurl):raise ValueError('拒绝非 GitHub 下载跳转')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def fetch(url):
    if not allowed(url):raise ValueError('拒绝非 GitHub URL')
    return build_opener(Redirect()).open(Request(url,headers={'User-Agent':'WH3LM-updater','Accept':'application/vnd.github+json' if url==API else '*/*'}),timeout=20)

def read_small(url,limit):
    with fetch(url) as r:
        b=r.read(limit+1)
        if len(b)>limit:raise ValueError('响应过大')
        return b

def select_release(rows,current,beta,ignored=''):
    valid=[]
    for r in rows:
        if not isinstance(r,dict) or r.get('draft') or not r.get('published_at'):continue
        tag=r.get('tag_name','')
        if not isinstance(tag,str) or not TAG.fullmatch(tag):continue
        if (r.get('prerelease') or '-' in tag) and not beta:continue
        if version(tag)<=version(current) or tag==ignored:continue
        name=f'WH3LM_V{tag[1:]}_Windows_x64.exe'; base=f'{REPO}/releases/download/{tag}/'
        assets={a.get('name'):a for a in r.get('assets',[]) if isinstance(a,dict) and a.get('state')=='uploaded'}
        exe=assets.get(name,{}); sums=assets.get('SHA256SUMS.txt',{})
        if exe.get('browser_download_url')!=base+name or sums.get('browser_download_url')!=base+'SHA256SUMS.txt':continue
        size=exe.get('size'); ss=sums.get('size')
        if type(size)!=int or not 1<=size<=LIMIT or type(ss)!=int or not 1<=ss<=65536:continue
        valid.append(dict(tag=tag,name=name,size=size,url=base+name,sums=base+'SHA256SUMS.txt',digest=exe.get('digest'),page=f'{REPO}/releases/tag/{tag}',notes=str(r.get('body') or '')[:24000],published=r['published_at']))
    return max(valid,key=lambda r:version(r['tag'])) if valid else None

def checksum(text,name):
    matches=[]
    for line in text.splitlines():
        m=re.fullmatch(r'([0-9a-fA-F]{64})[ \t]+\*?(.+)',line.strip())
        if m and m[2]==name:matches.append(m[1].lower())
    if len(matches)!=1:raise ValueError('校验文件缺少唯一的 EXE SHA256')
    return matches[0]

def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest() if hasattr(hashlib,'file_digest') else _sha(f)
def _sha(f):
    h=hashlib.sha256()
    for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def stage_root():return data_dir()/'updates'
def onefile():
    return sys.platform=='win32' and getattr(sys,'frozen',False) and Path(getattr(sys,'_MEIPASS','')).name.startswith('_MEI') and Path(sys.executable).suffix.lower()=='.exe'
def reset_env():
    env=os.environ.copy();env.pop('WH3LM_UPDATE_READY',None);env['PYINSTALLER_RESET_ENVIRONMENT']='1';return env

def load_json(path):
    """Read a JSON file written by any tool: UTF-8 with or without a BOM."""
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def save_json(path,obj):
    # encoding='utf-8' never writes a BOM; load_json still accepts one for files
    # produced by other tools or older builds.
    path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False),encoding='utf-8');tmp.replace(path)

def download_file(url,dest,size,expected,report=lambda n:None,attempts=3):
    """Stream to dest with bounded retries. A truncated stream is retried; a bad hash is fatal."""
    for attempt in range(1,attempts+1):
        try:
            h=hashlib.sha256();n=0
            with fetch(url) as response,dest.open('wb') as f:
                while True:
                    b=response.read(128*1024)
                    if not b:break
                    n+=len(b)
                    if n>size:raise ValueError('下载大小超出预期')
                    f.write(b);h.update(b);report(n)
            if n!=size:raise ConnectionError('下载不完整（收到 %d / %d 字节）'%(n,size))
            if h.hexdigest()!=expected:raise ValueError('SHA256 校验失败')
            return n
        except ValueError:
            raise
        except Exception:
            # TLS/connection resets are common on long downloads; restart this attempt.
            try:dest.unlink()
            except OSError:pass
            if attempt>=attempts:raise
            time.sleep(1.5*attempt)

class UpdateService:
    def __init__(self,current):
        self.current=current;self.lock=threading.RLock();self.path=stage_root()/'settings.json';self.info=None;self.token=None;self.state='idle';self.error='';self.done=0;self.total=0;self.published=None
        self.settings=dict(auto=True,beta=True,ignored='',last=0)
        try:
            d=load_json(self.path)
            if isinstance(d,dict):self.settings.update({k:d[k] for k in self.settings if k in d and type(d[k])==type(self.settings[k])})
        except (OSError,ValueError):pass
        # A previous updater process cannot delete its own EXE while running. Remove aged stages only.
        try:
            for p in stage_root().iterdir():
                if p.is_dir() and TOKEN.fullmatch(p.name) and time.time()-p.stat().st_mtime>7*86400:shutil.rmtree(p,ignore_errors=True)
        except OSError:pass
    def snapshot(self):
        with self.lock:return dict(current=self.current,settings=dict(self.settings),state=self.state,error=self.error,release=dict(self.info) if self.info else None,done=self.done,total=self.total,installable=bool(onefile()))
    def configure(self,auto,beta):
        with self.lock:
            if self.state in ('checking','downloading','installing'):raise ValueError('更新任务进行中')
            if self.settings['beta']!=bool(beta):self.info=None;self.token=None;self.state='idle';self.settings['last']=0
            self.settings.update(auto=bool(auto),beta=bool(beta));save_json(self.path,self.settings)
            return self.snapshot()
    def ignore(self):
        with self.lock:
            if self.state in ('checking','downloading','installing'):raise ValueError('更新任务进行中')
            if self.info:self.settings['ignored']=self.info['tag'];save_json(self.path,self.settings)
            self.info=None;self.token=None;self.state='idle';return self.snapshot()
    def check(self,manual=True):
        with self.lock:
            if self.state in ('checking','downloading','installing','ready'):return self.snapshot()
            if not manual and (not self.settings['auto'] or time.time()-self.settings['last']<86400):return self.snapshot()
            self.settings['last']=int(time.time());save_json(self.path,self.settings);self.state='checking';self.error='';self.info=None;beta=self.settings['beta'];ignored='' if manual else self.settings['ignored']
        def run():
            try:
                rows=json.loads(read_small(API,8*1024*1024));r=select_release(rows,self.current,beta,ignored)
                with self.lock:self.info=r;self.state='available' if r else 'current'
            except Exception as e:
                with self.lock:self.error=str(e);self.state='error'
        threading.Thread(target=run,daemon=True).start();return self.snapshot()
    def download(self):
        with self.lock:
            if self.state!='available' or not self.info:raise ValueError('请先检查新版本')
            r=dict(self.info);self.state='downloading';self.error='';self.done=0;self.total=r['size'];token=uuid.uuid4().hex;self.token=None
        def run():
            folder=stage_root()/token
            try:
                folder.mkdir(parents=True,exist_ok=False);expected=checksum(read_small(r['sums'],65536).decode('utf-8-sig'),r['name'])
                if r['digest'] and r['digest']!='sha256:'+expected:raise ValueError('GitHub 资产摘要不一致')
                dest=folder/'new.exe'
                def report(n):
                    with self.lock:self.done=n
                n=download_file(r['url'],dest,r['size'],expected,report)
                with dest.open('rb') as f:
                    if f.read(2)!=b'MZ':raise ValueError('不是 Windows EXE')
                save_json(folder/'manifest.json',dict(tag=r['tag'],sha=expected,size=n))
                with self.lock:self.token=token;self.state='ready'
            except Exception as e:
                shutil.rmtree(folder,ignore_errors=True)
                with self.lock:self.state='error';self.error=str(e)
        threading.Thread(target=run,daemon=True).start();return self.snapshot()
    def install(self):
        with self.lock:
            if self.state!='ready' or not self.token or not onefile():raise ValueError('仅 Windows 单文件 EXE 支持原位更新；请使用下载页面')
            folder=stage_root()/self.token;target=Path(sys.executable).resolve();manifest=load_json(folder/'manifest.json')
            if sha(folder/'new.exe')!=manifest['sha']:raise ValueError('安装前校验失败')
            manifest.update(target=str(target),pid=os.getpid(),oldsha=sha(target));save_json(folder/'manifest.json',manifest)
            helper=folder/'helper.exe';shutil.copy2(target,helper)
            subprocess.Popen([str(helper),'--wh3lm-update-helper',self.token],cwd=str(folder),env=reset_env(),creationflags=getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0))
            self.state='installing';return True

def mark_ready(current):
    token=os.environ.get('WH3LM_UPDATE_READY','')
    if TOKEN.fullmatch(token):
        folder=stage_root()/token
        m=load_json(folder/'manifest.json')
        if version(current)==version(m['tag']) and Path(sys.executable).resolve()==Path(m['target']).resolve():
            (folder/'ready').write_text(current,encoding='utf-8')

def wait_parent(pid):
    import ctypes
    from ctypes import wintypes
    k=ctypes.WinDLL('kernel32',use_last_error=True);k.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];k.OpenProcess.restype=wintypes.HANDLE;k.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD];k.WaitForSingleObject.restype=wintypes.DWORD;k.CloseHandle.argtypes=[wintypes.HANDLE]
    h=k.OpenProcess(0x00100000,False,pid)
    if not h:
        if ctypes.get_last_error()==87:return # already exited
        raise OSError('无法等待旧应用退出')
    try:
        if k.WaitForSingleObject(h,60000)!=0:raise TimeoutError('旧应用未退出')
    finally:k.CloseHandle(h)

def replace_and_launch(target,new,backup,expected,token,launch=subprocess.Popen,timeout=75):
    """Keep backup on failure; confirm new frontend started before removing old EXE."""
    target,new,backup=map(Path,(target,new,backup));folder=stage_root()/token
    pending=target.with_name(target.name+'.'+token+'.pending');child=None;swapped=False
    try:
        with pending.open('xb') as out,new.open('rb') as src:shutil.copyfileobj(src,out)
        if sha(pending)!=expected:raise ValueError('安装文件校验失败')
        if backup.exists():raise FileExistsError(str(backup))
        deadline=time.monotonic()+20
        while True:
            try:target.replace(backup);break
            except PermissionError:
                if time.monotonic()>=deadline:raise
                time.sleep(.5)
        swapped=True;pending.replace(target)
        env=reset_env();env['WH3LM_UPDATE_READY']=token
        child=launch([str(target)],cwd=str(target.parent),env=env)
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            if (folder/'ready').is_file() and child.poll() is None:return True
            if child.poll() is not None:raise RuntimeError('新版本启动失败')
            time.sleep(.25)
        raise TimeoutError('新版本未确认界面启动')
    except Exception:
        if child and child.poll() is None:
            # A PyInstaller bootloader may have spawned a GUI child. Do not force-kill it.
            # Keep the previous executable intact for manual rollback after the user exits.
            raise RuntimeError('新程序仍在运行但未确认启动；请退出后使用 .bak 备份手动恢复')
        if swapped:
            backup.replace(target)
            launch([str(target)],cwd=str(target.parent),env=reset_env())
        raise
    finally:pending.unlink(missing_ok=True)

def helper_main(token):
    if sys.platform!='win32' or not TOKEN.fullmatch(token):return 2
    folder=stage_root()/token
    try:
        if Path(sys.executable).resolve()!=(folder/'helper.exe').resolve():raise ValueError('更新进程路径无效')
        m=load_json(folder/'manifest.json');target=Path(m['target']);new=folder/'new.exe'
        if not target.is_absolute() or target.suffix.lower()!='.exe' or target.is_symlink() or sha(target)!=m['oldsha'] or sha(Path(sys.executable))!=m['oldsha'] or sha(new)!=m['sha']:raise ValueError('更新文件或目标无效')
        wait_parent(int(m['pid']));backup=target.with_name(target.name+'.'+token+'.bak');replace_and_launch(target,new,backup,m['sha'],token)
        # Retain the previous EXE for manual rollback, even after successful startup.
        return 0
    except Exception as e:
        try:(folder/'error.txt').write_text(str(e),encoding='utf-8')
        except OSError:pass
        import ctypes
        ctypes.windll.user32.MessageBoxW(None,'更新失败：'+str(e)+'\n如需恢复，请检查原 EXE 目录的 .bak 备份。','WH3LM 更新',0x10)
        return 1
