"""Install only WH3LM's generated pack; audit and backups outside the game."""
import hashlib, os, shutil, tempfile, json
from pathlib import Path
import generator
import output_names
from cache import data_dir

def digest(p):
    with Path(p).open('rb') as f:
        h=hashlib.sha256()
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
        return h.hexdigest()

def destination(game,pack_name=generator.PACK_NAME):
    if not game:raise ValueError('未设置游戏目录')
    root=Path(game).resolve();p=root/'data'
    if not (root/'Warhammer3.exe').is_file() or not p.is_dir() or p.resolve().parent!=root:raise ValueError('未识别有效 WH3 游戏目录（需 Warhammer3.exe 和 data）')
    return p/output_names.validate(pack_name)

def known_generated(p):
    # v0.3.1 structure or new generated LOC prefix; do not touch foreign same-name files.
    entries=generator.read_pack_index(p)
    layout=generator.read_pack_layout(p)
    return bool(layout and layout.magic==b'PFH5' and layout.type_and_flags==3 and entries and any(generator.loc_directory(e.name) and e.name.replace('/','\\').split('\\')[-1].casefold().startswith(generator.LOC_PREFIX) for e in entries))

def export_install(report,preferences,progress=lambda *_:None,forbidden=(),*,fallback=False,tagged_extra=False,approvals=(),app_root=None,manual_entries=None,complete_independent=False,use_scan_cache=False,review_nonloc=True,pack_name=generator.PACK_NAME):
    target=destination(report.get('game'),pack_name);base=Path(app_root or data_dir()).resolve();audit=base/'exports';audit.mkdir(parents=True,exist_ok=True)
    old_hash=None
    if target.exists():
        if target.is_symlink() or not target.is_file() or not known_generated(target):raise ValueError('目标同名文件不是可识别的 WH3LM 生成包，拒绝覆盖')
        old_hash=digest(target)
    dest,result=generator.export_bundle(report,preferences,audit,progress,forbidden,fallback=fallback,tagged_extra=tagged_extra,approvals=approvals,manual_entries=manual_entries,complete_independent=complete_independent,use_scan_cache=use_scan_cache,review_nonloc=review_nonloc,pack_name=pack_name)
    legacy=sorted(p.name for p in target.parent.iterdir() if p.is_file() and p.name.casefold().lstrip('!') in ('wh3lm_custom_cn.pack','wh3lm_custom_cn_priority_test.pack'))
    result['installation']={'status':'report_only','target':str(target),'backup':None}
    if legacy:
        result['installation']['legacy_packs_retained']=legacy
        result['installation']['warning']='旧生成包保留未修改；启用新包前请人工停用旧包，勿同时启用。'
    other_packs=sorted(p.name for p in target.parent.iterdir() if p.is_file() and p.name.casefold()!=target.name.casefold() and output_names.generated_name(p.name))
    if other_packs:
        result['installation']['other_generated_packs_retained']=other_packs
        result['installation']['warning']='保留其他播放集/旧汉化包。请在 MOD 管理器中只启用当前播放集对应的生成包。'
    def record():
        p=dest/'WH3LM_Manifest.json';tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');os.replace(tmp,p)
    if not result['pack']:
        # Only remove a previous output if the user explicitly closed every eligible target,
        # with no unresolved scan failures; otherwise preserve it and clearly report the state.
        targets=result['targets']
        if target.exists() and targets and all(t['preference']=='none' for t in targets) and not result['missing_or_partial']:
            if digest(target)!=old_hash:raise ValueError('旧生成包已变化，请重试')
            backup=dest/'previous.pack.bak';shutil.copy2(target,backup)
            if digest(backup)!=old_hash:raise ValueError('备份校验失败')
            target.unlink();result['installation'].update(status='removed_all_closed',backup=str(backup))
        elif target.exists():result['installation']['status']='old_retained_no_rows'
        record();return dest,result
    src=dest/pack_name
    fd,tmp=tempfile.mkstemp(prefix='.wh3lm-',suffix='.tmp',dir=target.parent);os.close(fd)
    try:
        shutil.copyfile(src,tmp)
        if digest(tmp)!=result['pack']['sha256']:raise ValueError('写入校验失败')
        if old_hash is not None:
            if not target.exists() or target.is_symlink() or digest(target)!=old_hash:raise ValueError('旧生成包在操作期间变化')
            backup=dest/'previous.pack.bak';shutil.copy2(target,backup)
            if digest(backup)!=old_hash:raise ValueError('备份校验失败')
            result['installation']['backup']=str(backup)
        elif target.exists():raise ValueError('目标在操作期间出现同名文件')
        # Persist recovery details before changing the game directory.
        result['installation']['status']='ready';record()
        os.replace(tmp,target)
        result['installation']['status']='installed';record()
        # Audit retains manifest, previous backup; avoid redundant copy of installed pack.
        try:src.unlink()
        except OSError:pass
        return dest,result
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
