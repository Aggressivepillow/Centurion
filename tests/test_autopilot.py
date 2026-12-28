"""Fictional profiles, fake mail, fake provider and fake OS key protection."""
import unittest
from datetime import timedelta
from unittest import mock
from tkinter import ttk
from privacy_guardian import autopilot as pilot,autopilot_ui,representative_cases,listing_tracking,recheck
from privacy_guardian.vault import generate_key
from tests import test_auto_send as mail,test_inbox_auto as inbox,test_scheduled_discovery as discover
from tests import test_recheck as pages,test_self_search as search,test_check_back as back

class Modes(search.Base):
    def test_policy(self):
        self.assertEqual(self.v.pilot(),'Custom')
        with self.assertRaises(ValueError):self.v.pilot('Automatic')
        with self.assertRaises(ValueError):self.v.pilot('other',confirmed=True)
        self.v.pilot('Manual',confirmed=True)
        with self.assertRaises(ValueError):self.v.release_checks(True)
        self.v.release_checks(True,confirmed=True)
        self.v.rotate(generate_key())
        self.assertTrue(self.v.release_checks())
        self.assertEqual(self.v.pilot(),'Manual')
        with self.v._db() as db:db.execute("UPDATE metadata SET value=? WHERE name='autopilot'",(b'Automatic',))
        with self.assertRaises(ValueError):pilot.guard(self.v,'AutoSend')

    def test_household(self):
        i=self.v.put({'legal_name':'Fictional Adult'},'explicit_subject_consent')
        pilot.family_consent(self.v,i,self.v.get(i))
        representative_cases.record(self.v,i,'apollo.io','planned',attested=True)
        self.assertEqual(len(representative_cases.cases(self.v,i)),1)
        self.assertEqual(self.v.active_self_ids(),{self.pid})
        self.v.revoke(i)
        with self.assertRaises(ValueError):representative_cases.cases(self.v,i)

    def test_comparison(self):
        row={'leads':[dict(url='https://apollo.io/a',shown=dict(search.PERSON,phones='5555550101'),result='likely'),
                      dict(url='https://apollo.io/b',shown=search.PERSON,result='possible')]}
        pilot.rank_import(self.v.get(self.pid),'apollo',row)
        self.assertEqual([r['result'] for r in row['leads']],['likely','possible'])
        self.assertIn('phone differs',row['leads'][1]['why'])
        self.assertNotIn('555',str([r['why'] for r in row['leads']]))

    def test_health(self):
        (self.core.root/'recheck.json').write_text('{}')
        self.assertEqual(pilot.diagnostics(self.core.root,'Manual'),[])
        self.assertEqual(pilot.diagnostics(self.core.root,'Assisted')[0][0],'Recheck')

class LaneTests(unittest.TestCase):
    def fixture(self,cls):
        case=cls()
        self.addCleanup(case.doCleanups)
        case.setUp()
        return case

    def test_modes_keep_approval_until_automatic(self):
        c=self.fixture(mail.AutoSendTests)
        c.approve()
        for mode in ('Manual','Assisted'):
            c.v.pilot(mode,confirmed=True)
            self.assertEqual(c.run_auto()['status'],'held')
            self.assertFalse(c.sent)
        c.v.pilot('Automatic',confirmed=True)
        self.assertEqual(c.run_auto()['sent'],1)
        self.assertEqual(c.run_auto()['sent'],0)

    def test_assisted_reads_but_never_opens(self):
        c=self.fixture(inbox.InboxAutoTests)
        msg=c.message('Please verify your email address.',html='<a href="https://privacy.apollo.io/confirm/t1">Confirm</a>')
        route=dict(inbox.PROCEDURES['apollo-privacy'],confirmation_host='privacy.apollo.io',confirmation_path='/confirm')
        with mock.patch.dict(inbox.PROCEDURES,{'apollo-privacy':route}):
            c.v.pilot('Manual',confirmed=True)
            self.assertEqual(c.handle([msg])['status'],'held')
            c.v.pilot('Assisted',confirmed=True)
            self.assertEqual(c.handle([msg])['needs_owner'],1)
            self.assertFalse(c.opened)

    def test_real_scheduler_entry_for_fictional_listing(self):
        c=self.fixture(pages.RecheckTests)
        recheck.enable(c.root,c.v,confirmed=True)
        listing_tracking.allow_checks(c.c,c.v,c.e,c.ledger.get(c.e),allow=True,confirmed=True)
        c.v.pilot('Manual',confirmed=True)
        self.assertEqual(c.run_at(1)['status'],'held')
        self.assertFalse(c.calls)
        c.v.pilot('Assisted',confirmed=True)
        self.assertEqual(c.run_at(2)['url_missing'],1)
        self.assertEqual(c.run_at(3)['url_confirmed'],1)

    def test_search_rotates(self):
        c=self.fixture(discover.ScheduledDiscoveryTests)
        c.full_enroll(limit=1)
        c.v.pilot('Manual',confirmed=True)
        self.assertEqual(c.run_discovery()['status'],'held')
        c.v.pilot('Automatic',confirmed=True)
        self.assertEqual(c.run_discovery()['searches'],1)
        c.t[0]+=timedelta(days=1)
        self.assertEqual(c.run_discovery()['searches'],1)
        self.assertNotEqual(c.payloads[0],c.payloads[1])

    def test_missing_page(self):
        c=self.fixture(back.Setup)
        c.email()
        self.assertEqual(pilot.coverage(c.rows(),[])['covered'],0)
        self.assertTrue(pilot.suggestions(c.core,c.v,c.pid,c.rows()))
        c.page()
        self.assertEqual(pilot.coverage(c.rows(),[])['covered'],1)

    def test_window(self):
        c=self.fixture(search.Window)
        d=autopilot_ui.show(c.app,c.v)
        c.window.update()
        tabs=next(w for w in c.walk(d) if isinstance(w,ttk.Notebook))
        self.assertEqual(len(tabs.tabs()),6)
        with mock.patch('tkinter.messagebox.askyesno',return_value=True):
            c.button(d,'Assisted').invoke()
        self.assertEqual(c.v.pilot(),'Assisted')
        for tab in tabs.tabs():
            tabs.select(tab);c.window.update()
        c.button(d,'Close').invoke()

    def test_send_inbox_claim_missing_and_return(self):
        c=self.fixture(mail.AutoSendTests)
        c.v.pilot('Automatic',confirmed=True)
        c.approve()
        self.assertEqual(c.run_auto()['sent'],1)
        ref=c.sent[0][3]['Message-ID']
        reply=inbox.InboxAutoTests.message(c,'Deletion completed for the profile described.',ref=ref)
        c.opened=[]
        c.now+=timedelta(minutes=3)
        self.assertEqual(inbox.InboxAutoTests.handle(c,[reply])['recorded'],1)
        self.assertEqual(inbox.InboxAutoTests.handle(c,[reply])['already_seen'],1)
        self.assertEqual(c.c.delivery.list()[0]['state'],'completion_claimed')
        recheck.enable(c.root,c.v,confirmed=True)
        ledger=c.c.exposure_ledger(c.v)
        listing_tracking.allow_checks(c.c,c.v,c.e,ledger.get(c.e),allow=True,confirmed=True,now=c.now)
        def visit(days,code):
            return recheck.run_with_vault(c.root,c.v,now=c.now+timedelta(days=days),transport=lambda u:code,scheduled=True)
        self.assertEqual(visit(1,404)['url_missing'],1)
        self.assertEqual(visit(2,410)['url_confirmed'],1)
        self.assertEqual(visit(33,200)['possible_returns'],1)
        self.assertEqual(ledger.get(c.e)['state'],'observed_present')
        self.assertEqual(len(c.sent),1)
