"""Guided automatic email setup: read-only status and hand-over to existing screens. No network, mailbox or real task."""
import os
import tempfile
import tkinter as tk
import unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from tkinter import ttk
from unittest import mock
from privacy_guardian import auto_email_setup as setup,auto_send
from privacy_guardian.controls import set_paused
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.google_oauth import SCOPES,TOKEN
from privacy_guardian.oauth_store import OAuthStore
from privacy_guardian.outbound import ProfileIssue
from privacy_guardian.service_credentials import enroll as enroll_key
from tests.test_service_review import Fake

XML='<?xml version="1.0" encoding="UTF-16"?>\r\n<Task xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task"><Triggers><CalendarTrigger><Enabled>true</Enabled></CalendarTrigger></Triggers><Settings><Enabled>%s</Enabled></Settings></Task>'

class Base(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name).resolve();self.c=DesktopCore(self.root);self.secret='synthetic-email-setup-passphrase'
        self.v=self.c.initialize_vault(self.secret);self.now=datetime.now(timezone.utc).replace(microsecond=0)
    def person(self):
        self.i=self.v.put({'legal_name':'Fictional Setup Person','emails':'setup@example.invalid','phones':'5555550100'},'self')
    def gmail(self):
        self.store=OAuthStore(self.root,self.v)
        self.store.write('gmail',{'mailbox':'mail@example.invalid','credentials':{'scopes':SCOPES,'token_uri':TOKEN,'token':'t'}})
    def key(self,now=None):enroll_key(self.root,self.secret,confirmed=True,now=now or self.now,backend=Fake)
    def approve(self):
        rows=auto_send.initial_candidates(self.root,self.v,self.c.delivery,self.store,self.i)
        auto_send.grant_initial(self.root,self.v,self.c.delivery,self.store,self.i,{r['procedure_id']:r['digest'] for r in rows},confirmed=True,now=self.now)
        return len(rows)
    def rows(self,task='missing',now=None):return setup.steps(self.root,self.v,self.c,now=now or self.now,backend=Fake,task=task)
    def states(self,**kw):return {r['key']:r['state'] for r in self.rows(**kw)}

class StepTests(Base):
    def test_steps_advance_one_at_a_time(self):
        self.assertEqual(self.states(),{'passphrase':'done','profile':'todo','running':'done','gmail':'todo','key':'todo','approve':'blocked','daily':'blocked'})
        self.assertIn('step 2, about you',setup.headline(self.rows()))
        self.person();self.gmail();self.key()
        self.assertEqual(self.states()['approve'],'todo');self.assertEqual(self.states()['daily'],'blocked')
        n=self.approve();rows={r['key']:r for r in self.rows()}
        self.assertEqual(rows['approve']['state'],'done');self.assertIn(str(n)+' email',rows['approve']['detail'])
        self.assertEqual((rows['daily']['state'],rows['daily']['button']),('todo','Turn on'))
        done=self.rows(task='on')
        self.assertTrue(all(r['state']=='done' for r in done));self.assertIn('complete',setup.headline(done))
        self.assertEqual(done[-1]['button'],'Turn off')

    def test_paused_is_not_reported_as_a_broken_key_or_missing_gmail(self):
        self.person();self.gmail();self.key();n=self.approve();set_paused(self.root,True,confirmed=True)
        rows={r['key']:r for r in self.rows(task='on')}
        self.assertEqual([rows[k]['state'] for k in ('running','gmail','key')],['todo','blocked','blocked'])
        self.assertIn('Saved until',rows['key']['detail'])
        self.assertIn('Resuming lets the daily run send the '+str(n)+' email',rows['running']['detail'])

    def test_recovery_copy_offers_no_resume(self):
        (self.root/'RECOVERY_REVIEW_REQUIRED').touch()
        row={r['key']:r for r in self.rows()}['running']
        self.assertEqual((row['state'],row['button']),('check','Open Maintenance'))

    def test_expiring_and_expired_key(self):
        self.key(self.now-timedelta(days=25));row={r['key']:r for r in self.rows()}['key']
        self.assertEqual(row['state'],'done');self.assertIn('Renew it soon',row['detail'])
        row={r['key']:r for r in self.rows(now=self.now+timedelta(days=6))}['key']
        self.assertEqual((row['state'],row['button']),('todo','Renew'))

    def test_tampered_approvals_are_flagged(self):
        self.person();self.gmail();self.approve();p=self.root/auto_send.APPROVALS
        p.write_text(p.read_text(encoding='utf-8').replace('initial','changed'),encoding='utf-8')
        row={r['key']:r for r in self.rows()}['approve']
        self.assertEqual((row['state'],row['button']),('check','Clear approvals'))

    def test_failed_sign_in_keeps_approvals_and_is_explained(self):
        self.person();self.gmail();self.key();n=self.approve();sent=[]
        def ended(_):raise ValueError('fictional ended sign-in')
        r=auto_send.run_once(self.root,backend=Fake,refresh_google=ended,transport=lambda *a:sent.append(a),clock=lambda:self.now+timedelta(seconds=30),show=lambda t:None)
        self.assertEqual((r['problem'],r['sent'],r['skipped']),('sign_in',0,0))
        self.assertEqual(sent,[]);self.assertEqual(len(auto_send.pending(self.root,self.v)),n)
        rows={r['key']:r for r in self.rows(task='on')}
        self.assertEqual(rows['approve']['state'],'done');self.assertIn('Gmail sign-in failed: reconnect',rows['daily']['detail'])
        self.assertEqual((rows['gmail']['state'],rows['gmail']['button']),('todo','Reconnect'));self.assertIn('step 4',setup.headline(self.rows(task='on')))
        os.utime(self.root/'oauth.vault',(self.now.timestamp()+60,)*2)  # a newer sign-in was saved
        self.assertEqual(self.states(task='on')['gmail'],'done')

    def test_status_never_changes_approvals_or_trackers(self):
        self.person();self.gmail();self.approve();p=self.root/auto_send.APPROVALS;before=p.read_bytes()
        rows=self.rows();self.assertEqual(p.read_bytes(),before);self.assertEqual(self.c.delivery.list(),[])
        text=str(rows);self.assertNotIn('Fictional',text);self.assertNotIn('example.invalid',text)

    def test_unusable_profile_email_is_named_before_gmail_or_approval(self):
        self.gmail();self.key()
        for bad in (None,'one@example.invalid, two@example.invalid','one@example.invalid two@example.invalid','name at example.invalid','name@example','n\u00e4me@example.invalid',['bad','good@example.invalid']):
            with self.subTest(bad=bad):
                attrs={'legal_name':'Fictional Setup Person'}
                if bad:attrs['emails']=bad
                i=self.v.put(attrs,'self');rows={r['key']:r for r in self.rows()}
                self.assertEqual((rows['profile']['state'],rows['profile']['button'],rows['approve']['state']),('todo','Fix profile','blocked'))
                self.assertIn('Email addresses',rows['profile']['detail']);self.assertNotIn('example.invalid',str(rows))
                self.assertEqual(setup.profile_issue(self.v,[i])[0],i)
                with self.assertRaises(ProfileIssue) as e:auto_send.initial_candidates(self.root,self.v,self.c.delivery,self.store,i)
                self.assertNotIn('ASCII',str(e.exception));self.v.revoke(i)
        broken=self.v.put({'legal_name':'Fictional Second Person'},'self');self.person()
        self.assertEqual(self.states()['profile'],'done');self.assertEqual(self.states()['approve'],'todo')

class TaskTests(unittest.TestCase):
    def state(self,code,raw):return setup.task_state(platform='win32',query=lambda name:(code,raw))
    def test_task_answers(self):
        self.assertEqual(self.state(0,(XML%'true').encode()),'on')
        self.assertEqual(self.state(0,(XML%'true').encode('utf-16')),'on')
        self.assertEqual(self.state(0,(XML%'false').encode()),'off')
        self.assertEqual(self.state(1,b''),'missing');self.assertEqual(self.state(0,b'not xml'),'unknown')
        self.assertEqual(setup.task_state(platform='linux',query=mock.Mock(side_effect=AssertionError)),'unknown')
        self.assertEqual(setup.task_state(platform='win32',query=mock.Mock(side_effect=OSError)),'unknown')

class HandOverTests(Base):
    def test_each_button_uses_the_existing_screen(self):
        app=mock.Mock();app.core.root=self.root;app.navigate.return_value=None
        for key,button,name in (('profile','Fix profile','fix_profile'),('gmail','Connect Gmail','enroll_mailbox'),('key','Set up key','enroll_service_key'),
                                ('approve','Review emails','automatic_email_requests'),('approve','Clear approvals','revoke_standing_approvals')):
            app.reset_mock();setup.act(app,{'key':key,'button':button});getattr(app,name).assert_called_once_with()
        app.reset_mock();setup.act(app,{'key':'profile','button':'Add profile'},self.v);app.about_you.assert_called_once_with(self.v)
        setup.act(app,{'key':'running','button':'Resume'});app.change_pause.assert_called_once_with(False)
        self.assertEqual(setup.act(app,{'key':'running','button':'Open Maintenance'}),'leave')
        with mock.patch('privacy_guardian.one_folder.updater_script',return_value=Path('x')),mock.patch('privacy_guardian.one_folder.launch_job') as job:
            with mock.patch('tkinter.messagebox.askyesno',return_value=False):setup.act(app,{'key':'daily','button':'Turn on'})
            job.assert_not_called()
            with mock.patch('tkinter.messagebox.askyesno',return_value=True) as asked:setup.act(app,{'key':'daily','button':'Turn on'})
            self.assertIn('SENDS REAL EMAILS',asked.call_args.args[1]);job.assert_called_with(Path('x'),'Schedule','AutoSend',confirmed=True)
            setup.act(app,{'key':'daily','button':'Turn off'});job.assert_called_with(Path('x'),'Unschedule','AutoSend',confirmed=False)

    def test_declining_reconnect_or_revoke_stops_there(self):
        self.gmail();self.key();app=mock.Mock();app.core.root=self.root;app.with_vault.side_effect=lambda fn:fn(self.v)
        row={'key':'gmail','button':'Reconnect'};before=self.store.read('gmail')
        with mock.patch('tkinter.messagebox.askyesno',return_value=False),mock.patch('privacy_guardian.oauth_sessions.reconnect_google') as again:setup.act(app,row);again.assert_not_called()
        # The fixture has no saved Google client, so reconnecting fails and must keep what was there.
        with mock.patch('tkinter.messagebox.askyesno',return_value=True),mock.patch('tkinter.messagebox.showerror') as error:setup.act(app,row)
        self.assertIn('Nothing was replaced',error.call_args.args[1]);self.assertEqual(self.store.read('gmail'),before)
        with mock.patch('tkinter.messagebox.askyesno',return_value=True),mock.patch('tkinter.messagebox.showinfo') as info,mock.patch('privacy_guardian.oauth_sessions.reconnect_google') as again:setup.act(app,row)
        again.assert_called_once();info.assert_called_once();app.disconnect_mailbox.assert_not_called();app.enroll_mailbox.assert_not_called()
        setup.act(app,{'key':'key','button':'Renew'});app.revoke_service_key.assert_called_once_with();app.enroll_service_key.assert_not_called()

    def test_window_from_home_highlights_next_step(self):
        from privacy_guardian import desktop
        try:window=tk.Tk()
        except tk.TclError as e:raise unittest.SkipTest('No Tk display: '+str(e))
        self.addCleanup(window.destroy);app=desktop.App(window,self.c)
        def walk(w):
            for c in w.winfo_children():
                yield c;yield from walk(c)
        def button(parent,text):return next(w for w in walk(parent) if isinstance(w,ttk.Button) and w.cget('text')==text)
        def dialogs():return [w for w in window.winfo_children() if isinstance(w,tk.Toplevel) and w.title()=='Setup checklist']
        with mock.patch.object(app,'with_vault',side_effect=lambda fn:fn(self.v)),mock.patch.object(window,'wait_window'),\
             mock.patch.object(setup,'task_state',return_value='missing'),mock.patch.object(app,'about_you',side_effect=lambda v:self.person()) as add,\
             mock.patch('privacy_guardian.google_oauth.downloaded_client',side_effect=[None,None,Path('client_secret_x.json')]) as found:
            button(app.profiles,'Setup checklist').invoke()
            d,=dialogs();add_button=button(d,'Add profile')
            self.assertEqual(str(add_button.cget('style')),'Primary.TButton')
            self.assertEqual(str(button(d,'Review emails').cget('state')),'disabled')
            add_button.invoke();add.assert_called_once()
            # No Google file yet: fetching it is the highlighted click. With the file there, connecting is.
            d,=dialogs();self.assertEqual(str(button(d,'Get the Google file').cget('style')),'Primary.TButton')
            self.assertNotEqual(str(button(d,'Connect Gmail').cget('style')),'Primary.TButton')
            button(d,'Refresh').invoke();self.assertEqual(str(button(d,'Connect Gmail').cget('style')),'Primary.TButton')

    def test_review_emails_opens_the_email_field_and_a_fix_unblocks_it(self):
        from privacy_guardian import desktop
        try:window=tk.Tk()
        except tk.TclError as e:raise unittest.SkipTest('No Tk display: '+str(e))
        self.addCleanup(window.destroy);self.gmail();app=desktop.App(window,self.c)
        i=self.v.put({'legal_name':'Fictional Setup Person','emails':'one@example.invalid, two@example.invalid'},'self');seen=[]
        def walk(w):
            for c in w.winfo_children():
                yield c;yield from walk(c)
        def button(parent,text):return next(w for w in walk(parent) if isinstance(w,ttk.Button) and w.cget('text')==text)
        def drive(d):
            seen.append(d.title())
            if d.title().startswith('View / Edit'):
                tree=next(w for w in walk(d) if isinstance(w,ttk.Treeview));self.assertEqual(tree.selection(),('emails:0',))
                button(d,'Edit selected').invoke();self.assertIn('valid single',info.call_args.args[1])
                button(d,'Edit selected').invoke();button(d,'Save changes').invoke()
            if d.winfo_exists():d.destroy()
        with mock.patch.object(app,'with_vault',side_effect=lambda fn:fn(self.v)),mock.patch.object(window,'wait_window',side_effect=drive),\
             mock.patch.object(desktop.messagebox,'askyesno',return_value=True) as ask,mock.patch.object(desktop.messagebox,'showinfo') as info,\
             mock.patch.object(desktop.simpledialog,'askstring',side_effect=['still wrong','one@example.invalid']):
            app.automatic_email_requests()
            self.assertIn('Email address 1 in your Centurion profile',ask.call_args_list[0].args[1])
            self.assertEqual(self.v.get(i)['attributes']['emails'],['one@example.invalid'])
            set_paused(self.root,False,confirmed=True);app.automatic_email_requests()
        self.assertEqual([t.split(' ')[0] for t in seen],['View','Automatic'])

    def sending(self,outcomes):
        """Press Send all now with a fake mail server; returns the final text and how often it was asked to send."""
        from privacy_guardian import desktop
        try:window=tk.Tk()
        except tk.TclError as e:raise unittest.SkipTest('No Tk display: '+str(e))
        self.addCleanup(window.destroy);app=desktop.App(window,self.c);calls=[];text=[]
        def walk(w):
            for c in w.winfo_children():
                yield c;yield from walk(c)
        def button(parent,label):return next(w for w in walk(parent) if isinstance(w,ttk.Button) and w.cget('text')==label)
        def smtp(*a):
            outcome=outcomes[len(calls)] if len(calls)<len(outcomes) else None;calls.append(a)
            # Sending runs beside the window, so the owner's click arrives on the window's own thread.
            if outcome=='stop':on_screen(lambda:button(app.dialog,'Stop').invoke())
            elif outcome=='close':on_screen(lambda:window.tk.call(app.dialog.protocol('WM_DELETE_WINDOW')))
            elif outcome=='pause':set_paused(self.root,True,confirmed=True)
            elif outcome:raise outcome
        from privacy_guardian.waiting import on_screen
        real=window.wait_window
        def wait(d):
            if d.title()!='Send all now':return
            app.dialog=d;label=next(w for w in walk(d) if isinstance(w,ttk.Label))
            def close():
                if any(isinstance(w,ttk.Button) and w.cget('text')=='Close' for w in walk(d)):text.append(d.getvar(str(label.cget('textvariable'))));d.destroy()
                else:d.after(20,close)
            close();real(d)
        with mock.patch.object(app,'with_vault',side_effect=lambda fn:fn(self.v)),mock.patch.object(window,'wait_window',side_effect=wait),\
             mock.patch.object(setup,'task_state',return_value='on'),mock.patch('tkinter.messagebox.askyesno',return_value=True),mock.patch.object(auto_send,'MANUAL_PAUSE',0),\
             mock.patch('privacy_guardian.saved_send.smtp_send',side_effect=smtp),mock.patch('privacy_guardian.oauth_sessions.google_refresh',side_effect=lambda d:('fictional',d)):
            setup.show(app,self.v);button(window,'Send all now').invoke()
        return text[0],len(calls)

    def ready_to_send(self,n=3):
        self.person();self.gmail();self.key();self.approve()
        self.assertFalse({r['key']:r for r in self.rows()}['approve']['send_all'])
        rows=auto_send._read(self.root,self.v.key);auto_send._write(self.root,self.v.key,rows[1:n+1])
        i=self.c.delivery.reserve(self.i,rows[0]['procedure_id']);self.c.delivery.finish(i,'smtp_accepted')
        self.assertTrue({r['key']:r for r in self.rows()}['approve']['send_all'])

    def test_send_all_now_sends_the_approved_emails(self):
        self.ready_to_send();text,calls=self.sending([])
        self.assertEqual(calls,3);self.assertIn('3 sent. All approved',text);self.assertEqual(auto_send.pending(self.root,self.v),[])

    def test_send_all_now_stops_at_the_first_problem(self):
        from privacy_guardian.outbound import NotSent
        for outcomes,sent,left,words in (([None,OSError('lost')],1,1,'may or may not'),([NotSent('x')],0,3,'could not be reached'),(['stop'],1,2,'Stopped. Unsent'),(['close'],1,2,'Stopped. Unsent'),(['pause'],1,2,'not paused')):
            with self.subTest(words=words):
                self.doCleanups();self.setUp();self.ready_to_send();text,calls=self.sending(outcomes)
                self.assertEqual(calls,len(outcomes));self.assertIn(str(sent)+' sent.',text);self.assertIn(words,text)
                set_paused(self.root,False,confirmed=True);self.assertEqual(len(auto_send.pending(self.root,self.v)),left)

    def test_add_profile_asks_again_for_a_bad_email(self):
        from privacy_guardian import desktop
        app=mock.Mock();app.with_vault.side_effect=lambda fn:fn(self.v)
        app.ask_secret.side_effect=['Fictional Setup Person','one@example.invalid two@example.invalid',' one@example.invalid ','','']
        with mock.patch.object(desktop.messagebox,'askyesno',return_value=True),mock.patch.object(desktop.messagebox,'showinfo') as info:desktop.App.add_profile(app)
        info.assert_called_once();i,=self.v.active_self_ids()
        self.assertEqual(self.v.get(i)['attributes']['emails'],'one@example.invalid')

if __name__=='__main__':unittest.main()
