"""Explicit, session-scoped approvals only; never infer functional resource ownership."""
import hashlib
from pathlib import Path
from pack_reader import read_pack_index, read_pack_layout
import generator

MAX_FILE=64*1024*1024
MAX_TOTAL=256*1024*1024

def inventory(mod):
    p=Path(mod['path']);layout=read_pack_layout(p)
    if not layout or layout.magic!=b'PFH5' or layout.type_and_flags not in (3,0x43):raise ValueError('仅支持未加密 PFH5 MOD')
    if generator.stamp(p)!=mod.get('file_stamp'):raise ValueError('文件已变化，请重新扫描')
    return [e for e in read_pack_index(p) if not e.name.lower().endswith('.loc') and e.name.casefold() not in generator.RESERVED]

def collect(report,result,approvals):
    mods={m['id']:m for m in report['mods']}; used={s for t in result['targets'] for s in t['source_counts']}; files={};audit=[];total=0
    for a in approvals:
        sid=a['source'];m=mods.get(sid)
        if not m or sid not in used:raise ValueError('资源批准来源不在本次实际使用的汉化中，请清除或重新选择：'+sid)
        if not m.get('translation_candidate') or m.get('path_note') or m.get('status')!='已扫描':raise ValueError('资源来源未确认')
        p=Path(m['path']);entries=inventory(m);matches=[e for e in entries if e.name==a['path']]
        if len(matches)!=1 or a['stamp']!=generator.stamp(p):raise ValueError('资源已变化或不唯一，请重新批准')
        e=matches[0];name=e.name.replace('/','\\');key=name.casefold()
        if not name or any(x in ('','.','..') or ':' in x or '\x00' in x for x in name.split('\\')):raise ValueError('无效资源路径')
        if e.compressed or e.size>MAX_FILE or total+e.size>MAX_TOTAL:raise ValueError('暂不迁移压缩或超限资源：'+name)
        with p.open('rb') as f:f.seek(e.offset);raw=f.read(e.size)
        if len(raw)!=e.size or generator.stamp(p)!=a['stamp']:raise ValueError('资源读取不完整或已变化')
        if key in files and files[key][1]!=raw:raise ValueError('不同来源的资源路径冲突：'+name)
        if key not in files:files[key]=(name,raw);total+=len(raw)
        audit.append({'source':sid,'path':name,'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'approval':'manual'})
    # Do not mark packages safe to disable automatically: dependency/DB/UI correctness is not proven.
    for d in result['selected_protected_sources']:
        copied={x['path'].replace('/','\\').casefold() for x in audit if x['source']==d['id']}
        d['migrated_nonloc_files']=[n for n in d['nonloc_files'] if n.replace('/','\\').casefold() in copied]
        d['remaining_nonloc_files']=[n for n in d['nonloc_files'] if n.replace('/','\\').casefold() not in copied]
    return list(files.values()),audit
