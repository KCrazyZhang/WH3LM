"""WH3LM's own cache; never writes Wyccc or game files."""
from pathlib import Path
import os, sqlite3, json, zlib, hashlib

def data_dir():
    return Path(os.environ.get('LOCALAPPDATA') or Path.home()/'.cache')/'WH3LM'

class ScanCache:
    def __init__(self, path=None):
        self.path=Path(path or data_dir()/'scan_v2.sqlite3'); self.path.parent.mkdir(parents=True,exist_ok=True)
        self.con=sqlite3.connect(self.path, timeout=15)
        self.con.execute('CREATE TABLE IF NOT EXISTS scans (path TEXT PRIMARY KEY, stamp TEXT NOT NULL, payload BLOB NOT NULL)')
        self.hits=0; self.misses=0
    def close(self): self.con.close()
    def stamp(self,path):
        p=Path(path); st=p.stat()
        with p.open('rb') as f:
            h=hashlib.sha256(f.read(65536)); f.seek(max(0,st.st_size-65536)); h.update(f.read(65536))
        return f'2:{st.st_size}:{st.st_mtime_ns}:{h.hexdigest()}'
    def read(self,path,reader):
        p=str(Path(path).resolve()); stamp=self.stamp(p)
        row=self.con.execute('SELECT payload FROM scans WHERE path=? AND stamp=?',(p,stamp)).fetchone()
        if row:
            try:
                rows,info=json.loads(zlib.decompress(row[0])); self.hits+=1;return rows,info
            except (ValueError,zlib.error): pass
        self.misses+=1; rows,info=reader(p)
        # Never cache a partial read or a file changed during scanning.
        if not info['errors'] and self.stamp(p)==stamp:
            blob=zlib.compress(json.dumps([rows,info],ensure_ascii=False,separators=(',',':')).encode(),3)
            try:
                with self.con:self.con.execute('INSERT OR REPLACE INTO scans VALUES(?,?,?)',(p,stamp,blob))
            except sqlite3.Error:pass  # A cache write failure must not invalidate the scan.
        return rows,info

class Preferences:
    def __init__(self,path=None):
        self.path=Path(path or data_dir()/'preferences.json'); self.error=''
        try: self.data=json.loads(self.path.read_text(encoding='utf-8'))
        except FileNotFoundError: self.data={}
        except (OSError,ValueError) as e: self.data={};self.error=str(e)
        if not isinstance(self.data,dict): self.data={};self.error='Invalid preferences'
    def save(self):
        if self.error: raise ValueError('配置文件无法读取，拒绝覆盖：'+self.error)
        self.path.parent.mkdir(parents=True,exist_ok=True); tmp=self.path.with_suffix('.tmp');tmp.write_text(json.dumps(self.data,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(self.path)
    def selections(self,playset):return self.data.setdefault('collections_v041',{}).setdefault(playset,{})
    def fallbacks(self,playset):return self.data.setdefault('collection_fallbacks_v041',{}).setdefault(playset,{})
    def roles(self):return self.data.setdefault('roles',{})
