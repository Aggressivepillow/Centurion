"""The data folder copy, on fictional files with a fake Windows credential protector."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from privacy_guardian import data_location as dl
from privacy_guardian import scheduled_discovery, service_credentials
from privacy_guardian.controls import RETIRED, migration_blocked


class FakeProtector:
    def protect(self, data, entropy):
        return entropy + data

    def unprotect(self, blob, entropy):
        if not blob.startswith(entropy):
            raise ValueError('wrong folder')
        return blob[len(entropy):]


class MoveTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        self.old = self.base / '.privacy-guardian'
        self.new = self.base / 'Documents' / dl.FOLDER
        self.new.parent.mkdir()
        self.record = self.base / 'local' / dl.POINTER
        self.record.parent.mkdir()
        for target, value in (('legacy_root', lambda: self.old), ('_record', lambda: self.record)):
            patcher = patch.object(dl, target, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        env = patch.dict(os.environ, {'LOCALAPPDATA': str(self.base / 'appdata'), 'OneDrive': '', 'OneDriveConsumer': '', 'OneDriveCommercial': ''})
        env.start()
        self.addCleanup(env.stop)

    def vault(self):
        (self.old / 'sub').mkdir(parents=True)
        (self.old / 'identity.key').write_bytes(b'fictional key')
        (self.old / 'identity.vault').write_bytes(b'fictional vault')
        (self.old / 'sub' / 'note.json').write_text('{}')

    def move(self, target=None):
        return dl.move(target or self.new, confirmed=True, backend=FakeProtector())

    def test_copies_everything_switches_and_retires_the_old_copy(self):
        self.vault()
        result = self.move()
        self.assertEqual(result['status'], 'moved')
        self.assertEqual(dl.data_root(), self.new)
        for name in ('identity.key', 'identity.vault', 'sub/note.json'):
            self.assertEqual((self.new / name).read_bytes(), (self.old / name).read_bytes())
        self.assertTrue(migration_blocked(self.old))
        self.assertFalse((self.new / RETIRED).exists())
        self.assertEqual(self.move()['status'], 'already')

    def test_credentials_are_wrapped_again_for_the_new_folder(self):
        self.vault()
        backend = FakeProtector()
        pairs = ((service_credentials.NAME, service_credentials.context), (scheduled_discovery.NAME, scheduled_discovery.context))
        for name, context in pairs:
            (self.old / name).write_bytes(backend.protect(b'fictional secret', context(self.old)))
        self.assertEqual(self.move()['dropped'], [])
        for name, context in pairs:
            self.assertEqual(backend.unprotect((self.new / name).read_bytes(), context(self.new)), b'fictional secret')

    def test_unreadable_credential_is_dropped_and_reported(self):
        self.vault()
        (self.old / service_credentials.NAME).write_bytes(b'someone else')
        self.assertEqual(self.move()['dropped'], [service_credentials.NAME])
        self.assertFalse((self.new / service_credentials.NAME).exists())
        self.assertTrue((self.old / service_credentials.NAME).exists())

    def test_existing_destination_and_bad_copy_change_nothing(self):
        self.vault()
        self.new.mkdir()
        with self.assertRaises(ValueError):
            self.move()
        self.new.rmdir()

        def damaged(source, destination):
            Path(destination).mkdir()
        with patch.object(dl.shutil, 'copytree', damaged), self.assertRaises(ValueError):
            self.move()
        self.assertEqual(list(self.new.parent.iterdir()), [])
        self.assertFalse(self.record.exists())
        self.assertFalse(migration_blocked(self.old))
        self.assertEqual(dl.data_root(), self.old)

    def test_failure_to_record_the_new_folder_leaves_no_copy_behind(self):
        self.vault()
        with patch.object(Path, 'replace', side_effect=OSError('fictional')), self.assertRaises(OSError):
            self.move()
        self.assertFalse(self.new.exists())
        self.assertFalse(migration_blocked(self.old))
        self.assertEqual(self.move()['status'], 'moved')

    def test_onedrive_keeps_data_where_it_is(self):
        self.vault()
        result = self.move(self.base / 'OneDrive' / 'Documents' / dl.FOLDER)
        self.assertEqual(result['status'], 'synced')
        self.assertFalse(self.record.exists())
        self.assertEqual(dl.data_root(), self.old)

    def test_first_install_starts_in_documents_without_retiring(self):
        self.assertEqual(self.move()['status'], 'moved')
        self.assertEqual(dl.data_root(), self.new)
        self.assertFalse(migration_blocked(self.old))

    def test_missing_moved_folder_never_falls_back_to_the_old_copy(self):
        self.vault()
        self.move()
        self.new.rename(self.base / 'elsewhere')
        with self.assertRaises(ValueError):
            dl.data_root()

    def test_needs_confirmation(self):
        with self.assertRaises(ValueError):
            dl.move(self.new)


if __name__ == '__main__':
    unittest.main()
