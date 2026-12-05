import unittest, tempfile
from pathlib import Path
import generator, engine, deployment
from test_engine import make_pack, mod

class BrandingAndPackTests(unittest.TestCase):
    def test_new_exact_name(self):
        self.assertEqual(generator.PACK_NAME,'!!!!!WH3CN_Custom_Mod_Compilation.pack')
    def test_both_generations_excluded(self):
        for name in ('!!!!!WH3CN_Custom_Mod_Compilation.pack','!!!!!!!!!!!!!!!!!!!!WH3LM_Custom_CN.pack','!WH3LM_Custom_CN_Priority_Test.pack'):
            self.assertEqual(engine.classify({'filename':name},{}),'WH3LM生成包（勿作来源）')
    def test_old_pack_retained_new_pack_installed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); game=root/'game'; data=game/'data';data.mkdir(parents=True);(game/'Warhammer3.exe').touch()
            old=data/'!!!!!!!!!!!!!!!!!!!!WH3LM_Custom_CN.pack';generator.write_pack(old,[('a','旧译',0)]);old_bytes=old.read_bytes()
            a=root/'A.pack'; c=root/'C.pack';make_pack(a,[('text\\a.loc',generator.encode_loc([('a','English',0)]))]);make_pack(c,[('text\\c.loc',generator.encode_loc([('a','新译',0)]))])
            report={'game':str(game),'workshop':'','playset':'test','mods':engine.match([mod(a,'A'),mod(c,'C','',True)])}
            dest,result=deployment.export_install(report,{'A':'auto'},app_root=root/'audit')
            self.assertEqual(old.read_bytes(),old_bytes)
            self.assertIn(old.name,result['installation']['legacy_packs_retained'])
            new=data/generator.PACK_NAME;self.assertTrue(new.exists());rows,info=engine.scan_pack(new);self.assertEqual(rows['a'][0][0],'新译')
