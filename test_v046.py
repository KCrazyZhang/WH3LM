import unittest
from pathlib import Path
import engine, generator, report_details, collection
import test_generator

class ReplacementPolicyTests(unittest.TestCase):
    def setUp(self):
        self.t=test_generator.ExportTests();self.t.setUp();self.addCleanup(self.t.tearDown)
    def add(self,*a,**kw):return self.t.add(*a,**kw)
    def report(self):return self.t.report()
    def hundred(self):
        original=[(f'k{i:03d}','English name',0) for i in range(100)]
        self.add('A',original,wid='1234567890')
        self.add('Standalone',[(k,'独立汉化',f) for k,_,f in original]+[(f'x{i}','额外词条',1) for i in range(5)],translation=True,deps=['1234567890'])
        return original
    def test_only_standalone_105(self):
        self.hundred();r=self.report();s=engine.suggested_source(r['mods'][0]);self.assertEqual(s['extra_count'],5)
        d,p=generator.export_bundle(r,{'A':'auto'},self.t.root,review_nonloc=False)
        self.assertEqual(p['generated_keys'],105);self.assertEqual(p['targets'][0]['extra_generated'],5);self.assertEqual(p['targets'][0]['coverage'],100)
        rows,info=engine.scan_pack(d/generator.PACK_NAME);self.assertEqual(len(rows),105);self.assertEqual(rows['x0'][0][1],1);self.assertEqual(info['errors'],[])
    def test_exact_auto_and_manual_override(self):
        original=self.hundred();self.add('Collection',[(k,'合集汉化',f) for k,_,f in original],translation=True,extra=[('script\\a.lua',b'code')]);r=self.report();self.assertEqual(collection.candidates(r['mods'][0])[0]['id'],'Collection')
        p=generator.plan(r,{'A':'auto'},fallback=True);self.assertEqual(p['generated_keys'],100);self.assertEqual({x['text'] for x in p['rows']},{'合集汉化'})
        p=generator.plan(r,{'A':'Standalone'},fallback=True);self.assertEqual(p['generated_keys'],105);self.assertEqual({x['source'] for x in p['rows']},{'Standalone'});self.assertEqual(sum('独立包额外词条' in x['kind'] for x in p['shared_conflicts']),5)
    def test_shared_manual_beats_auto_regardless_of_order(self):
        self.add('A',[('shared','English',0),('a','English',0)],wid='1234567890');self.add('B',[('shared','English',0),('b','English',0)],wid='1234567891')
        self.add('PA',[('shared','甲译',0),('a','甲',0)],translation=True);self.add('PB',[('shared','乙译',0),('b','乙',0)],translation=True)
        r=self.report();p=generator.plan(r,{'A':'auto','B':'PB'});self.assertEqual(p['generated_keys'],3);self.assertEqual(next(x for x in p['rows'] if x['key']=='shared')['text'],'乙译')
        self.assertEqual({t['coverage'] for t in p['targets']},{100});self.assertEqual(len([x for x in p['rows'] if x['key']=='shared']),1)
        p2=generator.plan(dict(r,mods=list(reversed(r['mods']))),{'A':'auto','B':'PB'});self.assertEqual(p['rows'],p2['rows']);self.assertEqual(p['shared_conflicts'],p2['shared_conflicts'])
    def test_only_shared_keys_auto_candidate(self):
        self.add('A',[('shared','English',0)]);self.add('B',[('shared','English',0)]);self.add('T',[('shared','译文',0)],translation=True)
        r=self.report();self.assertEqual(engine.suggested_source(r['mods'][0])['matched'],1);p=generator.plan(r,{'A':'auto'})
        self.assertEqual(p['generated_keys'],1);self.assertEqual(p['skipped'],[]);self.assertEqual(p['shared_conflicts'][0]['affected_unselected'],['B']);self.assertIn('B',report_details.diagnostic_rows(p,'shared')[0][5])
    def test_no_unrelated_collection_extras(self):
        self.add('A',[('k','English',0)],wid='1234567890');self.add('C',[('k','中文',0),('unknown','其他',0)],translation=True,deps=['1234567890','1234567891']);p=generator.plan(self.report(),{'A':'C'});self.assertEqual(p['generated_keys'],1)
    def test_equal_priority_manual_conflict_deterministic(self):
        self.add('A',[('shared','English',0)]);self.add('B',[('shared','English',0)]);self.add('P',[('shared','甲',0)],translation=True);self.add('Q',[('shared','乙',0)],translation=True)
        r=self.report();p=generator.plan(r,{'A':'P','B':'Q'});q=generator.plan(dict(r,mods=list(reversed(r['mods']))),{'B':'Q','A':'P'});self.assertEqual(p['rows'],q['rows']);self.assertEqual(p['generated_keys'],1);self.assertEqual(len(p['shared_conflicts'][0]['variants']),4)

if __name__=='__main__':unittest.main()
