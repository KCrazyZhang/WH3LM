import csv, tempfile, unittest
from pathlib import Path
import generator, engine, manual, steam_links, deployment
from test_engine import make_pack, mod
from unittest.mock import patch

class ManualTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name); self.mods=[];self.store=manual.Store(self.root/'manual.json')
    def tearDown(self):self.tmp.cleanup()
    def add(self,name,rows,trans=False,wid='',deps=(),active=True):
        p=self.root/(name+'.pack');make_pack(p,[('text\\db\\'+name+'.loc',generator.encode_loc(rows))]);m=mod(p,name,wid,trans);m.update(deps=list(deps),active=active);self.mods.append(m);return m
    def report(self):return dict(game='',workshop='',playset='p',mods=engine.match(self.mods))
    def sample(self):
        self.add('A',[('a','English',0),('b','Value %+n% [[col:red]]text[[/col]]',1)]);self.add('C',[('a','甲',0)],True);return self.report()
    def table(self,rows,text):
        p=self.root/'out.tsv';manual.export_table(p,rows)
        with p.open(encoding='utf-8-sig',newline='') as f:r=list(csv.DictReader(f,delimiter='\t'))
        for item in r:item['translation']=text
        with p.open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,manual.FIELDS,delimiter='\t',quoting=csv.QUOTE_ALL);w.writeheader();w.writerows(r)
        return p
    def test_export_import_pack_roundtrip(self):
        r=self.sample();plan=generator.plan(r,{'A':'auto'})
        rows=plan['missing_rows'];self.assertEqual([x['key'] for x in rows],['b']);text='数值 %+n% [[col:red]]文字[[/col]]';self.assertEqual(self.store.import_table(self.table(rows,text),rows),(1,0))
        dest,out=generator.export_bundle(r,{'A':'auto'},self.root,manual_entries=self.store.read());actual,info=engine.scan_pack(dest/generator.PACK_NAME)
        self.assertEqual(actual['b'][0][:2],(text,1));self.assertEqual(out['targets'][0]['manual_generated'],1);self.assertEqual(out['missing_manual_count'],0);self.assertEqual(next(x for x in out['rows'] if x['key']=='b')['source'],'manual:local')
    def test_no_source_no_export_or_generation(self):
        self.add('A',[('a','English',0)]);r=self.report();p=generator.plan(r,{'A':'auto'},manual_entries={'A':{'a':{'sha256':manual.fingerprint('English',0),'text':'甲'}}});self.assertEqual(p['missing_rows'],[]);self.assertEqual(p['rows'],[])
    def test_disabled_no_manual(self):
        r=self.sample();p=generator.plan(r,{'A':'none'},manual_entries={'A':{'b':{'sha256':manual.fingerprint('Value %+n% [[col:red]]text[[/col]]',1),'text':'值 %+n% [[col:red]]文本[[/col]]'}}});self.assertEqual(p['rows'],[]);self.assertEqual(p['missing_rows'],[])
    def test_existing_source_has_priority_even_without_fallback(self):
        r=self.sample();rows=generator.plan(r,{'A':'auto'})['missing_rows'];self.store.import_table(self.table(rows,'值 %+n% [[col:red]]字[[/col]]'),rows)
        self.add('D',[('b','新译',0)],True,active=False);r=self.report();p=generator.plan(r,{'A':'C'},manual_entries=self.store.read(),fallback=True);self.assertEqual(next(x for x in p['rows'] if x['key']=='b')['text'],'新译');self.assertEqual(p['missing_rows'],[])
        p=generator.plan(r,{'A':'C'},manual_entries=self.store.read(),fallback=False);self.assertNotIn('b',{x['key'] for x in p['rows']});self.assertEqual(p['missing_rows'],[])
    def test_marker_reject_and_atomic(self):
        rows=generator.plan(self.sample(),{'A':'auto'})['missing_rows'];p=self.table(rows,'缺少变量');self.assertRaises(ValueError,self.store.import_table,p,rows);self.assertEqual(self.store.read(),{})
    def test_changed_original_invalidates_saved(self):
        r=self.sample();rows=generator.plan(r,{'A':'auto'})['missing_rows'];p=self.table(rows,'值 %+n% [[col:red]]字[[/col]]');self.store.import_table(p,rows)
        make_pack(Path(self.mods[0]['path']),[('text\\a.loc',generator.encode_loc([('a','English',0),('b','New text',1)]))]);new=generator.plan(self.report(),{'A':'auto'},manual_entries=self.store.read());self.assertEqual(new['targets'][0]['manual_generated'],0);self.assertEqual(new['missing_rows'][0]['original'],'New text');self.assertRaises(ValueError,self.store.import_table,p,new['missing_rows'])
    def test_shared_original_not_exported(self):
        self.add('A',[('a','English',0),('b','Shared',0)]);self.add('B',[('b','Other',0)]);self.add('C',[('a','甲',0)],True);self.assertEqual(generator.plan(self.report(),{'A':'auto'})['missing_rows'],[])
    def test_independent_merge_default(self):
        self.add('A',[('a','English',0)],wid='1234567890');self.add('B',[('b','English',0)],wid='1234567891');self.add('C',[('a','甲',0),('extra_a','附加甲',0)],True,deps=['1234567890']);self.add('D',[('b','乙',0),('extra_b','附加乙',0)],True,deps=['1234567891']);r=self.report()
        self.assertEqual(generator.plan(r,{'A':'auto','B':'auto'})['generated_keys'],4);self.assertEqual(generator.plan(r,{'A':'auto','B':'auto'},complete_independent=True)['generated_keys'],4)
    def test_independent_foreign_key_blocks_extra(self):
        self.add('A',[('a','English',0)],wid='1234567890');self.add('B',[('b','English',0)],wid='1234567891',active=False);self.add('C',[('a','甲',0),('b','乙',0),('extra','附加',0)],True,deps=['1234567890']);r=self.report();self.assertEqual(generator.plan(r,{'A':'auto'},complete_independent=True)['generated_keys'],1)
    def test_duplicate_import_rejected(self):
        rows=generator.plan(self.sample(),{'A':'auto'})['missing_rows'];p=self.table(rows,'值 %+n% [[col:red]]字[[/col]]');s=p.read_text(encoding='utf-8-sig');p.write_text(s+s.splitlines(keepends=True)[1],encoding='utf-8-sig');self.assertRaises(ValueError,self.store.import_table,p,rows)
    def test_tampered_key_rejected(self):
        rows=generator.plan(self.sample(),{'A':'auto'})['missing_rows'];p=self.table(rows,'值 %+n% [[col:red]]字[[/col]]');p.write_text(p.read_text(encoding='utf-8-sig').replace('"b"','"other"',1),encoding='utf-8-sig');self.assertRaises(ValueError,self.store.import_table,p,rows)
    def test_blank_ignored(self):
        rows=generator.plan(self.sample(),{'A':'auto'})['missing_rows'];self.assertEqual(self.store.import_table(self.table(rows,''),rows),(0,1));self.assertFalse(self.store.path.exists())
    def test_utf16_excel(self):
        rows=generator.plan(self.sample(),{'A':'auto'})['missing_rows'];p=self.table(rows,'值 %+n% [[col:red]]字[[/col]]');p.write_text(p.read_text(encoding='utf-8-sig'),encoding='utf-16');self.assertEqual(self.store.import_table(p,rows),(1,0))
    def test_steam_uri(self):
        self.assertEqual(steam_links.item_uri('3849979532'),'steam://url/CommunityFilePage/3849979532');self.assertEqual(steam_links.item_uri('3849979532',False),'https://steamcommunity.com/sharedfiles/filedetails/?id=3849979532');self.assertRaises(ValueError,steam_links.item_uri,'1&x=2')
        with patch.object(steam_links.sys,'platform','win32'),patch.object(steam_links.os,'startfile',create=True) as f:steam_links.open_item('3849979532');f.assert_called_once_with('steam://url/CommunityFilePage/3849979532')
if __name__=='__main__':unittest.main()
