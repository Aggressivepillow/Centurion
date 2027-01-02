"""Other places. Fictional profile, mocked browser, no network."""
import tkinter as tk
import unittest
from datetime import timedelta
from tkinter import ttk
from unittest import mock
from urllib.parse import urlsplit
from privacy_guardian import check_back
from privacy_guardian.other_places import GROUPS,PLACES,record,snapshot,summary
from privacy_guardian.service_cases import FIXED_TARGETS,REVIEWED
from privacy_guardian.services import CATALOG
from tests.test_records_check import Base as RecordsBase,Window as RecordsWindow

class Rules(RecordsBase):
    def row(self,place,days=0):return next(r for r in snapshot(self.core.root,self.v,self.pid,now=self.now+timedelta(days=days)) if r['id']==place)
    def go(self,place,done,days=0):return record(self.core.root,self.v,self.pid,place,done,attested=True,now=self.now+timedelta(days=days))

    def test_every_place_has_a_fixed_page_and_no_personal_data(self):
        self.assertEqual(set(PLACES),{s.id for s in CATALOG if s.scope=='place_review'});self.assertEqual(len(PLACES),sum(len(i) for _,i in GROUPS))
        for place,(_,text,links) in PLACES.items():
            self.assertIn(place,REVIEWED);self.assertEqual(urlsplit(FIXED_TARGETS[place]).query,'');self.assertTrue(links)
            self.assertLess(len(text),330)
            for label,url in links:
                p=urlsplit(url);self.assertEqual((p.scheme,p.username,p.fragment),('https',None,''));self.assertNotIn('ictional',url);self.assertLess(len(label),32)

    def test_reading_writes_nothing_and_only_real_answers_are_saved(self):
        self.assertEqual({r['status'] for r in snapshot(self.core.root,self.v,self.pid)},{'none'})
        for args,kw in ((('place-hiya',True),{}),(('place-hiya',1),{'attested':True}),(('records-court',True),{'attested':True})):
            with self.assertRaises(ValueError):record(self.core.root,self.v,self.pid,*args,**kw)
        self.assertFalse((self.core.root/'exposures.vault').exists())

    def test_waiting_done_and_reminders(self):
        self.go('place-hiya',False);self.assertEqual(self.row('place-hiya')['status'],'other')
        self.assertFalse(self.row('place-hiya',29)['due']);self.assertTrue(self.row('place-hiya',31)['due'])
        with self.assertRaises(ValueError):self.go('place-hiya',False,1)
        self.go('place-hiya',True,2);self.assertEqual(self.row('place-hiya',2)['status'],'clear')
        self.assertFalse(self.row('place-hiya',170)['due']);self.assertTrue(self.row('place-hiya',183)['due'])
        # Asking again later reopens a finished place.
        self.go('place-hiya',False,190);self.assertEqual(self.row('place-hiya',190)['status'],'other')
        self.go('place-venmo',True);self.assertEqual(summary(snapshot(self.core.root,self.v,self.pid,now=self.now+timedelta(days=191))),f'1 of {len(PLACES)} done, 1 waiting for an answer, 1 to look at again.')
        # These are not broker requests, so Check back does not list them, and Records keeps its own rows.
        self.assertEqual(check_back.rows(self.core,self.v,self.pid),{})
        from privacy_guardian.records_check import snapshot as records
        self.assertEqual({r['status'] for r in records(self.core.root,self.v,self.pid)},{'none'})

class Window(RecordsWindow):
    def test_open_record_and_pause(self):
        self.app.other_places();d=next(w for w in self.window.winfo_children() if isinstance(w,tk.Toplevel))
        tree=next(w for w in self.walk(d) if isinstance(w,ttk.Treeview))
        button=lambda text:next(w for w in self.walk(d) if isinstance(w,ttk.Button) and w.cget('text')==text)
        self.assertEqual(tree.get_children(),tuple(PLACES));tree.selection_set('place-streetview');self.window.update()
        with mock.patch('webbrowser.open') as web:
            button('Google steps').invoke();web.assert_called_once_with('https://support.google.com/maps/answer/15439776?hl=en')
            button('I asked, waiting').invoke();self.window.update()
            self.assertEqual(tree.item('place-streetview','values')[2],'Waiting for them');self.assertIn('disabled',button('I asked, waiting').state())
            button('Done or not for me').invoke();self.assertEqual(tree.item('place-streetview','values')[2],'Done')
            self.core.set_paused(True,confirmed=True);button('Google steps').invoke();web.assert_called_once()

del RecordsBase,RecordsWindow
if __name__=='__main__':unittest.main()
