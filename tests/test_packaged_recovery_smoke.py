import unittest
from privacy_guardian.packaged_recovery_smoke import run

class PackagedRecoverySmokeTests(unittest.TestCase):
    def test_synthetic_recovery(self):
        self.assertTrue(run())
