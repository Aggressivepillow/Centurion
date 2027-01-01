"""Doing the by-hand list one site after another. Fictional people, no browser, network or real clipboard."""
import subprocess
import sys
import unittest
from unittest import mock
import tkinter as tk
from tkinter import ttk
from privacy_guardian import by_hand,search_flow,ui_audit
from privacy_guardian.operations import PROCEDURES
from tests import test_search_flow as flow,test_self_search as base

NAME=base.PERSON['legal_name']
NUWBER='https://nuwber.com/fictional'
# Runs in its own window station, which has its own clipboard, so the owner's clipboard is never touched.
CLIPBOARD='''
import ctypes,sys
from ctypes import wintypes as w
u=ctypes.WinDLL('user32',use_last_error=True)
for f in ('CreateWindowStationW','CreateDesktopW','CreateWindowExW','GetClipboardData'):getattr(u,f).restype=w.HANDLE
u.SetProcessWindowStation.argtypes=[w.HANDLE];u.SetThreadDesktop.argtypes=[w.HANDLE]
s=u.CreateWindowStationW(None,0,0x37F,None)
if not s or not u.SetProcessWindowStation(s):sys.exit(77)
d=u.CreateDesktopW('test',None,None,0,0x1FF,None)
if not d or not u.SetThreadDesktop(d):sys.exit(77)
u.CreateWindowExW.argtypes=[w.DWORD,w.LPCWSTR,w.LPCWSTR,w.DWORD]+[ctypes.c_int]*4+[w.HANDLE]*4
h=u.CreateWindowExW(0,'STATIC','x',0,0,0,1,1,None,None,None,None)
if not h:sys.exit(77)
# That station is shared by every test run of this user, so take turns.
k=ctypes.WinDLL('kernel32');k.CreateMutexW.restype=w.HANDLE;k.WaitForSingleObject.argtypes=[w.HANDLE,w.DWORD]
if k.WaitForSingleObject(k.CreateMutexW(None,False,'centurion-test-clipboard'),30000) not in (0,128):sys.exit(77)
from privacy_guardian import by_hand
class W:
    def winfo_id(self):return h
def text():
    k=ctypes.WinDLL('kernel32');k.GlobalLock.argtypes=[w.HANDLE];k.GlobalLock.restype=ctypes.c_void_p;k.GlobalUnlock.argtypes=[w.HANDLE]
    u.GetClipboardData.argtypes=[w.UINT];assert u.OpenClipboard(None)
    try:
        x=u.GetClipboardData(13)
        if not x:return None
        t=ctypes.wstring_at(k.GlobalLock(x));k.GlobalUnlock(x);return t
    finally:u.CloseClipboard()
old=by_hand.copy(W(),'Fictional \\u00e9 one');assert text()=='Fictional \\u00e9 one',text()
for n in ('ExcludeClipboardContentFromMonitorProcessing','CanIncludeInClipboardHistory','CanUploadToCloudClipboard'):assert u.IsClipboardFormatAvailable(u.RegisterClipboardFormatW(n)),n
new=by_hand.copy(W(),'two');by_hand.clear(W(),old);assert text()=='two'
by_hand.clear(W(),new);assert text() is None
'''

class Asking(unittest.TestCase):
    PERSON={'attributes':{'legal_name':'Fictional Q Searcher Jr.','aliases':['Fic Searcher'],'emails':['a@example.invalid','b@example.invalid'],'phones':'5555550100','birth_date':'1990-01-01',
                          'addresses':['10 Example Street Apt 4, Sampletown, PA 19000','Somewhere odd']}}
    def test_every_known_form_exists_and_asks_only_for_listed_details(self):
        for pid,wanted in by_hand.ASKS.items():
            self.assertIn(pid,PROCEDURES);self.assertTrue(set(wanted)<=set(by_hand.LABELS),pid)
        self.assertTrue(set(by_hand.FIRST)<=set(PROCEDURES));self.assertFalse(set(by_hand.FIRST)&set(by_hand.ASKS))
        from privacy_guardian.expanded_routes import REGISTRY_FORMS
        self.assertEqual(set(REGISTRY_FORMS)-set(by_hand.ASKS),{'infutor-optout','fullcontact-deletion','retention-optout',
            'wyty-optout','skipsmasher-optout','teamdms-optout','unmask-optout','veripages-optout','truepeoplesearchnet-removal'})  # not read for certain
        self.assertEqual(by_hand.asks('peoplesearcher-privacy',{'kind':'form'}),(('name','city','state','zip','email'),by_hand.KNOWN))
        self.assertFalse(any('birth' in x.lower() or 'security' in x.lower() for x in by_hand.LABELS.values()))
    def test_only_wanted_details_are_shown(self):
        found=dict(by_hand.details(self.PERSON,{'pages':[NUWBER]},('page','email')))
        self.assertEqual(found,{by_hand.LABELS['page']:[NUWBER],by_hand.LABELS['email']:['a@example.invalid','b@example.invalid']})
        found=dict(by_hand.details(self.PERSON,{},('name','street','city','state','zip')))
        self.assertEqual((found['First name'],found['Last name'],found['Full name'][0]),(['Fictional'],['Searcher'],'Fictional Q Searcher Jr.'))
        self.assertEqual([found[by_hand.LABELS[c]] for c in by_hand.PLACE],[['10 Example St, Unit 4'],['Sampletown'],['PA'],['19000']])
        found=dict(by_hand.details(self.PERSON,{},('street','city'),1));self.assertEqual((found['Street address'],found['City']),(['Somewhere odd'],[]))
        self.assertEqual(by_hand.details({'attributes':{'emails':'a@example.invalid'}},{},('phone','name')),[('Phone number',[]),('Full name',[])])
    def test_unread_forms_get_nothing_but_the_page(self):
        row={'kind':'page','domain':'unknown.invalid','pages':['https://unknown.invalid/x']}
        self.assertEqual(by_hand.asks('k',row),(('page',),by_hand.UNKNOWN));self.assertEqual(by_hand.asks('k',dict(row,pages=[])),((),by_hand.UNKNOWN))
        self.assertEqual(by_hand.asks('usphonebook-optout',{'kind':'form','pages':['x']}),(('email',),by_hand.STEP))
        self.assertEqual(by_hand.asks('k',dict(row,domain='nuwber.com'))[1],by_hand.GUIDES)
        self.assertEqual(by_hand.asks('k',{'kind':'reply','form':False,'domain':'truecaller.com','pages':[]}),((),by_hand.MAILBOX))
        self.assertEqual(by_hand.asks('k',{'kind':'reply','form':True,'domain':'truecaller.com','pages':[]})[0],('phone',))

@unittest.skipUnless(sys.platform=='win32','Windows clipboard')
class Clipboard(unittest.TestCase):
    def test_copy_is_kept_out_of_history_and_cleared(self):
        r=subprocess.run([sys.executable,'-c',CLIPBOARD],capture_output=True,text=True,timeout=60)
        if r.returncode==77:self.skipTest('No separate window station here')
        self.assertEqual(r.returncode,0,r.stderr)

class Steps(flow.Flow):
    def setUp(self):
        super().setUp();self.held=[];self.opened=[]
        def copy(_w,text):self.held.append(text);return len(self.held)
        self.clear=mock.Mock()
        for p in (mock.patch.object(by_hand,'copy',side_effect=copy),mock.patch.object(by_hand,'clear',self.clear),mock.patch('webbrowser.open',side_effect=self.opened.append)):
            p.start();self.addCleanup(p.stop)
    def start(self,first=None):
        d=search_flow.dialog(self.app,self.v,self.pid)
        if first:self.tree(d,1).selection_set(first)
        self.button(d,'Do these one by one').invoke();self.window.update()
        return d,self.top(by_hand.TITLE)
    def labels(self,d):return [str(w.cget('text')) for w in self.walk(d) if isinstance(w,ttk.Label) and not w.cget('textvariable')]
    def shown(self,d):return ' '.join(str(w.getvar(str(w.cget('textvariable')))) for w in self.walk(d) if isinstance(w,ttk.Label) and w.cget('textvariable'))
    def statuses(self):return {k:r['status'] for k,r in search_flow.steps(self.app,self.v,self.pid)[1].items()}

    def test_open_copy_record_and_move_on(self):
        self.save('nuwber',NUWBER);self.save('intelius','https://www.intelius.com/fictional')
        parent,d=self.start(NUWBER);keys=list(self.statuses());sent=self.button(d,'I sent it')
        self.assertIn('1 of 2',self.shown(d));self.assertEqual(str(sent.cget('state')),'disabled');self.assertEqual(self.opened,[])
        self.assertNotIn('Phone number',self.labels(d));self.button(d,'Open the form').invoke()
        self.assertEqual(self.opened,['https://nuwber.com/removal/link']);self.assertEqual(self.statuses()[NUWBER],search_flow.TODO)
        self.button(d,'Copy').invoke();self.assertEqual(self.held,[NUWBER]);self.clear.reset_mock()
        sent.invoke();self.clear.assert_called_with(d,1)
        self.assertEqual(self.statuses()[NUWBER],search_flow.SENT);self.assertIn('2 of 2',self.shown(d));self.assertEqual(str(sent.cget('state')),'disabled')
        self.assertIn('Email address',self.labels(d));self.assertNotIn(by_hand.LABELS['page'],self.labels(d))
        self.button(d,'Skip for now').invoke();self.assertIn('You skipped 1',self.shown(d));self.button(d,'Back').invoke();self.assertIn('Intelius',self.shown(d))
        d.destroy();self.window.update();self.assertEqual(self.tree(parent,1).set(NUWBER,'Status'),search_flow.SENT);self.assertEqual(len(keys),2)
    def test_more_details_only_when_picked_and_forgotten_afterwards(self):
        self.save('nuwber',NUWBER);self.save('intelius','https://www.intelius.com/fictional');_,d=self.start()
        box=next(w for w in self.walk(d) if isinstance(w,by_hand.Choice));box.shown.set('Phone number');self.window.update()
        self.assertIn('Phone number',self.labels(d));self.button(d,'Skip for now').invoke();self.window.update();self.assertNotIn('Phone number',self.labels(d))
        self.assertEqual(set(self.statuses().values()),{search_flow.TODO})
    def test_pause_opens_nothing(self):
        self.save('nuwber',NUWBER);_,d=self.start();self.core.set_paused(True,confirmed=True);self.button(d,'Open the form').invoke()
        self.assertEqual(self.opened,[]);self.assertIn('paused',self.shown(d));self.assertEqual(str(self.button(d,'I sent it').cget('state')),'disabled')
    def test_next_steps_opens_while_paused(self):
        self.save('nuwber',NUWBER);self.save('infotracer','https://infotracer.com/fictional');self.core.set_paused(True,confirmed=True)
        d,child=self.start();self.assertIn('External actions are paused',self.shown(d));self.assertIsNotNone(child)
        self.assertEqual(str(self.button(d,'Read and include').cget('state')),'disabled')
    def test_starting_lower_down_still_reaches_every_site(self):
        self.save('nuwber',NUWBER);self.save('intelius','https://www.intelius.com/fictional');self.save('mylife','https://www.mylife.com/fictional')
        rows=search_flow.steps(self.app,self.v,self.pid)[1];_,d=self.start(list(rows)[-1]);seen=set()
        for _ in rows:seen.update(n for n in ('Nuwber','Intelius','MyLife') if n in self.shown(d));self.button(d,'Skip for now').invoke()
        self.assertEqual(seen,{'Nuwber','Intelius','MyLife'});self.assertIn('You skipped 3',self.shown(d))
    def test_buttons_come_and_go_once_the_window_is_on_screen(self):
        # Shown windows place their button rows, so packing one of those buttons again stops the step.
        real=search_flow.steps
        def steps(*a):
            emails,manual=real(*a)
            for n,r in enumerate(manual.values()):r['form']=n==1
            return emails,manual
        self.save('nuwber',NUWBER);self.save('intelius','https://www.intelius.com/fictional');self.save('mylife','https://www.mylife.com/fictional')
        errors=[];self.window.report_callback_exception=lambda *e:errors.append(e);self.window.deiconify();self.window.update()
        on=lambda text:any(w.winfo_ismapped() for w in self.walk(d) if isinstance(w,ttk.Button) and w.cget('text')==text)
        with mock.patch.object(search_flow,'steps',steps),mock.patch('privacy_guardian.form_fill.available',side_effect=lambda pid:pid==helped):
            keys=list(steps(self.app,self.v,self.pid)[1]);row=steps(self.app,self.v,self.pid)[1][keys[1]];helped=by_hand.form_id(keys[1],row)
            _,d=self.start(keys[0]);self.window.update();self.assertTrue(d._fitted)
            self.assertFalse(on('Not listed there'));self.assertFalse(on('Fill it in for me'))
            self.button(d,'Open the form').invoke();self.button(d,'I sent it').invoke();self.window.update()
            self.assertEqual(errors,[]);self.assertIn('recorded.',self.shown(d));self.assertIn('2 of 3',self.shown(d));self.assertEqual(self.statuses()[keys[0]],search_flow.SENT)
            self.assertEqual([self.statuses()[k] for k in keys[1:]],[search_flow.TODO]*2)
            self.assertTrue(on('Not listed there'));self.assertTrue(on('Fill it in for me'));self.assertEqual(ui_audit.clipped(d),[])
            self.assertEqual(str(self.button(d,'I sent it').cget('state')),'disabled')
            self.button(d,'Skip for now').invoke();self.window.update();self.assertFalse(on('Not listed there'));self.assertFalse(on('Fill it in for me'))
        d.destroy();self.window.update();self.assertEqual(errors,[])
    def test_recorded_elsewhere_is_not_recorded_twice(self):
        self.save('nuwber',NUWBER);_,d=self.start();self.button(d,'Open the form').invoke()
        search_flow.mark_sent(self.app,self.v,self.pid,NUWBER,search_flow.steps(self.app,self.v,self.pid)[1][NUWBER])
        self.button(d,'I sent it').invoke();self.assertIn('Not recorded',self.shown(d))
    def filling(self,answer=True,sent=False,**change):
        """Open one form with Fill it in for me available and press it. Returns the dialog, the question and the browser stand-in."""
        from privacy_guardian import form_fill
        self.save('mylife','https://www.mylife.com/fictional');session=mock.Mock(**{'side_effect':lambda *a,finish,**k:finish(None) or ['last'],**change})
        with mock.patch.dict(form_fill.READY,{'mylife-deletion':('name','state')},clear=True),mock.patch('privacy_guardian.playwright_assist.available',return_value=True),\
             mock.patch.object(form_fill,'session',session),mock.patch.object(by_hand,'attend',return_value=sent) as attend,mock.patch.object(by_hand,'messagebox') as box:
            box.askyesno.return_value=answer;box.attend=attend;_,d=self.start();self.button(d,'Fill it in for me').invoke();self.window.update()
        return d,box,session
    def test_filling_shows_the_details_first_and_leaves_sending_to_the_owner(self):
        d,box,session=self.filling();asked=box.askyesno.call_args.args[1];values=session.call_args.args[3]
        self.assertEqual(set(values),{'first','last','name','state'});self.assertTrue(all(v in asked for v in values.values()));self.assertNotIn('City',asked)
        self.assertIn('Centurion does not send it',asked);self.assertEqual(str(self.button(d,'I sent it').cget('state')),'normal')
        self.assertEqual(set(self.statuses().values()),{search_flow.TODO})  # filling is not sending
    def test_an_accepted_form_is_recorded_without_another_click(self):
        self.filling(sent=True);self.assertEqual(set(self.statuses().values()),{search_flow.SENT})
    def test_the_waiting_window_ends_when_the_site_accepts_or_the_owner_answers(self):
        answers=(('The site accepted it',True),('Not yet',False),('Stop here',None));seen=[]
        def watch():seen.append(1);return len(seen)==3
        self.assertIs(by_hand.attend(self.window,'Fictional','Text',answers,watch),True);self.assertEqual(len(seen),3)
        def press(text,action=None):
            def go():
                w=next(x for x in self.window.winfo_children() if isinstance(x,tk.Toplevel))
                action(w) if action else self.button(w,text).invoke()
            return go
        for text,want in (('Not yet',False),('Stop here',None)):
            self.window.after(30,press(text));self.assertIs(by_hand.attend(self.window,'Fictional','Text',answers,lambda:False),want)
        self.window.after(30,press('',lambda w:w.destroy()));self.assertIsNone(by_hand.attend(self.window,'Fictional','Text',answers,lambda:False))
    def test_a_form_behind_a_choice_asks_the_owner_to_pick_first(self):
        def session(*a,finish,choose,**k):choose('pick Remove My Information');finish(None);return ['last']
        _,box,_=self.filling(side_effect=session)
        first,last=(c.args[2] for c in box.attend.call_args_list);self.assertIn('pick Remove My Information',first);self.assertIn('Nothing has been entered yet',first);self.assertIn('entered',last)
    def test_filling_needs_a_yes_and_no_pause(self):
        self.core.set_paused(True,confirmed=True);d,box,session=self.filling();box.askyesno.assert_not_called();session.assert_not_called();self.assertIn('paused',self.shown(d))
        d.destroy();self.core.set_paused(False,confirmed=True)
    def test_filling_declined_opens_nothing(self):
        d,_,session=self.filling(False);session.assert_not_called();self.assertEqual(str(self.button(d,'I sent it').cget('state')),'disabled')
    def test_filling_is_not_offered_for_an_unchecked_form(self):
        self.save('nuwber',NUWBER);_,d=self.start();self.assertFalse([w for w in self.walk(d) if isinstance(w,ttk.Button) and w.cget('text')=='Fill it in for me' and w.winfo_manager()])
    def test_nothing_to_do_and_layout(self):
        d=search_flow.dialog(self.app,self.v,self.pid);self.assertEqual(str(self.button(d,'Do these one by one').cget('state')),'disabled');d.destroy()
        self.save('nuwber',NUWBER);_,d=self.start()
        with mock.patch.object(by_hand,'asks',return_value=(tuple(by_hand.LABELS),by_hand.KNOWN)):self.button(d,'Skip for now').invoke();self.button(d,'Back').invoke()
        d.geometry('780x640');self.window.deiconify();self.window.update();self.assertIn('ZIP code',self.labels(d));self.assertEqual(ui_audit.clipped(d),[])

for _name in [n for n in dir(flow.Flow) if n.startswith('test_') and n not in vars(Steps)]:setattr(Steps,_name,None)  # already run by their own module

if __name__=='__main__':unittest.main()
