"""Opt-in count-only reminders after locked review."""
import tempfile
import unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from privacy_guardian.monitor import write_status
from privacy_guardian.review_notify import notify_after_review,should_notify,message,STATE
from privacy_guardian.synthetic_fixture import create_review_fixture

# The fixture dates its requests from the real clock, so a fixed date here would stop matching.
T0=datetime.now(timezone.utc).replace(microsecond=0)

class ReviewNotifyTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name).resolve()/'PG-test-notify';create_review_fixture(self.root)
        self.shown=[]
    def run_once(self,now):
        return notify_after_review(self.root,write_status(self.root,now),now=now,show=self.shown.append)

    def test_rate_limited_counts_only(self):
        self.assertTrue(self.run_once(T0))
        self.assertIn('2 item(s) due',self.shown[0]);self.assertIn('Nothing was sent',self.shown[0])
        self.assertFalse(self.run_once(T0+timedelta(hours=1)))
        self.assertFalse(self.run_once(T0+timedelta(hours=23)))
        self.assertTrue(self.run_once(T0+timedelta(hours=24,minutes=1)))
        self.assertEqual(len(self.shown),2)
        # Message carries only aggregate counts: no procedure or profile identifiers.
        for text in self.shown:
            for secret in ('peopleconnect','apollo','00000000-0000-4000-8000-000000000001'):self.assertNotIn(secret,text)

    def test_rises_notify_and_zero_or_failure_never(self):
        self.assertTrue(should_notify({'total':1,'notified_at':T0.isoformat()},2,T0+timedelta(minutes=5)))
        self.assertFalse(should_notify({},0,T0));self.assertFalse(should_notify({},None,T0))
        self.assertFalse(notify_after_review(self.root,{'status':'unavailable','mode':'local_review_only','total':5},now=T0,show=self.shown.append))
        self.assertFalse(notify_after_review(self.root,{'status':'ok','mode':'other','total':5},now=T0,show=self.shown.append))
        self.assertEqual(self.shown,[])

    def test_corrupt_state_treated_as_new(self):
        (self.root/STATE).write_text('{bad',encoding='utf-8')
        self.assertTrue(self.run_once(T0))

    def test_message_format(self):
        self.assertEqual(message({'total':3,'manual_due':1,'delivery_review':2}),'3 item(s) due in Centurion: 1 manual request review(s), 2 email request review(s). Open the app to review. Nothing was sent.')

    def test_reminder_window_closes_itself(self):
        import tkinter as tk
        try:tk.Tk().destroy()
        except tk.TclError:self.skipTest('No Tk display')
        from privacy_guardian.review_notify import show_window
        show_window('2 item(s) due',seconds=0)

if __name__=='__main__':
    unittest.main()
