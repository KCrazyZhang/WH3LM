import tempfile, unittest, json
from pathlib import Path
import report_details as d
import generator
import test_generator

class ReportDetailsTests(unittest.TestCase):
    def test_real_plan_diagnostics(self):
        t=test_generator.ExportTests();t.setUp();self.addCleanup(t.tearDown)
        t.add('A',[('good','English',0),('conflict','English',0)])
        t.add('C',[('good','良好',0),('conflict','译甲',0),('conflict','译乙',0)],translation=True)
        from test_engine import mod
        t.mods.append(mod(t.root/'missing.pack','Missing'))
        dest,r=generator.export_bundle(t.report(),{'A':'C'},t.root)
        skip=d.diagnostic_rows(r,'skipped');missing=d.diagnostic_rows(r,'missing')
        self.assertEqual(skip,[]);shared=d.diagnostic_rows(r,'shared');self.assertEqual(shared[0][0],'conflict');self.assertEqual(shared[0][2],'C 汉化');self.assertIn('C.loc',shared[0][6])
        self.assertEqual(missing[0][1],'其他扫描项目');self.assertTrue(missing[0][3].endswith('missing.pack'));self.assertNotEqual(missing[0][4],'未记录')
        self.assertEqual(d.diagnostic_rows(r,'skipped','B'),[])
        self.assertEqual(d.latest_manifest(t.root)[0],dest)
    def test_candidate_scope(self):
        r={'mods':[{'id':'A','name':'A','sources':[{'id':'S'}]}, {'id':'S','name':'S'},{'id':'B','name':'B'}]}
        c=d.catalog(r,{'A':'auto'});self.assertEqual(c['A']['scope'],'已选原MOD');self.assertEqual(c['S']['scope'],'相关候选来源');self.assertEqual(c['B']['scope'],'其他扫描项目')
    def test_legacy_report_no_invented_metadata(self):
        r={'skipped':[{'target':'A','source':'C','key':'a','reason':'x','files':[]}], 'missing_or_partial':[{'id':'M','name':'M','reason':'x'}], 'targets':[{'id':'A','name':'Original A'}]}
        self.assertEqual(d.diagnostic_rows(r,'skipped')[0],('Original A','a','x','C','未记录','未记录'))
        self.assertEqual(d.diagnostic_rows(r,'missing')[0][1],'旧报告未记录')
    def test_visible_multiselection(self):
        self.assertEqual(d.visible_selection(('a','b','c'),lambda x:x!='b'),('a','c'))
    def test_latest_manifest_skips_corruption(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);a=p/'WH3LM_export_1';a.mkdir();(a/'WH3LM_Manifest.json').write_text(json.dumps({'skipped':[],'missing_or_partial':[]}));b=p/'WH3LM_export_2';b.mkdir();(b/'WH3LM_Manifest.json').write_text('bad')
            self.assertEqual(d.latest_manifest(p)[0],a.resolve())
if __name__=='__main__':unittest.main()
