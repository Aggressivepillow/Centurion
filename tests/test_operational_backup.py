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

    def test_recovery_comparison_is_read_only_and_never_authorizes(self):
        from privacy_guardian.recovery_comparison import compare_recovery
        backup=self.base/'backup'
        info=create_backup(self.root,backup,self.secret,include_operations=True)
        before={n:digest(self.root/n) for n in info['files']}
        saved={n:digest(backup/n) for n in info['files']}
        result=compare_recovery(backup,self.root,self.secret,self.secret)
        self.assertFalse(result['activation_authorized'])
        self.assertTrue(result['current_consent_review_required'])
        self.assertTrue(result['request_reconciliation_required'])
        for n in self.names:self.assertEqual(result['members'][n],'unchanged')
        self.assertEqual(before,{n:digest(self.root/n) for n in info['files']})
        self.assertEqual(saved,{n:digest(backup/n) for n in info['files']})
        self.v.put({'legal_name':'Second Synthetic Owner'},'self')
        result=compare_recovery(backup,self.root,self.secret,self.secret)
        self.assertTrue(result['differences_detected'])
        self.assertEqual(result['members']['identity.vault'],'different')
        self.assertFalse(result['activation_authorized'])
    def test_comparison_rejects_legacy_and_inspection_reference(self):
        from privacy_guardian.recovery_comparison import compare_recovery
        legacy=self.base/'legacy'
        create_backup(self.root,legacy,self.secret)
        with self.assertRaises(ValueError):compare_recovery(legacy,self.root,self.secret,self.secret)
        backup=self.base/'backup'
        create_backup(self.root,backup,self.secret,include_operations=True)
        recovered=self.base/'inspection'
        recover_inspection(backup,recovered,self.secret)
        with self.assertRaises(ValueError):compare_recovery(backup,recovered,self.secret,self.secret)
        with self.assertRaises(ValueError):compare_recovery(backup,backup,self.secret,self.secret)
        (self.root/'delivery.db-wal').touch()
        with self.assertRaises(ValueError):compare_recovery(backup,self.root,self.secret,self.secret)

    def test_desktop_comparison_requires_pause_and_confirmation(self):
        from unittest.mock import patch
        backup=self.base/'backup'
        create_backup(self.root,backup,self.secret,include_operations=True)
        compare=self.c.compare_operational_backup
        with self.assertRaises(ValueError):compare(backup,self.secret,self.secret,confirmed=True)
        self.c.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):compare(backup,self.secret,self.secret)
        result=compare(backup,self.secret,self.secret,confirmed=True)
        self.assertFalse(result['activation_authorized'])
        self.assertTrue(result['current_consent_review_required'])
        self.assertTrue(self.c.is_paused())
        with patch('privacy_guardian.recovery_comparison.compare_recovery',return_value=result),patch.object(self.c,'is_paused',side_effect=[True,False]):
            with self.assertRaises(ValueError):compare(backup,self.secret,self.secret,confirmed=True)
