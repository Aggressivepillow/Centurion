"""Automate everything, automatic follow-ups, one-page approval and forms in a row. Fictional people; no network, browser or mailbox."""
import json
import tkinter as tk
import unittest
from datetime import timedelta
from tkinter import ttk
from unittest import mock
from privacy_guardian import auto_followup,auto_forms,auto_send,standing,service_credentials as keys,by_hand,check_back,form_fill,hands_off,inbox_auto,monitoring,recheck,search_flow,today
from privacy_guardian.service_credentials import enroll
from tests import test_by_hand as hand
from tests import test_check_back as base
from tests.test_service_review import Fake

LOOKER,TRACER=base.LOOKER,base.TRACER

class FollowUps(base.Setup):
    def allow(self):auto_followup.enable(self.core.root,self.v,confirmed=True);inbox_auto.enable(self.core.root,self.v,confirmed=True);self.inbox()
    def inbox(self,hours=2,**change):
        status={'format':'PG-INBOX-AUTO-STATUS-1','checked_at':(self.now-timedelta(hours=hours)).isoformat(),'status':'ok','more':False,'unreadable':0,'skipped_headers':0,**change}
        (self.core.root/inbox_auto.STATUS).write_text(json.dumps(status),encoding='utf-8')
    def daily(self,**kw):
        if not getattr(self,'key',None):enroll(self.core.root,base.base.PASS,confirmed=True,now=self.now,backend=Fake);self.key=True
        return auto_send.run_once(self.core.root,backend=Fake,refresh_google=lambda x:('fresh',dict(x,token='fresh')),transport=lambda *a:self.sent.append(a[3]),clock=lambda:self.now,show=lambda t:None,**kw)
    def saved(self):return auto_send._read(self.core.root,self.v.key)
    def test_off_until_agreed(self):
        self.email();self.inbox();inbox_auto.enable(self.core.root,self.v,confirmed=True)
        with self.assertRaises(ValueError):auto_followup.enable(self.core.root,self.v)
        self.assertEqual(auto_followup.prepare(self.core.root,self.v,now=self.now),0);self.assertEqual(self.daily()['status'],'not_enabled')
    def test_a_late_request_gets_one_follow_up(self):
        self.allow();i=self.email();self.email(TRACER,days=2);r=self.daily();self.assertEqual((r['status'],r['sent']),('ok',1))
        self.assertEqual(self.sent[0]['To'],auto_send.DESTINATIONS[LOOKER]);self.assertTrue(self.core.delivery.followup_used(i));self.assertEqual(self.saved(),[])
        text=' '.join(self.sent[0].get_content().split())
        for part in auto_followup.WORDING.split('(the day you asked)'):self.assertIn(part,text)
        self.assertEqual(self.daily()['sent'],0);self.assertEqual(len(self.sent),1)
    def test_needs_a_recent_complete_inbox_run(self):
        self.allow();self.email()
        for bad in (dict(hours=60),dict(hours=-3),dict(status='unavailable'),dict(more=True),dict(unreadable=1),dict(skipped_headers=2)):
            with self.subTest(bad=bad):self.inbox(**bad);self.assertEqual(self.daily()['sent'],0)
        self.inbox();inbox_auto.disable(self.core.root);self.assertEqual(self.daily()['sent'],0);self.assertEqual(self.sent,[])
    def test_mode_and_pause_hold_it(self):
        self.allow();self.email()
        for mode in ('Assisted','Manual'):self.v.pilot(mode,confirmed=True);self.assertEqual(self.daily()['status'],'held')
        self.v.pilot('Automatic',confirmed=True);self.core.set_paused(True,confirmed=True);self.daily();self.assertEqual(self.sent,[])
        self.core.set_paused(False,confirmed=True);self.assertEqual(self.daily()['sent'],1)
    def test_answered_or_gone_is_left_alone(self):
        self.allow();i=self.email(TRACER);self.core.delivery.review(i,'manual_review',attested=True)
        page=self.page();self.email();self.look(page,'gone')
        self.assertEqual(self.daily()['sent'],0)
    def test_an_edited_setting_counts_as_off(self):
        self.allow();p=self.core.root/auto_followup.SETTINGS;data=json.loads(p.read_text());data['settings']['granted']='x';p.write_text(json.dumps(data))
        self.assertFalse(auto_followup.enabled(self.core.root,self.v))
    def test_daily_cap_and_nothing_left_for_send_all_now(self):
        self.allow()
        for pid in list(auto_send.DESTINATIONS)[:5]:self.email(pid)
        self.assertEqual(auto_followup.prepare(self.core.root,self.v,now=self.now),3)
        # A crash could leave these behind. Only the scheduled run may use them.
        self.assertEqual(auto_send.pending(self.core.root,self.v),[]);self.assertEqual(self.deliver()['sent'],0);self.assertEqual(len(self.saved()),3)
        self.assertEqual(self.daily()['sent'],3);self.assertEqual(self.saved(),[]);self.assertEqual(self.daily()['sent'],0)
    def test_owner_approvals_go_first_and_stay(self):
        self.allow();i=self.email();self.email(TRACER);self.approve(i)
        auto_followup.prepare(self.core.root,self.v,now=self.now);auto_followup.clear(self.core.root,self.v)
        self.assertEqual([a['request_id'] for a in self.saved()],[i])
    def test_check_back_stops_asking_for_a_week(self):
        i=self.email(days=14);self.assertTrue(self.rows()['email:'+i]['followup']);self.allow()
        r=self.rows()['email:'+i];self.assertFalse(r['now']);self.assertIn('by itself',r['next'])
        later=self.now+timedelta(days=8);self.inbox(hours=-190);self.assertTrue(check_back.rows(self.core,self.v,self.pid,now=later)['email:'+i]['now'])

class FirstEmails(FollowUps):
    def test_only_companies_with_a_saved_page_and_only_when_allowed(self):
        self.page();self.assertEqual(self.daily()['status'],'not_enabled')
        standing.allow(self.core.root,self.v,'emails',confirmed=True);r=self.daily();self.assertEqual((r['status'],r['sent']),('ok',1))
        self.assertEqual([m['To'] for m in self.sent],[auto_send.DESTINATIONS[LOOKER]]);self.assertEqual(self.saved(),[]);self.assertEqual(self.daily()['sent'],0)
    def test_held_page_gone_or_mode(self):
        standing.allow(self.core.root,self.v,'emails',confirmed=True);i=self.page()
        self.v.pilot('Assisted',confirmed=True);self.assertEqual(self.daily()['status'],'held')
        self.v.pilot('Automatic',confirmed=True);self.look(i,'gone');self.assertEqual(self.daily()['sent'],0);self.assertEqual(self.sent,[])
    def test_edited_permission_is_off(self):
        with self.assertRaises(ValueError):standing.allow(self.core.root,self.v,'emails')
        standing.allow(self.core.root,self.v,'key',confirmed=True)
        (self.core.root/standing.name('emails')).write_bytes((self.core.root/standing.name('key')).read_bytes())
        self.assertFalse(standing.allowed(self.core.root,self.v,'emails'));self.assertTrue(standing.allowed(self.core.root,self.v,'key'))

class Key(base.Setup):
    def setUp(self):super().setUp();keys.enroll(self.core.root,base.base.PASS,confirmed=True,now=self.now,backend=Fake)
    def renew(self,days):return standing.renew_key(self.core.root,self.v,now=self.now+timedelta(days=days),backend=Fake)
    def valid(self,days):return keys.status(self.core.root,now=self.now+timedelta(days=days),backend=Fake)['valid']
    def test_only_with_permission_and_only_late(self):
        self.assertFalse(self.renew(20));standing.allow(self.core.root,self.v,'key',confirmed=True);self.assertFalse(self.renew(5))
        self.assertTrue(self.renew(20));self.assertTrue(self.valid(45));self.assertFalse(self.valid(51));self.assertEqual(keys.load(self.core.root,now=self.now+timedelta(days=45),backend=Fake),self.v.key)
    def test_revoked_or_changed_is_never_revived(self):
        standing.allow(self.core.root,self.v,'key',confirmed=True);keys.revoke(self.core.root,confirmed=True,backend=Fake);self.assertFalse(self.renew(20));self.assertFalse(keys.available(self.core.root))
        keys.enroll(self.core.root,base.base.PASS,confirmed=True,now=self.now,backend=Fake)
        with mock.patch.object(keys,'digest',return_value='0'*64),self.assertRaises(ValueError):self.renew(20)
        self.assertTrue(self.valid(10));self.assertFalse(list(self.core.root.glob('*.new')))

class Forms(base.Setup):
    def go(self,*outcomes,error=None):
        calls=[]
        def session(vault,profile,pid,values,*,sending,finish,**kw):
            calls.append((pid,values));self.assertTrue(kw['unattended'])
            for o in outcomes:sending(o)
            if error:raise error
            return []
        return auto_forms.run_with_vault(self.core.root,self.v,now=self.now,session=session),calls
    def ready(self):
        p=mock.patch.dict(form_fill.READY,{'mylife-deletion':('name','city','state','zip')},clear=True);p.start();self.addCleanup(p.stop)
        self.page('mylife','https://www.mylife.com/fictional');standing.allow(self.core.root,self.v,'forms',confirmed=True)
    def state(self):return {r['procedure_id']:r['outcome'] for r in auto_forms.attempts(self.core.delivery)}
    def test_accepted_form_is_recorded_once(self):
        self.ready();r,calls=self.go('sending','submitted');self.assertEqual((r['sent'],len(calls)),(1,1));self.assertEqual(set(calls[0][1]),{'first','last','name','city','state','zip'})
        self.assertEqual({c['state'] for c in self.core.operations.status()['cases']},{'submitted'});self.assertEqual(self.go('sending','submitted')[1],[])
        from privacy_guardian.migration_inventory import validate_ledger
        validate_ledger(self.core.root/'delivery.db')
    def test_unclear_or_interrupted_is_never_repeated(self):
        for outcomes,error,kept in ((('sending','handed_over_unconfirmed'),None,'unconfirmed'),(('sending',),RuntimeError('closed'),'sending')):
            with self.subTest(kept):
                if not self.state():self.ready()
                else:
                    with self.core.delivery.connect() as db:db.execute('DELETE FROM form_attempts')
                r,_=self.go(*outcomes,error=error);self.assertEqual((r['sent'],r['uncertain']),(0,1));self.assertEqual(self.state(),{'mylife-deletion':kept});self.assertEqual(self.go('sending')[1],[])
                row=search_flow.steps(mock.Mock(core=self.core),self.v,self.pid)[1]['mylife-deletion'];self.assertEqual(row['status'],search_flow.TODO);self.assertIn('before sending it again',row['note'])
    def test_human_check_goes_to_the_owner_and_a_dead_site_is_retried(self):
        self.ready();r,_=self.go(error=OSError('offline'));self.assertEqual((r['failed'],self.state()),(1,{'mylife-deletion':'failed-1'}))
        r,_=self.go('handed_over_challenge');self.assertEqual((r['needs_owner'],self.state()),(1,{'mylife-deletion':'owner'}))
    def test_cap_permission_and_pause(self):
        self.ready()
        for n in range(auto_forms.MAX_PER_DAY):auto_forms.mark(self.core.delivery,f'x{n}',self.pid,'owner',self.now)
        self.assertEqual(self.go()[1],[])
        with self.core.delivery.connect() as db:db.execute('DELETE FROM form_attempts')
        standing.withdraw(self.core.root,'forms');self.assertEqual(self.go()[1],[])
        standing.allow(self.core.root,self.v,'forms',confirmed=True);self.core.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):self.go(error=OSError())
    def test_run_once(self):
        keys.enroll(self.core.root,base.base.PASS,confirmed=True,now=self.now,backend=Fake);shown=[]
        run=lambda:auto_forms.run_once(self.core.root,backend=Fake,session=lambda *a,sending,**k:[sending('sending'),sending('submitted_check_email')],clock=lambda:self.now,show=shown.append)
        self.assertEqual(run()['status'],'not_enabled');self.ready();self.v.pilot('Assisted',confirmed=True);self.assertEqual(run()['status'],'held')
        self.v.pilot('Automatic',confirmed=True);r=run();self.assertEqual((r['status'],r['sent'],r['check_email']),('ok',1,1));self.assertIn('link to confirm',shown[0]);self.assertNotIn('MyLife',shown[0])

class TurnOn(base.Setup):
    def setUp(self):super().setUp();p=mock.patch.object(keys,'select_backend',return_value=Fake);p.start();self.addCleanup(p.stop)
    def test_one_agreement_turns_on_each_job(self):
        root=self.core.root
        with self.assertRaises(ValueError):hands_off.turn_on(root,self.v)
        self.assertFalse(any(on for _,on,_ in hands_off.status(root,self.v,state=lambda n:'on')))
        self.assertFalse(keys.available(root));hands_off.turn_on(root,self.v,confirmed=True);self.assertEqual(keys.load(root),self.v.key);self.assertTrue(all(on for _,on,_ in hands_off.status(root,self.v,state=lambda n:'on')))
        self.assertEqual([on for _,on,_ in hands_off.status(root,self.v,state=lambda n:'missing')],[False]*7+[True])
        for switch in ('emails','followup','forms','links','key'):hands_off.withdraw(root,switch);self.assertNotIn(switch,[s for _,_,s in hands_off.status(root,self.v,state=lambda n:'on')])
        hands_off.turn_on(root,self.v,confirmed=True)
        hands_off.turn_off(root,self.v);self.assertEqual(self.v.pilot(),'Manual');self.assertFalse(auto_followup.enabled(root,self.v))
        self.assertFalse(any(standing.allowed(root,self.v,k) for k in standing.KINDS));self.assertFalse(any(on for _,on,_ in hands_off.status(root,self.v,state=lambda n:'on')[:7]))
    def test_a_dead_key_is_replaced_and_a_working_one_kept(self):
        root=self.core.root;now=keys.utc(None)
        with self.assertRaises(ValueError):keys.enroll_unlocked(root,self.v.key)
        keys.enroll(root,base.base.PASS,confirmed=True,now=now-timedelta(days=40));hands_off.turn_on(root,self.v,confirmed=True);self.assertTrue(keys.status(root)['valid'])
        before=(root/keys.NAME).read_bytes();hands_off.turn_on(root,self.v,confirmed=True);self.assertEqual((root/keys.NAME).read_bytes(),before)
        keys.revoke(root,confirmed=True);self.assertFalse(all(on for _,on,_ in hands_off.status(root,self.v,state=lambda n:'on')))
        with self.assertRaises(Exception):keys.enroll_unlocked(root,b'0'*32,confirmed=True)
        self.assertFalse(keys.available(root))
    def test_paused_changes_nothing(self):
        self.core.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):hands_off.turn_on(self.core.root,self.v,confirmed=True)
        self.assertEqual(self.v.pilot(),'Custom');self.assertFalse(recheck.enabled(self.core.root,self.v));self.assertFalse(monitoring.settings(self.core.root)['popups']);self.assertFalse(keys.available(self.core.root))
    def test_agreement_says_what_is_sent(self):
        text=hands_off.agreement(4)
        for part in ('SENDS REAL EMAILS','4 already approved','not see each email first','SENDS OPT-OUT FORMS','never sends a form twice','until you revoke it',auto_followup.WORDING,'Pause external actions'):self.assertIn(part,text)
    def test_setup_comes_first(self):
        self.assertEqual([r['key'] for r in hands_off.missing(self.core.root,self.v,self.core,backend=Fake)],[])
        self.core.set_paused(True,confirmed=True);self.assertIn('running',[r['key'] for r in hands_off.missing(self.core.root,self.v,self.core,backend=Fake)])

class Windows(hand.Steps):
    def press(self,ready=(),answer=True,script='x.ps1'):
        job=mock.Mock()
        with mock.patch.object(hands_off,'missing',return_value=list(ready)),mock.patch('privacy_guardian.auto_email_setup.task_state',return_value='missing'),mock.patch.object(keys,'select_backend',return_value=Fake),\
             mock.patch('privacy_guardian.one_folder.updater_script',return_value=script),mock.patch('privacy_guardian.one_folder.launch_job',job),mock.patch.object(hands_off,'messagebox') as box:
            box.askyesno.return_value=answer;d=hands_off.show(self.app,self.v);self.button(d,'Turn on everything').invoke();self.window.update()
        return d,box,job
    def test_screen(self):
        from privacy_guardian import ui_audit
        d,box,job=self.press(answer=False);job.assert_not_called();self.assertEqual(self.v.pilot(),'Custom');d.destroy()
        d,_,job=self.press(ready=[{'title':'Connect your Gmail'}]);job.assert_not_called();self.assertIn('Connect your Gmail',self.shown(d));d.destroy()
        d,_,job=self.press(script=None);job.assert_not_called();self.assertEqual(self.v.pilot(),'Custom');d.destroy()
        d,_,job=self.press();job.assert_called_once_with('x.ps1','Schedule','Daily',confirmed=True);self.assertEqual(self.v.pilot(),'Automatic')
        self.window.deiconify();self.window.update();self.assertEqual(ui_audit.clipped(d),[]);d.destroy()
    def test_read_all_wakes_up_only_at_the_end(self):
        self.gmail();self.save('infotracer','https://infotracer.com/fictional');self.save('beenverified','https://www.beenverified.com/fictional')
        d=search_flow.dialog(self.app,self.v,self.pid);self.window.deiconify();self.window.update();self.button(d,'Read all on one page').invoke();self.window.update()
        w=next(x for x in self.walk(d) if isinstance(x,tk.Toplevel));box=next(x for x in self.walk(w) if isinstance(x,tk.Text));yes=self.button(w,'Approve all 2')
        text=box.get('1.0','end');self.assertIn('To: privacy@infotracer.com',text);self.assertIn('To: privacy@beenverified.com',text)
        self.assertEqual(str(yes.cget('state')),'disabled');box.yview_moveto(1);self.window.update();self.assertEqual(str(yes.cget('state')),'normal')
        yes.invoke();self.window.update()
        self.assertEqual({a['procedure_id'] for a in auto_send.pending(self.core.root,self.v)},{'privacy-infotracer-com','privacy-beenverified-com'});self.assertEqual(self.core.delivery.list(),[])
    def test_today_offers_it_until_a_mode_is_chosen(self):
        self.gmail();self.save('infotracer','https://infotracer.com/fictional')
        self.assertEqual(today.gather(self.app,self.v,self.pid)[0][-1][0],'automate')
        self.v.pilot('Manual',confirmed=True);self.assertNotIn('automate',[j[0] for j in today.gather(self.app,self.v,self.pid)[0]])
    def series(self,answers,session=None):
        for site in ('mylife','nuwber'):self.save(site,f'https://www.{site}.com/fictional') if site=='mylife' else self.save(site,hand.NUWBER)
        ids=iter(('mylife-deletion','uplead-deletion'));real=by_hand.form_id;names={}
        def form(key,row):
            if key not in names:names[key]=next(ids)
            return names[key]
        session=session or mock.Mock(side_effect=lambda *a,finish,**k:finish(None) or ['last'])
        attend=mock.Mock(side_effect=answers)
        with mock.patch.dict(form_fill.READY,{'mylife-deletion':('name','state'),'uplead-deletion':('name','email')},clear=True),mock.patch.object(by_hand,'form_id',form),\
             mock.patch('privacy_guardian.playwright_assist.available',return_value=True),mock.patch.object(form_fill,'session',session),mock.patch.object(by_hand,'attend',attend),mock.patch.object(by_hand,'messagebox') as box:
            box.askyesno.return_value=True;box.attend=attend
            _,d=self.start();self.button(d,'Fill in 2, one after another').invoke();self.window.update()
        return d,box,session
    def test_forms_in_a_row_ask_once_and_record_only_a_yes(self):
        d,box,session=self.series([True,False]);self.assertEqual(box.askyesno.call_count,1);self.assertEqual(session.call_count,2)
        self.assertEqual(sorted(self.statuses().values()),sorted([search_flow.SENT,search_flow.TODO]));self.assertIn('1 recorded. Still to do',self.shown(d))
        asked=box.askyesno.call_args.args[1];self.assertIn('Centurion does not send it',asked)
        for call in session.call_args_list:
            for value in call.args[3].values():self.assertIn(value,asked)
        self.assertEqual({tuple(sorted(c.args[3])) for c in session.call_args_list},{('first','last','name','state'),('email','first','last','name')})
    def test_with_permission_accepted_forms_need_no_answer(self):
        standing.allow(self.core.root,self.v,'forms',confirmed=True)
        # Only the reviewed form is sent by itself. The other site has no reviewed form of its own, so it still asks.
        def session(*a,finish,sending=None,**k):
            if sending:sending('sending');sending('submitted')
            else:finish(None)
            return ['last']
        _,box,_=self.series([True],mock.Mock(side_effect=session));self.assertEqual(box.attend.call_count,1);self.assertEqual(set(self.statuses().values()),{search_flow.SENT})
        self.assertIn('asks nothing else',box.askyesno.call_args.args[1])
    def test_cancel_stops_the_row(self):
        _,_,session=self.series([None]);self.assertEqual(session.call_count,1);self.assertEqual(set(self.statuses().values()),{search_flow.TODO})
    def test_a_form_that_does_not_open_is_left_for_the_owner(self):
        d,box,session=self.series([],mock.Mock(side_effect=ValueError('changed')));self.assertEqual(session.call_count,2);box.attend.assert_not_called()
        self.assertEqual(set(self.statuses().values()),{search_flow.TODO});self.assertIn('0 recorded. Still to do',self.shown(d))

for _name in [n for n in vars(FollowUps) if n.startswith('test_')]:setattr(FirstEmails,_name,None)
for _name in [n for n in dir(hand.Steps) if n.startswith('test_') and n not in vars(Windows)]:setattr(Windows,_name,None)  # already run by their own module

if __name__=='__main__':unittest.main()
