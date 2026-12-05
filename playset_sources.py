"""Read-only adapters for external WH3 playsets. Canonical PACK IDs are shared with engine."""
import os, re, hashlib, json
from pathlib import Path, PurePosixPath
from urllib.parse import unquote
from functools import cmp_to_key
import engine


def default_whmm():
    p=Path(os.environ.get('APPDATA') or Path.home()/'AppData/Roaming')/'wh3mm'/'config.json'
    return str(p)


def default_official():
    return str(Path(os.environ.get('APPDATA') or Path.home()/'AppData/Roaming')/'The Creative Assembly'/'Warhammer3'/'modprofiles')


def pid(source,path,name):
    return source+':'+hashlib.sha256((str(path.resolve()).casefold()+'\0'+name).encode()).hexdigest()[:24]


def read_json(path):
    if not path.is_file():raise ValueError('找不到配置文件：'+str(path))
    if path.stat().st_size>64*1024*1024:raise ValueError('配置文件超过 64 MiB')
    obj=json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(obj,dict):raise ValueError('配置文件不是 JSON 对象')
    return obj


def metadata(config):
    # Optional Wyccc metadata cache, never requires its database for external sources.
    f=config.get('folder')
    if f:
        try:return read_json(Path(f)/'workshop_cache.json')
        except (OSError,ValueError):pass
    return {}


def blank(config,game,workshop):
    md=metadata(config)
    return dict(sets=[],orders={},current='',aliases={},items=md.get('items',{}),authors=md.get('authors',{}),game=game,workshop=workshop,warnings=[])


def add_set(s,key,name,ids):
    s['sets'].append(dict(id=key,name=name));s['orders'][key]=list(dict.fromkeys(ids))
    if not s['current']:s['current']=key


def official_refs(path):
    if path.stat().st_size>5*1024*1024:raise ValueError('官方播放集文件过大')
    rows=[];header=False
    for raw in path.read_text(encoding='utf-8-sig').splitlines():
        line=raw.strip()
        if line=='# TW Mod Profile':header=True
        if not line or line.startswith('#'):continue
        m=re.fullmatch(r'mod_lookup_key://[0-9a-f]{32}@(steam_workshop:(\d+)/(\d+)@\d+/(.+\.pack)|game_dir:(.+\.pack))',line,re.I)
        if not m:raise ValueError('无法识别官方播放集条目：'+line[:100])
        if m[2] and m[2]!='1142710':raise ValueError('不是战锤 III 的播放集')
        rawpath=unquote(m[4] or m[5]).replace('\\','/');rel=PurePosixPath(rawpath)
        if rel.is_absolute() or '..' in rel.parts or ':' in rawpath or not rel.name:raise ValueError('无效 PACK 相对路径')
        rows.append((m[3] or '',rel))
    if not header:raise ValueError('缺少官方 TW Mod Profile 文件头')
    return rows


def official(config):
    p=Path(config.get('official_path') or default_official());game=config.get('game','');workshop=config.get('workshop','')
    if not game or not workshop:raise ValueError('请先设置游戏目录及创意工坊目录')
    s=blank(config,game,workshop);files=sorted(p.glob('*.twmods')) if p.is_dir() else [p] if p.is_file() and p.suffix.lower()=='.twmods' else []
    if not files:raise ValueError('未找到官方 .twmods 播放集，请先在官方管理器保存播放集')
    for f in files:
        try:
            ids=[]
            for wid,rel in official_refs(f):
                if wid:ids.append(f'steam:{wid}:{rel.name.casefold()}')
                elif rel.parts[0].casefold()=='data' and len(rel.parts)==2:ids.append(engine.asset_id(Path(game)/'data'/rel.name,'data'))
                else:raise ValueError('暂不支持游戏 data 目录以外的本地 PACK：'+str(rel))
            add_set(s,pid('official',f,'profile'),f.stem,ids)
        except (ValueError,OSError) as e:s['warnings'].append(f'{f.name}：{e}')
    if not s['sets']:raise ValueError('没有可读取的官方播放集：'+'；'.join(s['warnings']))
    return s


def old_order(mods):
    # Legacy WHMM sorts case-insensitively by filename, then inserts explicit loadOrder pins.
    def cmp(a,b):
        x=a['name'].lower();y=b['name'].lower()
        if x==y:return 0
        if x.startswith(y):return -1
        if y.startswith(x):return 1
        return -1 if x<y else 1
    rows=sorted(mods,key=cmp_to_key(cmp));pins=sorted((m for m in rows if type(m.get('loadOrder')) is int and m['loadOrder']>=0),key=lambda m:m['loadOrder']);rows=[m for m in rows if m not in pins]
    for m in pins:rows.insert(m['loadOrder'],m)
    return rows


def whmm(config):
    p=Path(config.get('whmm_path') or default_whmm());p=p/'config.json' if p.is_dir() else p
    d=read_json(p);g=(d.get('games') or {}).get('wh3')
    if isinstance(g,dict):current=g.get('currentPreset');presets=g.get('presets',[]);user=g.get('modUserData',{});modern=True
    else:current=(d.get('gameToCurrentPreset') or {}).get('wh3');presets=(d.get('gameToPresets') or {}).get('wh3',[]);user={};modern=False
    if current is None and not presets and not modern and 'currentPreset' in d and d.get('currentGame','wh3')=='wh3':current=d['currentPreset'];presets=d.get('presets',[])
    if not current and not presets:raise ValueError('没有找到 WHMM 战锤 III 播放集')
    paths=(d.get('gameFolderPaths') or {}).get('wh3') or d.get('appFolderPaths') or {};game=config.get('game') or paths.get('gamePath') or '';workshop=config.get('workshop') or paths.get('contentFolder') or ''
    if not game or not workshop:raise ValueError('请先设置游戏目录及创意工坊目录')
    s=blank(config,game,workshop);byname={}
    def register(f,source,wid=''):
        if f.is_file() and f.suffix.lower()=='.pack':byname.setdefault(f.name.casefold(),[]).append((engine.asset_id(f,source,wid),f,wid,source))
    if (Path(game)/'data').is_dir():
        for f in (Path(game)/'data').iterdir():register(f,'data')
    if Path(workshop).is_dir():
        for folder in Path(workshop).iterdir():
            if folder.is_dir() and folder.name.isdecimal():
                for f in folder.iterdir():register(f,'workshop',folder.name)
    def resolve(m):
        name=m['name'];matches=byname.get(name.casefold(),[]);path=m.get('path');wid=str(m.get('workshopId') or '')
        if path:
            # Match against enumerated roots only, never trust arbitrary config paths.
            normalized=str(path).replace('\\','/').casefold();exact=[x for x in matches if str(x[1]).replace('\\','/').casefold()==normalized]
            if len(exact)==1:return exact[0][0]
        if m.get('isInData') is True:
            local=[x for x in matches if x[3]=='data']
            if len(local)==1:return local[0][0]
        if wid.isdecimal():
            exact=[x for x in matches if x[2]==wid]
            if len(exact)==1:return exact[0][0]
            if not matches:return f'steam:{wid}:{name.casefold()}'
        if len(matches)==1:return matches[0][0]
        # Never guess when multiple installed packs use the same name.
        s['warnings'].append(('重名 PACK 无法确定：' if matches else '缺失 PACK：')+name)
        key='missing:whmm:'+hashlib.sha256(name.casefold().encode()).hexdigest()[:16];s['aliases'][key]=name;return key
    def collect(profile,name,key):
        if not isinstance(profile,dict) or not isinstance(profile.get('mods'),list):raise ValueError('无法识别 WHMM 播放集：'+name)
        rows=profile['mods'];
        if any(not isinstance(m,dict) or not isinstance(m.get('name'),str) or not m['name'].lower().endswith('.pack') for m in rows):raise ValueError('WHMM 播放集含未知 MOD 格式：'+name)
        if not modern and profile.get('version') is None:rows=old_order(rows)
        ids=[]
        for m in rows:
            # Saved compact presets omit isEnabled; legacy full records retain it.
            if m.get('isEnabled',True) is False:continue
            mid=resolve(m);ids.append(mid);u=user.get(m['name'],{}) if isinstance(user,dict) else {}
            title=m.get('humanName') or u.get('humanName');author=m.get('author') or u.get('author')
            if title:s['aliases'].setdefault(mid,title)
            if mid.startswith('steam:'):
                wid=mid.split(':',2)[1];item=s['items'].setdefault(wid,{})
                if title and not item.get('title'):item['title']=title
                if author and not item.get('author'):item['author']=author
        add_set(s,pid('whmm',p,key),name,ids)
    if current:collect(current,'WHMM · 当前启用列表','current')
    names=set()
    for profile in presets:
        name=profile.get('name','') if isinstance(profile,dict) else ''
        if not name or name in names:continue
        names.add(name);collect(profile,name,'preset:'+name)
    if d.get('alwaysEnabledMods') or d.get('alwaysEnabledModNames') or (modern and g.get('loadOrderRules')):s['warnings'].append('WHMM 存在始终启用设置或加载顺序规则：本版按已保存的播放集记录读取，不模拟额外规则。')
    return s


def load(config):
    source=config.get('playset_source','wyccc')
    if source=='wyccc':return engine.load_state(config['folder'])
    if source=='whmm':return whmm(config)
    if source=='official':return official(config)
    raise ValueError('未知播放集来源')
