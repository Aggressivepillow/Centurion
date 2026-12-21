"""Opt-in scheduled encrypted backups with the synthetic DPAPI stand-in."""
import tempfile
import unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from privacy_guardian.backup_set import verify_backup,recover_inspection
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.scheduled_backup import enable,disable,run_once
from privacy_guardian.service_credentials import enroll
from privacy_guardian.vault import Vault
from privacy_guardian.local_keys import unlock
from tests.test_service_review import Fake

class ScheduledBackupTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.base=Path(t.name).resolve();self.root=self.base/'live';self.dest=self.base/'backups';self.dest.mkdir()
        self.c=DesktopCore(self.root);self.secret='synthetic-scheduled-backup-pass'
        self.v=self.c.initialize_vault(self.secret)
        self.i=self.v.put({'legal_name':'Fictional Backup Subject'},'self')
        self.now=datetime.now(timezone.utc).replace(microsecond=0)
    def enroll(self):enroll(self.root,self.secret,confirmed=True,now=self.now,backend=Fake)
    def run_backup(self,offset=0):return run_once(self.root,backend=Fake,now=self.now+timedelta(minutes=offset))

    def test_unverified_folder_cannot_displace_new_copy(self):
        self.enroll();enable(self.root,self.dest,keep=1,confirmed=True)
        (self.dest/'PG-auto-29990101T000000Z').mkdir()
        r=self.run_backup(1)
        self.assertTrue((self.dest/r['latest']).is_dir())

    def test_hold_after_new_copy_prevents_retention(self):
        from unittest.mock import patch
        from privacy_guardian import scheduled_backup as sb
        self.enroll();enable(self.root,self.dest,keep=1,confirmed=True)
        older=self.run_backup(1)['latest']
        create=sb.create_backup_with_key
        def pause(*args,**kwargs):
            create(*args,**kwargs)
            self.c.set_paused(True,confirmed=True)
        with patch.object(sb,'create_backup_with_key',pause):
            self.assertEqual(self.run_backup(2)['status'],'unavailable')
        self.assertTrue((self.dest/older).exists())

    def test_recovery_fallback(self):
        from privacy_guardian.scheduled_backup import recovery_candidate
        self.enroll();enable(self.root,self.dest,confirmed=True)
        older=self.run_backup(1)['latest'];newer=self.run_backup(2)['latest']
        (self.dest/newer/'manifest.json').write_text('{}')
        with self.assertRaises(ValueError):recovery_candidate(self.root,self.secret,limit=1)
        with self.assertRaises(ValueError):recovery_candidate(self.root,self.secret,limit=13)
        result=recovery_candidate(self.root,self.secret)
        self.assertEqual((result['folder'],result['skipped']),(older,1))
        self.assertTrue((self.dest/newer).exists())

    def test_off_by_default_and_requires_enrollment(self):
        self.assertEqual(self.run_backup()['status'],'not_enabled')
        enable(self.root,self.dest,keep=2,confirmed=True)
        self.assertEqual(self.run_backup()['status'],'unavailable')  # no DPAPI enrollment
        self.assertEqual(list(self.dest.iterdir()),[])

    def test_creates_verifiable_passphrase_protected_backups_and_prunes_only_its_own(self):
        self.enroll();enable(self.root,self.dest,keep=2,confirmed=True)
        unrelated=self.dest/'my-manual-backup';unrelated.mkdir()
        lookalike=self.dest/'PG-auto-20000101T000000Z';lookalike.mkdir()  # not a valid backup: never deleted
        for minute in (1,2,3):
            self.assertEqual(self.run_backup(minute)['status'],'ok')
        auto=sorted(p.name for p in self.dest.iterdir() if p.name.startswith('PG-auto-') and p!=lookalike)
        self.assertEqual(len(auto),2)
        self.assertTrue(unrelated.is_dir());self.assertTrue(lookalike.is_dir())
        newest=self.dest/auto[-1]
        self.assertTrue(verify_backup(newest,self.secret)['verified'])  # restore still needs the passphrase
        with self.assertRaises(Exception):verify_backup(newest,'wrong-passphrase-value')
        recovered=self.base/'inspect';recover_inspection(newest,recovered,self.secret)
        self.assertIn(self.i,Vault(recovered/'identity.vault',unlock(recovered/'identity.key',self.secret)).list_profiles())

    def test_refuses_unsafe_destinations_and_needs_confirmation(self):
        for bad in (self.root,self.root/'sub',Path('relative'),self.base/'missing'):
            with self.subTest(bad=str(bad)):
                if bad==self.root/'sub':bad.mkdir()
                with self.assertRaises(ValueError):enable(self.root,bad,confirmed=True)
        with self.assertRaises(ValueError):enable(self.root,self.dest)
        with self.assertRaises(ValueError):enable(self.root,self.dest,keep=0,confirmed=True)

    def test_paused_or_disabled_stops(self):
        self.enroll();enable(self.root,self.dest,confirmed=True)
        self.c.set_paused(True,confirmed=True)
        self.assertEqual(self.run_backup()['status'],'unavailable')
        self.c.set_paused(False,confirmed=True)
        disable(self.root,confirmed=True)
        self.assertEqual(self.run_backup()['status'],'not_enabled')
        self.assertEqual(list(self.dest.iterdir()),[])

if __name__=='__main__':
    unittest.main()
