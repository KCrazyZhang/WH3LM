import hashlib, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import json
import updater

def release(v='0.6.4', beta=True):
    tag='v'+v;name='WH3LM_V'+v+'_Windows_x64.exe';base=updater.REPO+'/releases/download/'+tag+'/'
    return dict(tag_name=tag,published_at='2026-12-06',draft=False,prerelease=beta,assets=[dict(name=n,state='uploaded',size=123,browser_download_url=base+n) for n in [name,'SHA256SUMS.txt']])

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
            p=Path(t);target=p/'app.exe';new=p/'new.exe';backup=p/'old.bak';target.write_bytes(b'old');new.write_bytes(b'new')
            calls=[]
            def launch(*a,**kw):calls.append(target.read_bytes());return Child()
            with patch.object(updater,'stage_root',return_value=p):
                with self.assertRaises(RuntimeError):updater.replace_and_launch(target,new,backup,hashlib.sha256(b'new').hexdigest(),'a'*32,launch)
            self.assertEqual(target.read_bytes(),b'old');self.assertEqual(calls,[b'new',b'old'])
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
