"""Options for the automatic runs. Fictional people; no network, browser, mailbox or Windows scheduler."""
import tkinter as tk
import unittest
from datetime import timedelta
from pathlib import Path
from tkinter import ttk
from unittest import mock
from privacy_guardian import auto_followup,auto_forms,auto_send,autopilot,check_back,form_fill,hands_off,inbox_auto,options,recheck,search_flow,service_credentials as keys,standing,ui_audit
from tests import test_by_hand as hand
from tests import test_hands_off as base
from tests import test_recheck as rechecks
from tests.test_service_review import Fake

LOOKER,TRACER=base.LOOKER,base.TRACER

class Choices(base.base.Setup):
    def put(self,**kw):return options.save(self.core.root,self.v,{**options.load(self.v),**kw})
    def test_defaults_are_the_old_behaviour(self):
        o=options.load(self.v);self.assertEqual(o,options.DEFAULTS)
        self.assertEqual((o['emails'],o['forms'],o['recheck_days'],o['followup_wait']),(auto_send.MAX_PER_RUN,auto_forms.MAX_PER_DAY,30,0))
        self.assertTrue(options.sends_today(o,self.now));self.assertIsNone(options.job_time(o,'Forms'));self.assertFalse(options.skips(o,'email',LOOKER))
    def test_only_listed_values(self):
        for bad in ({'emails':4},{'emails':True},{'emails':100},{'forms':0},{'days':[]},{'days':[7]},{'days':[True]},{'start':'25:00'},{'followup_wait':1},{'recheck_days':1},
                    {'hold':['name']},{'skip':['not a domain']},{'skip':'x.com'},{'other':1},[]):
            with self.subTest(bad=bad),self.assertRaises(ValueError):options.checked(bad)
    def test_unreadable_choices_stop_the_runs(self):
        self.v.options({'emails':999})
        with self.assertRaises(ValueError):options.load(self.v)
        with self.assertRaises(ValueError):auto_send.run_with_vault(self.core.root,self.v)
        with mock.patch.object(keys,'select_backend',return_value=Fake):
            hands_off.turn_on(self.core.root,self.v,confirmed=True)
            on={n:x[1] for (n,_,_),x in zip(hands_off.STEPS,hands_off.status(self.core.root,self.v,state=lambda n:'on'))}
        self.assertFalse(on['emails'] or on['forms'] or on['recheck']);self.assertTrue(on['popups'])
    def test_choices_survive_a_key_change(self):
        from privacy_guardian.vault import Vault
        import os,tempfile
        with tempfile.TemporaryDirectory() as t:
            v=Vault(Path(t)/'identity.vault',os.urandom(32));v.options(options.checked({'skip':['example.com']}));new=os.urandom(32);v.rotate(new)
            self.assertEqual(options.load(Vault(Path(t)/'identity.vault',new))['skip'],['example.com'])
    def test_times_follow_each_other(self):
        o=options.checked({'start':'21:15'});self.assertEqual([options.job_time(o,j) for j in options.ORDER],['21:15','21:45','22:15','22:45'])
    def test_every_company_has_one_entry(self):
        names=options.companies(self.core.registry);self.assertGreater(len(names),100);self.assertTrue(all(options.DOMAIN.fullmatch(d) for d in names))

class Emails(base.FollowUps):
    put=Choices.put
    def send_first(self):standing.allow(self.core.root,self.v,'emails',confirmed=True)
    def test_daily_number(self):
        self.allow()
        for pid in list(auto_send.DESTINATIONS)[:7]:self.email(pid)
        self.put(emails=5);self.assertEqual(self.daily()['sent'],5);self.assertEqual(self.daily()['sent'],0)
        self.put(emails=1);self.assertEqual(self.daily()['sent'],0)
    def test_days_off(self):
        self.allow();self.email();today=self.now.astimezone().weekday();self.put(days=[(today+1)%7])
        r=self.daily();self.assertEqual((r['status'],r['sent'],r['resting']),('ok',0,True));self.assertEqual(self.sent,[])
        self.put(days=[today]);self.assertEqual(self.daily()['sent'],1)
    def test_left_alone_gets_no_first_email(self):
        self.page();self.send_first();self.put(skip=[check_back.reply_sort.domain_of(LOOKER)])
        row=search_flow.steps(mock.Mock(core=self.core),self.v,self.pid)[0][LOOKER];self.assertEqual(row['status'],search_flow.ALONE)
        self.assertEqual(self.daily()['sent'],0);self.assertEqual(self.sent,[]);self.put(skip=[]);self.assertEqual(self.daily()['sent'],1)
    def test_left_alone_drops_an_approval_and_a_follow_up(self):
        i=self.email();self.approve(i);self.assertEqual(len(auto_send.pending(self.core.root,self.v)),1)
        self.assertEqual(self.put(skip=[check_back.reply_sort.domain_of(LOOKER)]),1);self.assertEqual(auto_send.pending(self.core.root,self.v),[])
        self.allow();self.assertEqual(self.daily()['sent'],0);self.assertNotIn('by itself',self.rows()['email:'+i]['next'])
    def test_an_approval_from_before_is_not_sent_either(self):
        i=self.email();self.approve(i);self.v.options(options.checked({'skip':[check_back.reply_sort.domain_of(LOOKER)]}))
        self.assertEqual(self.deliver()['sent'],0);self.assertEqual(self.sent,[])
    def test_waiting_longer_before_a_follow_up(self):
        i=self.email(days=16);self.allow();self.put(followup_wait=14);self.assertEqual(self.daily()['sent'],0)
        self.assertIn('by itself',self.rows()['email:'+i]['next']);self.put(followup_wait=0);self.assertEqual(self.daily()['sent'],1)

class Forms(base.Forms):
    put=Choices.put
    def test_number_days_details_and_company(self):
        self.ready();today=self.now.astimezone().weekday()
        for change,back in ((dict(days=[(today+1)%7]),dict(days=list(range(7)))),(dict(skip=['mylife.com']),dict(skip=[]))):
            with self.subTest(change):self.put(**change);self.assertEqual(self.go('sending','submitted')[1],[]);self.put(**back)
        with mock.patch.dict(form_fill.READY,{'mylife-deletion':('name','street')},clear=True):
            self.put(hold=['street']);self.assertEqual(self.go()[1],[])
        self.put(hold=['phone','street']);self.assertEqual(len(self.go('sending','submitted')[1]),1)
    def test_chosen_number(self):
        self.ready();auto_forms.mark(self.core.delivery,'x',self.pid,'owner',self.now);self.put(forms=1);self.assertEqual(self.go()[1],[])
        self.put(forms=2);self.assertEqual(len(self.go('sending','submitted')[1]),1)
    def test_no_new_form_late_in_a_run(self):
        self.ready();ticks=iter((0,auto_forms.BUDGET+1))
        r=auto_forms.run_with_vault(self.core.root,self.v,now=self.now,session=mock.Mock(side_effect=AssertionError),clock=lambda:next(ticks));self.assertEqual(r['sent'],0)

class OneStep(base.base.Setup):
    def setUp(self):super().setUp();p=mock.patch.object(keys,'select_backend',return_value=Fake);p.start();self.addCleanup(p.stop)
    def on(self):return {n for (n,_,_),x in zip(hands_off.STEPS,hands_off.status(self.core.root,self.v,state=lambda n:'on')) if x[1]}
    def test_each_step_alone(self):
        root=self.core.root
        for kind,expected,mode in (('recheck',{'recheck'},'Assisted'),('emails',{'emails','recheck'},'Automatic')):
            self.v.pilot('Manual',confirmed=True) if kind=='recheck' else None
            with self.assertRaises(ValueError):hands_off.turn_on_one(root,self.v,kind)
            hands_off.turn_on_one(root,self.v,kind,confirmed=True);self.assertEqual((self.on(),self.v.pilot()),(expected,mode))
        hands_off.turn_on_one(root,self.v,'followup',confirmed=True);self.assertEqual(self.on(),{'emails','recheck','followup','inbox','links'})
        for kind in ('inbox','recheck','emails'):hands_off.withdraw(root,kind)
        self.assertEqual(self.on(),set())
    def test_a_held_permission_is_not_woken_up(self):
        root=self.core.root;hands_off.turn_on(root,self.v,confirmed=True);self.v.pilot('Assisted',confirmed=True)
        hands_off.turn_on_one(root,self.v,'forms',confirmed=True)
        self.assertEqual(self.v.pilot(),'Automatic');self.assertFalse(standing.allowed(root,self.v,'emails'));self.assertFalse(auto_followup.enabled(root,self.v));self.assertEqual(self.on(),{'forms','inbox','links','recheck','key','popups'})
    def test_paused(self):
        self.core.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):hands_off.turn_on_one(self.core.root,self.v,'forms',confirmed=True)
        self.assertFalse(standing.allowed(self.core.root,self.v,'forms'))
    def test_agreement_names_what_else_happens(self):
        root=self.core.root;text=lambda k,n=0,keyed=True:hands_off.agreement_one(root,self.v,k,n,keyed=keyed)
        self.assertIn('ANSWERS',text('followup'));self.assertIn('2 emails you already approved',text('followup',2));self.assertIn('2 already approved go first',text('emails',2))
        self.assertIn('ACCESS KEY',text('recheck',keyed=False));self.assertNotIn('ACCESS KEY',text('recheck'));self.assertNotIn('SENDS',text('recheck'))
        options.save(root,self.v,{'emails':10,'days':[0,1,2,3,4]});self.assertIn('at most 10, on weekdays',text('emails'));self.assertIn('at most 10',hands_off.agreement(0,self.v))

class Recheck(rechecks.RecheckTests):
    def test_pace_and_company(self):
        options.save(self.root,self.v,{'recheck_days':60});self.assertEqual(self.run_at(31)['checked'],0)
        options.save(self.root,self.v,{'recheck_days':60,'skip':['apollo.io']});self.assertEqual(self.run_at(61)['checked'],0);self.assertEqual(self.calls,[])
        options.save(self.root,self.v,{'recheck_days':14});self.assertEqual([self.run_at(n)['checked'] for n in (61,70,76)],[1,0,1])

class Window(hand.Steps):
    def open(self):d=options.dialog(self.app,self.v);self.window.deiconify();self.window.update();return d
    def box(self,d,name):return next(x for x in self.walk(d) if getattr(x,'option',None)==name)
    def test_choose_and_save(self):
        d=self.open();self.assertEqual(ui_audit.clipped(d),[]);self.box(d,'emails').set('Up to 10 a day')
        find=next(x for x in self.walk(d) if isinstance(x,ttk.Combobox) and not hasattr(x,'option'));find.set('mylife');self.button(d,'Leave alone').invoke()
        with mock.patch.object(options,'messagebox') as box:
            box.askyesno.return_value=False;self.button(d,'Save').invoke();self.assertEqual(options.load(self.v),options.DEFAULTS)
            self.assertIn('10 real emails',box.askyesno.call_args.args[1]);box.askyesno.return_value=True;self.button(d,'Save').invoke()
        o=options.load(self.v);self.assertEqual((o['emails'],o['skip']),(10,['mylife.com']))
        d=self.open();lst=next(x for x in self.walk(d) if isinstance(x,tk.Listbox));self.assertIn('mylife.com',lst.get(0));lst.selection_set(0);lst.event_generate('<<ListboxSelect>>');self.window.update()
        self.button(d,'Include again').invoke();self.button(d,'Save').invoke();self.assertEqual(options.load(self.v)['skip'],[])
        d=self.open()
        with mock.patch.object(options,'messagebox') as box:self.button(d,'Back to usual').invoke();box.askyesno.assert_not_called()
        self.assertEqual(options.load(self.v),options.DEFAULTS)
    def test_a_new_time_moves_only_existing_runs(self):
        for state,calls in (('missing',0),('on',1)):
            d=self.open();self.box(d,'start').set('18:15');job=mock.Mock()
            with mock.patch('privacy_guardian.auto_email_setup.task_state',return_value=state),mock.patch('privacy_guardian.one_folder.updater_script',return_value='x.ps1'),mock.patch('privacy_guardian.one_folder.launch_job',job):
                self.button(d,'Save').invoke()
            self.assertEqual(job.call_count,calls);self.assertEqual(options.load(self.v)['start'],'18:15');options.save(self.core.root,self.v,{})
        job.assert_called_with('x.ps1','Schedule','Times',confirmed=True,at='18:15')
    def test_one_step_from_the_screen(self):
        options.save(self.core.root,self.v,{'start':'08:15'});job=mock.Mock()
        with mock.patch.object(hands_off,'missing',return_value=[]),mock.patch('privacy_guardian.auto_email_setup.task_state',return_value='missing'),mock.patch.object(keys,'select_backend',return_value=Fake),\
             mock.patch('privacy_guardian.one_folder.updater_script',return_value='x.ps1'),mock.patch('privacy_guardian.one_folder.launch_job',job),mock.patch.object(hands_off,'messagebox') as box:
            box.askyesno.return_value=True;d=hands_off.show(self.app,self.v);self.window.update()
            first=next(w for w in self.walk(d) if isinstance(w,ttk.Button) and w.cget('text')=='Turn on' and int(w.grid_info()['row'])==2);first.invoke();self.window.update()
            self.window.deiconify();self.window.update();self.assertEqual(ui_audit.clipped(d),[])
        job.assert_called_once_with('x.ps1','Schedule','Forms',confirmed=True,at='09:45');self.assertTrue(standing.allowed(self.core.root,self.v,'forms'));self.assertFalse(standing.allowed(self.core.root,self.v,'emails'))

class Script(unittest.TestCase):
    def test_time_reaches_the_scheduler(self):
        from privacy_guardian.one_folder import launch_job
        calls=[];go=lambda *a,**k:launch_job('x.ps1',*a,popen=lambda args,**kw:calls.append(args),system_root='C:/Windows',**k)
        go('Schedule','Times',confirmed=True,at='18:15');self.assertEqual(calls[0][-6:],['-Job','Times','-At','18:15','-Confirmed','-PauseAtEnd'])
        for a,k in ((('Unschedule','Times'),{}),(('Schedule','Times'),{'at':'18:15; x'}),(('Unschedule','Inbox'),{'at':'18:15'})):
            with self.assertRaises(ValueError):go(*a,**k)

# The shared setups bring their own tests, which run in their own modules.
for c,parent in ((Emails,base.FollowUps),(Forms,base.Forms),(Recheck,rechecks.RecheckTests),(Window,hand.Steps)):
    for n in dir(parent):
        if n.startswith('test_') and n not in vars(c):setattr(c,n,None)
