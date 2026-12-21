from pathlib import Path
import tempfile,unittest,sys
from unittest.mock import Mock,patch
from privacy_guardian.windows_tray import hide,shortcut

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
