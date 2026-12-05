import tempfile, unittest, json, hashlib
from pathlib import Path
import deployment, generator, engine, resources
from test_engine import make_pack, mod

class NewTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.game=self.root/'game';self.game.mkdir();(self.game/'Warhammer3.exe').touch();(self.game/'data').mkdir();self.mods=[];self.app=self.root/'app'
    def tearDown(self):self.tmp.cleanup()
    def add(self,name,rows,translation=False,extra=()):
        p=self.root/(name+'.pack');make_pack(p,[('text\\db\\'+name+'.loc',generator.encode_loc(rows)),*extra]);m=mod(p,name,'',translation);self.mods.append(m);return m
    def report(self):return dict(game=str(self.game),workshop='',playset='test',mods=engine.match(self.mods))
    def install(self,r,prefs=None,**kw):return deployment.export_install(r,prefs if prefs is not None else {'A':'auto'},app_root=self.app,**kw)
    def test_install_and_backup(self):
        a=self.add('A',[('a','English',0)]);c=self.add('C',[('a','甲',0)],True);before=Path(c['path']).read_bytes();r=self.report();dest,res=self.install(r);target=deployment.destination(self.game);self.assertTrue(target.is_file());self.assertEqual(res['installation']['status'],'installed');old=target.read_bytes();self.assertEqual(Path(c['path']).read_bytes(),before);self.assertFalse((dest/generator.PACK_NAME).exists());self.assertEqual(json.loads((dest/'WH3LM_Manifest.json').read_text(encoding='utf-8'))['installation']['status'],'installed')
        make_pack(Path(c['path']),[('text\\db\\C.loc',generator.encode_loc([('a','乙',0)]))]);dest,res=self.install(self.report());self.assertEqual(Path(res['installation']['backup']).read_bytes(),old);self.assertNotEqual(target.read_bytes(),old)
    def test_all_off_removes_own_pack_with_backup(self):
        self.add('A',[('a','English',0)]);self.add('C',[('a','甲',0)],True);r=self.report();self.install(r);p=deployment.destination(self.game);old=p.read_bytes();_,res=self.install(r,{'A':'none'});self.assertFalse(p.exists());self.assertEqual(Path(res['installation']['backup']).read_bytes(),old)
    def test_unknown_no_rows_preserves_previous(self):
        self.add('A',[('a','English',0)]);self.add('C',[('a','甲',0)],True);r=self.report();self.install(r);p=deployment.destination(self.game);old=p.read_bytes();_,res=self.install(r,{'A':'missing_source'});self.assertEqual(res['installation']['status'],'old_retained_no_rows');self.assertEqual(p.read_bytes(),old)
    def test_foreign_same_name_not_overwritten(self):
        self.add('A',[('a','English',0)]);self.add('C',[('a','甲',0)],True);p=deployment.destination(self.game);p.write_bytes(b'foreign');
        with self.assertRaises(ValueError):self.install(self.report())
        self.assertEqual(p.read_bytes(),b'foreign')
    def test_debug_not_install(self):
        self.add('A',[('a','English',0)]);self.add('C',[('a','甲',0)],True);dest,r=generator.export_bundle(self.report(),{'A':'auto'},self.root);self.assertTrue((dest/generator.PACK_NAME).exists());self.assertFalse(deployment.destination(self.game).exists())
    def test_invalid_game(self):
        (self.game/'Warhammer3.exe').unlink();
        with self.assertRaises(ValueError):deployment.destination(self.game)
    def test_resource_exact_and_protected(self):
        self.add('A',[('a','English',0)]);c=self.add('C',[('a','甲',0)],True,[('script\\x.lua',b'-- text'),('ui\\x.xml',b'<x/>')]);r=self.report();dest,out=generator.export_bundle(r,{'A':'C'},self.root,approvals=[dict(source='C',path='script\\x.lua',stamp=c['file_stamp'])]);self.assertEqual(len(out['resource_migration']),1);self.assertEqual(out['selected_protected_sources'][0]['remaining_nonloc_files'],['ui\\x.xml']);self.assertEqual(out['keep'][0]['id'],'C');self.assertIn('script\\x.lua',[e.name for e in generator.read_pack_index(dest/generator.PACK_NAME)])
    def test_resource_approval_rejected_if_not_used(self):
        self.add('A',[('a','English',0)]);c=self.add('C',[('a','甲',0)],True,[('script\\x.lua',b'-- text')]);r=self.report();
        with self.assertRaises(ValueError):generator.export_bundle(r,{'A':'none'},self.root,approvals=[dict(source='C',path='script\\x.lua',stamp=c['file_stamp'])])
    def test_conflicting_resource_paths_rejected(self):
        self.add('A',[('a','English',0)]);self.add('B',[('b','English',0)]);c=self.add('C',[('a','甲',0)],True,[('script\\x.lua',b'a')]);d=self.add('D',[('b','乙',0)],True,[('script\\X.lua',b'b')]);r=self.report();
        with self.assertRaises(ValueError):generator.export_bundle(r,{'A':'C','B':'D'},self.root,approvals=[dict(source=x['id'],path=p,stamp=x['file_stamp']) for x,p in [(c,'script\\x.lua'),(d,'script\\X.lua')]])
if __name__=='__main__':unittest.main()
