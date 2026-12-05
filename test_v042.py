import tempfile, unittest, os
from pathlib import Path
from unittest.mock import patch
import collection, generator, engine, deployment
from cache import ScanCache
import test_generator

class SimplifiedFlowTests(unittest.TestCase):
    def setUp(self):
        self.t=test_generator.ExportTests();self.t.setUp();self.addCleanup(self.t.tearDown)
        self.addCleanup(patch.stopall)
        patch.dict(os.environ,{'LOCALAPPDATA':str(self.t.root/'local')}).start()
        self.a=self.t.add('A',[('a','English',0)])
        self.b=self.t.add('B',[('b','English',0)])
        self.c=self.t.add('C',[('c','English',0)])
        self.p=self.t.add('P',[('a','甲',0),('b','乙',0)],translation=True,active=False,extra=[('script\\x.lua',b'-- ui text')])
        self.q=self.t.add('Q',[('b','另译',0)],translation=True,active=False)
        self.r=self.t.report()
    def test_direct_auto_add_mixed(self):
        self.assertEqual(collection.auto_add(self.r,self.a),{'A':'auto'})
        self.assertEqual(collection.auto_add(self.r,self.b),{'B':'auto'})
        with self.assertRaises(ValueError):collection.auto_add(self.r,self.c)
        with self.assertRaises(ValueError):collection.auto_add(self.r,self.p)
    def test_skip_ignores_approvals_and_reports_remaining(self):
        approval={'source':'P','path':'script\\x.lua','stamp':self.p['file_stamp']}
        dest,out=generator.export_bundle(self.r,{'A':'P'},self.t.root,approvals=[approval],review_nonloc=False)
        self.assertEqual(out['nonloc_mode'],'skip');self.assertEqual(out['resource_migration'],[])
        self.assertEqual(out['selected_protected_sources'][0]['remaining_nonloc_files'],['script\\x.lua'])
        self.assertTrue(all(e.name.endswith('.loc') for e in generator.read_pack_index(dest/generator.PACK_NAME)))
        dest,out=generator.export_bundle(self.r,{'A':'P'},self.t.root,approvals=[approval],review_nonloc=True)
        self.assertEqual(out['nonloc_mode'],'manual_review');self.assertEqual(len(out['resource_migration']),1)
        self.assertIn('script\\x.lua',[e.name for e in generator.read_pack_index(dest/generator.PACK_NAME)])
    def test_cache_reuse_preserves_global_result(self):
        cache=ScanCache()
        try:
            for m in self.r['mods']:cache.read(m['path'],engine.scan_pack)
        finally:cache.close()
        fresh=generator.plan(self.r,{'A':'P'})
        with patch.object(engine,'scan_pack',wraps=engine.scan_pack) as read:
            out=generator.plan(self.r,{'A':'P'},use_scan_cache=True)
            self.assertEqual({Path(c.args[0]).name for c in read.call_args_list},{'A.pack','P.pack'})
        self.assertEqual(out['rows'],fresh['rows']);self.assertEqual(out['disable_review'],fresh['disable_review']);self.assertEqual(out['verification_cache']['hits'],3)
    def test_changed_unselected_pack_still_rejected(self):
        Path(self.b['path']).write_bytes(b'changed')
        with self.assertRaises(ValueError):generator.plan(self.r,{'A':'P'},use_scan_cache=True)
    def test_cached_shared_key_retained_and_reported(self):
        # Unselected active original also owns a; it must remain an ownership blocker.
        self.t.add('D',[('a','Other English',0)]);r=self.t.report()
        cache=ScanCache()
        try:
            for m in r['mods']:cache.read(m['path'],engine.scan_pack)
        finally:cache.close()
        out=generator.plan(r,{'A':'P'},use_scan_cache=True)
        self.assertEqual(len(out['rows']),1);self.assertEqual(out['shared_conflicts'][0]['affected_unselected'],['D'])
    def test_normal_deploy_skip_mode(self):
        game=self.t.root/'game';game.mkdir();(game/'Warhammer3.exe').touch();(game/'data').mkdir();r=dict(self.r,game=str(game))
        _,out=deployment.export_install(r,{'A':'P'},app_root=self.t.root/'app',review_nonloc=False,use_scan_cache=True)
        self.assertEqual(out['installation']['status'],'installed');self.assertEqual(out['nonloc_mode'],'skip');self.assertTrue(deployment.destination(game).exists())
if __name__=='__main__':unittest.main()
