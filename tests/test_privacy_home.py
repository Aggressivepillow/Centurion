import tempfile,unittest
from privacy_guardian.privacy_home import snapshot
from privacy_guardian.desktop_core import DesktopCore

class Overview(unittest.TestCase):
    def test_priorities_and_no_identity_leak(self):
        with tempfile.TemporaryDirectory() as t:
            core=DesktopCore(t)
            self.assertEqual(snapshot(core,[],[])[-1],'setup')
            core.initialize_vault('fictional-long-passphrase')
            values=snapshot(core,[],[{'id':'hidden'}])
            self.assertEqual(values[-1],'review');self.assertNotIn('hidden',str(values))
            (core.root/'RECOVERY_REVIEW_REQUIRED').touch()
            row=snapshot(core,[],[])
            self.assertEqual((row[0],row[-1]),('Paused','maintenance'))
