import hashlib, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import json
import time
import updater

def release(v='0.6.4', beta=True):
    tag='v'+v;name='WH3LM_V'+v+'_Windows_x64.exe';base=updater.REPO+'/releases/download/'+tag+'/'
    return dict(tag_name=tag,published_at='2026-12-06',draft=False,prerelease=beta,assets=[dict(name=n,state='uploaded',size=123,browser_download_url=base+n) for n in [name,'SHA256SUMS.txt']])

def fake_exe(payload=b'body'):
    """Minimal but structurally valid PE: MZ, e_lfanew at 0x3c, PE\\0\\0."""
    off=0x80
    head=bytearray(b'MZ'+b'\0'*62)
    head[0x3c:0x40]=off.to_bytes(4,'little')
    return bytes(head)+b'\0'*(off-len(head))+b'PE\0\0'+payload

def manifest(entries,app='WH3LM',schema=1):
    return dict(schema_version=schema,app=app,channels=entries)

def manifest_entry(v,sha=None,size=123,gitee=''):
    tag='v'+v;name='WH3LM_V'+v+'_Windows_x64.exe';base=updater.REPO+'/releases/download/'+tag+'/'
    mirrors={'github':base+name}
    if gitee:mirrors['gitee']=gitee
    return dict(version=v,published_at='2026-12-06',changelog='notes '+v,download=dict(url=base+name,mirrors=mirrors,filename=name,sha256=sha or ('a'*64),size=size))

class UpdateTests(unittest.TestCase):
    def test_version_numeric(self):self.assertGreater(updater.version('v0.6.10'),updater.version('v0.6.9'))
    def test_prerelease(self):self.assertGreater(updater.version('1.0.0'),updater.version('1.0.0-rc.2'))
    def test_channel(self):
        self.assertEqual(updater.select_release([release('0.6.9'),release('0.6.4',False)],'0.6.3',False)['tag'],'v0.6.4')
    def test_ignored_and_draft(self):
        r=release();self.assertIsNone(updater.select_release([r],'0.6.3',True,'v0.6.4'));r['draft']=True;self.assertIsNone(updater.select_release([r],'0.6.3',True))
    def test_asset_url(self):
        r=release();r['assets'][0]['browser_download_url']='https://example.com/test.exe';self.assertIsNone(updater.select_release([r],'0.6.3',True))
    def test_no_downgrade(self):self.assertIsNone(updater.select_release([release('0.6.2')],'0.6.3',True))
    def test_hash(self):
        h='a'*64;self.assertEqual(updater.checksum(h+'  x.exe','x.exe'),h)
        with self.assertRaises(ValueError):updater.checksum(h+' x.exe\n'+h+' x.exe','x.exe')
    def test_https(self):
        self.assertFalse(updater.allowed('http://github.com/x'));self.assertFalse(updater.allowed('https://github.com.evil.net/x'));self.assertTrue(updater.allowed('https://release-assets.githubusercontent.com/x'))
    def test_rollback(self):
        class Child:
            def poll(self):return 1
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);target=p/'app.exe';new=p/'new.exe';backup=p/'old.bak';target.write_bytes(b'old');new.write_bytes(fake_exe())
            calls=[]
            def launch(*a,**kw):calls.append(target.read_bytes());return Child()
            with patch.object(updater,'stage_root',return_value=p):
                with self.assertRaises(RuntimeError):updater.replace_and_launch(target,new,backup,hashlib.sha256(new.read_bytes()).hexdigest(),'a'*32,launch)
            self.assertEqual(target.read_bytes(),b'old');self.assertEqual(calls,[new.read_bytes(),b'old'])
    def test_reject_hash_before_replace(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);a=p/'app.exe';b=p/'new.exe';a.write_bytes(b'old');b.write_bytes(b'new')
            with self.assertRaises(ValueError):updater.replace_and_launch(a,b,p/'backup','0'*64,'a'*32)
            self.assertEqual(a.read_bytes(),b'old')
    def test_download_retries_transient_error(self):
        import io, ssl
        calls={'n':0}
        class Resp(io.BytesIO):
            def __enter__(self):return self
            def __exit__(self,*a):self.close()
        def fake_fetch(url):
            calls['n']+=1
            if calls['n']==1:raise ssl.SSLError('unexpected EOF')
            return Resp(b'x'*10)
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'new.exe';h=hashlib.sha256(b'x'*10).hexdigest()
            with patch.object(updater,'fetch',fake_fetch),patch.object(updater.time,'sleep',lambda *_:None):
                self.assertEqual(updater.download_file('https://github.com/x',p,10,h),10)
            self.assertEqual(p.read_bytes(),b'x'*10);self.assertEqual(calls['n'],2)
    def test_download_rejects_bad_hash_without_retry(self):
        import io
        calls={'n':0}
        class Resp(io.BytesIO):
            def __enter__(self):return self
            def __exit__(self,*a):self.close()
        def fake_fetch(url):
            calls['n']+=1;return Resp(b'y'*10)
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'new.exe'
            with patch.object(updater,'fetch',fake_fetch),patch.object(updater.time,'sleep',lambda *_:None):
                with self.assertRaises(ValueError):updater.download_file('https://github.com/x',p,10,'0'*64)
            self.assertEqual(calls['n'],1)
    def test_download_retries_truncated_stream(self):
        import io
        calls={'n':0}
        class Resp(io.BytesIO):
            def __enter__(self):return self
            def __exit__(self,*a):self.close()
        def fake_fetch(url):
            calls['n']+=1
            return Resp(b'x'*5 if calls['n']==1 else b'x'*10)
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'new.exe';h=hashlib.sha256(b'x'*10).hexdigest()
            with patch.object(updater,'fetch',fake_fetch),patch.object(updater.time,'sleep',lambda *_:None):
                self.assertEqual(updater.download_file('https://github.com/x',p,10,h),10)
            self.assertEqual(p.read_bytes(),b'x'*10);self.assertEqual(calls['n'],2)
    def test_load_json_accepts_bom_and_plain(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'a.json';obj={'tag':'v0.6.3','sha':'a'*64,'size':3}
            p.write_bytes(b'\xef\xbb\xbf'+json.dumps(obj).encode('utf-8'))
            self.assertEqual(updater.load_json(p),obj)
            p.write_text(json.dumps(obj),encoding='utf-8')
            self.assertEqual(updater.load_json(p),obj)
    def test_save_json_has_no_bom(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'updates'/'settings.json'
            updater.save_json(p,{'auto':False,'beta':True})
            self.assertFalse(p.read_bytes().startswith(b'\xef\xbb\xbf'))
            self.assertEqual(updater.load_json(p),{'auto':False,'beta':True})
    def test_settings_and_manifest_with_bom(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            (p/'settings.json').write_bytes(b'\xef\xbb\xbf'+json.dumps({'auto':False,'beta':False,'ignored':'v0.6.9','last':5}).encode('utf-8'))
            with patch.object(updater,'stage_root',return_value=p):
                svc=updater.UpdateService('0.6.3')
            self.assertFalse(svc.settings['auto']);self.assertFalse(svc.settings['beta'])
            self.assertEqual(svc.settings['ignored'],'v0.6.9');self.assertEqual(svc.settings['last'],5)
            (p/'manifest.json').write_bytes(b'\xef\xbb\xbf'+json.dumps({'tag':'v0.6.3','sha':'b'*64,'size':7}).encode('utf-8'))
            self.assertEqual(updater.load_json(p/'manifest.json')['tag'],'v0.6.3')
    def wait_state(self,svc,states,limit=5.0):
        end=time.time()+limit
        while time.time()<end:
            s=svc.snapshot()
            if s['state'] in states:return s['state']
            time.sleep(0.02)
        return svc.snapshot()['state']

    def test_exe_header_check(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            (p/'good.exe').write_bytes(fake_exe())
            (p/'text.exe').write_text('not an exe',encoding='utf-8')
            (p/'mz.exe').write_bytes(b'MZ'+b'\0'*200)
            self.assertTrue(updater.exe_ok(p/'good.exe'))
            self.assertFalse(updater.exe_ok(p/'text.exe'))
            self.assertFalse(updater.exe_ok(p/'mz.exe'))

    def test_manifest_channels(self):
        payload=manifest({'stable':manifest_entry('0.6.2'),'beta':manifest_entry('0.6.4')})
        self.assertEqual(updater.parse_manifest(payload,('beta','stable'))['tag'],'v0.6.4')
        self.assertEqual(updater.parse_manifest(payload,('stable',))['tag'],'v0.6.2')
        newer=manifest({'stable':manifest_entry('1.0.0'),'beta':manifest_entry('0.6.4')})
        self.assertEqual(updater.parse_manifest(newer,('beta','stable'))['tag'],'v1.0.0')

    def test_manifest_validation(self):
        good=manifest_entry('0.6.4')
        self.assertEqual(updater.parse_manifest(manifest({'beta':good}),('beta',))['sha'],'a'*64)
        with self.assertRaises(ValueError):updater.parse_manifest(manifest({'beta':good},app='Other'),('beta',))
        with self.assertRaises(ValueError):updater.parse_manifest(manifest({'beta':good},schema=2),('beta',))
        bad_sha=manifest_entry('0.6.4',sha='zz')
        with self.assertRaises(ValueError):updater.parse_manifest(manifest({'beta':bad_sha}),('beta',))
        zero=manifest_entry('0.6.4');zero['download']['size']=0
        with self.assertRaises(ValueError):updater.parse_manifest(manifest({'beta':zero}),('beta',))
        renamed=manifest_entry('0.6.4');renamed['download']['filename']='other.exe'
        with self.assertRaises(ValueError):updater.parse_manifest(manifest({'beta':renamed}),('beta',))
        with self.assertRaises(ValueError):updater.parse_manifest({'schema_version':1,'app':'WH3LM'},('beta',))

    def test_manifest_gitee_is_reserved_not_used(self):
        entry=manifest_entry('0.6.4',gitee='https://gitee.com/someone/WH3LM/releases/download/v0.6.4/WH3LM.exe')
        m=updater.parse_manifest(manifest({'beta':entry}),('beta',))
        self.assertEqual(m['urls'],[updater.REPO+'/releases/download/v0.6.4/WH3LM_V0.6.4_Windows_x64.exe'])
        self.assertFalse(updater.allowed('https://gitee.com/someone/WH3LM/releases/download/v0.6.4/WH3LM.exe'))
        self.assertIn('gitee',updater.MIRRORS)

    def test_download_rejects_manifest_release_mismatch(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            with patch.object(updater,'stage_root',return_value=p):
                svc=updater.UpdateService('0.6.3')
                svc.state='available'
                svc.info=dict(tag='v0.6.4',name='WH3LM_V0.6.4_Windows_x64.exe',size=4,url='https://github.com/x',urls=['https://github.com/x'],sums='https://github.com/s',sha='b'*64,digest=None,page='',notes='',published='',channel='beta',source='manifest')
                sums=(('a'*64)+'  WH3LM_V0.6.4_Windows_x64.exe\n').encode()
                with patch.object(updater,'read_small',return_value=sums):
                    with patch.object(updater,'download_file') as download:
                        svc.download()
                        self.assertEqual(self.wait_state(svc,('error','ready')),'error')
                        self.assertIn('不一致',svc.error)
                        download.assert_not_called()

    def test_download_falls_back_to_next_url(self):
        blob=fake_exe();h=hashlib.sha256(blob).hexdigest();calls=[]
        def fake_download(url,dest,size,expected,report=None,attempts=3):
            calls.append(url)
            if len(calls)==1:raise ConnectionError('boom')
            Path(dest).write_bytes(blob);return len(blob)
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            with patch.object(updater,'stage_root',return_value=p):
                svc=updater.UpdateService('0.6.3')
                svc.state='available'
                urls=['https://github.com/a.exe','https://github.com/b.exe']
                svc.info=dict(tag='v0.6.4',name='WH3LM_V0.6.4_Windows_x64.exe',size=len(blob),url=urls[0],urls=urls,sums='https://github.com/s',sha=h,digest=None,page='',notes='',published='',channel='beta',source='manifest')
                sums=((h+'  WH3LM_V0.6.4_Windows_x64.exe\n')).encode()
                with patch.object(updater,'read_small',return_value=sums),patch.object(updater,'download_file',fake_download):
                    svc.download()
                    self.assertEqual(self.wait_state(svc,('error','ready')),'ready')
                    self.assertEqual(calls,urls)
                    self.assertTrue((updater.stage_root()/svc.token/'new.exe').is_file())

    def test_chinese_path_rollback(self):
        class Child:
            def poll(self):return 1
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'中文 目录';p.mkdir()
            target=p/'汉化MOD管理器.exe';new=p/'new.exe';backup=p/(target.name+'.'+'a'*32+'.bak')
            target.write_bytes(b'old');new.write_bytes(fake_exe())
            def launch(*a,**kw):return Child()
            with patch.object(updater,'stage_root',return_value=p):
                with self.assertRaises(RuntimeError):
                    updater.replace_and_launch(target,new,backup,hashlib.sha256(new.read_bytes()).hexdigest(),'a'*32,launch)
            self.assertEqual(target.read_bytes(),b'old')
            self.assertFalse(backup.exists())
