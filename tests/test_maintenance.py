import tempfile
import unittest
from pathlib import Path
from datetime import date
from cryptography.exceptions import InvalidTag
from privacy_guardian.local_keys import create,unlock,change_passphrase
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.exposure import ExposureLedger
from privacy_guardian.oauth_store import OAuthStore
from privacy_guardian.maintenance import health,change_local_passphrase

class MaintenanceTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.old='synthetic-old-passphrase';self.new='synthetic-new-passphrase'
        self.key=create(self.root/'identity.key',self.old)
        self.v=Vault(self.root/'identity.vault',self.key)
        self.i=self.v.put({'legal_name':'Synthetic'},'self')
    def test_rewrap_preserves_all_stores(self):
        ExposureLedger(self.root/'exposures.vault',self.key)
        s=OAuthStore(self.root,self.v)
        s.write('gmail',{'mailbox':'synthetic@example.invalid','credentials':{'token':'synthetic-token'}})
        result=change_local_passphrase(self.root,self.old,self.new,confirmed=True)
        self.assertFalse(result['data_key_rotated'])
        with self.assertRaises(InvalidTag):unlock(self.root/'identity.key',self.old)
        key=unlock(self.root/'identity.key',self.new)
        self.assertEqual(key,self.key)
        v=Vault(self.root/'identity.vault',key)
        self.assertEqual(v.get(self.i)['attributes']['legal_name'],'Synthetic')
        self.assertTrue(OAuthStore(self.root,v).status()['gmail'])
        ExposureLedger(self.root/'exposures.vault',key)
    def test_refusals_preserve_key(self):
        p=self.root/'identity.key';before=p.read_bytes()
        with self.assertRaises(ValueError):change_passphrase(p,self.old,self.new)
        with self.assertRaises(InvalidTag):change_passphrase(p,'wrong-passphrase',self.new,confirmed=True)
        with self.assertRaises(ValueError):change_passphrase(p,self.old,'short',confirmed=True)
        self.assertEqual(p.read_bytes(),before)
        (self.root/'identity.key.rewrap-lock').touch()
        with self.assertRaises(FileExistsError):change_passphrase(p,self.old,self.new,confirmed=True)
        self.assertEqual(p.read_bytes(),before)
    def test_health_and_rotation_guard(self):
        r=health(self.root,date(2026,12,13))
        self.assertEqual(r['databases']['identity.vault'],'sqlite_ok')
        self.assertFalse(r['database_payloads_verified'])
        # New reviews are unavailable before Dec 20, including at these historical snapshots.
        later=45+20+88+15+7+60+16+6
        self.assertEqual(r['stale_procedures'],12+later)
        self.assertEqual(health(self.root,date(2026,12,14))['stale_procedures'],1+later)
        self.assertEqual(health(self.root,date(2026,12,15))['stale_procedures'],later)
        self.assertEqual(health(self.root,date(2026,12,20))['stale_procedures'],192)
        self.assertEqual(health(self.root,date(2027,4,1))['stale_procedures'],283)
        ExposureLedger(self.root/'exposures.vault',self.key)
        with self.assertRaises(ValueError):self.v.rotate(generate_key())
        (self.root/'RECOVERY_REVIEW_REQUIRED').touch()
        with self.assertRaises(ValueError):change_local_passphrase(self.root,self.old,self.new,confirmed=True)

    def test_authenticated_diagnostics_read_only_paused(self):
        from privacy_guardian.maintenance import authenticated_diagnostics
        from privacy_guardian.backup_set import digest
        from privacy_guardian.controls import set_paused
        s=OAuthStore(self.root,self.v)
        s.write('gmail',{'mailbox':'synthetic@example.invalid','credentials':{'token':'synthetic-token'}})
        set_paused(self.root,True,confirmed=True)
        before={n:digest(self.root/n) for n in ('oauth.vault','identity.vault','identity.key')}
        result=authenticated_diagnostics(self.root,self.key)
        self.assertTrue(result['encrypted_payloads_authenticated'])
        self.assertFalse(result['provider_credentials_verified'])
        self.assertEqual(before,{n:digest(self.root/n) for n in before})
        with self.assertRaises(InvalidTag):authenticated_diagnostics(self.root,generate_key())
    def test_dangling_optional_member_rejected(self):
        from privacy_guardian.backup_set import create_backup
        p=self.root/'exposures.vault'
        try:p.symlink_to(self.root/'missing')
        except OSError:self.skipTest('Symlink unavailable')
        with self.assertRaises((ValueError,OSError)):create_backup(self.root,self.root.parent/'unused-backup',self.old)
