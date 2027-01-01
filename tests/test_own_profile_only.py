"""Profiles are for the owner's own information; older adult profiles still load. Fictional data only."""
import tempfile
import tkinter as tk
import unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from tkinter import ttk
from unittest import mock
from privacy_guardian import representative_cases as cases
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.provider_history import record_consent
from privacy_guardian.review_desk import Desk
from privacy_guardian.review_queue import queue

GONE={'Consent overview','Adult consent / status','Adult subject cases'}

def walk(w):
    for c in w.winfo_children():
        yield c
        yield from walk(c)

class OwnProfileTests(unittest.TestCase):
    def setUp(self):
        from privacy_guardian.desktop import App
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.core=DesktopCore(Path(t.name).resolve());self.secret='synthetic-own-profile-passphrase'
        self.v=self.core.initialize_vault(self.secret)
        try:self.w=tk.Tk()
        except tk.TclError as e:self.skipTest('Display required: '+str(e))
        self.addCleanup(self.w.destroy);self.w.withdraw()
        self.app=App(self.w,self.core)
    def older(self):
        i=self.v.put({'legal_name':'Fictional Older Adult'},'explicit_subject_consent')
        record_consent(self.v,i,adult_confirmed=True,subject_confirmed=True,local_only_confirmed=True)
        cases.grant(self.v,i,adult_confirmed=True,subject_confirmed=True,scope_confirmed=True)
        return i

    def test_consent_screens_are_gone(self):
        labels={w.cget('text') for w in walk(self.app.profiles) if isinstance(w,ttk.Button)}
        self.assertFalse(labels&GONE);self.assertIn('Previous removal history',labels)

    def test_add_profile_is_only_for_the_owner(self):
        values=iter(['Fictional Owner','','',''])
        with mock.patch.object(self.app,'ask_secret',side_effect=lambda label:next(values)) as ask,\
             mock.patch.object(self.app,'with_vault',side_effect=lambda fn:fn(self.v)),\
             mock.patch('privacy_guardian.desktop.messagebox.askyesno',return_value=False) as confirm:
            self.app.add_profile()
            ask.assert_not_called();self.assertEqual(self.v.list_profiles(),[])
            confirm.return_value=True;self.app.add_profile()
        i,=self.v.list_profiles()
        self.assertEqual(self.v.get(i)['authorization'],'self')

    def test_older_adult_profile_loads_and_revoke_ends_its_reminders(self):
        i=self.older();self.app.render_profiles(self.v)
        self.assertTrue(self.app.pt.exists(i))
        later=datetime.now(timezone.utc)+timedelta(days=100)
        rows=[r for r in queue(self.core.root,self.v,later) if r['kind']=='adult_consent_review']
        self.assertTrue(rows)
        desk=Desk(self.core.root,self.v,self.core.registry,self.core.delivery,self.core.operations)
        self.assertIn('revoke or delete it on Home > Show my details',desk.snapshot(rows[0]['kind'],rows[0]['id'],now=later)['label'])
        self.v.revoke(i)
        self.assertFalse([r for r in queue(self.core.root,self.v,later) if r['kind'].startswith('adult_')])

if __name__=='__main__':unittest.main()
