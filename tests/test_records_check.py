"""Records and breaches. Fictional profile, mocked browser, no network."""
import gc
import tempfile
import tkinter as tk
import unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from tkinter import ttk
from unittest import mock
from urllib.parse import urlsplit
from privacy_guardian import desktop,records_check
from privacy_guardian.desktop import App
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.records_check import CHECKS,LINKS,STATE_LINKS,links,record,snapshot
from privacy_guardian.service_cases import FIXED_TARGETS,REVIEWED

PERSON={'legal_name':'Fictional Records Person','addresses':'10 Example Street, Sampletown, PA 19000','emails':'records@example.invalid'}

class Base(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.core=DesktopCore(Path(t.name)/'active');self.v=self.core.initialize_vault('synthetic-records-pass');self.pid=self.v.put(PERSON,'self')
        self.now=datetime.now(timezone.utc)

class Rules(Base):
    def row(self,check,now=None):return next(r for r in snapshot(self.core.root,self.v,self.pid,now=now or self.now) if r['id']==check)
    def test_fixed_public_links_without_personal_data(self):
        profile=self.v.get(self.pid)
        for check in CHECKS:
            self.assertIn(check,FIXED_TARGETS);self.assertIn(check,REVIEWED)
            for label,url in links(check,profile):
                p=urlsplit(url);self.assertEqual(p.scheme,'https');self.assertIn(p.query,('','hl=en'));self.assertNotIn('ictional',url)
        self.assertEqual(links('records-court',profile)[0],STATE_LINKS['records-court','PA'])
        self.assertEqual(len(links('records-court',{'attributes':{'addresses':'1 Example Street, Otherville, OH 43000'}})),1)
        self.assertLessEqual(set(LINKS),set(CHECKS))

    def test_reading_writes_nothing_and_records_need_confirmation(self):
        self.assertEqual({r['status'] for r in snapshot(self.core.root,self.v,self.pid)},{'none'})
        self.assertFalse((self.core.root/'exposures.vault').exists())
        for args,kw in ((('records-court',True),{}),(('records-court',1),{'attested':True}),(('google',True),{'attested':True})):
            with self.assertRaises(ValueError):record(self.core.root,self.v,self.pid,*args,**kw)
        self.assertFalse((self.core.root/'exposures.vault').exists())

    def test_outcomes_and_reminders(self):
        go=lambda found,days=0:record(self.core.root,self.v,self.pid,'records-breach',found,attested=True,now=self.now+timedelta(days=days))
        go(False);self.assertEqual(self.row('records-breach')['status'],'clear');self.assertFalse(self.row('records-breach')['due'])
        self.assertTrue(self.row('records-breach',self.now+timedelta(days=31))['due'])
        go(True,1);go(True,2);later=self.now+timedelta(days=9)
        self.assertEqual((self.row('records-breach',later)['status'],self.row('records-breach',later)['due']),('found',True))
        go(False,10);self.assertEqual(self.row('records-breach',self.now+timedelta(days=10))['status'],'clear')
        self.assertEqual(self.row('records-court')['status'],'none')
        self.assertNotIn(b'records@example.invalid',(self.core.root/'exposures.vault').read_bytes())
        self.v.revoke(self.pid)
        with self.assertRaises(Exception):snapshot(self.core.root,self.v,self.pid)

class Window(Base):
    def setUp(self):
        try:self.window=tk.Tk()
        except tk.TclError as e:raise unittest.SkipTest('No Tk display: '+str(e))
        self.addCleanup(gc.collect);self.addCleanup(self.window.destroy);super().setUp();self.app=App(self.window,self.core)
        for p in (mock.patch.object(desktop.messagebox,'showerror',side_effect=AssertionError),mock.patch.object(self.app,'open_desktop_vault',side_effect=lambda *a:self.v)):
            p.start();self.addCleanup(p.stop)
    def walk(self,w):
        for c in w.winfo_children():
            yield c
            yield from self.walk(c)
    def test_open_record_and_pause(self):
        self.app.records_check();d=next(w for w in self.window.winfo_children() if isinstance(w,tk.Toplevel))
        tree=next(w for w in self.walk(d) if isinstance(w,ttk.Treeview))
        button=lambda text:next(w for w in self.walk(d) if isinstance(w,ttk.Button) and w.cget('text')==text)
        self.assertEqual(tree.get_children(),CHECKS);tree.selection_set('records-court');self.window.update()
        with mock.patch('webbrowser.open') as web,mock.patch.object(records_check.messagebox,'askyesno',return_value=True):
            button('Pennsylvania court search').invoke();web.assert_called_once_with('https://ujsportal.pacourts.us/CaseSearch')
            button('Found something').invoke();self.assertEqual(tree.item('records-court','values')[1],'Follow up')
            self.core.set_paused(True,confirmed=True);button('Find the official page').invoke();web.assert_called_once()

if __name__=='__main__':unittest.main()
