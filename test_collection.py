import tempfile, unittest
from pathlib import Path
import collection, generator, engine
from cache import Preferences
import test_generator

class CollectionTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.p=Preferences(Path(self.t.name)/'prefs.json')
    def tearDown(self):self.t.cleanup()
    def fixture(self):
        a=dict(id='A',name='A',active=True,eligible_keys=2,translation_candidate=False,sources=[dict(id='X',name='X',matched=2,coverage=100,partial=False),dict(id='Y',name='Y',matched=1,coverage=50,partial=False)])
        b=dict(a,id='B',name='B');c=dict(a,id='C',name='C');d=dict(a,id='D',name='D',sources=[]);e=dict(a,id='E',active=False);f=dict(a,id='F',translation_candidate=True)
        return {'mods':[a,b,c,d,e,f]}
    def test_batch_protects_manual_and_explicit_off(self):
        r=self.fixture();s={'A':'Y','B':'none'};self.assertEqual(collection.fill_unconfigured(r,s),{'C':'auto'});self.assertEqual(s,{'A':'Y','B':'none'})
    def test_independent_save_and_playset_isolation(self):
        collection.set_choices(self.p,'one',{'A':'X'});collection.set_choices(self.p,'one',{'B':'auto'});collection.set_choices(self.p,'two',{'A':'none'});p=Preferences(self.p.path);self.assertEqual(p.selections('one'),{'A':'X','B':'auto'});self.assertEqual(p.selections('two'),{})
    def test_save_failure_rollback(self):
        collection.set_choices(self.p,'one',{'A':'X'});self.p.error='broken';self.assertRaises(ValueError,collection.set_choices,self.p,'one',{'A':'none','B':'auto'});self.assertEqual(self.p.selections('one'),{'A':'X'})
    def test_configuration_modes_and_stale_source(self):
        rows={r['id']:r for r in collection.configuration(self.fixture(),{'A':'Y','B':'none','C':'missing'})};self.assertEqual(rows['A']['source'],'Y');self.assertNotIn('B',rows);self.assertEqual(rows['C']['state'],'待重选');self.assertNotIn('D',rows);self.assertNotIn('E',rows);self.assertNotIn('F',rows)
    def test_default_auto_and_no_eligible_source(self):
        r=self.fixture();r['mods'][0]['sources'][0]['export_eligible']=False;self.assertEqual(collection.configuration(r,{}),[]);row=collection.configuration(r,{'A':'auto'})[0];self.assertEqual(row['source'],'Y');self.assertEqual(row['mode'],'自动')
    def test_actual_plan_separate_choices(self):
        t=test_generator.ExportTests();t.setUp()
        try:
            t.add('A',[('a','English',0),('aa','English',0)]);t.add('B',[('b','English',0)]);t.add('C',[('c','English',0)]);t.add('D',[('d','English',0)])
            t.add('Pack1',[('a','甲',0),('aa','补充',0),('b','乙',0),('c','丙',0)],translation=True,active=False)
            t.add('Pack2',[('a','指定',0),('d','丁',0)],translation=True,active=False)
            r=t.report();prefs={'A':'Pack2','B':'auto','C':'none'};plan=generator.plan(r,prefs,fallback=True);self.assertEqual({x['key']:x['text'] for x in plan['rows']},{'a':'指定','aa':'补充','b':'乙'});self.assertEqual(collection.preview_summary(plan)['included'],2);self.assertEqual(collection.preview_summary(plan)['closed'],2);dest,out=generator.export_bundle(r,prefs,t.root,fallback=True);self.assertEqual(plan['rows'],out['rows']);self.assertEqual(out['generated_keys'],3)
        finally:t.tearDown()
