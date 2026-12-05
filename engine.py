"""Read-only WH3 localization scanner. PACK metadata via WH3LM read-only directory reader."""
from __future__ import annotations
import collections, datetime, hashlib, json, lzma, re, sqlite3, struct, zlib
from pathlib import Path
from pack_reader import read_pack_index, read_pack_layout

HAN = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002fa1f]')
LATIN = re.compile(r'[A-Za-z]')
MARKUP = re.compile(r'\[\[.*?\]\]|\{\{.*?\}\}', re.S)
TRANS = re.compile(r'汉化|漢化|中文|简体|簡體|chinese\s*(translation|locali[sz]ation)?|\bcn\s*(submod|translation|locali[sz]ation)\b',re.I)
ID_RE = re.compile(r'(?<!\d)(\d{9,12})(?!\d)')
LIMIT = 64*1024*1024

def language(text):
    text=MARKUP.sub('',text).replace('\\n',' ').strip()
    if HAN.search(text): return 'han'
    if LATIN.search(text): return 'latin'
    return 'other'

def loc_rows(data):
    if len(data)<14 or data[:6]!=b'\xff\xfeLOC\0': raise ValueError('LOC header invalid')
    count=struct.unpack_from('<I',data,10)[0]
    if count>2_000_000: raise ValueError('LOC row count exceeds limit')
    pos=14
    for _ in range(count):
        values=[]
        for _ in range(2):
            if pos+2>len(data): raise ValueError('truncated LOC length')
            size=struct.unpack_from('<H',data,pos)[0]*2;pos+=2
            if pos+size>len(data): raise ValueError('truncated LOC text')
            values.append(data[pos:pos+size].decode('utf-16le'));pos+=size
        if pos>=len(data): raise ValueError('truncated LOC flag')
        flag=data[pos];pos+=1
        yield values[0],values[1],flag
    if pos!=len(data): raise ValueError('unexpected trailing LOC bytes')

def unpack(raw):
    if raw.startswith(b'\xff\xfeLOC\0'): return raw
    for i in (4,0):
        magic=raw[i:i+4]
        if magic==b'\x28\xb5\x2f\xfd':
            import zstandard
            size=struct.unpack_from('<I',raw,0)[0] if i else LIMIT
            if not 0<size<=LIMIT: raise ValueError('compressed LOC size invalid')
            return zstandard.ZstdDecompressor().decompress(raw[i:],max_output_size=size)
        if magic==b'\x04\x22\x4d\x18':
            import lz4.frame
            d=lz4.frame.LZ4FrameDecompressor()
            out=d.decompress(raw[i:],max_length=LIMIT+1)
            if len(out)>LIMIT or not d.eof: raise ValueError("LZ4 LOC exceeds limit or truncated")
            return out
    # CA legacy LZMA frame: size + filter properties + raw stream
    if len(raw)>=10:
        size,prop,ds=struct.unpack_from('<IBI',raw)
        if 0<size<=LIMIT and prop<225 and 0<ds<=LIMIT:
            try:
                d=lzma.LZMADecompressor(format=lzma.FORMAT_RAW,filters=[dict(id=lzma.FILTER_LZMA1,dict_size=ds,lc=prop%9,lp=(prop//9)%5,pb=prop//45)])
                out=d.decompress(raw[9:],max_length=size+1)
                if len(out)==size and out.startswith(b'\xff\xfeLOC\0'): return out
            except (ValueError,lzma.LZMAError): pass
    for i in (0,4):
        for w in (15,-15):
            try:
                out=zlib.decompressobj(w).decompress(raw[i:],LIMIT+1)
                if len(out)<=LIMIT and out.startswith(b'\xff\xfeLOC\0'): return out
            except zlib.error: pass
    raise ValueError('unsupported compressed LOC frame')

def read_json(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))

def load_state(root):
    root=Path(root); settings=read_json(root/'settings.json'); cache=read_json(root/'workshop_cache.json') if (root/'workshop_cache.json').is_file() else {}
    # Read-only SQLite URI, no database mutations.
    con=sqlite3.connect((root/'state.db').resolve().as_uri()+'?mode=ro',uri=True)
    try:
        app=dict(con.execute('SELECT key,value FROM app_state'))
        sets=[dict(id=i,name=n) for i,n in con.execute("SELECT id,name FROM playsets WHERE game_id='warhammer3' ORDER BY name")]
        orders={s['id']:[r[0] for r in con.execute('SELECT mod_id FROM playset_items WHERE playset_id=? ORDER BY position',(s['id'],))] for s in sets}
        aliases={i:a for i,a in con.execute('SELECT mod_id,alias FROM user_mod_data') if a}
        current=app.get('current_playset_id:warhammer3',app.get('current_playset_id','default'))
        if current in orders and 'enabled_order:warhammer3' in app: orders[current]=json.loads(app['enabled_order:warhammer3'])
    finally: con.close()
    paths=settings.get('game_installations',{}).get('warhammer3',{})
    return dict(sets=sets,orders=orders,current=current,aliases=aliases,items=cache.get('items',{}),authors=cache.get('authors',{}),game=paths.get('game_path',''),workshop=paths.get('workshop_path',''))

def asset_id(p,source,wid=''):
    if wid: return f'steam:{wid}:{p.name.casefold()}'
    canonical=str(p.resolve()).replace('\\','/').casefold()
    return f'local:{source}:'+hashlib.sha256(canonical.encode()).hexdigest()[:18]

def date(v):
    try:
        v=float(v);return datetime.datetime.fromtimestamp(v/1000 if v>1e11 else v,datetime.timezone.utc).strftime('%Y-%m-%d') if v else ''
    except (TypeError,ValueError,OSError,OverflowError): return ''

def display_time(v):
    try:
        v=float(v);return datetime.datetime.fromtimestamp(v/1000 if v>1e11 else v,datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC') if v else ''
    except (TypeError,ValueError,OSError,OverflowError):return ''

def describe(state,mid,path=None):
    parts=mid.split(':',2); wid=parts[1] if parts[0]=='steam' and len(parts)==3 else ''
    filename=path.name if path else (parts[2] if wid else mid)
    item=state['items'].get(wid,{})
    name=item.get('title') or filename
    author=item.get('author') or state['authors'].get(str(item.get('creator_id','')),{}).get('name','')
    deps=[str(d.get('workshop_id','')) for d in item.get('required_workshop_items',[]) if isinstance(d,dict)]
    return dict(id=mid,wid=wid,name=name,alias=state['aliases'].get(mid,''),filename=filename,path=str(path) if path else '',author=author,created=date(item.get('created_at')),updated=date(item.get('updated_at')),created_time=display_time(item.get('created_at')),updated_time=display_time(item.get('updated_at')),deps=deps,description=item.get('description',''),title_hint=bool(TRANS.search(name+' '+filename)),active=False)

def discover(state,playset,all_workshop=True,extra=()):
    active=list(dict.fromkeys(state['orders'][playset])); aset=set(active); paths={}; notes={}; claimed=set(); metadata_alias={}
    root=Path(state['workshop']) if state['workshop'] else None
    # Discover filenames even in active-only mode, for stale filename and local-copy recovery.
    steam_by_wid=collections.defaultdict(list); steam_by_name=collections.defaultdict(list)
    if root and root.is_dir():
        for d in sorted(root.iterdir()):
            if d.is_dir() and d.name.isdecimal():
                for p in sorted(d.iterdir()):
                    if p.is_file() and p.suffix.lower()=='.pack':
                        i=asset_id(p,'workshop',d.name);steam_by_wid[d.name].append((i,p));steam_by_name[p.name.casefold()].append((i,p))
                        if all_workshop or i in aset: paths[i]=p
    local_by_name=collections.defaultdict(list)
    game=Path(state['game']) if state['game'] else None
    if game and (game/'data').is_dir():
        for p in sorted((game/'data').iterdir()):
            if p.is_file() and p.suffix.lower()=='.pack':
                i=asset_id(p,'data');local_by_name[p.name.casefold()].append((i,p))
                if i in aset:
                    paths[i]=p
                    hits=steam_by_name[p.name.casefold()]
                    if len(hits)==1:metadata_alias[i]=hits[0][0]
    for i in active:
        if i in paths:continue
        if i.startswith('steam:'):
            _,wid,name=i.split(':',2); candidates=steam_by_wid[wid]
            exact=[(j,p) for j,p in candidates if p.name.casefold()==name]
            if len(exact)==1:paths[i]=exact[0][1]
            elif len(candidates)==1 and candidates[0][0] not in aset and candidates[0][0] not in claimed:
                j,p=candidates[0];paths[i]=p;claimed.add(j);notes[i]='工坊ID唯一PACK候选（文件名已变化，需确认）'
            elif len(candidates)>1:notes[i]='工坊目录含多个PACK，无法安全确定旧文件对应关系'
            elif len(local_by_name[name])==1 and len(steam_by_name[name])==0 and local_by_name[name][0][0] not in aset:
                j,p=local_by_name[name][0];paths[i]=p;notes[i]='data同名副本候选（需确认）'
            else:notes[i]='未找到工坊目录或同名PACK'
        else:notes[i]='本地路径哈希未匹配：文件可能移动、重命名或已删除'
    for p in map(Path,extra):
        if p.is_file():paths[asset_id(p,'manual')]=p
    mods=[]
    for i in dict.fromkeys([*active,*sorted(paths)]):
        if i in claimed and i not in aset:continue
        m=describe(state,metadata_alias.get(i,i),paths.get(i));m['id']=i;m['alias']=state['aliases'].get(i,'') or m['alias'];m['active']=i in aset;m['path_note']=notes.get(i,'');mods.append(m)
    return mods

# Use explicit translation labels rather than Chinese title or dependency alone.
STRONG_TRANS=re.compile(r'汉化|漢化|汉译|漢譯|中文(?:翻译|補丁|补丁|语言包)|chinese\s+(?:translation|locali[sz]ation|patch)|\b(?:hanhua|translation)\b',re.I)
FUNCTIONAL_ROOTS={'db','script','ui','campaigns','campaign_maps','animations','rigidmodels','variantmeshes','vfx','audio','prefabs','battle_ai','models','movies','materials','terrain','warmachines'}
def classify(m,info):
    if re.fullmatch(r'!*(?:wh3lm_custom_cn(?:_priority_test)?|wh3cn_custom_mod_compilation)\.pack',m.get('filename','').casefold()):return 'WH3LM生成包（勿作来源）'
    other=info.get('other_files',{}); title=m.get('name',''); filename=m.get('filename',''); explicit=bool(STRONG_TRANS.search(title+' '+filename)); suffix=bool(re.search(r'\[CN\]|(?:_|-)cn(?:\.|_|-)',title+' '+filename,re.I))
    han=info.get('han_keys',0); functional=any(other.get(k,0) for k in FUNCTIONAL_ROOTS)
    # CN suffix alone may denote a Chinese edition of a functional MOD, e.g. Cathay Expanded Waterways.
    if explicit or (suffix and not functional):
        if functional:return '混合汉化（需确认）' if han or not info.get('loc_files') else '原MOD（有LOC）'
        if han:return '文本汉化'
        return '非LOC汉化（需确认）'
    if han and len(info.get('file_ids',{}))>=3:return '混合汉化（需确认）' if functional else '文本汉化'
    if han:return '含中文原MOD'
    if info.get('loc_files'):return '原MOD（有LOC）'
    return '无LOC（可能含脚本文本）'

def scan_pack(path):
    path=Path(path); rows=collections.defaultdict(list); errors=[]; others=collections.Counter(); loc_files=0; file_ids=collections.defaultdict(set)
    layout=read_pack_layout(path)
    if not layout: raise ValueError('unrecognized PACK header')
    with path.open('rb') as f:
        for e in read_pack_index(path):
            if not e.name.lower().endswith('.loc'):
                others[e.name.replace('\\','/').split('/')[0].lower()]+=1;continue
            loc_files+=1
            try:
                if e.size>LIMIT: raise ValueError('LOC exceeds size limit')
                f.seek(e.offset); data=f.read(e.size)
                if e.compressed or data[:6]!=b'\xff\xfeLOC\0': data=unpack(data)
                parsed=list(loc_rows(data)); ids=ID_RE.findall(e.name)
                for wid in ids: file_ids[wid].add(e.name)
                for k,t,flag in parsed:
                    if k: rows[k].append((t,flag,e.name,ids,language(t)))
            except Exception as ex: errors.append(f'{e.name}: {ex}')
    return rows,dict(loc_files=loc_files,keys=len(rows),rows=sum(map(len,rows.values())),han_keys=sum(any(r[4]=='han' for r in rs) for rs in rows.values()),latin_keys=sum(any(r[4]=='latin' for r in rs) for rs in rows.values()),other_files=dict(others),file_ids={k:sorted(v) for k,v in file_ids.items()},errors=errors)

def attributed_rows(rows, wid, known_wids, shared_wids=()):
    """Prefer own file tag, then untagged, then other verified shared owners."""
    zh=[r for r in rows if r[4]=='han' and r[1] in (0,1)]
    own=[r for r in zh if wid and wid in r[3]]
    untagged=[r for r in zh if not known_wids.intersection(r[3])]
    shared=[r for r in zh if set(r[3]) & set(shared_wids)]
    return own or untagged or shared


def independent_scope(target, source, rows, owners, known_wids):
    """Recognize a pure standalone translation only with positive scope evidence."""
    wid=target.get('wid');mid=target['id'];info=source.get('scan',{})
    if not wid or source.get('role')!='文本汉化' or info.get('other_files') or info.get('errors') or source.get('path_note'):
        return False
    deps=set(source.get('deps',[]))
    if deps and deps!={wid}:return False
    tags={w for rs in rows.values() for r in rs for w in r[3] if w in known_wids}
    if not (deps=={wid} or (not deps and tags=={wid})):return False
    if tags-{wid}:return False
    return not any(owners.get(k) and mid not in owners[k] for k in rows)


def match(mods,progress=lambda *_:None,cache=None,roles=None):
    roles=roles or {}; scans={}; byid={m['id']:m for m in mods}; owners=collections.defaultdict(set); known_wids={m['wid'] for m in mods if m['wid']}
    for n,m in enumerate(mods):
        progress(n+1,len(mods),m['filename']);m.update(status='未找到文件',scan={},sources=[],role='未扫描',translation_candidate=False,native_candidate=False,eligible_keys=0)
        if not m['path']:continue
        try:
            before=Path(m['path']).stat()
            rows,info=cache.read(m['path'],scan_pack) if cache else scan_pack(m['path'])
            after=Path(m['path']).stat()
            if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError('文件在扫描期间变化')
            m['file_stamp']=[after.st_size,after.st_mtime_ns];scans[m['id']]=rows;m['scan']=info;m['status']='部分读取' if info['errors'] else '已扫描'
        except Exception as ex:m['status']='读取失败';m['scan']={'errors':[str(ex)]};continue
        m['role']=classify(m,info);m['auto_role']=m['role']
        if m['role']!='WH3LM生成包（勿作来源）' and roles.get(m['id']) in ('原MOD','文本汉化','混合汉化（需确认）'):m['role']=roles[m['id']]
        m['translation_candidate']=m['role'] in ('文本汉化','混合汉化（需确认）','非LOC汉化（需确认）','WH3LM生成包（勿作来源）')
        m['native_candidate']=info['han_keys']>0 and not m['translation_candidate']
        if not m['translation_candidate']:
            for k,rs in rows.items():
                if any(r[4]=='latin' for r in rs) and not any(r[4]=='han' for r in rs):owners[k].add(m['id'])
    all_owners=collections.defaultdict(set)
    for mid,rows in scans.items():
        if not byid[mid]['translation_candidate']:
            for k in rows:all_owners[k].add(mid)
    wanted=collections.Counter(i for ids in owners.values() for i in ids)
    hits=collections.defaultdict(lambda:collections.defaultdict(lambda:{'keys':set(),'ambiguous':set(),'files':set(),'evidence':set(),'conflict':set(),'variants':{}}))
    for sid,rows in scans.items():
        src=byid[sid]
        if not src['translation_candidate'] or src['role']=='WH3LM生成包（勿作来源）':continue
        for key,rs in rows.items():
            zh=[r for r in rs if r[4]=='han']
            if not zh:continue
            ids={i for i in owners.get(key,set()) if i!=sid and not(src['wid'] and src['wid']==byid[i]['wid'])}
            active_ids={i for i in ids if byid[i]['active']}
            if active_ids:ids=active_ids
            explicit={i for i in ids if byid[i]['wid'] and any(byid[i]['wid'] in r[3] for r in zh)}
            for target in ids:
                h=hits[target][sid]
                use=attributed_rows(rs,byid[target]['wid'],known_wids,{byid[i]['wid'] for i in all_owners[key]} if len(all_owners[key])>1 else ())
                if use:
                    h['keys'].add(key);h['evidence'].add('共享KEY（全局生效）' if len(ids)>1 else '文件名ID+KEY' if any(byid[target]['wid'] in r[3] for r in use) else '唯一已扫描候选KEY');h['files'].update(r[2] for r in use)
                    variants={r[0] for r in use};h['variants'][key]=variants
                    if len(variants)>1:h['conflict'].add(key)
                if len(all_owners[key])>1 or not use:h['ambiguous'].add(key)
                if byid[target]['wid'] and byid[target]['wid'] in src['deps']:h['evidence'].add('工坊依赖')
    for m in mods:
        i=m['id'];m['eligible_keys']=wanted[i];m['sources']=[];m['metadata_candidates']=[];m['conflict_examples']=[]
        union=set(); all_variants=collections.defaultdict(dict)
        for sid,h in hits[i].items():
            for k,v in h['variants'].items():all_variants[k][sid]=v
            union.update(h['keys'])
        conflict_keys={k for k,v in all_variants.items() if len(set().union(*v.values()))>1}
        for k in sorted(conflict_keys)[:100]:
            m['conflict_examples'].append({'key':k,'variants':[{'source':byid[sid]['name'],'text':t} for sid,vs in all_variants[k].items() for t in sorted(vs)]})
        m['distinct_conflicts']=len(conflict_keys);m['union_matched']=len(union);m['union_coverage']=round(100*len(union)/wanted[i],1) if wanted[i] else None
        for sid,h in hits[i].items():
            s=byid[sid];count=len(h['keys']);standalone=independent_scope(m,s,scans[sid],all_owners,known_wids);extra_count=sum(k not in all_owners for k in scans[sid]) if standalone else 0; m['sources'].append(dict(standalone=standalone,extra_count=extra_count,id=sid,name=s['name'],filename=s['filename'],wid=s['wid'],author=s['author'],created=s['created'],updated=s['updated'],active=s['active'],role=s['role'],matched=count,ambiguous=len(h['ambiguous']),conflicts=len(h['keys']&conflict_keys),coverage=round(100*count/wanted[i],1) if wanted[i] else None,files=sorted(h['files']),evidence=sorted(h['evidence']),partial=bool(s['scan'].get('errors')) or s['role']!='文本汉化',export_eligible=not s['scan'].get('errors') and not s.get('path_note') and s['status']=='已扫描'))
        if m['wid'] and not m['translation_candidate']:
            for s in mods:
                if s['id']==i or s['role']=='WH3LM生成包（勿作来源）' or (s['wid'] and s['wid']==m['wid']):continue
                id_files=s['scan'].get('file_ids',{}).get(m['wid'],[]) if s['translation_candidate'] else []
                dep=(s['translation_candidate'] or s.get('title_hint') and s['status']=='未找到文件') and m['wid'] in s['deps']
                if not(id_files or dep):continue
                existing=next((h for h in m['sources'] if h['id']==s['id']),None)
                ev=(['LOC文件名ID（待验证）'] if id_files else [])+(['工坊依赖（仅线索）'] if dep else [])
                if existing:existing['evidence']=sorted(set(existing['evidence']+ev))
                else:m['metadata_candidates'].append(dict(id=s['id'],name=s['name'],filename=s['filename'],wid=s['wid'],author=s['author'],created=s['created'],updated=s['updated'],active=s['active'],matched=0,ambiguous=0,conflicts=0,coverage=None,files=id_files,evidence=ev,partial=True,role=s['role']))
        m['sources'].sort(key=source_rank,reverse=True)
    return mods


def source_rank(s):
    return (s['matched'], not s.get('extra_count',0), not s.get('partial',False), s.get('conflicts',0)==0, s.get('updated',''), s.get('active',False), s['id'])

def suggested_source(m):
    """Coverage first; mixed LOC sources are allowed, resource safety is separate."""
    return max((s for s in m.get('sources',[]) if s['matched']>0 and s.get('export_eligible',True)),key=source_rank,default=None)
