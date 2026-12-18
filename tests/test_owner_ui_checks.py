"""The automated owner checks pass on the current app and fail when behaviour regresses.

Needs a Tk display (a Windows desktop, or Xvfb on Linux) and skips otherwise.
Each run uses its own temporary fictional vault; no network.
"""
import json
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from privacy_guardian import desktop,laws,owner_ui_checks

def display_available():
    try:
        w=tk.Tk();w.destroy();return True
    except tk.TclError:return False

@unittest.skipUnless(display_available(),'No Tk display available')
class OwnerUiChecksTests(unittest.TestCase):
    def test_all_checks_pass_offline_and_results_hold_no_profile_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'results.json'
            summary=owner_ui_checks.run(path)
            failing=[(c['id'],c['status'],c['note']) for c in summary['checks'] if c['status']!='pass']
            self.assertEqual(failing,[])
            self.assertEqual([c['id'] for c in summary['checks']],[cid for cid,_ in owner_ui_checks.CHECKS])
            self.assertEqual((summary['network_attempts'],summary['browser_opens']),(0,0))
            text=path.read_text(encoding='utf-8')
            self.assertEqual(json.loads(text)['format'],'PG-OWNER-UI-CHECKS-1')
            for fictional in ('example.invalid','5555550','Example Street',owner_ui_checks.SECRET):
                self.assertNotIn(fictional,text)
            with self.assertRaises(FileExistsError):owner_ui_checks.run(path)

    def test_browser_open_while_paused_fails_every_check(self):
        import webbrowser
        original=desktop.App.launch
        def leaky(app):
            webbrowser.open('https://example.invalid/')
        desktop.App.launch=leaky
        try:summary=owner_ui_checks.run()
        finally:desktop.App.launch=original
        status={c['id']:c['status'] for c in summary['checks']}
        self.assertEqual(status['Q09'],'fail')
        self.assertEqual(summary['passed'],0)
        self.assertGreaterEqual(summary['browser_opens'],1)

    def test_wrong_letter_deadline_fails_l02_and_blocks_l03(self):
        original=laws.complaint_route
        def changed(key,today=None):
            return dict(original(key,today),deadline_days=30)
        laws.complaint_route=changed
        try:summary=owner_ui_checks.run()
        finally:laws.complaint_route=original
        status={c['id']:c['status'] for c in summary['checks']}
        self.assertEqual((status['L02'],status['L03'],status['Q01']),('fail','blocked','pass'))

if __name__=='__main__':
    unittest.main()
