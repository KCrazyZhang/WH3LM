"""Local cover artwork, separate list/detail sizes, bounded persistent cache.
No network requests or changes to original MOD files.
"""
from pathlib import Path
import base64, hashlib, io, os, tempfile, threading
from functools import lru_cache
from cache import data_dir

EXTS=('.png','.jpg','.jpeg','.webp','.bmp','.gif')
SIZES={'list':128,'cover':640}
MAX_DISK=96*1024*1024
_prune_lock=threading.Lock()

def candidates(mod):
    path=mod.get('path')
    if not path:return []
    p=Path(path); files=[p.with_suffix(e) for e in EXTS]
    if mod.get('wid') and p.parent.is_dir():
        files.extend(p.parent/(n+e) for n in ('preview','thumbnail','image','cover') for e in EXTS)
        try:
            others=[f for f in p.parent.iterdir() if f.is_file() and f.suffix.lower() in EXTS]
            if len(others)==1:files+=others
        except OSError:pass
    return list(dict.fromkeys(files))

def prune(folder):
    with _prune_lock:
        try:
            entries=[]
            for p in folder.glob('*.jpg'):
                try:s=p.stat();entries.append((s.st_mtime,s.st_size,p))
                except OSError:pass
            total=sum(s for _,s,_ in entries)
            for _,size,p in sorted(entries):
                if total<=MAX_DISK:break
                try:p.unlink();total-=size
                except OSError:pass
        except OSError:pass

@lru_cache(maxsize=384)
def _encoded(path,mtime,size,edge,folder):
    from PIL import Image,ImageOps
    folder=Path(folder);digest=hashlib.sha256(repr(('v1',path,mtime,size,edge)).encode('utf-8')).hexdigest();cached=folder/(digest+'.jpg')
    try:
        raw=cached.read_bytes()
        if len(raw)>2*1024*1024 or not raw.startswith(b'\xff\xd8'):raise ValueError('invalid cache')
        try:os.utime(cached,None)
        except OSError:pass
    except (OSError,ValueError):
        with Image.open(path) as im:
            if im.width*im.height>30_000_000:return ''
            im=ImageOps.exif_transpose(im).convert('RGB');im.thumbnail((edge,edge),Image.Resampling.LANCZOS);b=io.BytesIO();im.save(b,'JPEG',quality=78 if edge==128 else 84);raw=b.getvalue()
        tmp=None
        try:
            folder.mkdir(parents=True,exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=folder,suffix='.tmp',delete=False) as f:tmp=Path(f.name);f.write(raw)
            tmp.replace(cached);prune(folder)
        except OSError:pass
        finally:
            if tmp is not None:
                try:tmp.unlink(missing_ok=True)
                except OSError:pass
    return 'data:image/jpeg;base64,'+base64.b64encode(raw).decode('ascii')

def artwork(mod,kind='cover'):
    edge=SIZES[kind];folder=str(data_dir()/'artwork_v1')
    for f in candidates(mod):
        try:
            s=f.stat()
            if not f.is_file() or s.st_size>20*1024*1024:continue
            result=_encoded(str(f.resolve()),s.st_mtime_ns,s.st_size,edge,folder)
            if result:return result
        except (OSError,ValueError,ImportError):continue
    return ''
