import json,tempfile,unittest
from pathlib import Path
import collection,generator,deployment,engine
from cache import Preferences
import test_generator

class ExplicitCollectionTests(unittest.TestCase):
    def setUp(self):
        self.t=test_generator.ExportTests();self.t.setUp();self.addCleanup(self.t.tearDown)
        self.t.add('A',[('a','English',0),('a2','Other',0)]);self.t.add('B',[('b','English',0),('b2','Other',0)]);self.t.add('C',[('c','English',0)])
        self.t.add('P',[('a','甲',0),('b','乙',0),('c','丙',0)],translation=True,active=False)
        self.t.add('Q',[('a2','补甲',0),('b2','补乙',0)],translation=True,active=False)
        self.r=self.t.report();self.p=Preferences(self.t.root/'prefs.json')
    def test_new_collection_empty_and_no_output(self):
        self.assertEqual(collection.configuration(self.r,{}),[])
        d,o=generator.export_bundle(self.r,{},self.t.root);self.assertEqual(o['generated_keys'],0);self.assertIsNone(o['pack'])
    def test_legacy_settings_not_automatically_added(self):
        self.p.path.write_text(json.dumps({'playsets':{'x':{'A':'auto','B':'P'}},'roles':{'P':'文本汉化'}}),encoding='utf-8');p=Preferences(self.p.path)
        self.assertEqual(p.selections('x'),{});collection.set_choices(p,'x',{'A':'P'});saved=json.loads(p.path.read_text(encoding='utf-8'));self.assertEqual(saved['playsets']['x'],{'A':'auto','B':'P'});self.assertEqual(saved['roles'],{'P':'文本汉化'})
    def test_per_mod_fallback_remove_readd(self):
        collection.set_choices(self.p,'x',{'A':'P'},{'A':False});collection.set_choices(self.p,'x',{'B':'auto'},{'B':True});p=Preferences(self.p.path)
        plan=generator.plan(self.r,p.selections('x'),fallback=p.fallbacks('x'));self.assertEqual({x['key'] for x in plan['rows']},{'a','b','b2'})
        collection.set_choices(p,'x',{'A':None});self.assertNotIn('A',p.fallbacks('x'));plan=generator.plan(self.r,p.selections('x'),fallback=p.fallbacks('x'));self.assertEqual({x['key'] for x in plan['rows']},{'b','b2'})
        collection.set_choices(p,'x',{'A':'P'});self.assertTrue(p.fallbacks('x')['A']);self.assertEqual(len(collection.configuration(self.r,p.selections('x'))),2)
    def test_batch_visible_and_existing_preserved(self):
        collection.set_choices(self.p,'x',{'A':'P'},{'A':False});s=self.p.selections('x');self.assertEqual(collection.fill_unconfigured(self.r,s,['A','C']),{'C':'auto'});collection.set_choices(self.p,'x',collection.fill_unconfigured(self.r,s,['A','C']));self.assertEqual(s,{'A':'P','C':'auto'});self.assertFalse(self.p.fallbacks('x')['A'])
    def test_remove_all_backup(self):
        game=self.t.root/'game';game.mkdir();(game/'Warhammer3.exe').touch();(game/'data').mkdir();r=dict(self.r,game=str(game));d,o=deployment.export_install(r,{'A':'P'},app_root=self.t.root/'app');target=deployment.destination(game);old=target.read_bytes();d,o=deployment.export_install(r,{},app_root=self.t.root/'app');self.assertEqual(o['installation']['status'],'removed_all_closed');self.assertFalse(target.exists());self.assertEqual(Path(o['installation']['backup']).read_bytes(),old)
    def test_inactive_saved_entry_visible_but_not_generated(self):
        self.r['mods'][0]['active']=False;rows=collection.configuration(self.r,{'A':'P'});self.assertEqual(rows[0]['state'],'原MOD未启用或不可用');self.assertEqual(generator.plan(self.r,{'A':'P'})['rows'],[])
if __name__=='__main__':unittest.main()
