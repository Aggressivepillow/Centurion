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
