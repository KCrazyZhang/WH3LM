"""Replacement-mode personal-use export. Never changes a game or source pack."""
from __future__ import annotations
import collections, datetime, hashlib, json, os, shutil, struct, tempfile, re
from pathlib import Path
import engine
import manual
from pack_reader import read_pack_index, read_pack_layout
import output_names

PACK_NAME=output_names.PACK_NAME
LOC_PREFIX='!!!!!!!!!!!!!!!!!!!!wh3lm_'
RESERVED={'dependencies_manager_v2.rpfm_reserved','notes.rpfm_reserved','settings.rpfm_reserved'}

def stamp(path):
    s=Path(path).stat();return [s.st_size,s.st_mtime_ns]

def encode_loc(rows):
    if len(rows)>2_000_000:raise ValueError('LOC row limit')
    out=bytearray(b'\xff\xfeLOC\0'+struct.pack('<II',1,len(rows)))
    for key,text,flag in rows:
        if not key or flag not in (0,1):raise ValueError('Invalid LOC key/flag')
        for value in (key,text):
            b=value.encode('utf-16le');n=len(b)//2
            if n>65535:raise ValueError('LOC field too long')
            out+=struct.pack('<H',n)+b
        out.append(flag)
    return bytes(out)

def loc_directory(path):
    """Return a safe internal LOC parent (not an OS filesystem path)."""
    parts=str(path).replace('/', '\\').split('\\')
    if len(parts)<2 or parts[0].casefold()!='text' or not parts[-1].casefold().endswith('.loc') or any(not p or p in ('.','..') or ':' in p or '\0' in p for p in parts):
        return None
    return '\\'.join(p.casefold() for p in parts[:-1])

def write_pack(path, rows, groups=None, resources=(), directories=None):
    """One logical winner per KEY, partitioned by original MOD and actual LOC directory.

    A shared KEY spanning different directories receives the same winner in each.
    No original .loc basename is reused (which could replace an untranslated file).
    """
    rows=sorted(rows,key=lambda r:r[0]); keys=[r[0] for r in rows]
    if len(keys)!=len(set(keys)):raise ValueError('Duplicate output key')
    buckets=collections.defaultdict(list)
    for row in rows:
        dirs=set((directories or {}).get(row[0],()) or {'text\\db'})
        for directory in dirs:
            if loc_directory(directory+'\\file.loc')!=directory:raise ValueError('Invalid LOC directory')
            buckets[(directory,(groups or {}).get(row[0],'custom'))].append(row)
    files=[]
    for (directory,group),items in sorted(buckets.items()):
        label=re.sub(r'[^a-zA-Z0-9_-]','_',group)[:64]+'_'+hashlib.sha256(group.encode()).hexdigest()[:12]
        chunks=[];chunk=[];size=14
        for r in items:
            n=5+len(r[0].encode('utf-16le'))+len(r[1].encode('utf-16le'))
            if chunk and size+n>16*1024*1024:chunks.append(chunk);chunk=[];size=14
            chunk.append(r);size+=n
        if chunk:chunks.append(chunk)
        for i,c in enumerate(chunks):files.append((f'{directory}\\{LOC_PREFIX}{label}_{i:03d}.loc',encode_loc(c)))
    files.extend((name,data) for name,data in resources)
    if not files:raise ValueError('No resources or LOC rows')
    if len({n.replace('/', '\\').casefold() for n,_ in files})!=len(files):raise ValueError('Duplicate internal file path')
    idx=b''.join(struct.pack('<IB',len(b),0)+name.encode('utf-8')+b'\0' for name,b in files)
    with Path(path).open('xb') as f:
        f.write(b'PFH5'+struct.pack('<6I',3,0,0,len(files),len(idx),0));f.write(idx)
        for _,b in files:f.write(b)
    actual,info=engine.scan_pack(path)
    expected_rows={k:sorted((d,t,f) for d in set((directories or {}).get(k,()) or {'text\\db'})) for k,t,f in rows}
    actual_rows={k:sorted((loc_directory(v[2]),v[0],v[1]) for v in values) for k,values in actual.items()}
    if info['errors'] or actual_rows!=expected_rows:raise ValueError('PACK readback mismatch')
    if read_pack_layout(Path(path)).type_and_flags!=3:raise ValueError('Unexpected pack type')
    if resources:
        expected=dict(resources)
        with Path(path).open('rb') as f:
            for entry in read_pack_index(Path(path)):
                if entry.name in expected:
                    f.seek(entry.offset)
                    if entry.compressed or f.read(entry.size)!=expected.pop(entry.name):raise ValueError('Resource readback mismatch')
        if expected:raise ValueError('Missing resource in output')
    elif info['other_files']:raise ValueError('Unexpected non-LOC resource')
    return info

def resource_guard(path):
    p=Path(path);layout=read_pack_layout(p)
    if not layout:raise ValueError('invalid PACK')
    entries=read_pack_index(p)
    other=[e.name for e in entries if not (e.name.lower().replace('\\','/').startswith('text/') and e.name.lower().endswith('.loc')) and e.name.lower() not in RESERVED]
    # Header dependency names for warning; do not infer that absence guarantees safety.
    with p.open('rb') as f:
        f.seek(layout.header_size); raw=f.read(layout.dependency_size)
    deps=[x.decode('utf-8','replace').casefold() for x in raw.split(b'\0') if x]
    return other,layout.type_and_flags&0xf,deps

def plan(report, preferences, progress=lambda *_:None, *, fallback=False, tagged_extra=False, manual_entries=None, complete_independent=False, use_scan_cache=False):
    # Preserve global ownership and dependency checks. Only unchanged, non-selected
    # inputs can reuse the persistent LOC cache. Selected targets/sources are read fresh.
    cache=None
    if use_scan_cache:
        from cache import ScanCache
        try:cache=ScanCache()
        except Exception:pass
    try:
        result=_plan(report,preferences,progress,fallback=fallback,tagged_extra=tagged_extra,manual_entries=manual_entries,complete_independent=complete_independent,scan_cache=cache)
        result['verification_cache']={'hits':cache.hits if cache else 0,'misses':cache.misses if cache else 0,'direct_reads':result.pop('_fresh_selected',0)}
        return result
    finally:
        if cache:cache.close()

def _plan(report, preferences, progress=lambda *_:None, *, fallback=False, tagged_extra=False, manual_entries=None, complete_independent=False, scan_cache=None):
    """Read or validate cached data; resolve shared keys globally, with manual primary sources first.
    Mixed sources can supply LOC; non-LOC resources are never silently migrated.
    """
    mods=report['mods']; byid={m['id']:m for m in mods}; scans={}; guards={}; notes=[]; failures=[]; stamps={}
    active=[m for m in mods if m['active']]
    known_wids={m['wid'] for m in mods if m['wid']}
    fresh_ids={mid for mid,v in preferences.items() if v!='none'}
    fresh_ids.update(h['id'] for m in mods if m['id'] in fresh_ids and not m.get('translation_candidate') for h in m.get('sources',[]) if h.get('matched',0)>0)
    fresh_count=0
    for i,m in enumerate(mods):
        progress(i+1,len(mods),m['name'])
        path=m.get('path')
        if not path or m.get('status') not in ('已扫描','部分读取'):
            if m['active']:failures.append({'id':m['id'],'name':m['name'],'reason':'未扫描或缺失文件','path':path or '', 'errors':m.get('scan',{}).get('errors',[])})
            continue
        try:
            before=stamp(path)
            if m.get('file_stamp')!=before:raise ValueError('文件已变化或旧扫描记录，请重新扫描')
            if scan_cache and m['id'] not in fresh_ids:rows,info=scan_cache.read(path,engine.scan_pack)
            else:
                rows,info=engine.scan_pack(path);fresh_count+=1
            other,ptype,deps=resource_guard(path)
            if stamp(path)!=before:raise ValueError('文件在读取期间变化')
            stamps[path]=before;scans[m['id']]=rows;guards[m['id']]=(other,ptype,deps,info['errors'])
            if info['errors'] and m['active']:failures.append({'id':m['id'],'name':m['name'],'reason':'LOC 部分读取','path':path,'errors':info['errors']})
        except Exception as e:
            failures.append({'id':m['id'],'name':m['name'],'reason':str(e)})
            # A previously scanned file changing is a hard failure, not a silent exclusion.
            raise ValueError(f"{m['name']}：{e}") from e
    pure=set(); exportable=set(); protected={}
    for m in mods:
        mid=m['id']
        if not m.get('translation_candidate'):continue
        g=guards.get(mid)
        if m.get('role')=='WH3LM生成包（勿作来源）':protected[mid]='旧WH3LM生成包：应用新包前手动替换，勿同时启用两份';continue
        if not g:protected[mid]='文件未读取';continue
        other,ptype,deps,errors=g
        if not errors and not m.get('path_note') and ptype==3 and m['role'] in ('文本汉化','混合汉化（需确认）') and scans.get(mid):exportable.add(mid)
        if m['role']!='文本汉化' or other or ptype!=3 or errors or m.get('path_note'):
            protected[mid]='混合/非LOC资源、非MOD类型、读取错误或路径未确认';continue
        pure.add(mid)
    owners=collections.defaultdict(set); eligible={}
    for mid,rows in scans.items():
        if byid[mid].get('translation_candidate'):continue
        eligible[mid]={k for k,rs in rows.items() if any(r[4]=='latin' for r in rs) and not any(r[4]=='han' for r in rs)}
        # Include native Chinese and non-Latin/blank keys as ownership blockers.
        for k in rows:owners[k].add(mid)
    active_ids={m['id'] for m in active}
    active_owners={k:v & active_ids for k,v in owners.items()}
    chosen={}; priorities={}; decisions=collections.defaultdict(list); target_keys=collections.defaultdict(set); primary_keys=collections.defaultdict(set); skipped=[]; targets=[]; off=set(); considered=set(); missing_rows=[]; manual_entries=manual_entries or {}
    extra_tags=collections.defaultdict(set)
    if tagged_extra:
        for sid in exportable:
            for key,rs in scans[sid].items():
                if key not in owners:
                    for r in rs:extra_tags[key].update(set(r[3]) & known_wids)
    # Ownership is global among enabled original packs. Inactive originals remain evidence for extras.
    for m in sorted(active,key=lambda x:x['id']):
        mid=m['id']
        if mid not in eligible or not eligible[mid]:continue
        pref=preferences.get(mid,'none'); eligible_keys=eligible[mid]; src=None
        candidates=[s for s in m.get('sources',[]) if s['matched']>0 and s['id'] in exportable]
        candidates.sort(key=engine.source_rank,reverse=True)
        ranks={x['id']:engine.source_rank(x) for x in candidates}
        if pref=='auto' and candidates:src=candidates[0]['id']
        elif pref!='none' and any(s['id']==pref for s in candidates):src=pref
        result={'id':mid,'name':m['name'],'preference':pref,'source':src,'eligible':len(eligible_keys),'generated':0,'extra_generated':0,'skipped':0,'reason':'','primary_available':0,'primary_migrated':0,'fallback_generated':0,'source_counts':{},'coverage':0.0,'primary_migration':None,'manual_generated':0,'missing_available':0,'independent_extra':0}
        targets.append(result)
        if m.get('path_note') or guards[mid][3]:result['reason']='原MOD路径/读取状态未确认';continue
        if pref=='none':off.update(k for k in eligible_keys if active_owners[k]=={mid});result['reason']='未加入个人合集或明确关闭（须停用所有覆盖来源）';continue
        if not src:result['reason']='无已验证可导出的LOC来源';continue
        considered.add(src)
        ordered=[src]+([x['id'] for x in candidates if x['id']!=src] if (fallback.get(mid,True) if isinstance(fallback,dict) else fallback) else [])
        def valid_rows(sid,key,all_languages=False):
            ws={byid[i]['wid'] for i in owners.get(key,())} if len(owners.get(key,()))>1 else ()
            return engine.attributed_rows(scans[sid].get(key,[]),m['wid'],known_wids,ws)
        def add_row(key,sid,use,extra=False):
            usable=[r for r in use if r[1] in (0,1)]
            if not usable:
                skipped.append({'key':key,'target':mid,'source':sid,'reason':'LOC标记异常','files':sorted({r[2] for r in use})});result['skipped']+=1;return False
            # Within the same source, deterministic internal LOC order, then original row order.
            row=min(usable,key=lambda r:r[2].replace('\\','/').casefold()); source=byid[sid]
            rank=(3 if sid==src and pref!='auto' else 2 if sid==src else 1,ranks[sid],mid)
            proposal={'key':key,'text':row[0],'flag':row[1],'target':mid,'target_workshop_id':m['wid'],'source':sid,'source_name':source['name'],'source_workshop_id':source['wid'],'source_updated':source['updated'],'files':sorted({r[2] for r in usable}),'attribution':'额外词条（归属推断）' if extra else '原MOD KEY 匹配'}
            # Save alternatives only when relevant; source-level priority never depends on scan order.
            if key in chosen or len(active_owners.get(key,()))>1 or len({(r[0],r[1]) for r in usable})>1 or extra:
                if key in chosen and not decisions[key]:decisions[key].append(dict(chosen[key]))
                decisions[key].extend(dict(proposal,text=r[0],flag=r[1],files=[r[2]]) for r in usable)
            if key not in chosen or rank>priorities.get(key,(-1,)):
                chosen[key]=proposal;priorities[key]=rank
            target_keys[mid].add(key)
            result['extra_generated' if extra else 'generated']+=1
            considered.add(sid);return True
        possible=set().union(*(set(scans[s]) for s in ordered)) & eligible_keys
        for key in sorted(possible):
            primary=valid_rows(src,key)
            if primary:result['primary_available']+=1;primary_keys[mid].add(key)
            for sid in ordered:
                use=valid_rows(sid,key)
                if use:
                    add_row(key,sid,use);break
            # Record distinct alternate source translations, including nonselected sources.
            if key in chosen:
                alternatives=[]
                for h in candidates:
                    for r in valid_rows(h['id'],key):
                        if (r[0],r[1])!=(chosen[key]['text'],chosen[key]['flag']):
                            alternatives.append({'target':mid,'source':h['id'],'source_name':h['name'],'text':r[0],'flag':r[1],'files':[r[2]]})
                if alternatives:
                    if not decisions[key]:decisions[key].append(dict(chosen[key]))
                    decisions[key].extend(alternatives)
        # Missing means absent from every verified local source, not merely the chosen source.
        # No confirmed primary = no manual translation workflow; never create a translation from scratch.
        all_source_ids=[x['id'] for x in candidates]
        for key in sorted(eligible_keys):
            if active_owners[key]!={mid} or any(valid_rows(sid,key) for sid in all_source_ids):continue
            original={(r[0],r[1]) for r in scans[mid][key] if r[4]=='latin'}
            if len(original)!=1:continue
            text,flag=next(iter(original))
            if flag not in (0,1):continue
            fp=manual.fingerprint(text,flag)
            entry={'mod_id':mid,'mod_name':m['name'],'key':key,'original':text,'original_sha256':fp,'translation':''}
            saved=manual_entries.get(mid,{}).get(key,{})
            if saved.get('sha256')==fp:
                try:manual.validate_text(text,saved['text'])
                except (ValueError,KeyError,TypeError):pass
                else:
                    chosen[key]={'key':key,'text':saved['text'],'flag':flag,'target':mid,'target_workshop_id':m['wid'],'source':'manual:local','source_name':'本地人工补译','source_workshop_id':'','source_updated':'','files':[],'attribution':'人工补译（原文指纹验证）','original_sha256':fp}
                    target_keys[mid].add(key);result['generated']+=1;result['manual_generated']+=1
                    continue
            missing_rows.append(entry);result['missing_available']+=1
        # Standalone scope positively identified: preserve all unowned rows from the selected primary.
        # Never treat unrelated keys belonging to another original as standalone extras.
        if src in pure and engine.independent_scope(m,byid[src],scans[src],owners,known_wids):
            for key,rs in sorted(scans[src].items()):
                if key in owners or key in off:continue
                if add_row(key,src,rs,True):result['independent_extra']+=1
        # Opt-in: include rows not present in any scanned original, only from files with
        # exactly one known workshop ID and at least one confirmed original-key match.
        # Unknown references may still belong to vanilla or missing packs; manifest marks inference.
        if tagged_extra and m['wid']:
            for sid in ordered:
                verified=set()
                for key in eligible_keys & scans[sid].keys():
                    if active_owners[key]=={mid}:
                        verified.update(r[2] for r in valid_rows(sid,key) if set(r[3]) & known_wids=={m['wid']})
                for key,rs in scans[sid].items():
                    if key in owners or key in chosen or key in off or extra_tags[key]!={m['wid']}:continue
                    use=[r for r in rs if r[2] in verified and set(r[3]) & known_wids=={m['wid']}]
                    # Avoid importing untranslated prose; keep original non-language markers/numbers.
                    if use and not any(r[4]=='latin' for r in use):add_row(key,sid,use,True)
        result['coverage']=round(100*result['generated']/result['eligible'],2)
        result['primary_migration']=round(100*result['primary_migrated']/result['primary_available'],2) if result['primary_available'] else None
    # Reconcile per-target coverage against the final global winner, not the number of copies.
    for t in targets:
        mid=t['id'];keys=target_keys[mid]; original=eligible.get(mid,set())
        if t['source'] and not t['reason']:
            keys.update(k for k in original if k in chosen and len(active_owners.get(k,()))>1)
        t['generated']=len(keys & original);t['extra_generated']=len(keys-original)
        t['source_counts']=dict(collections.Counter(chosen[k]['source'] for k in keys if k in chosen and chosen[k]['source']!='manual:local'))
        t['primary_migrated']=sum(chosen[k]['source']==t['source'] for k in keys & primary_keys[mid])
        t['fallback_generated']=sum(chosen[k]['source'] not in (t['source'],'manual:local') for k in keys & original)
        t['coverage']=round(100*t['generated']/t['eligible'],2)
        t['primary_migration']=round(100*t['primary_migrated']/t['primary_available'],2) if t['primary_available'] else None
    shared_conflicts=[]
    for key,variants in sorted(decisions.items()):
        winner=chosen[key]; owners_here=sorted(active_owners.get(key,()))
        uniq={(v['source'],v['target'],v['text'],v['flag']):v for v in variants+[winner]}
        shared_conflicts.append({'key':key,'target':winner['target'],'source':winner['source'],'text':winner['text'],'flag':winner['flag'],'owners':owners_here,'affected_unselected':[i for i in owners_here if preferences.get(i,'none')=='none'],'kind':' / '.join(x for x,yes in [('共享KEY',len(owners_here)>1),('译文冲突',len({(v['text'],v['flag']) for v in uniq.values()})>1),('独立包额外词条',not owners.get(key))] if yes),'variants':list(uniq.values())})
    # A saved selection can outlive its original MOD or path. Do not silently treat it as migrated.
    available_targets={t['id'] for t in targets}
    for mid,value in preferences.items():
        if value!='none' and mid not in available_targets:
            failures.append({'id':mid,'name':byid.get(mid,{}).get('name',mid),'reason':'已加入但原MOD未启用、缺失或无可识别待译KEY'})
    # Inventory which active sources must be kept, which could be disabled, and why.
    # No automatic edits. Unknown/ambiguous rows may be useful and must be reviewed.
    disable=[]; kept=[]; residual=[]; replace_old=[]
    for m in active:
        mid=m['id']
        if not m.get('translation_candidate'):continue
        if m.get('role')=='WH3LM生成包（勿作来源）':replace_old.append({'id':mid,'name':m['name'],'filename':m['filename']});continue
        rows=scans.get(mid,{})
        # Test selected/closed key overlap, including conflicts with remaining packages.
        relevant=set(rows).intersection(set(chosen)|off)
        if mid not in pure:
            kept.append({'id':mid,'name':m['name'],'reason':protected.get(mid,'非纯LOC'),'overlap_generated':len(set(rows)&set(chosen)),'overlap_closed':len(set(rows)&off),'nonloc_files':guards.get(mid,([],0,[],[]))[0]});continue
        dependents=[x['name'] for x in active if x['id']!=mid and ((m['wid'] and m['wid'] in x.get('deps',[])) or m['filename'].casefold() in guards.get(x['id'],([],0,[],[]))[2])]
        if dependents:
            kept.append({'id':mid,'name':m['name'],'reason':'其他启用MOD声明依赖此包','dependents':dependents,'overlap_generated':len(set(rows)&set(chosen)),'overlap_closed':len(set(rows)&off),'nonloc_files':guards.get(mid,([],0,[],[]))[0]});continue
        excluded={k for k in rows if owners.get(k) and not active_owners.get(k)}
        unknown=set(rows)-set(chosen)-off-excluded
        # preserve details for review, including non-Han rows; absence of English owner does not imply unused.
        residual.extend({'source':mid,'key':k,'files':sorted({r[2] for r in rows[k]}),'has_han':any(r[4]=='han' for r in rows[k])} for k in sorted(unknown))
        disable.append({'id':mid,'name':m['name'],'filename':m['filename'],'workshop_id':m['wid'],'total_keys':len(rows),'replaced_keys':len(set(rows)&set(chosen)),'intentionally_closed_keys':len(set(rows)&off),'inactive_original_keys':len(excluded),'unaccounted_keys':len(unknown),'unaccounted_han_keys':sum(any(r[4]=='han' for r in rows[k]) for k in unknown),'status':'需人工审核' if unknown or failures else '可考虑停用（需实机确认）'})
    # Native/functional packs can also already contain Chinese values for some generated/closed keys.
    retained=[]
    for m in active:
        if m.get('translation_candidate'):continue
        rows=scans.get(m['id'],{});overlap=[k for k in (set(chosen)|off)&set(rows) if any(r[4]=='han' for r in rows[k])]
        if overlap:retained.append({'id':m['id'],'name':m['name'],'overlap':len(overlap)})
    considered={r['source'] for r in chosen.values() if r['source']!='manual:local'}
    selected_protected=[{'id':sid,'name':byid[sid]['name'],'active':byid[sid]['active'],'reason':protected.get(sid,'需审核'),'nonloc_files':guards[sid][0],'generated_keys':sum(r['source']==sid for r in chosen.values())} for sid in sorted(considered-pure)]
    for path,before in stamps.items():
        if stamp(path)!=before:raise ValueError('文件在生成期间变化，请重新扫描：'+path)
    # Preserve the directory of each enabled English owner. Extra rows without an
    # original owner follow their selected translation's directory.
    for key, row in chosen.items():
        original_paths=[r[2] for mid in active_owners.get(key,()) if key in eligible.get(mid,()) for r in scans[mid][key] if r[4]=='latin']
        dirs={d for p in original_paths or row['files'] if (d:=loc_directory(p))}
        row['output_directories']=sorted(dirs or {'text\\db'})
    from report_details import catalog
    return {'diagnostic_catalog':catalog(report,preferences),'version':'0.4.6','shared_conflicts':shared_conflicts,'_fresh_selected':fresh_count,'mode':'replacement','complete_independent':True,'missing_rows':missing_rows,'fallback':fallback,'tagged_extra':tagged_extra,'playset':report['playset'],'generated_keys':len(chosen),'closed_keys':len(off),'targets':targets,'rows':list(chosen.values()),'skipped':skipped,'missing_or_partial':failures,'disable_review':disable,'keep':kept,'replace_old_generated':replace_old,'retained_native_overlaps':retained,'selected_protected_sources':selected_protected,'unaccounted':residual,'warnings':['允许混合汉化的LOC提取；仅人工批准的非LOC文件可迁移，原包不得自动停用。','带ID的补充文本仅为推断；需审核。','高优先级命名仍须游戏实测。','关闭只是从新PACK省略文本；原包/原版中文仍可能生效。','停用清单仅供人工审核；未扫描或未归属KEY可能仍然需要。','共享KEY仅保留一次，可能影响未加入的MOD；详见共享/冲突报告。','独立包额外词条按归属证据提取，可能含旧文本或原版覆盖；详见报告。','仅个人本地使用，不应重新发布他人译文。']}

def export_bundle(report,preferences,parent,progress=lambda *_:None,forbidden=(), *, fallback=False, tagged_extra=False, approvals=(), manual_entries=None, complete_independent=False, use_scan_cache=False, review_nonloc=True, pack_name=PACK_NAME):
    pack_name=output_names.validate(pack_name)
    parent=Path(parent).resolve()
    for root in [report.get('game'),report.get('workshop'),*forbidden]:
        if root and (parent==Path(root).resolve() or Path(root).resolve() in parent.parents):raise ValueError('请选择游戏、工坊及Wyccc目录之外的输出位置')
    if not parent.is_dir():raise ValueError('输出目录不存在')
    result=plan(report,preferences,progress,fallback=fallback,tagged_extra=tagged_extra,manual_entries=manual_entries,complete_independent=complete_independent,use_scan_cache=use_scan_cache)
    from resources import collect
    resources, audit = collect(report,result,approvals if review_nonloc else ())
    result['resource_migration']=audit
    result['nonloc_mode']='manual_review' if review_nonloc else 'skip'
    if not review_nonloc:result['warnings'].append('已选择跳过非LOC：仅生成LOC，未迁移的混合资源仍可能需要原包。')
    # Never produce empty pack to disguise an all-disabled or unresolvable selection.
    tmp=Path(tempfile.mkdtemp(prefix='.wh3lm-',dir=parent))
    try:
        if result['rows'] or resources:
            p=tmp/pack_name; info=write_pack(p,[(r['key'],r['text'],r['flag']) for r in result['rows']],{r['key']:r['target_workshop_id'] or r['target'] for r in result['rows']},resources,{r['key']:r['output_directories'] for r in result['rows']});result['pack']={'name':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'loc_files':info['loc_files'],'physical_rows':info['rows'],'bytes':p.stat().st_size}
        else:result['pack']=None
        missing=result.pop('missing_rows');result['missing_manual_count']=len(missing);
        residual=result.pop('unaccounted');(tmp/'WH3LM_Unaccounted_KEYS.json').write_text(json.dumps(residual,ensure_ascii=False,indent=2),encoding='utf-8')
        result['unaccounted_count']=len(residual)
        (tmp/'WH3LM_Manifest.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        lines=['WH3LM V0.4.6 替代模式停用审核清单（不是自动执行指令）','先备份/复制播放集；仅在确认无其他必要译文后手动停用。不要停用原功能MOD。','混合包与被依赖包保留（非LOC需审核）；若仍覆盖目标KEY，关闭/选择可能不生效。',f"缺失或部分读取项：{len(result['missing_or_partial'])}；生成KEY：{result['generated_keys']}",'','[候选停用 — 需逐项审核]']
        for d in result['disable_review']:lines.append(f"{d['name']} | {d['filename']} | {d['status']} | 替代 {d['replaced_keys']} / 关闭 {d['intentionally_closed_keys']} / 未启用原MOD {d['inactive_original_keys']} / 未处理 {d['unaccounted_keys']}（中文 {d['unaccounted_han_keys']}）")
        lines+=['','[旧WH3LM生成包：启用新包前替换/停用旧包]']+[d['filename'] for d in result['replace_old_generated']]
        lines+=['','[保留]']+[f"{d['name']} | {d['reason']} | 与生成重叠 {d['overlap_generated']} / 与关闭重叠 {d['overlap_closed']}" for d in result['keep']]
        lines+=['','[未迁移非LOC资源]']+[f"{d['name']} | {name}" for d in result['keep'] for name in d.get('nonloc_files',[])]
        lines+=['','[所选混合来源（包括当前未启用）：原始非LOC资源清单]']
        for d in result['selected_protected_sources']:
            lines.append(f"{d['name']} | 当前启用：{d['active']} | 已提取KEY：{d['generated_keys']} | {d['reason']}")
            lines.extend('  '+n for n in d['nonloc_files'])
        lines+=['','[原MOD实际迁移]']+[f"{t['name']} | 生成 {t['generated']}/{t['eligible']} | 主来源 {t['primary_migrated']}/{t['primary_available']} | 补充 {t['fallback_generated']} | 人工补译 {t['manual_generated']} | 待补译 {t['missing_available']} | 推断额外 {t['extra_generated']} | {t['reason']}" for t in result['targets']]
        lines+=['', '非LOC模式：'+('人工审核' if review_nonloc else '跳过（仅LOC）'),'[人工批准的非LOC迁移 — 仍需实机审核]']+[f"{r['source']} | {r['path']} | {r['sha256']}" for r in audit]
        (tmp/'WH3LM_Disable_List.txt').write_text('\n'.join(lines),encoding='utf-8-sig')
        dest=parent/('WH3LM_export_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f'));tmp.rename(dest)
        return dest,result
    except BaseException:
        shutil.rmtree(tmp,ignore_errors=True);raise
