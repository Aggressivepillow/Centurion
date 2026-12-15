import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.backup_set import create_backup,verify_backup,recover_inspection,digest
from privacy_guardian.migration_inventory import logical_digest
from privacy_guardian.controls import require_running

class OperationalBackupTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.base=Path(t.name)
        self.root=self.base/'live';self.c=DesktopCore(self.root)
        self.secret='synthetic-operational-backup-passphrase'
        self.v=self.c.initialize_vault(self.secret)
        self.i=self.v.put({'legal_name':'Synthetic Owner'},'self')
        self.now=datetime(2026,12,15,tzinfo=timezone.utc)
        self.c.operations.start('peopleconnect-suppression',now=self.now)
        self.c.delivery.reserve(self.i,'apollo-privacy',now=self.now)
        self.names={'registry.db','operations.db','delivery.db'}
    def test_opt_in_preserves_operational_history(self):
        before={n:digest(self.root/n) for n in self.names}
        backup=self.base/'backup';recovered=self.base/'inspection'
        result=create_backup(self.root,backup,self.secret,include_operations=True)
        self.assertEqual(result['format'],'PG-BACKUP-3')
        self.assertTrue(result['manifest_authenticated'])
        self.assertTrue(self.names<=set(result['files']))
        self.assertEqual(verify_backup(backup,self.secret),result)
        info=recover_inspection(backup,recovered,self.secret)
        self.assertEqual(info['mode'],'inspection_only')
        self.assertTrue((recovered/'RECOVERY_REVIEW_REQUIRED').is_file())
        with self.assertRaises(ValueError):require_running(recovered)
        for n in self.names:self.assertEqual(logical_digest(self.root/n),logical_digest(recovered/n))
        self.assertEqual(before,{n:digest(self.root/n) for n in self.names})
        self.assertFalse((recovered/'oauth.vault').exists())
        self.assertFalse((recovered/'service-credential.vault').exists())
    def test_default_excludes_operations(self):
        info=create_backup(self.root,self.base/'default',self.secret)
        self.assertEqual(info['format'],'PG-BACKUP-2')
        self.assertFalse(self.names & set(info['files']))
    def test_missing_required_or_sidecar_rejects(self):
        p=self.root/'operations.db-journal';p.touch()
        with self.assertRaises(ValueError):create_backup(self.root,self.base/'rejected',self.secret,include_operations=True)
        p.unlink()
        (self.root/'operations.db').unlink()
        with self.assertRaises(ValueError):create_backup(self.root,self.base/'rejected',self.secret,include_operations=True)
        self.assertFalse((self.base/'rejected').exists())
    def test_tampered_operational_member_rejected(self):
        backup=self.base/'backup'
        create_backup(self.root,backup,self.secret,include_operations=True)
        with (backup/'delivery.db').open('ab') as f:f.write(b'tampered')
        with self.assertRaises(ValueError):recover_inspection(backup,self.base/'inspection',self.secret)
        self.assertFalse((self.base/'inspection').exists())
