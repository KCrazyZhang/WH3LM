import unittest, tempfile, json
from pathlib import Path
import test_web_backend
import playset_sources,engine

class ExternalPlaysetTests(test_web_backend.WebBackendTests):
    # Inherit full backend regression tests plus external-source tests.
    def test_whmm_legacy_and_current(self):
        f=self.root/'config.json'
        cfg={'currentGame':'wh3','gameToCurrentPreset':{'wh3':{'name':'current','version':2,'mods':[{'name':'b.pack','isEnabled':False},{'name':'a.pack','isEnabled':True,'workshopId':'1234567890','humanName':'WHMM title'}]}},'gameToPresets':{'wh3':[{'name':'Legacy','mods':[{'name':'a.pack','isEnabled':True,'loadOrder':1},{'name':'c.pack','isEnabled':True}]}]}}
        f.write_text(json.dumps(cfg));self.api.config.update(playset_source='whmm',whmm_path=str(f));before=f.read_bytes();v=self.ok(self.api.load());self.assertEqual([p['count'] for p in v['sets']],[1,2]);self.ok(self.api.scan(v['current']));r=self.wait();self.assertEqual(r['mods'][0]['id'],self.a);self.assertEqual(r['mods'][0]['order'],1);self.assertTrue(r['mods'][0]['can_add']);self.ok(self.api.add([self.a]));self.assertEqual(f.read_bytes(),before)
        state=playset_sources.whmm(self.api.config);self.assertEqual(state['orders'][v['sets'][1]['id']],[self.c,self.a]);self.assertNotEqual(v['current'],'p')
    def test_whmm_compact(self):
        f=self.root/'config.json';f.write_text(json.dumps({'games':{'wh3':{'currentPreset':{'mods':[{'name':'c.pack','isEnabled':False},{'name':'a.pack'}]},'presets':[{'name':'saved','mods':[{'name':'b.pack'},{'name':'a.pack'}]}]}}}));self.api.config.update(playset_source='whmm',whmm_path=str(f));s=playset_sources.whmm(self.api.config);self.assertEqual(s['orders'][s['current']],[self.a]);self.assertEqual(s['orders'][s['sets'][1]['id']],[self.b,self.a])
    def test_official_real_format_scan(self):
        f=self.root/'test.twmods';f.write_text('# TW Mod Profile\nmod_lookup_key://'+'a'*32+'@steam_workshop:1142710/1234567890@1791560245/a.pack\n');self.api.config.update(playset_source='official',official_path=str(f));before=f.read_bytes();v=self.ok(self.api.load());self.ok(self.api.scan(v['current']));r=self.wait();self.assertEqual(r['mods'][0]['id'],self.a);self.assertEqual(r['mods'][0]['order'],1);self.ok(self.api.choose(self.a,self.c));self.ok(self.api.generate());self.assertEqual(self.wait()['keys'],1);self.assertEqual(f.read_bytes(),before)
    def test_official_invalid(self):
        f=self.root/'bad.twmods';f.write_text('# TW Mod Profile\nmod_lookup_key://'+'a'*32+'@steam_workshop:123/1234567890@1791560245/a.pack');self.api.config.update(playset_source='official',official_path=str(f));self.assertFalse(self.api.load()['ok'])
    def test_whmm_missing_and_duplicate(self):
        p=self.root/'workshop'/'1234567899';p.mkdir();(p/'a.pack').touch();f=self.root/'config.json';f.write_text(json.dumps({'gameToCurrentPreset':{'wh3':{'version':2,'mods':[{'name':'a.pack','isEnabled':True},{'name':'missing.pack','isEnabled':True}]}}}));self.api.config.update(playset_source='whmm',whmm_path=str(f));v=self.ok(self.api.load());self.assertEqual(len(v['warnings']),2);self.assertEqual(v['sets'][0]['count'],2)
    def test_switch_invalidates_scan(self):
        self.scan();v=self.ok(self.api.save_settings({**self.api.config,'playset_source':'official'}));self.assertIsNone(v['playset']);self.assertFalse(self.api.scan('p')['ok']);self.assertFalse(self.api.generate()['ok'])
