import tempfile
import tkinter as tk
import unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch
from privacy_guardian import representative_cases as cases
from privacy_guardian.provider_history import record_consent
from privacy_guardian.profile_progress import progress
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key

class ProgressTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.core=DesktopCore(Path(t.name));self.v=Vault(self.core.root/'identity.vault',generate_key())
        self.attrs={'legal_name':'Synthetic Person','emails':'private@example.invalid','phones':'5555550100'}
        self.i=self.v.put(self.attrs,'self');self.now=datetime.now(timezone.utc)

    def test_sources_deadlines_and_isolation(self):
        c=self.core;v=self.v;then=self.now-timedelta(days=16)
        other=v.put(self.attrs,'self')
        c.delivery.reserve(other,'zoominfo-profile',then)
        ledger=c.exposure_ledger(v)
        e=ledger.add(v,self.i,c.broker('apollo'),'https://apollo.io/private-path',self.attrs,attested=True,now=then)
        req=c.delivery.reserve(self.i,'apollo-privacy',then,exposure_id=e)
        c.delivery.finish(req,'smtp_accepted',then)
        c.delivery.review(req,'completion_claimed',attested=True,now=then+timedelta(days=1))
        ledger.record(v,e,'explicit_absence',attested=True,now=self.now)
        r=progress(c,v,self.i,now=self.now)
        self.assertEqual(r['buckets'][4],[1,1,1,0])
        self.assertEqual(r['buckets'][5],[0,0,0,1])
        self.assertEqual(len(r['brokers']),2)
        self.assertTrue(all(b[0] for b in r['brokers']))
        for value in ('zoominfo','private-path','private@',self.i,other,'Synthetic Person'):self.assertNotIn(value,str(r))
        v.revoke(self.i)
        with self.assertRaises(ValueError):progress(c,v,self.i)

    def test_score_excludes_uncertain_and_overdue(self):
        from privacy_guardian.profile_progress import exposure_score
        def row(s,due=False):return dict(state=s,confidence='high_confidence',due=due)
        self.assertIn('Unknown',exposure_score([row('review_required')]))
        text=exposure_score([row('observed_recurrence'),row('operator_observed_absent'),
                             row('observed_present',True),row('completion_claimed')])
        self.assertIn('50/100',text);self.assertIn('2 overdue',text)

    def test_subject_reports_never_become_observations(self):
        i=self.v.put(self.attrs,'explicit_subject_consent')
        day=self.now.date()
        with self.assertRaises(ValueError):progress(self.core,self.v,i,now=self.now)
        record_consent(self.v,i,adult_confirmed=True,subject_confirmed=True,local_only_confirmed=True,today=day)
        cases.grant(self.v,i,adult_confirmed=True,subject_confirmed=True,scope_confirmed=True,today=day)
        for state in ('planned','subject_reported_submitted','subject_reported_completed'):
            cases.record(self.v,i,'apollo.io',state,attested=True,today=day)
        cases.record_check(self.v,i,'apollo.io','subject_reported_not_found',attested=True,subject_confirmed=True,today=day)
        r=progress(self.core,self.v,i,now=self.now)
        self.assertEqual(r['buckets'][-1],[0,0,1,0])
        self.assertEqual(r['brokers'][0][0],(day+timedelta(days=30)).isoformat())
        self.assertEqual(progress(self.core,self.v,self.i,now=self.now)['brokers'],[])
        cases.withdraw(self.v,i,confirmed=True)
        self.assertNotIn('apollo.io',str(progress(self.core,self.v,i,now=self.now)))
        with self.assertRaises(ValueError):progress(self.core,self.v,i,now=self.now+timedelta(days=400))

    def test_desktop_chart_and_timeline(self):
        from privacy_guardian.desktop import App
        try:w=tk.Tk()
        except tk.TclError as e:raise unittest.SkipTest(str(e))
        self.addCleanup(w.destroy)
        app=App(w,self.core);app.render_profiles(self.v);app.pt.selection_set(self.i)
        with patch.object(app,'with_vault',side_effect=lambda fn:fn(self.v)),patch.object(w,'wait_window') as wait,patch('tkinter.messagebox.showerror') as error:
            app.selected_profile_report()
            error.assert_not_called()
            dialog=wait.call_args.args[0]
            tabs=next(child for child in dialog.winfo_children() if isinstance(child,ttk.Notebook))
            names=[tabs.tab(t,'text') for t in tabs.tabs()]
            self.assertIn('Timeline',names);self.assertIn('Brokers and deadlines',names)
            tabs.select(names.index('90-day activity'));w.update()
            chart=next(c for c in w.nametowidget(tabs.select()).winfo_children() if isinstance(c,tk.Canvas))
            self.assertGreater(len(chart.find_all()),20)
            dialog.destroy()
