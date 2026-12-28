import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import deployment, engine, generator, output_names, web_main
from test_engine import make_pack, mod

class CompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.game=self.root/'game';(self.game/'data').mkdir(parents=True);(self.game/'Warhammer3.exe').touch()
        self.mods=[]
    def add(self,mid,files,translation=False,active=True):
        path=self.root/(mid+'.pack');make_pack(path,[(p,generator.encode_loc(rows)) for p,rows in files]);m=mod(path,mid,'',translation);m['active']=active;self.mods.append(m);return m
    def report(self,pid='set-a',name='Cathay Campaign'):
        return {'playset':pid,'playset_name':name,'playset_source':'wyccc','mods':engine.match(self.mods),'game':str(self.game),'workshop':''}
    def test_mixed_paths_and_shared_winner(self):
        self.add('A',[('text\\a.loc',[('root','English',0),('shared','English',0)]),('text/db/b.loc',[('db','English',0),('shared','English',0)]),('text\\db\\nested\\sub.loc',[('nested','English',0)])]);self.add('C',[('text\\db\\cn.loc',[('root','根',0),('db','库',0),('nested','子',0),('shared','共享',1)])],True,False)
        d,r=generator.export_bundle(self.report(),{'A':'C'},self.root)
        rows,info=engine.scan_pack(d/generator.PACK_NAME)
        self.assertEqual(r['generated_keys'],4);self.assertEqual(info['rows'],5)
        self.assertEqual({k:{generator.loc_directory(v[2]) for v in vs} for k,vs in rows.items()}, {'root':{'text'},'db':{'text\\db'},'nested':{'text\\db\\nested'},'shared':{'text','text\\db'}})
        self.assertEqual({(v[0],v[1]) for v in rows['shared']},{('共享',1)})
        self.assertTrue(deployment.known_generated(d/generator.PACK_NAME))
    def test_unsafe_directory_rejected(self):
        with self.assertRaises(ValueError):generator.write_pack(self.root/'bad.pack',[('a','甲',0)],directories={'a':['text\\..\\data']})
    def test_profile_name_isolated_and_safe(self):
        self.add('A',[('text\\a.loc',[('k','English',0)])]);self.add('C',[('text\\cn.loc',[('k','中文',0)])],True,False)
        a=self.report('a','Same');b=self.report('b','Same')
        n1=output_names.for_report(a,'playset');n2=output_names.for_report(b,'playset');self.assertNotEqual(n1,n2)
        self.assertEqual(output_names.for_report(a,'playset'),n1)
        self.assertNotEqual(n1,output_names.for_report(a|{'playset_source':'official'},'playset'))
        self.assertTrue(output_names.generated_name(n1));self.assertTrue(output_names.generated_name(output_names.for_report(a,'playset','../测试 / custom')))
        with self.assertRaises(ValueError):deployment.destination(self.game,'../bad.pack')
        _,r1=deployment.export_install(a,{'A':'C'},app_root=self.root/'audit',pack_name=n1);p1=deployment.destination(self.game,n1);before=p1.read_bytes()
        _,r2=deployment.export_install(b,{'A':'C'},app_root=self.root/'audit',pack_name=n2)
        self.assertEqual(p1.read_bytes(),before);self.assertTrue(deployment.destination(self.game,n2).is_file());self.assertIn(n1,r2['installation']['other_generated_packs_retained'])
        self.assertIn('勿作来源',engine.classify({'filename':n1},{}))
        _,r3=deployment.export_install(b,{'A':'C'},app_root=self.root/'audit',pack_name=n2);self.assertTrue(Path(r3['installation']['backup']).is_file())
    def test_foreign_named_profile_never_overwritten(self):
        self.add('A',[('text\\a.loc',[('k','English',0)])]);self.add('C',[('text\\cn.loc',[('k','中文',0)])],True,False)
        report=self.report();name=output_names.for_report(report,'playset');p=deployment.destination(self.game,name);p.write_bytes(b'foreign')
        with self.assertRaises(ValueError):deployment.export_install(report,{'A':'C'},app_root=self.root/'audit',pack_name=name)
        self.assertEqual(p.read_bytes(),b'foreign')
    def test_launch_failure_logged(self):
        with patch.dict(os.environ,{'LOCALAPPDATA':str(self.root/'local')}),patch.object(sys,'argv',['web_main.py','--diagnose']),patch.object(web_main,'main',side_effect=ImportError('test missing module')):
            self.assertEqual(web_main.run(),1)
        path=self.root/'local'/'WH3LM'/'logs'/'startup_error.log'
        self.assertIn('test missing module',path.read_text(encoding='utf-8'))

if __name__=='__main__': unittest.main()
