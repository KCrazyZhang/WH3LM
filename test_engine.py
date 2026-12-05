import struct,tempfile,unittest
from pathlib import Path
import engine

def make_loc(rows):
    data=bytearray(b'\xff\xfeLOC\0'+struct.pack('<II',1,len(rows)))
    for k,t in rows:
        for s in (k,t):
            v=s.encode('utf-16le');data+=struct.pack('<H',len(v)//2)+v
        data+=b'\x00'
    return bytes(data)

def make_pack(p,files):
    idx=b''.join(struct.pack('<IB',len(data),0)+name.encode()+b'\0' for name,data in files)
    p.write_bytes(b'PFH5'+struct.pack('<6I',3,0,0,len(files),len(idx),0)+idx+b''.join(data for _,data in files))

def mod(path,i,wid='',hint=False):
    return dict(id=i,wid=wid,name=i+(' 汉化' if hint else ''),filename=path.name,path=str(path),active=True,author='',created='',updated='',deps=[],title_hint=hint)

class Tests(unittest.TestCase):
    def test_loc(self):
        self.assertEqual(list(engine.loc_rows(make_loc([('k','中文😀')]))),[('k','中文😀',0)])
        with self.assertRaises(ValueError):list(engine.loc_rows(make_loc([('k','x')])[:-1]))
    def test_matching(self):
        with tempfile.TemporaryDirectory() as d:
            a,b,c,e=[Path(d)/f'{i}.pack' for i in 'abce']
            make_pack(a,[('text/a.loc',make_loc([('unique','Test'),('shared','Shared'),('missing','Missing')]))]);make_pack(b,[('text/b.loc',make_loc([('shared','Shared'),('ambiguity','Ambiguous')]))]);make_pack(c,[('text/ttcn_1234567890.loc',make_loc([('unique','测试'),('shared','共享'),('ambiguity','歧义')]))]);make_pack(e,[('text/e.loc',make_loc([('ambiguity','Another'),('shared','Other')]))])
            ms=engine.match([mod(a,'A','1234567890'),mod(b,'B','1234567891'),mod(c,'C','1234567892',True),mod(e,'E','1234567893')]);self.assertEqual(ms[0]['sources'][0]['matched'],2);self.assertAlmostEqual(ms[0]['sources'][0]['coverage'],66.7);self.assertEqual(ms[1]['sources'][0]['matched'],1);self.assertEqual(ms[1]['sources'][0]['ambiguous'],2)
    def test_errors(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bad.pack';make_pack(p,[('text/bad.loc',b'bad'),('text/good.loc',make_loc([('k','中文')]))]);rows,info=engine.scan_pack(p);self.assertEqual(info['keys'],1);self.assertEqual(len(info['errors']),1)
    def test_classification(self):
        m={'name':'与龙同行','filename':'original.pack','deps':['1234567890']}
        info={'han_keys':700,'latin_keys':3,'loc_files':4,'other_files':{'db':415},'file_ids':{}}
        self.assertEqual(engine.classify(m,info),'含中文原MOD')
        self.assertEqual(engine.classify(dict(m,filename='original_CN.pack'),info),'含中文原MOD')
        self.assertEqual(engine.classify(dict(m,name='某MOD汉化'),info),'混合汉化（需确认）')
    def test_conflicts_and_metadata(self):
        with tempfile.TemporaryDirectory() as d:
            a,b,c,e,f=[Path(d)/f'{i}.pack' for i in 'abcef']
            make_pack(a,[('text/a.loc',make_loc([('k','English'),('identical','Name')]))])
            make_pack(b,[('text/b.loc',make_loc([('k','甲'),('identical','名字')]))])
            make_pack(c,[('text/c.loc',make_loc([('k','乙'),('identical','名字')]))])
            make_pack(e,[('text/e.loc',make_loc([('other','其他')]))])
            make_pack(f,[('text/f.loc',make_loc([('k','不是汉化') ])),('db/some_table/data',b'data')])
            ms=[mod(a,'A','1234567890'),mod(b,'B','1234567891',True),mod(c,'C','1234567892',True),mod(e,'E','1234567893',True),mod(f,'F','1234567894')];ms[3]['deps']=['1234567890'];engine.match(ms)
            self.assertEqual(ms[0]['distinct_conflicts'],1);self.assertEqual(ms[0]['union_matched'],2);self.assertEqual(len(ms[0]['sources']),2);self.assertEqual(len(ms[0]['metadata_candidates']),1)
            self.assertEqual(len(ms[0]['conflict_examples'][0]['variants']),2)
            self.assertIsNotNone(engine.suggested_source(ms[0]));self.assertFalse(ms[4]['translation_candidate'])
    def test_cache_and_preferences(self):
        from cache import ScanCache,Preferences
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.pack';make_pack(p,[('text/a.loc',make_loc([('a','中文')]))]);c=ScanCache(Path(d)/'cache.db')
            _,info=c.read(p,engine.scan_pack);_,info=c.read(p,engine.scan_pack);self.assertEqual((c.hits,c.misses),(1,1));make_pack(p,[('text/a.loc',make_loc([('b','英文文本')]))]);rows,_=c.read(p,engine.scan_pack);self.assertIn('b',rows);self.assertEqual(c.misses,2);c.close()
            pp=Path(d)/'preferences.json';pref=Preferences(pp);pref.selections('p')['a']='none';pref.save();self.assertEqual(Preferences(pp).selections('p')['a'],'none');self.assertEqual(Preferences(pp).selections('other'),{})
    def test_path_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);w=root/'workshop';w.mkdir();a=w/'1234567890';a.mkdir();p=a/'new.pack';make_pack(p,[])
            state=dict(workshop=str(w),game='',orders={'p':['steam:1234567890:old.pack']},items={},authors={},aliases={})
            ms=engine.discover(state,'p',True);self.assertEqual(len(ms),1);self.assertEqual(ms[0]['path'],str(p));self.assertTrue(ms[0]['path_note'])
            make_pack(a/'second.pack',[]);ms=engine.discover(state,'p',False);self.assertFalse(ms[0]['path']);self.assertIn('多个PACK',ms[0]['path_note'])
if __name__=='__main__':unittest.main()
