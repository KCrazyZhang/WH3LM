from pathlib import Path
import tempfile, unittest, json, os, hashlib
import engine, generator
from test_engine import make_pack, make_loc, mod

class ExportTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.mods=[]
    def tearDown(self):self.temp.cleanup()
    def add(self,mid,rows,*,wid='',translation=False,extra=(),active=True,deps=(),filename=None):
        p=self.root/(filename or mid+'.pack');make_pack(p,[('text\\db\\'+mid+'.loc',generator.encode_loc(rows)),*extra]);m=mod(p,mid,wid,translation);m['active']=active;m['deps']=list(deps);self.mods.append(m);return m
    def report(self):return {'playset':'test','mods':engine.match(self.mods),'game':'','workshop':''}
    def test_roundtrip_unicode_flags(self):
        p=self.root/'output.pack';rows=[('key_1','中文😀[[col:red]]\n文本',1),('key_2','中文\\n{{tr:test}}',0)];generator.write_pack(p,rows);actual,info=engine.scan_pack(p);self.assertEqual(info['rows'],2);self.assertEqual({k:(r[0][0],r[0][1]) for k,r in actual.items()},{k:(t,f) for k,t,f in rows});self.assertEqual(generator.resource_guard(p),([],3,[]))
    def test_select_one_source_and_disable_other_target(self):
        self.add('A',[('a','English',0)]);self.add('B',[('b','English',0)]);self.add('C',[('a','甲',1),('b','乙',0),('unowned','未知',0)],translation=True);self.add('D',[('a','另译',0)],translation=True,active=False)
        report=self.report();dest,r=generator.export_bundle(report,{'A':'D','B':'none'},self.root)
        self.assertEqual(r['generated_keys'],1);self.assertEqual(r['closed_keys'],1);self.assertEqual(r['rows'][0]['text'],'另译');self.assertEqual(r['disable_review'][0]['unaccounted_keys'],1);self.assertEqual(r['disable_review'][0]['status'],'需人工审核');self.assertTrue((dest/generator.PACK_NAME).is_file());self.assertEqual(len(json.loads((dest/'WH3LM_Unaccounted_KEYS.json').read_text())),1)
    def test_internal_conflicts_and_native_shared_key(self):
        self.add('A',[('good','English',0),('conflict','English',0),('shared','English',0)]);self.add('Native',[('shared','原有中文',0)]);self.add('C',[('good','良好',0),('conflict','译甲',0),('conflict','译乙',0),('shared','共享',0)],translation=True)
        r=generator.plan(self.report(),{'A':'C'});self.assertEqual(r['generated_keys'],3);self.assertEqual(r['skipped'],[]);self.assertEqual({x['key'] for x in r['shared_conflicts']},{'shared','conflict'})
    def test_shared_key_tag_retained(self):
        self.add('A',[('shared','English',0),('unique','English',0)],wid='1234567890');self.add('B',[('shared','English',0)],wid='1234567891')
        c=self.add('C',[('shared','共享',0),('unique','唯一',0)],translation=True);make_pack(Path(c['path']),[('text\\1234567890.loc',make_loc([('shared','共享'),('unique','唯一')]))]);r=generator.plan(self.report(),{'A':'C'});self.assertEqual(r['generated_keys'],2);self.assertEqual(r['shared_conflicts'][0]['key'],'shared');self.assertEqual(r['shared_conflicts'][0]['affected_unselected'],['B'])
    def test_mixed_pack_exports_loc_but_is_protected(self):
        self.add('A',[('a','English',0)]);self.add('Mixed',[('a','中文',0)],translation=True,extra=[('script\\a.lua',b'code')]);r=generator.plan(self.report(),{'A':'Mixed'});self.assertEqual(r['generated_keys'],1);self.assertEqual(r['disable_review'],[]);self.assertEqual(r['keep'][0]['id'],'Mixed');self.assertEqual(r['selected_protected_sources'][0]['nonloc_files'],['script\\a.lua'])
    def test_unknown_nonloc_protected_even_if_classified_pure(self):
        self.add('A',[('a','English',0)]);self.add('C',[('a','中文',0)],translation=True,extra=[('custom_resource.bin',b'x')]);r=generator.plan(self.report(),{'A':'C'});self.assertEqual(r['generated_keys'],1);self.assertEqual(r['keep'][0]['id'],'C')
    def test_active_dependency_keeps_source(self):
        self.add('A',[('a','English',0)],deps=['1234567890']);self.add('C',[('a','中文',0)],translation=True,wid='1234567890');r=generator.plan(self.report(),{'A':'C'});self.assertEqual(r['generated_keys'],1);self.assertEqual(r['disable_review'],[]);self.assertIn('依赖',r['keep'][0]['reason'])
    def test_stale_input_aborts(self):
        a=self.add('A',[('a','English',0)]);self.add('C',[('a','中文',0)],translation=True);r=self.report();Path(a['path']).write_bytes(b'changed');
        with self.assertRaises(ValueError):generator.export_bundle(r,{},self.root)
        self.assertFalse(list(self.root.glob('WH3LM_export_*')))
    def test_no_rows_reports_only_and_source_unchanged(self):
        self.add('A',[('a','English',0)]);c=self.add('C',[('a','中文',0)],translation=True);p=Path(c['path']);before=hashlib.sha256(p.read_bytes()).digest();dest,r=generator.export_bundle(self.report(),{'A':'none'},self.root);self.assertIsNone(r['pack']);self.assertFalse((dest/generator.PACK_NAME).exists());self.assertEqual(before,hashlib.sha256(p.read_bytes()).digest());self.assertEqual(r['disable_review'][0]['unaccounted_keys'],0)
    def test_previous_generated_pack_not_source(self):
        self.add('A',[('a','English',0)]);self.add('Old',[('a','旧译',0)],translation=True,filename=generator.PACK_NAME);self.add('C',[('a','新译',0)],translation=True,active=False);r=self.report();self.assertEqual([x['id'] for x in r['mods'][0]['sources']],['C']);out=generator.plan(r,{'A':'auto'});self.assertEqual(out['rows'][0]['text'],'新译');self.assertEqual(out['replace_old_generated'][0]['id'],'Old')
    def test_output_protection(self):
        report={'playset':'test','mods':[],'game':str(self.root),'workshop':''}
        with self.assertRaises(ValueError):generator.export_bundle(report,{},self.root)
    def test_missing_input_warns_disable(self):
        self.add('A',[('a','English',0)]);self.add('C',[('a','中文',0)],translation=True);self.mods.append(mod(self.root/'missing.pack','Missing'));r=self.report();self.assertTrue(r['mods'][-1]['status']=='读取失败');p=generator.plan(r,{'A':'auto'});self.assertEqual(p['disable_review'][0]['status'],'需人工审核');self.assertEqual(len(p['missing_or_partial']),1)
    def test_primary_and_fallback_grouped(self):
        self.add('A',[('a','English',0),('b','English',0)],wid='1234567890');self.add('B',[('c','English',0)],wid='1234567891')
        self.add('Primary',[('a','主译',1)],translation=True,active=False,extra=[('script\\a.lua',b'code')]);self.add('Other',[('a','另译',0),('b','补充',0),('c','丙',0)],translation=True,active=False)
        dest,r=generator.export_bundle(self.report(),{'A':'Primary','B':'Other'},self.root,fallback=True)
        self.assertEqual({x['key']:x['text'] for x in r['rows']},{'a':'主译','b':'补充','c':'丙'})
        self.assertEqual(r['targets'][0]['fallback_generated'],1);self.assertEqual(r['targets'][0]['primary_migration'],100)
        self.assertFalse(r['selected_protected_sources'][0]['active'])
        entries=generator.read_pack_index(dest/generator.PACK_NAME);self.assertEqual(len(entries),2);self.assertTrue(all(e.name.split('\\')[-1].startswith(generator.LOC_PREFIX) for e in entries))
    def test_auto_prefers_coverage_mixed(self):
        self.add('A',[('a','English',0),('b','English',0)]);self.add('Mixed',[('a','甲',0),('b','乙',0)],translation=True,extra=[('ui\\a.xml',b'x')]);self.add('Pure',[('a','另译',0)],translation=True)
        report=self.report();self.assertEqual(engine.suggested_source(report['mods'][0])['id'],'Mixed');r=generator.plan(report,{'A':'auto'});self.assertEqual(r['generated_keys'],2);self.assertEqual(r['targets'][0]['source'],'Mixed')
    def test_tagged_extra_opt_in_and_other_owner(self):
        self.add('A',[('a','English',0)],wid='1234567890');self.add('B',[('b','English',0)],wid='1234567891',active=False)
        c=self.add('C',[('a','甲',0)],translation=True);make_pack(Path(c['path']),[('text\\1234567890.loc',make_loc([('a','甲'),('extra','补充'),('b','乙')]))]);report=self.report()
        self.assertEqual(generator.plan(report,{'A':'C'})['generated_keys'],1)
        r=generator.plan(report,{'A':'C'},tagged_extra=True);self.assertEqual({x['key'] for x in r['rows']},{'a','extra'});self.assertEqual(r['targets'][0]['extra_generated'],1)
    def test_inactive_source_owner_does_not_block_active(self):
        self.add('A',[('a','English',0)]);self.add('B',[('a','English',0)],active=False);self.add('C',[('a','中文',0)],translation=True)
        self.assertEqual(generator.plan(self.report(),{'A':'auto'})['generated_keys'],1)
    def test_fallback_does_not_override_explicit_conflict_or_closed(self):
        self.add('A',[('a','English',0),('b','English',0)]);self.add('B',[('c','English',0)]);self.add('C',[('a','甲',0),('a','乙',0),('b','主',0)],translation=True);self.add('D',[('a','补',0),('b','另',0),('c','丙',0)],translation=True)
        r=generator.plan(self.report(),{'A':'C','B':'none'},fallback=True);self.assertEqual({x['key']:x['text'] for x in r['rows']},{'a':'甲','b':'主'});self.assertEqual(r['closed_keys'],1)
    def test_priority_old_generated_names(self):
        for name in ['!WH3LM_Custom_CN.pack','!!!!!!!!!!!!!!!!!!!!WH3LM_Custom_CN_Priority_Test.pack',generator.PACK_NAME]:self.assertEqual(engine.classify({'filename':name},{}),'WH3LM生成包（勿作来源）')
if __name__=='__main__':unittest.main()
