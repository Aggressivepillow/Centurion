import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
from privacy_guardian.update_watch import Watch,describe
from privacy_guardian.controls import set_paused

class WatchTests(unittest.TestCase):
    def test_session(self):
        with tempfile.TemporaryDirectory() as t,patch('privacy_guardian.update_watch.check',return_value={'status':'no_newer_release'}) as check:
            w=Watch(Path(t))
            w.poll();check.assert_not_called()
            with self.assertRaises(ValueError):w.toggle()
            w.toggle(confirmed=True)
            set_paused(t,True,confirmed=True);w.poll();check.assert_not_called()
            set_paused(t,False,confirmed=True);w.poll();w.worker.join()
            self.assertEqual(w.poll(),'no newer release')
            w.poll();check.assert_called_once()
            w.toggle();self.assertFalse(w.enabled)
            other=Watch(Path(t));other.toggle(confirmed=True)
            self.assertIn('Already checked',other.poll());check.assert_called_once()
    def test_build_comparison(self):
        result={'status':'one_folder_build_published','latest':'build-123456789abc'}
        self.assertIn('Running',describe(result,Path('123456789abc/tools/overwatch.ps1')))
        self.assertIn('Different',describe(result,Path('abcdef123456/tools/overwatch.ps1')))
