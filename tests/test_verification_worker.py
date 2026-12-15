import tempfile
import unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.registry import Broker
from privacy_guardian.verification_policy import VerificationPolicy
from privacy_guardian.verification_enrollment import grant,withdraw
from privacy_guardian.verification_worker import run_fixture
from privacy_guardian.verification_attempts import Attempts

class WorkerTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root)
        self.v=self.c.initialize_vault('synthetic-rehearsal-passphrase')
        self.attrs={'legal_name':'Synthetic Person','emails':'test@example.invalid','phones':'5555550100'}
        self.p=self.v.put(self.attrs,'self')
        self.now=datetime(2026,12,14,tzinfo=timezone.utc)
        self.b=Broker('fixture','Synthetic','fixture.invalid','people_search')
        self.c.registry.save(self.b)
        self.l=self.c.exposure_ledger(self.v)
        self.i=self.l.add(self.v,self.p,self.b,'https://fixture.invalid/record',self.attrs,attested=True,now=self.now)
        self.l.record(self.v,self.i,'blocked',attested=True,now=self.now)
        self.args=(self.root,self.v,self.c.registry,self.c.delivery,self.i)
        grant(*self.args,confirmed=True,terms_permit=True,now=self.now)
        self.now+=timedelta(days=7)
        self.policies={'fixture':VerificationPolicy('fixture','fixture.invalid',('fixture.invalid',),'https://fixture.invalid/terms',self.now.date(),self.now.date()+timedelta(days=30))}
    def run_worker(self,transport,**kwargs):
        return run_fixture(*self.args,**({'policies':self.policies,'transport':transport,'clock':lambda:self.now}|kwargs))
    def test_completed_hint_and_duplicate(self):
        before=self.l.get(self.i);history=self.l.history(self.v,self.i)
        def fake(url,broker,hosts,*,guard):
            guard();self.assertEqual(url,'https://fixture.invalid/record');return 404
        r=self.run_worker(fake)
        self.assertEqual(r['hint'],'not_found_status_hint')
        self.assertFalse(r['backend_deletion_verified'])
        self.assertEqual(self.l.get(self.i),before)
        self.assertEqual(self.l.history(self.v,self.i),history)
        self.assertEqual(self.run_worker(lambda *a,**k:self.fail())['reason'],'interval_not_elapsed')
        self.assertEqual(Attempts(self.root).summary(),{'not_found_status_hint':1})
    def test_withdrawal_during_attempt(self):
        def fake(*args,guard):
            withdraw(self.v,self.p,self.i,confirmed=True)
            guard()
            self.fail('Guard accepted withdrawn consent')
        r=self.run_worker(fake)
        self.assertEqual(r['reason'],'fixture_cancelled_or_interrupted')
        self.assertIsNone(r['hint'])
        self.assertEqual(Attempts(self.root).summary(),{'cancelled':1})
    def test_expired_lease(self):
        def fake(*args,guard):
            self.now+=timedelta(minutes=2)
            guard()
            self.fail('Expired reservation accepted')
        r=self.run_worker(fake)
        self.assertEqual(r['reason'],'fixture_cancelled_or_interrupted')
        self.assertEqual(Attempts(self.root).summary(),{'interrupted':1})
    def test_denied_policy_and_pause(self):
        self.assertEqual(self.run_worker(lambda *a,**k:self.fail(),policies={})['reason'],'no_reviewed_policy')
        self.assertFalse((self.root/'verification-attempts.db').exists())
        self.c.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):self.run_worker(lambda *a,**k:self.fail())
    def test_real_broker_refused(self):
        other=self.l.add(self.v,self.p,self.c.broker('apollo'),'https://apollo.io/fictional',self.attrs,attested=True,now=self.now)
        with self.assertRaises(ValueError):
            run_fixture(*self.args[:-1],other,policies={},transport=lambda *a,**k:self.fail(),clock=lambda:self.now)

    def test_possible_reappearance_after_inconclusive_review(self):
        self.l.record(self.v,self.i,'explicit_absence',attested=True,now=self.now-timedelta(days=7))
        self.l.record(self.v,self.i,'blocked',attested=True,now=self.now-timedelta(days=7))
        before=self.l.get(self.i);history=self.l.history(self.v,self.i)
        r=self.run_worker(lambda *args,**kw:200)
        self.assertEqual(r['recurrence_signal'],'possible_reappearance_review')
        self.assertFalse(r['recurrence_verified'])
        self.assertFalse(r['state_changed'])
        self.assertEqual(self.l.get(self.i),before)
        self.assertEqual(self.l.history(self.v,self.i),history)

    def test_status_signal_matrix(self):
        from privacy_guardian.verification_worker import recurrence_signal
        from privacy_guardian.listing_probe import classify
        for state,expected in (
            ({'state':'operator_observed_absent'},'possible_reappearance_review'),
            ({'state':'review_required','last_conclusive':'absent'},'possible_reappearance_review'),
            ({'state':'review_required','last_conclusive':'present'},'reachable_listing_review'),
            ({'state':'observed_recurrence'},'reachable_listing_review'),
            ({'state':'observed_present'},'reachable_listing_review')):
            self.assertEqual(recurrence_signal(state,classify(200)['classification']),expected)
            for status in (404,410):
                self.assertEqual(recurrence_signal(state,classify(status)['classification']),'not_found_manual_verification')
            for status in (None,302,403,429,500):
                self.assertEqual(recurrence_signal(state,classify(status)['classification']),'inconclusive_manual_review')
            self.assertEqual(recurrence_signal(state,None),'no_usable_hint')

    def prepare_rehearsal(self):
        from unittest.mock import patch
        from privacy_guardian import verification_readiness as r,verification_execution_state as e
        p=patch('privacy_guardian.verification_policy.POLICIES',self.policies)
        p.start();self.addCleanup(p.stop)
        Attempts(self.root)
        r.prepare(self.root,'synthetic-rehearsal-passphrase',['fixture'],confirmed=True,now=self.now)
        e.prepare(self.root,'synthetic-rehearsal-passphrase',['fixture'],confirmed=True,now=self.now)
        return e

    def test_authenticated_rehearsal_completion(self):
        from privacy_guardian.verification_worker import run_rehearsal
        e=self.prepare_rehearsal()
        before=self.l.get(self.i)
        r=run_rehearsal(*self.args,timeout=10,clock=lambda:self.now)
        self.assertEqual(r['hint'],'not_found_status_hint')
        self.assertEqual(e.status(self.root,self.v.key,now=self.now)['sequence'],2)
        self.assertEqual(self.l.get(self.i),before)
        self.assertEqual(run_rehearsal(*self.args,clock=lambda:self.now)['reason'],'interval_not_elapsed')

    def test_authenticated_rehearsal_timeout(self):
        from privacy_guardian.verification_worker import run_rehearsal
        e=self.prepare_rehearsal()
        r=run_rehearsal(*self.args,scenario='hang',timeout=0.3,clock=lambda:self.now)
        self.assertIsNone(r['hint'])
        self.assertEqual(r['reason'],'fixture_cancelled_or_interrupted')
        self.assertEqual(Attempts(self.root).summary(),{'cancelled':1})
        self.assertEqual(e.status(self.root,self.v.key,now=self.now)['sequence'],2)

    def test_authenticated_rehearsal_withdrawal(self):
        from unittest.mock import patch
        from privacy_guardian.verification_worker import run_rehearsal
        e=self.prepare_rehearsal()
        e.withdraw(self.root,confirmed=True)
        with patch('privacy_guardian.verification_deadline.run_fixture') as child:
            with self.assertRaises(ValueError):run_rehearsal(*self.args,clock=lambda:self.now)
            child.assert_not_called()

    def test_lifecycle_backup_recovery_and_cutover(self):
        from privacy_guardian.verification_worker import run_rehearsal,keys
        from privacy_guardian.backup_set import create_backup,recover_inspection,digest
        from privacy_guardian.cutover import cutover
        from privacy_guardian.controls import require_running,set_paused
        from privacy_guardian import verification_readiness as readiness
        from tempfile import TemporaryDirectory
        e=self.prepare_rehearsal()
        self.assertEqual(run_rehearsal(*self.args,timeout=10,clock=lambda:self.now)['hint'],'not_found_status_hint')
        original=self.l.get(self.i)
        history=self.l.history(self.v,self.i)
        old='synthetic-rehearsal-passphrase';new='synthetic-rotated-passphrase'
        listing_key,_=keys(self.v.key,self.p,self.i,self.b)
        before=digest(self.root/'verification-attempts.db')
        with TemporaryDirectory() as folder:
            base=Path(folder);backup=base/'backup';restored=base/'restored';target=base/'target'
            self.assertTrue(create_backup(self.root,backup,old)['manifest_authenticated'])
            recover_inspection(backup,restored,old)
            self.assertEqual(Attempts(restored).last_attempt(listing_key),self.now)
            for name in (e.NAME,readiness.NAME):
                self.assertFalse((restored/name).exists())
            with self.assertRaises(ValueError):require_running(restored)
            result=cutover(self.root,target,old,new,confirmed=True,reconciled=True)
            self.assertTrue(result['source_retired'])
            self.assertTrue(result['destination_paused'])
            c=DesktopCore(target);v=c.unlock_vault(new)
            l=c.exposure_ledger(v)
            self.assertEqual(l.get(self.i),original)
            self.assertEqual(l.history(v,self.i),history)
            args=(target,v,c.registry,c.delivery,self.i)
            with self.assertRaises(ValueError):run_rehearsal(*args,clock=lambda:self.now)
            for name in (e.NAME,readiness.NAME):
                self.assertFalse((target/name).exists())
            self.assertEqual(digest(self.root/'verification-attempts.db'),before)
            new_key,_=keys(v.key,self.p,self.i,self.b)
            self.assertNotEqual(new_key,listing_key)
            self.assertEqual(Attempts(target).last_attempt(new_key),self.now)
            set_paused(target,False,confirmed=True)
            with self.assertRaises(ValueError):run_rehearsal(*args,clock=lambda:self.now)
            readiness.prepare(target,new,['fixture'],confirmed=True,now=self.now)
            e.prepare(target,new,['fixture'],confirmed=True,now=self.now)
            self.assertEqual(run_rehearsal(*args,clock=lambda:self.now)['reason'],'interval_not_elapsed')
            self.assertEqual(e.status(target,v.key,now=self.now)['sequence'],0)
            with self.assertRaises(ValueError):require_running(self.root)

    def test_revoke_during_authenticated_rehearsal(self):
        from unittest.mock import patch
        from privacy_guardian.verification_worker import run_rehearsal
        e=self.prepare_rehearsal()
        before=self.l.get(self.i)
        def child(*args,guard,**kwargs):
            self.v.revoke(self.p)
            guard()
            self.fail('Revoked authorization accepted')
        with patch('privacy_guardian.verification_deadline.run_fixture',side_effect=child):
            r=run_rehearsal(*self.args,clock=lambda:self.now)
        self.assertIsNone(r['hint'])
        self.assertEqual(r['external_actions'],0)
        self.assertEqual(self.l.get(self.i),before)
        self.assertEqual(Attempts(self.root).summary(),{'cancelled':1})
        self.assertEqual(e.status(self.root,self.v.key,now=self.now)['sequence'],2)
