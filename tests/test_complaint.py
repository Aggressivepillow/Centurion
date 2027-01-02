"""File a complaint. Fictional people, no network, browser, mailbox or clipboard."""
import tkinter as tk
import unittest
from datetime import timedelta
from tkinter import ttk
from unittest import mock
from privacy_guardian import check_back,complaint,laws,reply_sort
from privacy_guardian.migration_inventory import validate_ledger
from tests import test_self_search as base
from tests.test_check_back import LOOKER,Setup as Requests

class Ready(Requests):
    def only(self,days=0):r,=self.rows(days).values();return r
    def text(self,row,days=0):return complaint.draft(self.core,self.v,self.pid,row,now=self.now+timedelta(days=days))

    def test_silence_counts_only_after_the_full_time(self):
        self.email(days=44);self.assertEqual(self.only()['complain'],'');self.assertEqual(self.only(2)['complain'],'silent')
        with self.assertRaises(ValueError):self.text(self.only())
        text=self.text(self.only(2),2)
        self.assertIn('It has been 46 days and I have no final answer.',text);self.assertIn(check_back.day(self.request(next(iter(self.rows())).split(':')[1])['created'])+': I emailed the company my request.',text)
        for private in (base.PERSON['legal_name'],base.PERSON['emails'],'sender@example.invalid'):self.assertNotIn(private,text)
        self.assertIn('unfair or deceptive',text)

    def test_the_chosen_law_sets_the_time_and_the_place(self):
        self.email(days=35);self.core.delivery.set_jurisdiction(self.pid,'uk');row=self.only()
        self.assertEqual(row['complain'],'silent');text=self.text(row)
        self.assertIn('United Kingdom',text);self.assertIn('30-day',text);self.assertNotIn('deceptive',text)
        self.assertEqual(complaint.route('uk')['complaint_url'],'https://ico.org.uk/make-a-complaint/')
        self.assertEqual(complaint.route(None)['complaint_url'],laws.JURISDICTIONS['us_other']['complaint_url'])
        with self.assertRaises(ValueError):complaint.draft(self.core,self.v,self.pid,row,now=self.now+timedelta(days=400))

    def test_a_refusal_is_ready_at_once_but_a_question_is_not(self):
        for kind,expected in (('more_info',''),('denied','denied'),('bounced','')):
            with self.subTest(kind=kind):
                pid={'more_info':LOOKER,'denied':'privacy-infotracer-com','bounced':'privacy-staterecords-org'}[kind];i=self.email(pid,days=60)
                reply_sort.record(self.core.delivery,self.v,self.request(i),kind,attested=True);self.assertEqual(self.rows()['email:'+i]['complain'],expected)

    def test_a_claim_needs_a_look_afterwards(self):
        page=self.page(days=70);i=self.email(days=60)
        reply_sort.record(self.core.delivery,self.v,self.request(i),'done',attested=True);self.assertEqual(self.rows()[page]['complain'],'')
        self.look(page,'still',1);row=self.rows(2)[page];self.assertEqual(row['complain'],'still');text=self.text(row,2)
        self.assertIn('https://www.peoplelooker.com/fictional',text);self.assertIn('I looked at the page and my information was still there.',text)
        self.look(page,'gone',3);self.assertEqual(self.rows(4)[page]['complain'],'')

    def test_forms_and_filing(self):
        self.core.operations.start('zoominfo-assisted',now=self.ago(51));self.core.operations.record('zoominfo-assisted','record_submitted',attested=True,now=self.ago(50))
        row=self.only();self.assertEqual(row['complain'],'silent');self.assertIn("I sent my request on the company's own form.",self.text(row))
        with self.assertRaises(ValueError):complaint.record(self.core,self.v,self.pid,row)
        self.assertEqual(row['filed'],'');complaint.record(self.core,self.v,self.pid,row,attested=True,now=self.now)
        self.assertTrue(self.only()['filed']);validate_ledger(self.core.root/'delivery.db')

class Window(base.Window):
    def test_copy_open_and_file(self):
        now=check_back.datetime.now(check_back.timezone.utc);old=now-timedelta(days=60)
        i=self.core.delivery.reserve(self.pid,LOOKER,old,message_id='<x@example.invalid>');self.core.delivery.finish(i,'smtp_accepted',old)
        d=check_back.dialog(self.app,self.v,self.pid);self.button(d,'File a complaint').invoke()
        w=next(x for x in d.winfo_children() if isinstance(x,tk.Toplevel));box=next(x for x in self.walk(w) if isinstance(x,tk.Text));box.insert('end','\nMy own line.')
        with mock.patch('webbrowser.open') as opened,mock.patch.object(complaint.by_hand,'copy',return_value=1) as copy,mock.patch.object(complaint.by_hand,'clear') as clear,\
             mock.patch.object(complaint.messagebox,'askyesno',return_value=True):
            self.button(w,'Copy text').invoke();self.assertIn('My own line.',copy.call_args[0][1])
            self.button(w,'Open their page').invoke();self.button(w,'Report to the FTC').invoke()
            self.assertEqual([c[0][0] for c in opened.call_args_list],['https://www.usa.gov/state-attorney-general',complaint.FTC])
            self.core.set_paused(True,confirmed=True);self.button(w,'Report to the FTC').invoke();self.assertEqual(opened.call_count,2)
            self.button(w,'I filed it').invoke();clear.assert_called()
        self.assertTrue(next(iter(check_back.rows(self.core,self.v,self.pid).values()))['filed']);self.assertTrue(any('You filed a complaint' in str(x.cget('text')) for x in self.walk(d) if isinstance(x,ttk.Label)))
        d.destroy()

del Requests
if __name__=='__main__':unittest.main()
