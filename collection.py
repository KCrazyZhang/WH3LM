"""Explicit personal collections. An absent selection is never implicit auto."""
import engine

def targets(report):
    return [m for m in report.get('mods',[]) if m.get('active') and not m.get('translation_candidate') and m.get('eligible_keys',0)>0]

def candidates(m):
    return sorted((s for s in m.get('sources',[]) if s.get('matched',0)>0 and s.get('export_eligible',True)),key=engine.source_rank,reverse=True)

def configuration(report,prefs):
    out=[]; active={m['id']:m for m in targets(report)}; allmods={m['id']:m for m in report.get('mods',[])}
    for mid,saved in prefs.items():
        if saved=='none':continue
        m=active.get(mid); known=allmods.get(mid,{})
        sources=candidates(m) if m else []
        source=sources[0] if saved=='auto' and sources else next((s for s in sources if s['id']==saved),None)
        state='原MOD未启用或不可用' if m is None else '待重选' if saved!='auto' and source is None else '无本地来源' if source is None else '需资源审核' if source.get('partial') else '可提取（待核验）'
        out.append(dict(id=mid,name=known.get('alias') or known.get('name') or mid,mode='自动' if saved=='auto' else '手动',value=saved,source=source['name'] if source else '',source_id=source['id'] if source else None,matched=source['matched'] if source else 0,eligible=known.get('eligible_keys',0),coverage=source.get('coverage') if source else None,state=state))
    return out

def fill_unconfigured(report,prefs,ids=None):
    allowed=None if ids is None else set(ids)
    return {m['id']:'auto' for m in targets(report) if m['id'] not in prefs and candidates(m) and (allowed is None or m['id'] in allowed)}

def set_choices(prefs,playset,updates,fall=None):
    sel=prefs.selections(playset); fb=prefs.fallbacks(playset); before=dict(sel); beforefb=dict(fb)
    for mid,value in updates.items():
        if value is None or value=='none':sel.pop(mid,None);fb.pop(mid,None)
        else:sel[mid]=value;fb[mid]=bool((fall or {}).get(mid,fb.get(mid,True)))
    try:prefs.save()
    except Exception:
        sel.clear();sel.update(before);fb.clear();fb.update(beforefb);raise
    return dict(sel)

def preview_summary(result):
    return dict(keys=result['generated_keys'],targets=len(result['targets']),included=sum(t['generated']+t.get('extra_generated',0)>0 for t in result['targets']),closed=sum(t['preference']=='none' for t in result['targets']),skipped=len(result['skipped']),missing=len(result['missing_or_partial']),review=len(result['disable_review']),keep=len(result['keep']),protected=len(result['selected_protected_sources']))


def auto_add(report,mod):
    """Direct automatic add; no source picker or mixed-resource confirmation."""
    if mod not in targets(report):raise ValueError('请选择当前播放集内含待匹配文本的原MOD。')
    if not candidates(mod):raise ValueError('没有可用本地汉化来源；请自行订阅汉化并重新扫描。')
    return {mod['id']:'auto'}
