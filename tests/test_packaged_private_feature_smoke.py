import unittest
from privacy_guardian.packaged_private_feature_smoke import run

class PackagedPrivateFeatureSmokeTests(unittest.TestCase):
    def test_cross_feature_recovery(self):
        self.assertTrue(run())
