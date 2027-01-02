"""Wrong, repeated, missed and hidden results of the daily jobs. Fictional people; no network, browser or mailbox."""
import json
import unittest
from datetime import timedelta
from unittest import mock
from privacy_guardian import (auto_forms,auto_send,automation_dashboard as dash,autopilot,check_back,confirm_links as links,form_fill,inbox_auto,
                              mail_progress,monitoring,popups,recheck,search_flow,service_credentials as keys,standing)
from tests import test_confirm_links as confirm,test_hands_off as hands,test_inbox_auto as inbox,test_recheck as again,test_self_search as seek,test_standalone as alone
from tests.test_service_review import Fake

def alone_only(cls,base):
    """Inherited tests already run in their own module."""
    for n in dir(base):
        if n.startswith('test_') and n not in vars(cls):setattr(cls,n,None)

class Replies(inbox.InboxAutoTests):
    def test_a_promise_or_a_partial_answer_is_not_a_completion(self):
        for text in ('Once your information has been removed, we will send you a confirmation.','We will let you know when your information has been removed.',
                     'Until deletion completed, your data may still appear.','Some of your information has been removed. The rest is exempt.',
                     'Your information has been removed from our mailing list. To be removed from our database, visit our opt-out form.',
                     'Request completed. We did find your data but will retain it.','We are unable to process requests by email. Please use our web form.'):
            with self.subTest(text):
                r=self.handle([self.message(text)]);self.assertEqual((r['recorded'],r['needs_owner']),(0,1));self.assertEqual(self.state(),'smtp_accepted')
    def test_a_clear_completion_still_counts(self):
        self.assertEqual(self.handle([self.message('Your information has been removed.')])['recorded'],1);self.assertEqual(self.state(),'completion_claimed')
    def test_one_unreadable_message_does_not_stop_the_rest(self):
        real=inbox.FakeMailbox.uid
        def uid(box,command,number,query):
            status,rows=real(box,command,number,query)
            if number=='101':rows=[(rows[0][0].replace(b'RFC822.SIZE ',b'RFC822.SIZE 9'),rows[0][1])]
            return status,rows
        good=self.message('Your information has been removed.')
        scope=lambda self_,*a,**k:setattr(self_,'scope','x')
        with mock.patch.object(inbox.FakeMailbox,'uid',uid),mock.patch.object(mail_progress.Progress,'finish',lambda *a:None):
            init=mail_progress.Progress.__init__
            def start(p,*a,**k):init(p,*a,**k);p.scope='x'
            with mock.patch.object(mail_progress.Progress,'__init__',start):r=self.handle([self.message('Anything'),good])
        self.assertEqual((r['status'],r['unreadable'],r['recorded'],r['needs_owner']),('ok',1,1,1))
alone_only(Replies,inbox.InboxAutoTests)

class Mailbox(alone.Recovery):
    def test_reading_starts_at_the_first_request(self):
        seen=[]
        class Box(alone.Gmail):
            def uid(self,command,*args):
                if command=='SEARCH':seen.append(args)
                return super().uid(command,*args)
        self.mail=Box([self.c.message('Your information has been removed.')]);self.check()
        created=next(iter(self.c.c.delivery.list()))['created']
        from datetime import datetime
        self.assertEqual(seen[0][1:3],('SINCE',mail_progress.imap_day(datetime.fromisoformat(created)-timedelta(days=2))))
alone_only(Mailbox,alone.Recovery)

class Links(confirm.Runs):
    def test_a_crash_after_the_click_never_opens_it_again(self):
        m=self.message('Please verify your email: https://apollo.io/confirm/abc')
        with mock.patch.object(links,'_get',side_effect=KeyboardInterrupt) as get:
            with self.assertRaises(KeyboardInterrupt):self.handle([m])
            self.handle([m]);self.assertEqual(get.call_count,1)
        self.assertEqual([r['action'] for r in inbox_auto.findings(self.c.delivery)],['owner_link'])
    def test_old_mail_does_not_crowd_out_a_new_link(self):
        self.form();old=[confirm.mail(f'Newsletter {n}',when=self.now) for n in range(7)];new=confirm.mail(when=self.now)
        self.assertEqual(self.handle([new,new]+old)['links_opened'],1);self.assertEqual(len(self.opened),1)
    def test_a_link_over_the_limit_is_handed_over_before_it_runs_out(self):
        self.form(days=6);m=[confirm.mail(f'Please confirm your request: https://www.datonics.com/confirm?t={n}',when=self.now) for n in range(4)]
        r=self.handle(m);self.assertEqual((r['links_opened'],r['needs_owner']),(3,1))
    def test_page_that_did_not_finish(self):
        for body in ('<p>This link has expired.</p>','<button type="submit">Confirm my request</button>','<input type="submit" value="Verify">'):
            with self.subTest(body):self.assertFalse(links.finished(body))
        self.assertTrue(links.finished('<h1>Thank you, your request is confirmed.</h1><button>Search</button>'))
    def test_a_privacy_policy_link_is_not_the_confirmation(self):
        self.assertIsNone(confirm.pick('Please confirm your request by replying. https://www.datonics.com/privacy'))
        self.assertIsNotNone(confirm.pick('Please verify your email address: https://privacy.datonics.com/r/9'))
alone_only(Links,confirm.Runs)

class Forms(hands.Forms):
    def test_a_form_that_never_opens_goes_to_the_owner(self):
        self.ready()
        for day,kept in ((0,'failed-1'),(1,'failed-2'),(2,'failed')):
            with mock.patch.object(self,'now',self.now+timedelta(days=day)):self.assertEqual(self.go(error=OSError('down'))[0]['failed'],1)
            self.assertEqual(self.state(),{'mylife-deletion':kept})
        self.assertEqual(self.go()[1],[])
        self.assertIn('three days',search_flow.steps(mock.Mock(core=self.core),self.v,self.pid)[1]['mylife-deletion']['note'])
    def test_sent_but_not_recorded_is_said_and_not_repeated(self):
        self.ready()
        with mock.patch.object(search_flow,'mark_sent',side_effect=ValueError):r,_=self.go('sending','submitted')
        self.assertEqual((r['sent'],r['unrecorded']),(1,1));self.assertEqual(self.go('sending')[1],[])
        self.assertIn('Do not send it again',search_flow.steps(mock.Mock(core=self.core),self.v,self.pid)[1]['mylife-deletion']['note'])
    def test_an_explanation_is_not_an_acceptance(self):
        for text in ('once your request has been received we will look for your record','if your form was submitted twice, call us'):self.assertFalse(form_fill.says_accepted(text))
        for text in ('your request has been received','if you need help, call us. your request has been received.'):self.assertTrue(form_fill.says_accepted(text))
alone_only(Forms,hands.Forms)

class InARow(hands.Windows):
    def test_a_form_that_may_have_arrived_is_not_in_the_row(self):
        standing.allow(self.core.root,self.v,'forms',confirmed=True)
        self.save('mylife','https://www.mylife.com/fictional');auto_forms.mark(self.core.delivery,'mylife-deletion',self.pid,'unconfirmed')
        sent=[]
        def session(*a,finish,sending=None,**k):sent.append(sending);finish(None);return ['last']
        with mock.patch.dict(form_fill.READY,{'mylife-deletion':('name','state')},clear=True),mock.patch('privacy_guardian.playwright_assist.available',return_value=True),\
             mock.patch.object(form_fill,'session',session),mock.patch.object(hands.by_hand,'attend',return_value=False),mock.patch.object(hands.by_hand,'messagebox') as box:
            box.askyesno.return_value=True;_,d=self.start()
            self.assertFalse([b for b in self.walk(d) if b.winfo_class()=='TButton' and 'one after another' in str(b.cget('text')) and b.winfo_manager()])
            self.button(d,'Fill it in for me').invoke();self.window.update()
        self.assertEqual(sent,[None])  # filled in, but only the owner sends it
alone_only(InARow,hands.Windows)

class Rechecks(again.RecheckTests):
    def test_no_answer_is_tried_again_soon_but_not_for_ever(self):
        self.status=None
        self.assertEqual([self.run_at(d)['checked'] for d in (31,32,33,34,35,36)],[1,1,1,1,0,0])
        self.status=404;self.assertEqual(self.run_at(65)['still_gone'],1);self.assertEqual(self.run_at(67)['checked'],0)
alone_only(Rechecks,again.RecheckTests)

class Hidden(hands.FollowUps):
    def test_an_email_job_that_stopped_is_noticed(self):
        standing.allow(self.core.root,self.v,'emails',confirmed=True);self.v.pilot('Automatic',confirmed=True)
        self.assertIn('AutoSend',[t for t,_ in autopilot.diagnostics(self.core.root,'Automatic',now=self.now)])
        self.assertTrue(dash.ran(self.core.root,now=self.now,vault=self.v)[0]['late'])
        self.daily();self.assertEqual(autopilot.diagnostics(self.core.root,'Automatic',now=self.now),[])
    def test_first_emails_that_cannot_be_prepared_are_said(self):
        standing.allow(self.core.root,self.v,'emails',confirmed=True);self.page();shown=[]
        with mock.patch.object(auto_send,'initial_candidates',side_effect=ValueError('Enroll')):
            keys.enroll(self.core.root,hands.base.base.PASS,confirmed=True,now=self.now,backend=Fake)
            r=auto_send.run_once(self.core.root,backend=Fake,clock=lambda:self.now,show=shown.append)
        self.assertEqual((r['sent'],r['problem']),(0,'prepare'));self.assertIn('could not be prepared',shown[0])
    def test_failing_runs_speak_up_once_a_week(self):
        root=self.core.root;monitoring.save(root,dict(monitoring.DEFAULTS,popups=True));standing.allow(root,self.v,'emails',confirmed=True);shown=[]
        def day(n):return auto_send.run_once(root,backend=Fake,clock=lambda:self.now+timedelta(days=n),show=shown.append)
        counts=[]
        for n in range(10):self.assertEqual(day(n)['status'],'unavailable');counts.append(len(shown))  # no key was set up
        self.assertEqual(counts,[0,1,1,1,1,1,1,1,2,2])
        recheck.enable(root,self.v,confirmed=True)
        for n in (9,10):recheck.run_once(root,backend=Fake,clock=lambda:self.now+timedelta(days=n),show=shown.append)
        self.assertEqual(len(shown),2)  # one message for all jobs
        self.core.set_paused(True,confirmed=True);day(20);self.assertEqual(len(shown),2)
alone_only(Hidden,hands.FollowUps)

class Search(seek.Running):
    def test_a_site_without_the_middle_name_is_still_found(self):
        sent=[]
        def fake(p,k):
            sent.append(p['q']);return seek.answer(('https://www.spokeo.com/x','Fictional Searcher, Sampletown, PA','')) if '"Fictional Searcher"' in p['q'] else seek.answer()
        self.assertEqual(self.go(fake,['spokeo'])[1][0]['result'],'likely')
        self.assertEqual(sent,['site:spokeo.com "Fictional Q Searcher"','site:spokeo.com "Fictional Searcher"'])
alone_only(Search,seek.Running)

if __name__=='__main__':unittest.main()
