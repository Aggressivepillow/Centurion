"""Synthetic backup/recovery regression for the full profile editor.

Edits made with Vault.edit_profile_fields must be captured by a later
authenticated backup, must not alter earlier backups, must keep the profile
UUID and unrelated profiles intact, must not touch operational request
ledgers, and must stay refused inside an inspection-only recovery copy.
Fictional data and example.invalid contacts only; no network access.
"""
import tempfile
import unittest
from datetime import datetime,timezone
from pathlib import Path
from privacy_guardian.backup_set import create_backup,verify_backup,recover_inspection,digest
from privacy_guardian.controls import set_paused,require_running
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.local_keys import unlock
from privacy_guardian.migration_inventory import logical_digest
from privacy_guardian.vault import Vault

LEDGERS=('registry.db','operations.db','delivery.db')

class ProfileEditBackupTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.base=Path(t.name);self.root=self.base/'live'
        self.secret='synthetic-profile-edit-backup-passphrase'
        self.c=DesktopCore(self.root)
        self.v=self.c.initialize_vault(self.secret)
        self.i=self.v.put({'legal_name':'Fictional Editor Subject','emails':'before@example.invalid','usernames':['fictional.before']},'self')
        self.other=self.v.put({'legal_name':'Unrelated Fictional Profile','emails':['other@example.invalid']},'self')
        now=datetime(2026,12,16,tzinfo=timezone.utc)
        self.c.operations.start('peopleconnect-suppression',now=now)
        self.c.delivery.reserve(self.i,'apollo-privacy',now=now)
        set_paused(self.root,True,confirmed=True)
        self.original=self.v.get(self.i);self.other_original=self.v.get(self.other)

    def open(self,root):
        return Vault(Path(root)/'identity.vault',unlock(Path(root)/'identity.key',self.secret))

    def test_backup_captures_edit_without_rewriting_history_or_earlier_backup(self):
        before_backup=self.base/'before-edit'
        create_backup(self.root,before_backup,self.secret,include_operations=True)
        ledgers={n:logical_digest(self.root/n) for n in LEDGERS}
        changes={'legal_name':['Edited Fictional Subject'],'emails':['after@example.invalid','second@example.invalid'],'usernames':[],'websites':['https://example.invalid']}
        self.v.edit_profile_fields(self.i,changes,confirmed=True,same_subject=True,expected=self.original)
        # Editing must not rewrite operational request/delivery history.
        self.assertEqual(ledgers,{n:logical_digest(self.root/n) for n in LEDGERS})
        earlier={n:digest(before_backup/n) for n in ('identity.vault','identity.key')}
        after_backup=self.base/'after-edit'
        result=create_backup(self.root,after_backup,self.secret,include_operations=True)
        self.assertTrue(result['manifest_authenticated'])
        self.assertEqual(verify_backup(after_backup,self.secret),result)
        # The earlier backup is untouched and still describes the pre-edit record.
        self.assertEqual(earlier,{n:digest(before_backup/n) for n in ('identity.vault','identity.key')})
        verify_backup(before_backup,self.secret)
        for backup,expected in ((before_backup,self.original),(after_backup,None)):
            recovered=self.base/('inspect-'+backup.name)
            info=recover_inspection(backup,recovered,self.secret)
            self.assertEqual(info['mode'],'inspection_only')
            with self.assertRaises(ValueError):require_running(recovered)
            vault=self.open(recovered)
            self.assertEqual(set(vault.list_profiles()),{self.i,self.other})
            self.assertEqual(vault.get(self.other),self.other_original)
            record=vault.get(self.i)
            if expected is not None:
                self.assertEqual(record,expected)
                continue
            attrs=record['attributes']
            self.assertEqual(attrs['legal_name'],'Edited Fictional Subject')
            self.assertEqual(attrs['emails'],['after@example.invalid','second@example.invalid'])
            self.assertEqual(attrs['websites'],['https://example.invalid'])
            self.assertNotIn('usernames',attrs)
            self.assertEqual(record['authorization'],'self')
            for n in LEDGERS:self.assertEqual(ledgers[n],logical_digest(recovered/n))
            # Encrypted at rest in the backup copy as well.
            raw=(after_backup/'identity.vault').read_bytes()
            for value in ('Edited Fictional Subject','after@example.invalid','second@example.invalid'):
                self.assertNotIn(value.encode(),raw)
            # Inspection-only recovery refuses further edits even when paused.
            set_paused(recovered,True,confirmed=True)
            with self.assertRaises(ValueError):
                vault.edit_profile_fields(self.i,{'emails':['blocked@example.invalid']},confirmed=True,same_subject=True,expected=record)
            self.assertEqual(vault.get(self.i),record)

    def test_tampered_post_edit_backup_rejected(self):
        self.v.edit_profile_fields(self.i,{'emails':['after@example.invalid']},confirmed=True,same_subject=True,expected=self.original)
        backup=self.base/'tamper'
        create_backup(self.root,backup,self.secret)
        data=bytearray((backup/'identity.vault').read_bytes());data[-1]^=1
        (backup/'identity.vault').write_bytes(bytes(data))
        with self.assertRaises(ValueError):verify_backup(backup,self.secret)
        with self.assertRaises(ValueError):recover_inspection(backup,self.base/'tamper-inspect',self.secret)
        self.assertFalse((self.base/'tamper-inspect').exists())

if __name__=='__main__':
    unittest.main()
