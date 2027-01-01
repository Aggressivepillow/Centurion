"""Phase 5 automation dashboard: read-only summary of what ran, what waits on the owner and what is due."""
import json
import tempfile
import tkinter as tk
import unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from unittest import mock
from tkinter import ttk
from privacy_guardian import automation_dashboard as dash
from privacy_guardian.controls import set_paused
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.google_oauth import SCOPES,TOKEN
from privacy_guardian.oauth_store import OAuthStore
from privacy_guardian.service_credentials import enroll as enroll_key
from tests.test_service_review import Fake

class DashboardTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name).resolve();self.c=DesktopCore(self.root);self.secret='synthetic-dashboard-passphrase'
        self.v=self.c.initialize_vault(self.secret)
        self.attrs={'legal_name':'Fictional Dashboard Person','emails':'dash@example.invalid','phones':'5555550100'}
        self.i=self.v.put(self.attrs,'self');self.now=datetime.now(timezone.utc)
    def status(self,name,data):(self.root/name).write_text(json.dumps(data))
    def whats(self):return [r['what'] for r in dash.waiting(self.root,self.v,self.c,backend=Fake)]

    def test_empty_install_shows_everything_off_and_nothing_waiting(self):
        ran=dash.ran(self.root)
        self.assertEqual([r['result'] for r in ran],['Off']*len(dash.JOBS))
        self.assertEqual(self.whats(),[]);self.assertEqual(dash.due(self.root,self.v,self.c),[])
        s=dash.summary(self.root,self.v,self.c,backend=Fake)
        self.assertNotIn('%',json.dumps(s));self.assertNotIn('score',json.dumps(s).casefold())

    def test_last_run_results_and_late_jobs(self):
        (self.root/'inbox-auto.json').write_text('{}')
        self.status('inbox-auto-status.json',{'status':'ok','checked_at':self.now.isoformat(),'recorded':2,'needs_owner':1,'links_opened':0})
        (self.root/'recheck.json').write_text('{}')
        self.status('recheck-status.json',{'status':'ok','checked_at':(self.now-timedelta(days=5)).isoformat(),'checked':0})
        self.status('auto-send-status.json',{'status':'unavailable','checked_at':self.now.isoformat()})
        rows={r['job']:r for r in dash.ran(self.root,now=self.now)}
        self.assertEqual(rows['Inbox handling']['result'],'OK: 2 replies recorded, 1 need you');self.assertFalse(rows['Inbox handling']['late'])
        self.assertEqual(rows['Monthly re-checks']['result'],'OK: nothing to do');self.assertTrue(rows['Monthly re-checks']['late'])
        self.assertTrue(rows['Automatic email requests']['result'].startswith('Did not run'))
        self.assertIn('Monthly re-checks has not run recently',self.whats())

    def test_owner_actions_are_listed(self):
        (self.root/'inbox-auto.json').write_text('{}')
        w=self.whats()
        self.assertIn('Local review key not set up',w);self.assertIn('Gmail not connected',w)
        enroll_key(self.root,self.secret,confirmed=True,now=self.now-timedelta(days=25),backend=Fake)
        self.assertTrue(any(x.startswith('Local review key expires') for x in self.whats()))
        OAuthStore(self.root,self.v).write('gmail',{'mailbox':'m@example.invalid','credentials':{'scopes':SCOPES,'token_uri':TOKEN,'token':'t'}})
        self.assertNotIn('Gmail not connected',self.whats())
        set_paused(self.root,True,confirmed=True)
        self.assertEqual(self.whats()[0],'External actions are paused')

    def test_key_alert_warns_before_and_after_daily_runs_stop(self):
        def alert(days):return dash.key_alert(self.root,now=start+timedelta(days=days),backend=Fake)
        start=self.now-timedelta(days=1)
        enroll_key(self.root,self.secret,confirmed=True,now=start,backend=Fake)
        self.assertIsNone(alert(29))  # no daily run is turned on
        self.status('auto-send-approvals.json',{'format':'PG-AUTO-SEND-1','approvals':[],'mac':''})
        self.assertIsNone(alert(29))  # nothing left to send
        (self.root/'inbox-auto.json').write_text('{}')
        self.assertIsNone(alert(10))
        self.assertIn('stop in 5 days',alert(24.5));self.assertIn('stop in 1 day.',alert(28.5));self.assertIn('stop today',alert(29.5))
        self.assertIn('have stopped',alert(31))
        set_paused(self.root,True,confirmed=True);self.assertIsNone(alert(31))

    def test_key_alert_ignores_a_key_that_was_never_set_up(self):
        (self.root/'inbox-auto.json').write_text('{}')
        self.assertIsNone(dash.key_alert(self.root,backend=Fake))

    def test_tracker_items_from_phases_2_and_4(self):
        req=self.c.delivery.reserve(self.i,'apollo-privacy',message_id='<dash@example.invalid>')
        self.c.delivery.finish(req,'smtp_accepted');self.c.delivery.review(req,'manual_review',attested=True)
        with self.c.delivery.connect() as db:
            db.execute('CREATE TABLE inbox_findings(key TEXT PRIMARY KEY, request_id TEXT NOT NULL, category TEXT NOT NULL, authenticated INTEGER NOT NULL, action TEXT NOT NULL, seen TEXT NOT NULL)')
            db.execute('INSERT INTO inbox_findings VALUES (?,?,?,?,?,?)',('k',req,'ambiguous',1,'owner_unclear',self.now.isoformat()))
            db.execute('CREATE TABLE listing_rechecks(id INTEGER PRIMARY KEY, exposure_id TEXT NOT NULL, checked TEXT NOT NULL, result TEXT NOT NULL, http_status INTEGER)')
            db.execute("INSERT INTO listing_rechecks(exposure_id,checked,result,http_status) VALUES ('e1','t','still_gone',404),('e1','t2','may_be_back',200),('e2','t','still_gone',404)")
        w=self.whats()
        self.assertIn('1 broker reply needs you',w);self.assertNotIn('1 listing may be back',w)  # orphaned hint has no actionable listing
        self.assertIn('1 email request needs review',w)

    def test_due_list_is_sorted_and_marks_overdue(self):
        self.c.operations.start('atdata-optout');self.c.operations.record('atdata-optout','record_submitted',attested=True)
        req=self.c.delivery.reserve(self.i,'apollo-privacy',message_id='<due@example.invalid>');self.c.delivery.finish(req,'smtp_accepted')
        self.assertEqual(dash.due(self.root,self.v,self.c,now=self.now),[])  # both due in 14 days, outside a 13-day look
        rows=dash.due(self.root,self.v,self.c,now=self.now+timedelta(days=15))
        self.assertEqual(len(rows),2);self.assertTrue(all(r['overdue'] for r in rows))
        self.assertEqual(rows,sorted(rows,key=lambda r:r['when']))
        self.assertIn('AtData',{r['who'] for r in rows})

class DashboardUiTests(unittest.TestCase):
    def test_close_cancels_pending_layout_and_poll(self):
        from privacy_guardian import desktop
        try:window=tk.Tk()
        except tk.TclError as e:raise unittest.SkipTest('No Tk display: '+str(e))
        with tempfile.TemporaryDirectory() as root:
            try:
                app=desktop.App(window,DesktopCore(Path(root)))
                app.schedule_fit()
                pending=set(window.tk.call('after','info'))
                self.assertIn(app._poll_id,pending);self.assertIn(app._fit_id,pending)
                layouts={token for token in pending if 'initial_layout' in str(window.tk.call('after','info',token))}
                self.assertTrue(layouts)
                owned=layouts|{app._poll_id,app._fit_id}
            finally:window.destroy()
            self.assertFalse(owned.intersection(window.tk.call('after','info')))

    def test_inbox_command_opens_review_queue(self):
        from privacy_guardian import desktop
        try:window=tk.Tk()
        except tk.TclError as e:raise unittest.SkipTest(str(e))
        self.addCleanup(window.destroy)
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        core=DesktopCore(Path(t.name));v=core.initialize_vault('synthetic-inbox-ui-passphrase')
        app=desktop.App(window,core)
        with mock.patch.object(app,'with_vault',side_effect=lambda fn:fn(v)),mock.patch.object(window,'wait_window') as wait:
            app.automatic_inbox_handling()
            wait.assert_called_once()
            self.assertEqual(wait.call_args.args[0].title(),'Automatic inbox handling')

    def test_dashboard_window_opens_with_three_lists(self):
        from privacy_guardian import desktop
        try:window=tk.Tk()
        except tk.TclError as e:raise unittest.SkipTest('No Tk display: '+str(e))
        self.addCleanup(window.destroy)
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        core=DesktopCore(Path(t.name)/'active');core.initialize_vault('synthetic-dashboard-ui-passphrase')
        app=desktop.App(window,core)
        with mock.patch.object(app,'ask_secret',return_value='synthetic-dashboard-ui-passphrase'),mock.patch.object(window,'wait_window'):
            buttons=[]
            def walk(w):
                for c in w.winfo_children():
                    yield c;yield from walk(c)
            buttons=[w for w in walk(app.profiles) if isinstance(w,ttk.Button) and w.cget('text')=='Activity']
            self.assertEqual(len(buttons),1);buttons[0].invoke()
        d=[w for w in window.winfo_children() if isinstance(w,tk.Toplevel) and w.title()=='Automation dashboard']
        self.assertEqual(len(d),1)
        trees=[w for w in walk(d[0]) if isinstance(w,ttk.Treeview)]
        self.assertEqual(len(trees),3)
        window.update()
        self.assertEqual((trees[1].get_children(),trees[1].note.cget('text'),trees[1].note.winfo_manager()),((),'Nothing right now.','place'))

if __name__=='__main__':unittest.main()
