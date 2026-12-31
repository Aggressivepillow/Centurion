"""Email breach check. Fictional addresses, made-up answers, no network."""
import gc
import io
import json
import tempfile
import tkinter as tk
import unittest
from email.message import Message
from pathlib import Path
from tkinter import ttk
from unittest import mock
from urllib.error import HTTPError,URLError
from privacy_guardian import email_breach as eb
from privacy_guardian.breach_remediation import snapshot
from privacy_guardian.controls import set_paused
from privacy_guardian.desktop import App
from privacy_guardian.desktop_core import DesktopCore

ADDRESS='fictional+one@example.com'
def answer(*rows):return json.dumps({'ExposedBreaches':{'breaches_details':list(rows)}}).encode()
OLD={'breach':'OldForum','domain':'forum.example.com','xposed_data':'Usernames;Passwords','xposed_date':'2012'}
NEW={'breach':'NewShop','domain':'shop.example.com','xposed_data':'Email addresses','xposed_date':'2024'}
NONE=json.dumps({'BreachMetrics':None,'BreachesSummary':{'site':''},'ExposedBreaches':None,'ExposedPastes':None}).encode()

class Rules(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
    def refuse(self,_):self.fail('nothing may be sent')
    def test_off_by_default_and_needs_approval(self):
        self.assertFalse(eb.enabled(self.root))
        with self.assertRaises(eb.CheckError):eb.check(self.root,ADDRESS,confirmed=True,transport=self.refuse)
        with self.assertRaises(ValueError):eb.set_enabled(self.root,True)
        for damaged in ('{}','{"enabled":"yes"}','x','{"enabled":1.0,"a":2}'):
            (self.root/eb.SETTINGS).write_text(damaged);self.assertFalse(eb.enabled(self.root))
        eb.set_enabled(self.root,True,confirmed=True);self.assertTrue(eb.enabled(self.root))
        with self.assertRaises(ValueError):eb.check(self.root,ADDRESS,transport=self.refuse)
        eb.set_enabled(self.root,False,confirmed=True);self.assertFalse(eb.enabled(self.root))
    def test_pause_and_bad_addresses_send_nothing(self):
        eb.set_enabled(self.root,True,confirmed=True)
        for bad in ('','name','a@b','a b@example.com','a@example.com\r\nX: y','a@example.com,b@example.com','a'*250+'@example.com',None):
            with self.assertRaises(eb.CheckError):eb.check(self.root,bad,confirmed=True,transport=self.refuse)
        set_paused(self.root,True,confirmed=True)
        with self.assertRaises(ValueError):eb.check(self.root,ADDRESS,confirmed=True,transport=self.refuse)
    def test_results_sorted_and_nothing_saved(self):
        eb.set_enabled(self.root,True,confirmed=True);sent=[]
        rows=eb.check(self.root,' '+ADDRESS+' ',confirmed=True,transport=lambda e:sent.append(e) or answer(NEW,OLD))
        self.assertEqual(sent,[ADDRESS]);self.assertEqual([(r['name'],r['password']) for r in rows],[('OldForum',True),('NewShop',False)])
        self.assertEqual([p.name for p in self.root.iterdir()],[eb.SETTINGS]);self.assertNotIn('example',(self.root/eb.SETTINGS).read_text())
    def test_not_found_and_odd_answers_differ(self):
        self.assertEqual(eb.parse(NONE),[]);self.assertEqual(eb.parse(b'{"Error":"Not found","email":null}'),[])
        for odd in (b'',b'[]',b'{}',b'<html>',b'{"Error":"Blocked"}',b'{"ExposedBreaches":[]}',b'{"ExposedBreaches":{}}',answer('x'),answer({'domain':'a.example'}),b'['*200000,b' '*(eb.MAX_RESPONSE+1)):
            with self.assertRaises(eb.CheckError):eb.parse(odd)
    def test_untrusted_text_is_cleaned(self):
        row,=eb.parse(answer({'breach':'A\n\x1b[31mB'+'x'*500,'domain':'http://evil.example/path','xposed_data':None,'xposed_date':2020}))
        self.assertTrue(row['name'].isprintable());self.assertLessEqual(len(row['name']),120);self.assertEqual((row['domain'],row['year']),('','2020'))

class Transport(unittest.TestCase):
    def ask(self,**kw):
        opener=mock.Mock();opener.open.configure_mock(**kw)
        with mock.patch.object(eb,'build_opener',return_value=opener):return opener,eb.request_breaches(ADDRESS)
    def error(self,code,body=b''):return HTTPError(eb.ENDPOINT,code,'x',Message(),io.BytesIO(body))
    def test_fixed_encoded_request(self):
        response=mock.MagicMock(status=200);response.__enter__.return_value=response
        response.headers.get_content_type.return_value='application/json';response.read.return_value=NONE
        opener,raw=self.ask(return_value=response);self.assertEqual(raw,NONE);opener.open.assert_called_once()
        self.assertEqual(opener.open.call_args.args[0].full_url,'https://api.xposedornot.com/v1/breach-analytics?email=fictional%2Bone%40example.com')
        response.headers.get_content_type.return_value='text/html'
        with self.assertRaises(eb.CheckError):self.ask(return_value=response)
    def test_errors_are_plain_and_hold_no_address(self):
        self.assertEqual(eb.parse(self.ask(side_effect=self.error(404,b'{"Error":"Not found"}'))[1]),[])
        for e,text in ((self.error(429),'25 checks an hour'),(self.error(302),'refused'),(self.error(500),'refused'),(URLError(ADDRESS),'could not be reached')):
            with self.assertRaises(eb.CheckError) as caught:self.ask(side_effect=e)
            self.assertIn(text,str(caught.exception));self.assertNotIn(ADDRESS,str(caught.exception))

class Window(unittest.TestCase):
    def setUp(self):
        try:self.window=tk.Tk()
        except tk.TclError as e:raise unittest.SkipTest('No Tk display: '+str(e))
        self.addCleanup(gc.collect);self.addCleanup(self.window.destroy)
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.core=DesktopCore(Path(t.name)/'active');self.v=self.core.initialize_vault('synthetic-breach-pass')
        self.pid=self.v.put({'legal_name':'Fictional Breach Person','emails':ADDRESS},'self')
        self.app=App(self.window,self.core)
        p=mock.patch.object(self.app,'open_desktop_vault',side_effect=lambda *a:self.v);p.start();self.addCleanup(p.stop)
    def walk(self,w):
        for c in w.winfo_children():
            yield c
            yield from self.walk(c)
    def top(self,title):return next(w for w in self.window.winfo_children() if isinstance(w,tk.Toplevel) and w.title()==title)
    def button(self,d,text):return next(w for w in self.walk(d) if isinstance(w,ttk.Button) and w.cget('text')==text)
    def test_from_records_turn_on_check_track_and_close(self):
        self.app.records_check();records=self.top('Records and breaches')
        next(w for w in self.walk(records) if isinstance(w,ttk.Treeview)).selection_set('records-breach');self.window.update()
        with mock.patch.object(eb,'request_breaches',return_value=answer(NEW,OLD)) as send:
            self.button(records,'Check inside Centurion').invoke();d=self.top(eb.TITLE);check=self.button(d,'Check')
            self.assertTrue(any('sends the full email address' in str(w.cget('text')) for w in self.walk(d) if isinstance(w,ttk.Label)))
            check.invoke();send.assert_not_called()
            next(w for w in self.walk(d) if isinstance(w,ttk.Checkbutton)).invoke();send.assert_not_called()
            check.invoke();self.window.update();send.assert_called_once_with(ADDRESS)
            tree=next(w for w in self.walk(d) if isinstance(w,ttk.Treeview));self.assertEqual(len(tree.get_children()),2)
            self.button(d,'Track steps for this site').invoke()
            self.assertEqual([r['host'] for r in snapshot(self.core.root,self.v,self.pid)['rows']],['forum.example.com'])
            self.core.set_paused(True,confirmed=True);check.invoke();send.assert_called_once()
        d.destroy();self.window.update();self.assertIs(self.window.grab_current(),records)
    def test_reachable_from_extra_checks(self):
        self.app.email_breach();self.assertFalse(eb.enabled(self.core.root));self.top(eb.TITLE)

if __name__=='__main__':unittest.main()
