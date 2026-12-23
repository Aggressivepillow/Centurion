"""Check back after a request. Fictional people, fake mail transport; no network, browser or mailbox."""
import unittest
from datetime import datetime,timedelta,timezone
from tkinter import ttk
from unittest import mock
from privacy_guardian import auto_send,check_back,followup,recheck,reply_sort
from privacy_guardian.check_back import BACK,DONE,GONE,LATE,NEEDS,NO_PAGE,NOT_LOOKED,STILL,UNCLEAR,UNSURE,WAITING,WORKING
from privacy_guardian.migration_inventory import validate_ledger
from privacy_guardian.oauth_store import OAuthStore
from privacy_guardian.outbound import NotSent
from privacy_guardian.service_cases import ServiceCases
from tests import test_self_search as base
from tests.test_auto_send import SCOPES,TOKEN

LOOKER,TRACER='privacy-peoplelooker-com','privacy-infotracer-com'

class Setup(base.Base):
    def setUp(self):
        super().setUp();self.sent=[]
        self.args=(self.core.root,self.v,self.core.registry,self.core.delivery,self.core.operations)
        self.store=OAuthStore(self.core.root,self.v)
        self.store.write('gmail',{'mailbox':'sender@example.invalid','credentials':{'scopes':SCOPES,'token_uri':TOKEN,'token':'old'}},expected=None)
    def ago(self,days):return self.now-timedelta(days=days)
    def email(self,pid=LOOKER,days=20,exposure=None):
        i=self.core.delivery.reserve(self.pid,pid,self.ago(days),message_id=f'<{pid}@example.invalid>',exposure_id=exposure)
        self.core.delivery.finish(i,'smtp_accepted',self.ago(days));return i
    def page(self,broker='peoplelooker',url='https://www.peoplelooker.com/fictional',days=25,sure=True):
        attrs=base.PERSON if sure else {'legal_name':base.PERSON['legal_name']}
        return self.core.exposure_ledger(self.v).add(self.v,self.pid,self.core.broker(broker),url,attrs,attested=True,now=self.ago(days))
    def rows(self,days=0):return check_back.rows(self.core,self.v,self.pid,now=self.now+timedelta(days=days))
    def look(self,i,result,days=0):
        return check_back.record_look(self.core,self.v,i,result,expected=self.core.exposure_ledger(self.v).get(i),attested=True,now=self.now+timedelta(days=days))
    def request(self,i):return next(r for r in self.core.delivery.list() if r['id']==i)
    def approve(self,i):
        _,digest=auto_send.preview_followup(*self.args,self.store,i)
        return auto_send.grant_followup(*self.args,self.store,i,digest,confirmed=True,mailbox_reviewed=True)
    def deliver(self,transport=None,**kw):
        return auto_send.run_with_vault(self.core.root,self.v,transport=transport or (lambda *a:self.sent.append(a[3])),refresh_google=lambda x:('fresh',dict(x,token='fresh')),**kw)

class Rows(Setup):
    def test_waiting_then_late(self):
        self.email(days=5);r,=self.rows().values()
        self.assertEqual((r['site'],r['listing'],r['request']['status'],r['now'],r['followup']),('PeopleLooker',NO_PAGE,WAITING,False,False))
        r,=self.rows(10).values();self.assertEqual((r['request']['status'],r['now'],r['followup']),(LATE,True,True))
    def test_the_page_is_looked_at_before_a_follow_up(self):
        for sure in (True,False):
            with self.subTest(sure=sure):
                i=self.page(sure=sure,url='https://www.peoplelooker.com/'+str(sure))
                if sure:self.email()
                r=self.rows()[i];self.assertEqual((r['listing'],r['followup'],r['now']),(NOT_LOOKED,False,True))
                self.look(i,'still');r=self.rows()[i];self.assertEqual((r['listing'],r['followup']),(STILL,True))
    def test_a_form_sent_instead_of_an_email_is_one_row(self):
        i=self.email('zoominfo-profile');self.assertEqual([r['request']['kind'] for r in self.rows().values()],['email'])
        self.core.operations.start('zoominfo-assisted');self.core.operations.record('zoominfo-assisted','record_submitted',attested=True)
        self.assertEqual([r['request']['kind'] for r in self.rows().values()],['form'])
        reply_sort.record(self.core.delivery,self.v,self.request(i),'use_form',attested=True)
        self.assertEqual([r['request']['kind'] for r in self.rows().values()],['form'])
    def test_gone_then_back(self):
        for sure in (True,False):
            with self.subTest(sure=sure):
                i=self.page(sure=sure,url='https://www.peoplelooker.com/'+str(sure))
                if sure:self.email()
                self.look(i,'gone');r=self.rows()[i];self.assertEqual((r['listing'],r['now'],r['ask'],r['followup']),(GONE,False,False,False))
                self.assertTrue(self.rows(31)[i]['now']);self.look(i,'unsure',31);self.assertEqual(self.rows(31)[i]['listing'],UNSURE)
                self.look(i,'still',32);r=self.rows(32)[i];self.assertEqual((r['listing'],r['ask'],r['now']),(BACK,True,True))
                self.look(i,'still',33);self.assertEqual(self.rows(33)[i]['listing'],BACK)
        validate_ledger(self.core.root/'delivery.db')
    def test_a_claim_is_checked_not_believed(self):
        i=self.page();e=self.email();self.core.delivery.review(e,'completion_claimed',attested=True,now=self.now)
        r=self.rows()[i];self.assertEqual((r['listing'],r['request']['status'],r['now']),(NOT_LOOKED,DONE,True))
        self.look(i,'still',1);r=self.rows(1)[i];self.assertTrue(r['ask'])
        check_back.asked_again(self.core,self.v,self.pid,r,attested=True,now=self.now+timedelta(days=1))
        r=self.rows(1)[i];self.assertEqual((r['request']['status'],r['now'],r['ask']),(WORKING,False,False))
    def test_an_answered_request_gets_the_legal_time(self):
        e=self.email(days=20);self.core.delivery.review(e,'acknowledged',attested=True,now=self.ago(18))
        r,=self.rows().values();self.assertEqual((r['request']['status'],r['now']),(WORKING,False))
        r,=self.rows(26).values();self.assertEqual(r['request']['status'],LATE)
    def test_replies_and_unclear_sends(self):
        e=self.email();self.core.delivery.review(e,'manual_review',attested=True)
        self.core.delivery.reserve(self.pid,TRACER,message_id='<x@example.invalid>')
        self.assertEqual({r['request']['status'] for r in self.rows().values()},{NEEDS,UNCLEAR});self.assertFalse(any(r['followup'] for r in self.rows().values()))
    def test_forms_and_pages_done_by_hand(self):
        form=self.page('truthfinder','https://www.truthfinder.com/fictional');pid='peopleconnect-suppression'
        self.core.operations.start(pid,self.ago(20));self.core.operations.record(pid,'record_submitted',attested=True,now=self.ago(20))
        url='https://www.radaris.com/fictional';hand=self.page('radaris',url,sure=False)
        service=ServiceCases(self.core.root,self.v);case=service.add(self.pid,'broker-form',url,confirmed=True,now=self.ago(20));service.record(case,'submitted',attested=True,now=self.ago(20))
        for i in (form,hand):
            self.assertEqual(self.rows()[i]['request']['status'],LATE);self.look(i,'still');r=self.rows()[i];self.assertTrue(r['ask'] and not r['followup'])
            self.assertTrue(check_back.link(r,self.now.date()).startswith('https://'))
            check_back.asked_again(self.core,self.v,self.pid,r,attested=True,now=self.now+timedelta(minutes=1))
            r=self.rows(1)[i];self.assertEqual((r['request']['status'],r['now']),(WAITING,False))
    def test_a_form_that_came_back_early_waits_for_its_date(self):
        i=self.page('truthfinder','https://www.truthfinder.com/fictional');pid='peopleconnect-suppression'
        self.core.operations.start(pid,self.ago(5));self.core.operations.record(pid,'record_submitted',attested=True,now=self.ago(5))
        self.look(i,'gone');self.look(i,'still',1);r=self.rows(1)[i];self.assertEqual((r['listing'],r['ask'],r['now']),(BACK,False,False))
        self.assertTrue(self.rows(10)[i]['ask'])
    def test_pages_without_a_request_and_other_people_are_left_out(self):
        self.page();other=self.v.put(dict(base.PERSON,legal_name='Other Fictional'),'self')
        self.core.delivery.reserve(other,LOOKER,message_id='<o@example.invalid>');self.assertEqual(self.rows(),{})
    def test_look_needs_the_owner_and_the_same_record(self):
        i=self.page();data=self.core.exposure_ledger(self.v).get(i)
        with self.assertRaises(ValueError):check_back.record_look(self.core,self.v,i,'gone',expected=data)
        self.look(i,'still')
        with self.assertRaises(ValueError):check_back.record_look(self.core,self.v,i,'gone',expected=data,attested=True)

class FollowUps(Setup):
    def test_approved_follow_up_is_sent_once(self):
        i=self.email();self.assertEqual(self.deliver()['sent'],0);self.approve(i)
        r,=self.rows().values();self.assertTrue(r['approved'] and not r['followup'])
        self.assertEqual(self.deliver()['sent'],1);self.assertEqual(self.deliver()['sent'],0);self.assertEqual(len(self.sent),1)
        self.assertEqual(str(self.sent[0]['To']),auto_send.DESTINATIONS[LOOKER]);self.assertIn('following up',self.sent[0].get_content())
        self.assertNotIn('5555550100',self.sent[0].get_content())
        r,=self.rows().values();self.assertEqual((r['request']['status'],r['followed_up']),(WAITING,True))
        r,=self.rows(15).values();self.assertTrue(r['ask'] and not r['followup'])
        with self.assertRaises(LookupError):auto_send.preview_followup(*self.args,self.store,i)
    def test_an_answer_or_a_removed_page_drops_the_approval(self):
        a=self.email();b=self.email(TRACER);page=self.page('research-d698aeda3beb3d9d867f8ff7','https://infotracer.com/fictional')
        self.approve(a);self.approve(b);self.core.delivery.review(a,'acknowledged',attested=True);self.look(page,'gone')
        r=self.deliver();self.assertEqual((r['sent'],r['skipped'],self.sent),(0,2,[]));self.assertEqual(auto_send.pending(self.core.root,self.v),[])
    def test_a_waiting_reply_blocks_it(self):
        i=self.email()
        with mock.patch('privacy_guardian.inbox_auto.pending_reviews',return_value=[{'profile_id':self.pid,'procedure_id':LOOKER}]):
            with self.assertRaises(LookupError):self.approve(i)
    def test_early_cancelled_paused_and_unlisted(self):
        early=self.email(TRACER,days=3)
        with self.assertRaises(LookupError):self.approve(early)
        i=self.email();self.approve(i)
        self.core.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):self.deliver()
        self.assertEqual(self.sent,[]);self.core.set_paused(False,confirmed=True)
        self.assertEqual(len(auto_send.pending(self.core.root,self.v)),1)
        self.assertEqual(auto_send.revoke_followup(self.core.root,self.v,i),{'removed':1});self.assertEqual(self.deliver()['sent'],0)
        other=self.email('traackr-influencer')
        with self.assertRaises(LookupError):self.approve(other)
        with self.assertRaises(ValueError):auto_send.grant_followup(*self.args,self.store,i,'x',confirmed=True)
    def test_shares_the_daily_limit(self):
        pids=list(auto_send.DESTINATIONS)[:5]
        for pid in pids:self.approve(self.email(pid))
        self.assertEqual(self.deliver()['sent'],auto_send.MAX_PER_RUN);self.assertEqual(self.deliver()['sent'],0)
        self.assertEqual(len(auto_send.pending(self.core.root,self.v)),2)
    def test_a_failed_connection_keeps_the_one_follow_up(self):
        i=self.email();before=self.request(i);events=self.core.delivery.history(i);self.approve(i)
        def down(*a):raise NotSent('down')
        self.assertEqual(self.deliver(down)['problem'],'mail_server');self.assertEqual((self.request(i),self.core.delivery.history(i)),(before,events))
        self.assertFalse(self.core.delivery.followup_used(i));self.assertEqual(self.deliver()['sent'],1)
    def test_an_uncertain_follow_up_is_never_repeated(self):
        i=self.email();self.approve(i)
        def lost(*a):raise OSError('lost')
        self.assertEqual(self.deliver(lost)['uncertain'],1);self.assertEqual(self.request(i)['state'],'delivery_uncertain');self.assertEqual(self.deliver()['sent'],0)

class Blocked(Setup):
    def test_a_site_that_refuses_is_not_asked_again(self):
        now=self.now;pages=[self.page('apollo','https://apollo.io/fictional-'+x,sure=True) for x in 'ab']
        self.core.operations.start('zoominfo-assisted',now)
        calls=[];e=self.email('apollo-privacy',days=20,exposure=pages[0])
        for status in (403,200):
            for days in (31,62,93):recheck.run_with_vault(self.core.root,self.v,transport=lambda u:calls.append(u) or status,now=now+timedelta(days=days),sleep=lambda s:None)
        self.assertEqual(len(calls),1)
        row,=recheck.listings(*self.args,now=now+timedelta(days=100));self.assertEqual((row['due'],row['last_result']),(False,'blocked'));self.assertIn('look yourself',recheck.LABELS['blocked'])
        from privacy_guardian.listing_probe import probe
        for i in pages:
            with self.assertRaises(ValueError):probe(*self.args[:4],i,confirmed=True,transport=lambda u:self.fail('asked again'))

class Dialog(base.Window):
    ago=Setup.ago;email=Setup.email;page=Setup.page;rows=Setup.rows
    def test_look_then_approve_then_cancel(self):
        OAuthStore(self.core.root,self.v).write('gmail',{'mailbox':'sender@example.invalid','credentials':{'scopes':SCOPES,'token_uri':TOKEN,'token':'old'}},expected=None)
        i=self.page(sure=False);self.email();opened=[]
        with mock.patch.object(check_back.messagebox,'askyesno',return_value=True) as ask,mock.patch('webbrowser.open',side_effect=lambda u:opened.append(u) or True):
            self.button(self.window,'Check back').invoke();d=self.top(check_back.TITLE);tree=next(w for w in self.walk(d) if isinstance(w,ttk.Treeview));self.window.update()
            state=lambda text:str(self.button(d,text).cget('state'))
            self.assertEqual(tree.selection(),(i,));self.assertEqual(state('Read follow-up'),'disabled')
            self.button(d,'Open page').invoke();self.assertEqual(opened,['https://www.peoplelooker.com/fictional'])
            self.button(d,'Still there').invoke();self.window.update();self.assertEqual((tree.set(i,'Your page'),state('Read follow-up')),(STILL,'normal'))
            self.button(d,'Read follow-up').invoke();self.window.update();self.assertIn('To: privacy@peoplelooker.com',ask.call_args[0][1])
            self.assertEqual(tree.set(i,'The company'),'Follow-up approved');self.assertEqual(len(auto_send.pending(self.core.root,self.v)),1)
            self.button(d,'Cancel follow-up').invoke();self.window.update();self.assertEqual(auto_send.pending(self.core.root,self.v),[])
            self.button(d,'It is gone').invoke();self.window.update();self.assertEqual(tree.set(i,'Your page'),GONE);self.button(d,'It is back')
        d.destroy()
    def test_paused_opens_nothing_and_a_no_saves_nothing(self):
        i=self.page(sure=False);self.email();self.core.set_paused(True,confirmed=True)
        with mock.patch.object(check_back.messagebox,'askyesno',return_value=False),mock.patch('webbrowser.open',side_effect=AssertionError):
            d=check_back.dialog(self.app,self.v,self.pid);self.window.update();self.button(d,'Open page').invoke();self.button(d,'It is gone').invoke()
            self.assertEqual(self.rows()[i]['listing'],NOT_LOOKED);d.destroy()
    def test_empty(self):
        d=check_back.dialog(self.app,self.v,self.pid);self.assertIn('No requests yet',check_back.summary({}));d.destroy()

if __name__=='__main__':unittest.main()
