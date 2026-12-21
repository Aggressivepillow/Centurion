"""Phase 4 monthly re-checks. Fictional profile, fake HEAD transport; no network."""
import json
import tempfile
import unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from privacy_guardian import recheck
from privacy_guardian.controls import set_paused,paused
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.exposure import ExposureLedger
from privacy_guardian.migration_inventory import validate_ledger
from privacy_guardian.service_credentials import enroll as enroll_key,revoke as revoke_key
from tests.test_service_review import Fake

class RecheckTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name).resolve();self.c=DesktopCore(self.root);self.secret='synthetic-recheck-passphrase'
        self.v=self.c.initialize_vault(self.secret)
        self.attrs={'legal_name':'Fictional Recheck Person','emails':'recheck@example.invalid','phones':'5555550100'}
        self.i=self.v.put(self.attrs,'self')
        self.start=datetime.now(timezone.utc)
        self.ledger=self.c.exposure_ledger(self.v)
        self.e=self.ledger.add(self.v,self.i,self.c.broker('apollo'),'https://apollo.io/fictional-recheck',self.attrs,attested=True,now=self.start)
        self.req=self.c.delivery.reserve(self.i,'apollo-privacy',message_id='<recheck@example.invalid>',exposure_id=self.e)
        self.c.delivery.finish(self.req,'smtp_accepted')
        self.c.delivery.review(self.req,'completion_claimed',attested=True)
        self.calls=[];self.shown=[];self.status=404
    def transport(self,url):self.calls.append(url);return self.status
    def later(self,days):return self.start+timedelta(days=days)
    def run_at(self,days,enable=True):
        if enable and not recheck.enabled(self.root,self.v):recheck.enable(self.root,self.v,confirmed=True)
        # The local review key lasts 30 days; the owner renews it, so enroll it as of the run.
        if not paused(self.root):  # enrolment itself is refused while paused
            revoke_key(self.root,confirmed=True,backend=Fake);enroll_key(self.root,self.secret,confirmed=True,now=self.later(days),backend=Fake)
        return recheck.run_once(self.root,backend=Fake,transport=self.transport,clock=lambda:self.later(days),sleep=lambda s:None,show=self.shown.append)

    def test_return_after_temporary_failure(self):
        self.assertEqual(self.run_at(31)['still_gone'],1)
        self.status=503
        self.assertEqual(self.run_at(62)['unknown'],1)
        self.status=200
        self.assertEqual(self.run_at(93)['possible_returns'],1)
        self.assertEqual(self.run_at(124)['possible_returns'],0)

    def test_muting_keeps_checks(self):
        from privacy_guardian.monitoring import save,DEFAULTS
        save(self.root,dict(DEFAULTS,recheck=False))
        self.status=200
        self.assertEqual(self.run_at(31)['may_be_back'],1)
        self.assertEqual(self.shown,[])

    def test_off_by_default_and_tampered_setting_is_off(self):
        self.assertEqual(recheck.run_once(self.root,backend=Fake)['status'],'not_enabled')
        recheck.enable(self.root,self.v,confirmed=True)
        p=self.root/recheck.SETTINGS;d=json.loads(p.read_text());d['settings']['enabled']='yes';p.write_text(json.dumps(d))
        self.assertFalse(recheck.enabled(self.root,self.v))

    def test_monthly_schedule_per_listing(self):
        r=self.run_at(10);self.assertEqual((r['status'],r['checked']),('ok',0))  # not due before 30 days
        r=self.run_at(31);self.assertEqual((r['checked'],r['still_gone']),(1,1))
        self.assertEqual(self.calls,['https://apollo.io/fictional-recheck'])
        self.assertEqual(self.run_at(45)['checked'],0)  # checked 14 days ago
        self.assertEqual(self.run_at(62)['checked'],1)

    def test_transition_and_due_guidance(self):
        self.run_at(31)
        self.status=200
        self.assertEqual(self.run_at(62)['possible_returns'],1)
        rows=recheck.listings(self.root,self.v,self.c.registry,self.c.delivery,self.c.operations,now=self.later(62))
        self.assertTrue(rows[0]['verify_due'])
        self.assertEqual(self.c.delivery.list()[0]['state'],'completion_claimed')
        self.assertEqual(self.run_at(93)['possible_returns'],0)

    def test_may_be_back_only_notifies(self):
        self.status=200
        r=self.run_at(31)
        self.assertEqual(r['may_be_back'],1);self.assertIn('may be back',self.shown[-1])
        self.assertEqual(self.c.delivery.list()[0]['state'],'completion_claimed')  # nothing reopened automatically
        self.assertEqual(self.ledger.get(self.e)['state'],'observed_present')

    def test_owner_confirmation_reopens_the_request(self):
        self.status=200;self.run_at(31)
        r=recheck.confirm_back(self.root,self.v,self.c,self.e,confirmed=True,now=self.later(31)+timedelta(minutes=1))
        self.assertTrue(r['request_reopened']);self.assertEqual(self.c.delivery.list()[0]['state'],'recurrence')
        with self.assertRaises(ValueError):recheck.confirm_back(self.root,self.v,self.c,self.e)

    def test_only_unresolved_hints_appear_on_dashboard(self):
        from privacy_guardian import automation_dashboard as dash
        def alerts(day):
            return [r for r in dash.waiting(self.root,self.v,self.c,now=self.later(day),backend=Fake)
                    if 'may be back' in r['what']]
        self.status=200;self.run_at(31)
        self.assertEqual(len(alerts(31)),1)
        self.ledger.record(self.v,self.e,'uncertain',attested=True,now=self.later(32))
        self.assertEqual(len(alerts(32)),1)
        self.ledger.record(self.v,self.e,'explicit_absence',attested=True,now=self.later(33))
        self.assertEqual(alerts(33),[])
        self.assertEqual(self.run_at(62)['checked'],1)
        self.assertEqual(len(alerts(62)),1)
        recheck.confirm_back(self.root,self.v,self.c,self.e,confirmed=True,now=self.later(63))
        self.assertEqual(alerts(63),[])

    def test_other_statuses_are_unknown(self):
        for status in (403,301,None,500):
            with self.subTest(status=status):
                self.setUp();self.status=status
                self.assertEqual(self.run_at(31)['unknown'],1)

    def test_pause_and_requests_without_a_send_are_skipped(self):
        self.run_at(1);set_paused(self.root,True,confirmed=True)
        self.assertEqual(self.run_at(31)['status'],'unavailable');self.assertEqual(self.calls,[])
        set_paused(self.root,False,confirmed=True)
        other=self.ledger.add(self.v,self.i,self.c.broker('intelius'),'https://intelius.com/fictional-recheck',self.attrs,attested=True,now=self.start)
        ids=[x['exposure_id'] for x in recheck.listings(self.root,self.v,self.c.registry,self.c.delivery,self.c.operations,now=self.later(31))]
        self.assertEqual(ids,[self.e])  # PeopleConnect form never submitted: not re-checked
        self.c.operations.start('peopleconnect-suppression');self.c.operations.record('peopleconnect-suppression','record_submitted',attested=True)
        ids=[x['exposure_id'] for x in recheck.listings(self.root,self.v,self.c.registry,self.c.delivery,self.c.operations,now=self.later(31))]
        self.assertEqual(sorted(ids),sorted([self.e,other]))

    def test_ambiguous_forms_and_mismatched_mail_are_not_probed(self):
        other=self.v.put(self.attrs,'self')
        self.ledger.add(self.v,self.i,self.c.broker('intelius'),'https://intelius.com/example',self.attrs,attested=True,now=self.start)
        self.c.operations.start('peopleconnect-suppression')
        self.c.operations.record('peopleconnect-suppression','record_submitted',attested=True)
        with self.c.delivery.connect() as db:
            db.execute('UPDATE delivery SET profile_id=? WHERE id=?',(other,self.req))
        self.assertEqual(self.run_at(31)['checked'],0)
        self.assertFalse(self.calls)

    def test_cap_and_stored_data(self):
        for n in range(recheck.MAX_PER_RUN+2):
            e=self.ledger.add(self.v,self.i,self.c.broker('intelius'),'https://intelius.com/fictional-'+str(n),self.attrs,attested=True,now=self.start)
        self.c.operations.start('peopleconnect-suppression');self.c.operations.record('peopleconnect-suppression','record_submitted',attested=True)
        r=self.run_at(31)
        self.assertEqual((r['checked'],r['waiting']),(recheck.MAX_PER_RUN,3))
        db=(self.root/'delivery.db').read_bytes()
        for secret in (b'fictional',b'Fictional',b'apollo.io',b'intelius.com'):self.assertNotIn(secret,db)
        self.assertIn('listing_rechecks',validate_ledger(self.root/'delivery.db'))
        self.assertNotIn(b'fictional',(self.root/recheck.STATUS).read_bytes())

if __name__=='__main__':unittest.main()
