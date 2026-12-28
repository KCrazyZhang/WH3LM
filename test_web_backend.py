import tempfile, unittest, time, json, sqlite3, os
from pathlib import Path
from unittest.mock import patch
from test_engine import make_pack,make_loc
from web_backend import API
import engine, generator, deployment
from cache import Preferences

class WebBackendTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);r=self.root
        self.env=patch.dict(os.environ,{'LOCALAPPDATA':str(r/'appdata')});self.env.start();self.addCleanup(self.env.stop)
        self.game=r/'game';self.game.mkdir();(self.game/'data').mkdir();(self.game/'Warhammer3.exe').touch();w=r/'workshop';w.mkdir();d=r/'wyccc';d.mkdir();self.d=d
        self.a='steam:1234567890:a.pack';self.b='steam:1234567891:b.pack';self.c='steam:1234567892:c.pack'
        for wid,name,rows in [('1234567890','a.pack',[('k','English')]),('1234567891','b.pack',[('k','中文')]),('1234567892','c.pack',[('k','另译')])]:
            p=w/wid;p.mkdir();make_pack(p/name,[('text\\db\\main.loc',make_loc(rows))]);
        (d/'settings.json').write_text(json.dumps({'game_installations':{'warhammer3':{'game_path':str(self.game),'workshop_path':str(w)}}}));(d/'workshop_cache.json').write_text(json.dumps({'items':{'1234567890':{'title':'原MOD','description':'[h1]Intro[/h1]'},'1234567891':{'title':'独立汉化'},'1234567892':{'title':'备用汉化'}}},ensure_ascii=False),encoding='utf-8')
        # Close the fixture database explicitly: `with sqlite3.connect(...)` only
        # commits, it does not release the Windows file handle, and the temp
        # directory cleanup below would then fail with WinError 32.
        c=sqlite3.connect(d/'state.db')
        try:
            c.executescript('CREATE TABLE app_state(key,value); CREATE TABLE playsets(id,name,game_id); CREATE TABLE playset_items(playset_id,mod_id,position); CREATE TABLE user_mod_data(mod_id,alias);');c.execute("INSERT INTO playsets VALUES ('p','Test','warhammer3')");c.execute("INSERT INTO app_state VALUES ('current_playset_id:warhammer3','p')");c.execute('INSERT INTO playset_items VALUES (?,?,?)',('p',self.a,0));c.commit()
        finally:
            c.close()
        self.api=API();self.api.config.update(folder=str(d),game=str(self.game),workshop=str(w),usecache=False)
    def ok(self,res):self.assertTrue(res['ok'],res);return res['value']
    def wait(self):
        for _ in range(500):
            p=self.ok(self.api.poll())
            if not p['busy']:
                self.assertFalse(p['error'],p);return p['result']
            time.sleep(.01)
        self.fail('timeout')
    def scan(self):self.ok(self.api.load());self.ok(self.api.scan('p'));return self.wait()
    def test_scan_choose_persist_generate(self):
        r=self.scan();self.assertEqual(r['mods'][0]['order'],1);self.assertIsNone(r['mods'][1]['order']);self.assertTrue(r['mods'][0]['can_add']);self.assertEqual(len(self.ok(self.api.detail(self.a))['sources']),2)
        self.ok(self.api.choose(self.a,self.c,False));self.ok(self.api.add([self.a]));self.assertEqual(Preferences().selections('p')[self.a],self.c);self.assertFalse(Preferences().fallbacks('p')[self.a]);self.ok(self.api.generate());out=self.wait();self.assertEqual(out['keys'],1);rows,_=engine.scan_pack(deployment.destination(self.game));self.assertEqual(rows['k'][0][0],'另译');self.ok(self.api.remove([self.a]));self.assertEqual(Preferences().selections('p'),{})
    def test_debug_preview_invalidates(self):
        self.scan();self.ok(self.api.add([self.a]));self.api.config['debug']=True;self.assertFalse(self.api.generate()['ok']);self.ok(self.api.preview());r=self.wait();self.assertEqual(r['summary']['keys'],1);self.ok(self.api.choose(self.a,self.c));self.assertFalse(self.api.generate()['ok'])
    def test_invalid_selection(self):
        self.scan();self.assertFalse(self.api.choose(self.a,'bogus')['ok']);self.assertFalse(self.api.choose(self.b,'auto')['ok']);self.assertFalse(self.api.file_action('missing','path')['ok']);self.assertFalse(self.api.open_url('javascript:alert(1)')['ok'])
    def test_playset_output_setting(self):
        r=self.scan();self.assertEqual(r['output_name'],generator.PACK_NAME)
        r=self.ok(self.api.save_settings({**self.api.config,'per_playset_output':True,'output_labels':{'wyccc:p':'Cathay'}}));name=r['output_name'];self.assertIn('__cathay_',name)
        self.ok(self.api.add([self.a]));self.ok(self.api.generate());r=self.wait();self.assertEqual(r['pack_name'],name);self.assertTrue(deployment.destination(self.game,name).is_file())
if __name__=='__main__':unittest.main()
