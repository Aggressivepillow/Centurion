import tempfile
import unittest
from pathlib import Path
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.first_run import status,initialize,add_owner

class FirstRunTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.core=DesktopCore(Path(t.name))
        self.password='synthetic-test-passphrase-only'
    def test_first_run_and_preservation(self):
        self.assertEqual(status(self.core),'fresh')
        with self.assertRaises(ValueError):initialize(self.core,self.password)
        v=initialize(self.core,self.password,confirmed=True)
        self.assertTrue(self.core.is_paused())
        self.assertEqual(status(self.core),'existing')
        i=add_owner(self.core,v,'Synthetic Owner',confirmed=True)
        self.assertEqual(v.get(i)['authorization'],'self')
        with self.assertRaises(ValueError):add_owner(self.core,v,'Another Synthetic',confirmed=True)
        with self.assertRaises(ValueError):initialize(self.core,self.password,confirmed=True)
        self.assertEqual(v.list_profiles(),[i])
        self.assertEqual(self.core.delivery.list(),[])
    def test_partial_and_recovery_refuse(self):
        self.core.keyfile.write_bytes(b'synthetic-partial')
        self.assertEqual(status(self.core),'recovery_required')
        with self.assertRaises(ValueError):initialize(self.core,self.password,confirmed=True)
        self.assertEqual(self.core.keyfile.read_bytes(),b'synthetic-partial')
        self.core.keyfile.unlink()
        (self.core.root/'RECOVERY_REVIEW_REQUIRED').touch()
        self.assertEqual(status(self.core),'recovery_required')

    def test_residual_data_blocks_both_initialization_paths(self):
        for name in ('exposures.vault','oauth.vault','service-credential.vault','verification-attempts.db','identity.vault-wal','identity.key.rewrap-lock'):
            p=self.core.root/name
            p.write_bytes(b'synthetic-residual')
            with self.subTest(name=name):
                self.assertEqual(status(self.core),'recovery_required')
                with self.assertRaises(ValueError):initialize(self.core,self.password,confirmed=True)
                with self.assertRaises(ValueError):self.core.initialize_vault(self.password)
                self.assertFalse(self.core.keyfile.exists())
                self.assertFalse(self.core.vaultfile.exists())
                self.assertEqual(p.read_bytes(),b'synthetic-residual')
            p.unlink()
        self.assertEqual(status(self.core),'fresh')

    def test_residual_email_history_blocks_initialization(self):
        from uuid import uuid4
        self.core.delivery.reserve(str(uuid4()),'apollo-privacy')
        self.assertEqual(status(self.core),'recovery_required')
        with self.assertRaises(ValueError):self.core.initialize_vault(self.password)
        self.assertFalse(self.core.keyfile.exists())

    def test_unlock_does_not_initialize_missing_metadata(self):
        import sqlite3
        from privacy_guardian.local_keys import create
        create(self.core.keyfile,self.password)
        # sqlite3.Connection's context manager commits/rolls back but does not
        # close the handle. Windows requires explicit closure before cleanup.
        from contextlib import closing
        with closing(sqlite3.connect(self.core.vaultfile)) as db, db:
            db.execute('CREATE TABLE unrelated (id INTEGER)')
        before=self.core.vaultfile.read_bytes()
        with self.assertRaises((ValueError,sqlite3.Error)):self.core.unlock_vault(self.password)
        self.assertEqual(self.core.vaultfile.read_bytes(),before)
        # Also prove that the rejected unlock left no open handle on this fixture.
        self.core.vaultfile.unlink()
        self.assertFalse(self.core.vaultfile.exists())
