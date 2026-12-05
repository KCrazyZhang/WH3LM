"""Read-only presentation of actual generation diagnostics (also reads older manifests)."""
from pathlib import Path
import json


def catalog(report, preferences):
    selected={k for k,v in preferences.items() if v and v!='none'}
    candidates={s['id'] for m in report['mods'] if m['id'] in selected for s in m.get('sources',[])+m.get('metadata_candidates',[])}
    candidates.update(v for v in preferences.values() if v and v not in ('auto','none'))
    return {m['id']:{'name':m['name'],'path':m.get('path') or '', 'filename':m.get('filename',''),'active':bool(m.get('active')),'scope':'已选原MOD' if m['id'] in selected else '相关候选来源' if m['id'] in candidates else '其他扫描项目'} for m in report['mods']}


def diagnostic_rows(result, kind, target=None):
    cat=result.get('diagnostic_catalog',{})
    names={t['id']:t['name'] for t in result.get('targets',[])}
    for t in result.get('rows',[]):
        if t.get('source'):names[t['source']]=t.get('source_name') or t['source']
    def meta(mid):return cat.get(mid,{})
    def name(mid):return meta(mid).get('name') or names.get(mid) or mid or '—'
    if kind=='skipped':
        return [(name(x.get('target')),x.get('key',''),x.get('reason',''),name(x.get('source')),meta(x.get('source')).get('path') or meta(x.get('source')).get('filename') or '未记录','\n'.join(x.get('files',[])) or '未记录') for x in result.get('skipped',[]) if target is None or x.get('target')==target]
    if kind=='shared':
        return [(x.get('key',''),x.get('kind',''),name(x.get('source')),x.get('text',''),', '.join(name(i) for i in x.get('owners',[])) or '无已扫描原MOD归属',', '.join(name(i) for i in x.get('affected_unselected',[])) or '—','\n'.join(f"{name(v.get('target'))} | {name(v.get('source'))} | {v.get('text','')} | {'; '.join(v.get('files',[]))}" for v in x.get('variants',[]))) for x in result.get('shared_conflicts',[]) if target is None or x.get('target')==target or target in x.get('owners',[]) or any(v.get('target')==target for v in x.get('variants',[]))]
    if kind=='missing':
        # A selected MOD can be affected by other missing owners. Do not claim unrelated = harmless.
        return [(x.get('name') or name(x.get('id')),meta(x.get('id')).get('scope','旧报告未记录'),x.get('reason',''),x.get('path') or meta(x.get('id')).get('path') or meta(x.get('id')).get('filename') or '未记录','\n'.join(x.get('errors',[])) or '未记录') for x in result.get('missing_or_partial',[])]
    raise ValueError(kind)


def latest_manifest(parent):
    # Resolve once so the returned folder matches generator.export_bundle(),
    # which also resolves its parent (8.3 short paths otherwise differ on Windows).
    for p in sorted(Path(parent).resolve().glob('WH3LM_export_*/WH3LM_Manifest.json'),reverse=True):
        try:
            r=json.loads(p.read_text(encoding='utf-8-sig'))
            if isinstance(r,dict) and isinstance(r.get('skipped'),list) and isinstance(r.get('missing_or_partial'),list):return p.parent,r
        except (OSError,ValueError):continue
    return None


def visible_selection(previous, exists):
    return tuple(i for i in previous if exists(i))
