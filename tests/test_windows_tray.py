from pathlib import Path
import tempfile,unittest,sys
from unittest.mock import Mock,patch
from privacy_guardian.windows_tray import hide,long_path,shortcut

class DesktopIntegration(unittest.TestCase):
    def test_restore_and_fallback(self):
        a=Mock(tray_icon=None);a.w.grab_current.return_value=None;a.w.winfo_children.return_value=[]
        icon=Mock(restore=False)
        with patch('privacy_guardian.windows_tray.messagebox.showerror') as error:
            hide(a,Mock(side_effect=OSError()))
            error.assert_called_once();a.w.withdraw.assert_not_called()
        hide(a,lambda w:icon);a.w.withdraw.assert_called_once()
        icon.restore=True;a.w.after.call_args.args[1]()
        icon.close.assert_called_once();a.w.deiconify.assert_called_once()
    def test_requires_confirmation(self):
        with self.assertRaises(ValueError):shortcut(Path('Start Centurion.cmd'),'enable')
    @unittest.skipUnless(sys.platform=='win32','Windows shortcut')
    def test_shortcut_round_trip_without_registration(self):
        with tempfile.TemporaryDirectory() as t:
            folder=Path(t);launcher=folder/'Start Centurion.cmd';launcher.touch()
            def change(action):return shortcut(launcher,action,confirmed=True,test_folder=folder)
            self.assertEqual(change('status'),'disabled')
            self.assertEqual(change('enable'),'enabled')
            self.assertEqual(change('disable'),'disabled')
            other=folder/'Centurion.lnk';other.write_bytes(b'unrelated')
            with self.assertRaises(Exception):change('disable')
            self.assertEqual(other.read_bytes(),b'unrelated')
    @unittest.skipUnless(sys.platform=='win32','Windows short names')
    def test_short_folder_name_matches_its_own_shortcut(self):
        """A launcher reached through an 8.3 name (AGGRES~1) must recognise the shortcut it created."""
        import ctypes
        with tempfile.TemporaryDirectory() as t:
            folder=long_path(Path(t))/'Folder with a long name';folder.mkdir()
            launcher=folder/'Start Centurion.cmd';launcher.touch()
            text=ctypes.create_unicode_buffer(32768)
            self.assertTrue(ctypes.windll.kernel32.GetShortPathNameW(str(folder),text,len(text)))
            short=Path(text.value)/launcher.name
            if short==launcher:self.skipTest('This drive has no short names')
            self.assertEqual(long_path(short),launcher)
            for path,action,state in ((short,'enable','enabled'),(short,'status','enabled'),(launcher,'status','enabled'),(short,'disable','disabled')):
                self.assertEqual(shortcut(path,action,confirmed=True,test_folder=folder),state)
