import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime,timezone,timedelta
from unittest.mock import patch
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.registry import Broker
from privacy_guardian.verification_policy import VerificationPolicy
from privacy_guardian.verification_attempts import Attempts
from privacy_guardian import verification_readiness as r
from privacy_guardian import verification_execution_state as e

class ExecutionStateTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);c=DesktopCore(self.root)
        self.secret='synthetic-execution-passphrase';self.v=c.initialize_vault(self.secret)
        self.now=datetime(2026,12,14,tzinfo=timezone.utc)
        c.registry.save(Broker('fixture','Synthetic','fixture.invalid','people_search'))
        policy=VerificationPolicy('fixture','fixture.invalid',('fixture.invalid',),'https://fixture.invalid/terms',self.now.date(),self.now.date()+timedelta(days=30))
        p=patch('privacy_guardian.verification_policy.POLICIES',{'fixture':policy});p.start();self.addCleanup(p.stop)
        self.a=Attempts(self.root)
        r.prepare(self.root,self.secret,['fixture'],confirmed=True,now=self.now)
        e.prepare(self.root,self.secret,['fixture'],confirmed=True,now=self.now)
    def status(self,now=None):
        return e.status(self.root,self.v.key,now=now or self.now)
    def transition(self,action,**kw):
        return e.transition(self.root,self.v.key,'fixture','a'*64,'b'*64,action=action,now=self.now,**kw)
    def test_authenticated_transitions(self):
        self.assertEqual(self.status()['sequence'],0)
        i=self.transition('reserve')
        self.assertEqual(self.status()['sequence'],1)
        self.assertEqual(self.transition('finish',reservation=i,outcome='not_found_status_hint'),'not_found_status_hint')
        self.assertEqual(self.status()['sequence'],2)
        self.assertIsNone(self.transition('reserve'))
        self.assertFalse(self.status()['external_authorized'])
        self.assertEqual(self.status(self.now+timedelta(hours=24))['status'],'unavailable')
    def test_untracked_mutation_and_missing_history(self):
        self.a.reserve('a'*64,'b'*64,now=self.now,interval_days=7)
        self.assertEqual(self.status()['status'],'unavailable')
        with self.assertRaises(ValueError):self.transition('reserve')
        (self.root/r.LEDGER).unlink()
        self.assertEqual(self.status()['status'],'unavailable')
        self.assertFalse((self.root/r.LEDGER).exists())
    def test_interrupted_checkpoint(self):
        with patch('privacy_guardian.verification_execution_state.publish',side_effect=OSError('fixture')):
            with self.assertRaises(OSError):self.transition('reserve')
        self.assertEqual(self.status()['status'],'unavailable')
        self.assertEqual(self.a.summary(),{'reserved':1})
    def test_withdraw_and_lock(self):
        (self.root/e.LOCK).touch()
        self.assertEqual(self.status()['status'],'unavailable')
        (self.root/e.LOCK).unlink()
        e.withdraw(self.root,confirmed=True)
        self.assertEqual(self.status()['status'],'unavailable')

    def test_parent_withdrawal_after_reservation(self):
        i=self.transition('reserve')
        self.assertIsNotNone(i)
        r.withdraw(self.root,confirmed=True)
        self.assertEqual(self.status()['status'],'unavailable')
        with self.assertRaises(ValueError):
            self.transition('finish',reservation=i,outcome='not_found_status_hint')
        self.assertEqual(self.a.summary(),{'reserved':1})

    def test_parent_replacement_does_not_reauthorize(self):
        self.transition('reserve')
        r.withdraw(self.root,confirmed=True)
        r.prepare(self.root,self.secret,['fixture'],confirmed=True,now=self.now)
        self.assertEqual(self.status()['status'],'unavailable')
        with self.assertRaises(ValueError):self.transition('reserve')

    def test_legacy_unbound_state_rejected(self):
        import json
        path=self.root/e.NAME
        obj=json.loads(path.read_text())
        obj['data'].pop('readiness_digest')
        obj['mac']=e.tag(self.v.key,obj['data'])
        path.write_text(json.dumps(obj))
        self.assertEqual(self.status()['status'],'unavailable')
