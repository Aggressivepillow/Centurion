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

    def test_attention_priorities_and_privacy(self):
        from privacy_guardian.privacy_home import attention
        rows = [dict(state=s, profile_id='private') for s in
                ('recurrence','reserved','followup_reserved','manual_review',
                 'delivery_uncertain','smtp_accepted')]
        groups = attention([{'procedure_id':'private'}], rows)
        self.assertEqual([g[0] for g in groups], [3,1,1,1,1])
        self.assertEqual(groups[0][1], 'Unconfirmed delivery')
        self.assertEqual(groups[3][-1], 'requests')
        self.assertNotIn('private', str(groups))
        self.assertEqual(attention([], []), [])

    def test_recovery_overrides_due_work(self):
        with tempfile.TemporaryDirectory() as t:
            core = DesktopCore(t)
            core.initialize_vault('fictional-long-passphrase')
            rows = [{'state':'recurrence'}]
            self.assertEqual(snapshot(core, [], rows)[3], 'Possible return (1)')
            (core.root/'RECOVERY_REVIEW_REQUIRED').touch()
            self.assertEqual(snapshot(core, [], rows)[-1], 'maintenance')

    def test_key_alert_comes_before_reviews_but_not_recovery(self):
        with tempfile.TemporaryDirectory() as t:
            core = DesktopCore(t)
            core.initialize_vault('fictional-long-passphrase')
            rows = [{'state':'recurrence'}]
            self.assertEqual(snapshot(core, [], rows, 'Daily runs have stopped.')[2:], ('1', 'Daily runs have stopped.', 'key'))
            (core.root/'RECOVERY_REVIEW_REQUIRED').touch()
            self.assertEqual(snapshot(core, [], rows, 'Daily runs have stopped.')[-1], 'maintenance')

    def test_key_alert_offers_renewal_on_home(self):
        import gc
        import tkinter as tk
        from unittest import mock
        from privacy_guardian.desktop import App
        try:
            window = tk.Tk()
        except tk.TclError:
            self.skipTest('Tk display unavailable')
        self.addCleanup(gc.collect)
        self.addCleanup(window.destroy)
        with tempfile.TemporaryDirectory() as folder:
            core = DesktopCore(folder)
            core.initialize_vault('fictional-long-passphrase')
            app = App(window, core)
            with mock.patch('privacy_guardian.automation_dashboard.key_alert', return_value='Daily runs stop today.'):
                app.refresh_due()
            self.assertEqual(app.overview.hint.cget('text'), 'Daily runs stop today.')
            self.assertEqual(app.overview.next.cget('text'), 'Renew key')
            with mock.patch.object(app, 'enroll_service_key') as enroll:
                app.overview.next.invoke()
            enroll.assert_called_once_with()
            self.assertNotEqual(app.overview.next.cget('text'), 'Renew key')

    def test_attention_opens_delivery_without_modifying_it(self):
        import gc
        import tkinter as tk
        from tkinter import ttk
        from privacy_guardian.desktop import App
        try:
            window = tk.Tk()
        except tk.TclError:
            self.skipTest('Tk display unavailable')
        self.addCleanup(gc.collect)
        self.addCleanup(window.destroy)
        with tempfile.TemporaryDirectory() as folder:
            core = DesktopCore(folder)
            vault = core.initialize_vault('fictional-long-passphrase')
            pid = vault.put({'legal_name':'Fictional Owner'}, 'self')
            core.delivery.reserve(pid, 'apollo-privacy')
            before = core.delivery.list()
            app = App(window, core)
            app.refresh_due()
            self.assertEqual(app.overview.next.cget('text'), 'Needs attention')
            app.overview.next.invoke()
            dialog = next(w for w in window.winfo_children()
                          if isinstance(w, tk.Toplevel) and w.title() == 'Needs attention')
            buttons = [w for frame in dialog.winfo_children() for w in frame.winfo_children()
                       if isinstance(w, ttk.Button) and w.cget('text') == 'View ledger']
            self.assertEqual(len(buttons), 1)
            buttons[0].invoke()
            self.assertEqual(app.active_page, 'delivery')
            self.assertEqual(core.delivery.list(), before)
