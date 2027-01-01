"""Automate everything, automatic follow-ups, one-page approval and forms in a row. Fictional people; no network, browser or mailbox."""
import json
import tkinter as tk
import unittest
from datetime import timedelta
from tkinter import ttk
from unittest import mock
from privacy_guardian import auto_followup,auto_send,by_hand,check_back,form_fill,hands_off,inbox_auto,monitoring,recheck,search_flow,today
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

class TurnOn(base.Setup):
    def test_one_agreement_turns_on_each_job(self):
        root=self.core.root
        with self.assertRaises(ValueError):hands_off.turn_on(root,self.v)
        self.assertEqual([on for _,on in hands_off.status(root,self.v,state=lambda n:'on')],[True,False,False,False,False])
        hands_off.turn_on(root,self.v,confirmed=True);self.assertTrue(all(on for _,on in hands_off.status(root,self.v,state=lambda n:'on')))
        self.assertEqual([on for _,on in hands_off.status(root,self.v,state=lambda n:'missing')],[False]*4+[True])
        hands_off.turn_off(root,self.v);self.assertEqual(self.v.pilot(),'Manual');self.assertFalse(auto_followup.enabled(root,self.v))
        self.assertFalse(any(on for _,on in hands_off.status(root,self.v,state=lambda n:'on')[:4]))
    def test_paused_changes_nothing(self):
        self.core.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):hands_off.turn_on(self.core.root,self.v,confirmed=True)
        self.assertEqual(self.v.pilot(),'Custom');self.assertFalse(recheck.enabled(self.core.root,self.v));self.assertFalse(monitoring.settings(self.core.root)['popups'])
    def test_agreement_says_what_is_sent(self):
        text=hands_off.agreement(4)
        for part in ('SENDS REAL EMAILS','4 approved now','not see each follow-up first',auto_followup.WORDING,'Pause external actions'):self.assertIn(part,text)
    def test_setup_comes_first(self):
        self.assertEqual([r['key'] for r in hands_off.missing(self.core.root,self.v,self.core,backend=Fake)],['key'])

class Windows(hand.Steps):
    def press(self,ready=(),answer=True,script='x.ps1'):
        job=mock.Mock()
        with mock.patch.object(hands_off,'missing',return_value=list(ready)),mock.patch('privacy_guardian.auto_email_setup.task_state',return_value='missing'),\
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
        with mock.patch.dict(form_fill.READY,{'mylife-deletion':('name','state'),'uplead-deletion':('name','email')},clear=True),mock.patch.object(by_hand,'form_id',form),\
             mock.patch('privacy_guardian.playwright_assist.available',return_value=True),mock.patch.object(form_fill,'session',session),mock.patch.object(by_hand,'messagebox') as box:
            box.askyesno.return_value=True;box.askyesnocancel.side_effect=answers
            _,d=self.start();self.button(d,'Fill in 2, one after another').invoke();self.window.update()
        return d,box,session
    def test_forms_in_a_row_ask_once_and_record_only_a_yes(self):
        d,box,session=self.series([True,False]);self.assertEqual(box.askyesno.call_count,1);self.assertEqual(session.call_count,2)
        self.assertEqual(sorted(self.statuses().values()),sorted([search_flow.SENT,search_flow.TODO]));self.assertIn('1 recorded. Still to do',self.shown(d))
        asked=box.askyesno.call_args.args[1];self.assertIn('Centurion does not send a form',asked)
        for call in session.call_args_list:
            for value in call.args[3].values():self.assertIn(value,asked)
        self.assertEqual({tuple(sorted(c.args[3])) for c in session.call_args_list},{('first','last','name','state'),('email','first','last','name')})
    def test_cancel_stops_the_row(self):
        _,_,session=self.series([None]);self.assertEqual(session.call_count,1);self.assertEqual(set(self.statuses().values()),{search_flow.TODO})
    def test_a_form_that_does_not_open_is_left_for_the_owner(self):
        d,box,session=self.series([],mock.Mock(side_effect=ValueError('changed')));self.assertEqual(session.call_count,2);box.askyesnocancel.assert_not_called()
        self.assertEqual(set(self.statuses().values()),{search_flow.TODO});self.assertIn('0 recorded. Still to do',self.shown(d))

for _name in [n for n in dir(hand.Steps) if n.startswith('test_') and n not in vars(Windows)]:setattr(Windows,_name,None)  # already run by their own module

if __name__=='__main__':unittest.main()
