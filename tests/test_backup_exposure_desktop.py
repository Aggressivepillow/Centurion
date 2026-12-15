import tempfile
import unittest
from pathlib import Path
from datetime import date
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.backup_set import create_backup,verify_backup,recover_inspection
from privacy_guardian.exposure import ExposureLedger,search_url
from privacy_guardian.local_keys import unlock
from privacy_guardian.vault import Vault
from privacy_guardian.outbound import build_request

class BackupExposureTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.base=Path(t.name);self.root=self.base/'active'
        self.c=DesktopCore(self.root)
        self.secret='synthetic-test-passphrase'
        self.v=self.c.initialize_vault(self.secret)
        self.attrs={'legal_name':'Synthetic Person','emails':'a@example.invalid','phones':'5555550100'}
        self.i=self.v.put(self.attrs,'self')
        self.url='https://spokeo.com/fictional-record'
    def add(self,attrs=None):
        return self.c.add_listing(self.v,self.i,'spokeo',self.url,attrs or self.attrs,confirmed=True)
    def test_ambiguity_resolution(self):
        i=self.add({'legal_name':'Synthetic Person'})
        l=self.c.exposure_ledger(self.v)
        self.assertEqual(l.get(i)['state'],'identity_review_required')
        self.assertEqual(self.add(),i)
        self.assertEqual(l.get(i)['state'],'observed_present')
        self.assertEqual(l.history(self.v,i)[-1]['outcome'],'identity_corroborated')
        self.add({'legal_name':'Synthetic Person','emails':'other@example.invalid'})
        self.assertEqual(l.get(i)['state'],'identity_review_required')
    def test_backup_and_recovery(self):
        i=self.add();dest=self.base/'backup'
        r=create_backup(self.root,dest,self.secret)
        self.assertTrue(r['verified'])
        self.assertEqual(len(r['files']),3)
        with self.assertRaises(FileExistsError):create_backup(self.root,dest,self.secret)
        restored=self.base/'restored'
        recover_inspection(dest,restored,self.secret)
        key=unlock(restored/'identity.key',self.secret)
        v=Vault(restored/'identity.vault',key)
        l=ExposureLedger(restored/'exposures.vault',key)
        self.assertEqual(v.get(self.i)['attributes'],self.attrs)
        self.assertEqual(l.get(i)['url'],self.url)
        self.assertEqual(len(l.history(v,i)),1)
        with self.assertRaises(ValueError):l.target(v,i)
        with self.assertRaises(ValueError):search_url(v,self.i,self.c.broker('spokeo'))
        with self.assertRaises(ValueError):build_request(v,self.i,'apollo-privacy','a@example.invalid',today=date(2026,12,13))
    def test_tamper_rejected(self):
        dest=self.base/'backup';create_backup(self.root,dest,self.secret)
        with (dest/'identity.vault').open('ab') as f:f.write(b'corrupt')
        with self.assertRaises(ValueError):verify_backup(dest,self.secret)
        with self.assertRaises(ValueError):recover_inspection(dest,self.base/'restored',self.secret)
        self.assertFalse((self.base/'restored').exists())

    def test_authenticated_manifest_and_legacy_compatibility(self):
        import json
        dest=self.base/'backup';result=create_backup(self.root,dest,self.secret)
        self.assertTrue(result['manifest_authenticated'])
        p=dest/'manifest.json';m=json.loads(p.read_text())
        m['created']='2000-01-01T00:00:00+00:00'
        p.write_text(json.dumps(m))
        with self.assertRaises(ValueError):verify_backup(dest,self.secret)
        m['format']='PG-BACKUP-1';m.pop('authentication')
        p.write_text(json.dumps(m))
        self.assertFalse(verify_backup(dest,self.secret)['manifest_authenticated'])
        restored=self.base/'legacy-restore'
        self.assertFalse(recover_inspection(dest,restored,self.secret)['manifest_authenticated'])
        with self.assertRaises(ValueError):Vault(restored/'identity.vault',unlock(restored/'identity.key',self.secret)).require_external_actions()

    def test_interrupted_recovery_always_has_inspection_marker(self):
        from unittest.mock import patch
        from privacy_guardian.backup_set import copy_file
        dest=self.base/'backup';create_backup(self.root,dest,self.secret)
        restored=self.base/'interrupted'
        def interrupted(src,dst):
            self.assertTrue((restored/'RECOVERY_REVIEW_REQUIRED').is_file())
            copy_file(src,dst)
            raise KeyboardInterrupt()
        with patch('privacy_guardian.backup_set.copy_file',side_effect=interrupted):
            with self.assertRaises(KeyboardInterrupt):recover_inspection(dest,restored,self.secret)
        from privacy_guardian.controls import require_running
        with self.assertRaises(ValueError):require_running(restored)

    def test_source_mutation_rejected_without_overwriting(self):
        from unittest.mock import patch
        from privacy_guardian.backup_set import snapshot
        dest=self.base/'backup'
        def changed(src,dst):
            snapshot(src,dst)
            self.v.revoke(self.i)
        with patch('privacy_guardian.backup_set.snapshot',side_effect=changed):
            with self.assertRaises(ValueError):create_backup(self.root,dest,self.secret)
        self.assertFalse(dest.exists())
        self.assertEqual(self.v.get(self.i)['authorization'],'revoked')

    def test_backup_refuses_sidecars_and_preserves_revocation(self):
        marker=self.root/'identity.vault-wal';marker.touch()
        dest=self.base/'backup'
        with self.assertRaises(ValueError):create_backup(self.root,dest,self.secret)
        self.assertFalse(dest.exists())
        marker.unlink()
        self.v.revoke(self.i)
        create_backup(self.root,dest,self.secret)
        restored=self.base/'restored'
        recover_inspection(dest,restored,self.secret)
        v=Vault(restored/'identity.vault',unlock(restored/'identity.key',self.secret))
        self.assertEqual(v.get(self.i)['authorization'],'revoked')
        from privacy_guardian.controls import set_paused
        with self.assertRaises(ValueError):set_paused(restored,False,confirmed=True)

    def test_attempt_history_backup_and_inspection_recovery(self):
        from datetime import datetime,timezone
        from privacy_guardian.verification_attempts import Attempts
        from privacy_guardian.backup_set import digest
        from privacy_guardian.controls import require_running
        a=Attempts(self.root);now=datetime(2026,12,14,tzinfo=timezone.utc)
        i=a.reserve('a'*64,'b'*64,now=now,interval_days=7)
        a.finish(i,'not_found_status_hint',now=now)
        before=digest(self.root/'verification-attempts.db')
        dest=self.base/'backup';info=create_backup(self.root,dest,self.secret)
        self.assertTrue(info['manifest_authenticated'])
        self.assertIn('verification-attempts.db',info['files'])
        restored=self.base/'restored';recover_inspection(dest,restored,self.secret)
        self.assertEqual(Attempts(restored).last_attempt('a'*64),now)
        self.assertEqual(Attempts(restored).summary(),{'not_found_status_hint':1})
        self.assertEqual(digest(self.root/'verification-attempts.db'),before)
        with self.assertRaises(ValueError):require_running(restored)
        import json
        manifest=dest/'manifest.json';m=json.loads(manifest.read_text())
        m['format']='PG-BACKUP-1';m.pop('authentication')
        manifest.write_text(json.dumps(m))
        with self.assertRaises(ValueError):verify_backup(dest,self.secret)

    def test_attempt_history_backup_refuses_corruption_and_sidecar(self):
        from privacy_guardian.verification_attempts import Attempts
        from datetime import datetime,timezone
        a=Attempts(self.root)
        a.reserve('a'*64,'b'*64,now=datetime(2026,12,14,tzinfo=timezone.utc),interval_days=7)
        dest=self.base/'backup';sidecar=self.root/'verification-attempts.db-wal'
        sidecar.touch()
        with self.assertRaises(ValueError):create_backup(self.root,dest,self.secret)
        sidecar.unlink()
        with a.db() as db:db.execute("UPDATE attempts SET listing_key='invalid'")
        with self.assertRaises(ValueError):create_backup(self.root,dest,self.secret)
        self.assertFalse(dest.exists())
