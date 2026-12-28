import os, sys, tempfile, time, unittest
from pathlib import Path
from unittest.mock import patch
import updater
from test_updater import fake_exe

class Child:
    def __init__(self,ret=None):self.ret=ret
    def poll(self):return self.ret

class UpdateFixture(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        self.stage=patch.object(updater,'stage_root',return_value=self.root);self.stage.start();self.addCleanup(self.stage.stop)
    def wait(self,svc):
        until=time.monotonic()+3
        while svc.snapshot()['state']=='checking' and time.monotonic()<until:time.sleep(.01)
        return svc.snapshot()['state']

class StartupUpdateTests(UpdateFixture):
    def test_every_launch_once_despite_recent_check(self):
        updater.save_json(self.root/'settings.json',dict(auto=True,beta=True,ignored='',last=int(time.time())))
        for _ in range(2):
            svc=updater.UpdateService('0.7.1')
            with patch.object(svc,'_discover',return_value={'tag':'v0.7.2'}) as discover:
                svc.check(False);self.assertEqual(self.wait(svc),'available')
                svc.check(False);self.assertEqual(discover.call_count,1)
    def test_disabled_and_ignored_and_manual(self):
        svc=updater.UpdateService('0.7.1')
        svc.settings.update(auto=False,ignored='v0.7.2')
        with patch.object(svc,'_discover',return_value=None) as discover:
            self.assertEqual(svc.check(False)['state'],'idle');discover.assert_not_called()
            svc.check(True);self.assertEqual(self.wait(svc),'current');discover.assert_called_once_with(True,'')
        svc=updater.UpdateService('0.7.1');svc.settings.update(auto=True,ignored='v0.7.2')
        with patch.object(svc,'_discover',return_value=None) as discover:
            svc.check(False);self.assertEqual(self.wait(svc),'current');discover.assert_called_once_with(True,'v0.7.2')
    def test_offline_nonblocking_and_manual_retry(self):
        svc=updater.UpdateService('0.7.1')
        with patch.object(svc,'_discover',side_effect=ConnectionError('offline')):
            svc.check(False);self.assertEqual(self.wait(svc),'error')
        with patch.object(svc,'_discover',return_value=None):
            svc.check(True);self.assertEqual(self.wait(svc),'current')

class FilenameTests(UpdateFixture):
    def setUp(self):
        super().setUp()
        self.token='a'*32;self.folder=self.root/self.token;self.folder.mkdir()
        self.path=self.root/'中文 path';self.path.mkdir()
        self.old=self.path/'WH3LM_V0.6.4_Windows_x64.exe';self.old.write_bytes(fake_exe(b'old'))
        self.new=self.folder/'new.exe';self.new.write_bytes(fake_exe(b'new'))
        self.dest=updater.destination_for(self.old,'v0.7.1')
        self.backup=self.old.with_name(self.old.name+'.bak')
        self.expected=updater.sha(self.new)
    def replace(self,launch,timeout=1):
        return updater.replace_and_launch(self.old,self.new,self.backup,self.expected,self.token,launch,timeout,destination=self.dest)
    def test_rename_success(self):
        def launch(args,**kwargs):
            self.assertEqual(args,[str(self.dest)]);self.assertFalse(self.old.exists())
            (self.folder/'ready').write_text('0.7.1')
            return Child()
        self.assertTrue(self.replace(launch));self.assertEqual(self.dest.read_bytes(),self.new.read_bytes())
        self.assertEqual(self.backup.read_bytes(),fake_exe(b'old'))
    def test_rollback_renamed_file(self):
        calls=[]
        def launch(args,**kwargs):
            calls.append(args[0]);return Child(1)
        with self.assertRaises(RuntimeError):self.replace(launch)
        self.assertEqual(calls,[str(self.dest),str(self.old)])
        self.assertFalse(self.dest.exists());self.assertEqual(self.old.read_bytes(),fake_exe(b'old'))
    def test_collision_preserves_both(self):
        self.dest.write_bytes(b'other app')
        with self.assertRaises(FileExistsError):self.replace(lambda *a,**k:self.fail('must not launch'))
        self.assertEqual(self.dest.read_bytes(),b'other app');self.assertTrue(self.old.exists());self.assertFalse(self.backup.exists())
    def test_race_collision_restores_old(self):
        original=updater.move_exclusive
        def move(src,dst):
            if dst==self.dest:dst.write_bytes(b'new foreign file')
            return original(src,dst)
        with patch.object(updater,'move_exclusive',side_effect=move):
            with self.assertRaises(FileExistsError):self.replace(lambda *a,**k:Child())
        self.assertEqual(self.dest.read_bytes(),b'new foreign file');self.assertEqual(self.old.read_bytes(),fake_exe(b'old'))
    def test_timeout_keeps_backup_and_running_new(self):
        with self.assertRaises(RuntimeError):self.replace(lambda *a,**k:Child(),timeout=0)
        self.assertTrue(self.dest.is_file());self.assertTrue(self.backup.is_file())
    def test_ready_matches_new_destination_and_legacy_target(self):
        for m,target in [(dict(tag='v0.7.1',target=str(self.old),destination=str(self.dest)),self.dest),(dict(tag='v0.7.1',target=str(self.old)),self.old)]:
            updater.save_json(self.folder/'manifest.json',m)
            with patch.dict(os.environ,{'WH3LM_UPDATE_READY':self.token}),patch.object(sys,'executable',str(target)):
                updater.mark_ready('0.7.1')
            self.assertTrue((self.folder/'ready').is_file());(self.folder/'ready').unlink()
    def test_migrate_stale_filename_on_following_launch(self):
        with patch.dict(os.environ,{},clear=True),patch.object(updater,'onefile',return_value=True),patch.object(sys,'executable',str(self.old)),patch.object(updater,'start_helper') as start:
            self.assertTrue(updater.migrate_legacy_filename('0.7.1'))
            stage,target,m,token=start.call_args.args;self.assertEqual(target,self.old);self.assertEqual(m['tag'],'v0.7.1');self.assertEqual((stage/'new.exe').read_bytes(),self.old.read_bytes())
            with patch.dict(os.environ,{'WH3LM_UPDATE_READY':self.token}):self.assertFalse(updater.migrate_legacy_filename('0.7.1'))
            with patch.dict(os.environ,{'WH3LM_SKIP_RENAME':'1'}):self.assertFalse(updater.migrate_legacy_filename('0.7.1'))
            self.dest.write_bytes(b'occupied');self.assertFalse(updater.migrate_legacy_filename('0.7.1'))
            self.assertEqual(start.call_count,1)
    def test_reject_traversal_version(self):
        with self.assertRaises(ValueError):updater.destination_for(self.old,'../other')

if __name__=='__main__':unittest.main()
