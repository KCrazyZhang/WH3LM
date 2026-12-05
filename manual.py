"""Local-only, exact original-text-bound manual translations; no AI/network."""
import csv, json, hashlib, re, collections, tempfile, os
from pathlib import Path
from cache import data_dir

FIELDS=('mod_id','key','original','original_sha256','translation')
# Common Total War markup and variables; deliberately conservative. Actual in-game validation is still needed.
TOKEN=re.compile(r'\[\[.*?\]\]|\{\{.*?\}\}|%[+\-]?[A-Za-z0-9_.]+%|%(?:\d+\$)?[sdif]|\{\d+\}|\\[nrt]|\r\n|\n|\r',re.S)

def fingerprint(text,flag):
    return hashlib.sha256(json.dumps([text,flag],ensure_ascii=False,separators=(',',':')).encode()).hexdigest()

def safe_cell(value):
    # Prevent spreadsheet formula execution when opening exported text.
    return "'"+value if value.startswith(('=','+','-','@','\t','\r','\n',"'")) else value

def validate_text(original,translated):
    if not translated.strip() or '\x00' in translated or translated.startswith(('=','+','-','@','\t','\r','\n')):raise ValueError('译文为空、含非法字符或疑似公式')
    if len(translated.encode('utf-16le'))//2>65535:raise ValueError('译文超出LOC长度限制')
    if collections.Counter(TOKEN.findall(original))!=collections.Counter(TOKEN.findall(translated)):raise ValueError('游戏标记/变量/换行不一致')
    if translated==original:raise ValueError('译文与原文相同')
    # Non-Han translations are intentionally allowed for proper names, etc.

def export_table(path,rows):
    if not rows:raise ValueError('没有可导出的缺失词条')
    with Path(path).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=FIELDS,delimiter='\t',quoting=csv.QUOTE_ALL);w.writeheader()
        for r in rows:w.writerow({k:safe_cell(str(r.get(k,''))) for k in FIELDS})

class Store:
    def __init__(self,path=None):self.path=Path(path or data_dir()/'manual_translations.json')
    def read(self):
        try:d=json.loads(self.path.read_text(encoding='utf-8'))
        except FileNotFoundError:return {}
        if not isinstance(d,dict) or d.get('schema')!=1 or not isinstance(d.get('mods'),dict):raise ValueError('本地人工译文库格式异常，拒绝覆盖')
        return d['mods']
    def save(self,d):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        fd,tmp=tempfile.mkstemp(dir=self.path.parent,prefix='.manual-',suffix='.tmp');os.close(fd)
        try:
            Path(tmp).write_text(json.dumps({'schema':1,'mods':d},ensure_ascii=False,indent=2),encoding='utf-8');os.replace(tmp,self.path)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
    def import_table(self,path,allowed):
        # all nonempty rows must validate before any write, blanks intentionally ignored
        lookup={(safe_cell(r['mod_id']),safe_cell(r['key'])):r for r in allowed};seen=set();incoming=[];blank=0;errors=[]
        with Path(path).open('rb') as b: header=b.read(3)
        encoding='utf-16' if header[:2] in (b'\xff\xfe',b'\xfe\xff') else 'utf-8-sig'
        with Path(path).open(encoding=encoding,newline='') as f:
            reader=csv.DictReader(f,delimiter='\t');
            if tuple(reader.fieldnames or ())!=FIELDS:raise ValueError('表头不匹配，请保留导出的TSV格式及全部列')
            for n,r in enumerate(reader,2):
                if None in r or any(v is None for v in r.values()):errors.append(f'第{n}行：列数错误');continue
                ident=(r['mod_id'],r['key']);a=lookup.get(ident)
                if ident in seen:errors.append(f'第{n}行：重复KEY');continue
                seen.add(ident)
                if not r['translation'].strip():blank+=1;continue
                if not a or r['original']!=safe_cell(a['original']) or r['original_sha256']!=a['original_sha256']:
                    errors.append(f'第{n}行：KEY/原文已变化、非缺失词条或归属不明确');continue
                try:validate_text(a['original'],r['translation'])
                except ValueError as e:errors.append(f'第{n}行：{e}');continue
                incoming.append((a,r['translation']))
        if errors:raise ValueError('导入未写入：\n'+'\n'.join(errors[:20])+f'\n错误共 {len(errors)} 条')
        d=self.read()
        for a,text in incoming:d.setdefault(a['mod_id'],{})[a['key']]={'sha256':a['original_sha256'],'text':text}
        if incoming:self.save(d)
        return len(incoming),blank
