import tempfile
import unittest
import subprocess
import sys
from pathlib import Path
from privacy_guardian.review_lock import exclusive,ReviewBusy

class ReviewLockTests(unittest.TestCase):
    def test_cross_process_and_exception_release(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            script="from privacy_guardian.review_lock import exclusive,ReviewBusy; import sys\ntry:\n with exclusive(sys.argv[1],'locked'): pass\nexcept ReviewBusy: sys.exit(7)"
            with exclusive(root,'locked'):
                self.assertEqual(subprocess.run([sys.executable,'-c',script,t],timeout=10).returncode,7)
                with exclusive(root,'interactive'):pass
            self.assertEqual(subprocess.run([sys.executable,'-c',script,t],timeout=10).returncode,0)
            with self.assertRaises(RuntimeError):
                with exclusive(root,'locked'):raise RuntimeError('synthetic interruption')
            with exclusive(root,'locked'):pass
            self.assertEqual((root/'.review-locked.lock').stat().st_size,0)

    def test_reject_link(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);target=root/'target';target.touch()
            try:(root/'.review-locked.lock').symlink_to(target)
            except (OSError,NotImplementedError):self.skipTest('Symlinks unavailable')
            with self.assertRaises(ValueError):
                with exclusive(root,'locked'):self.fail()
