import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from unittest.mock import patch
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.verification_attempts import Attempts
from privacy_guardian.verification_policy import VerificationPolicy
from privacy_guardian.registry import Broker
from privacy_guardian.controls import set_paused
from privacy_guardian import verification_readiness as r

class ReadinessTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root)
        self.secret='synthetic-readiness-passphrase';self.v=self.c.initialize_vault(self.secret)
        self.now=datetime(2026,12,14,tzinfo=timezone.utc)
        self.b=Broker('fixture','Synthetic','fixture.invalid','people_search')
        self.c.registry.save(self.b)
        self.policy=VerificationPolicy('fixture','fixture.invalid',('fixture.invalid',),'https://fixture.invalid/terms',self.now.date(),self.now.date()+timedelta(days=30))
        self.a=Attempts(self.root)
    def prepare(self):
        return r.prepare(self.root,self.secret,['fixture'],confirmed=True,now=self.now)
    def check(self,now=None):
        return r.check(self.root,self.v.key,now=now or self.now)
    def test_default_denial(self):
        self.assertEqual(self.check()['status'],'unavailable')
        with self.assertRaises(ValueError):self.prepare()
        self.assertFalse((self.root/r.NAME).exists())
    def test_snapshot_and_change(self):
        with patch('privacy_guardian.verification_policy.POLICIES',{'fixture':self.policy}):
            result=self.prepare()
            self.assertEqual(result['status'],'snapshot_current')
            self.assertFalse(result['external_authorized'])
            with self.assertRaises(FileExistsError):self.prepare()
            self.assertEqual(self.check(self.now+timedelta(days=7))['status'],'unavailable')
            set_paused(self.root,True,confirmed=True)
            self.assertEqual(self.check()['status'],'unavailable')
            set_paused(self.root,False,confirmed=True)
            self.a.reserve('a'*64,'b'*64,now=self.now,interval_days=7)
            self.assertEqual(self.check()['status'],'unavailable')
            r.withdraw(self.root,confirmed=True)
            self.assertEqual(self.check()['status'],'unavailable')
    def test_missing_and_tampered_history(self):
        with patch('privacy_guardian.verification_policy.POLICIES',{'fixture':self.policy}):
            self.prepare()
            path=self.root/r.LEDGER
            path.unlink()
            self.assertEqual(self.check()['status'],'unavailable')
            self.assertFalse(path.exists())
    def test_policy_removal_and_tampered_approval(self):
        with patch('privacy_guardian.verification_policy.POLICIES',{'fixture':self.policy}):self.prepare()
        self.assertEqual(self.check()['status'],'unavailable')
        with patch('privacy_guardian.verification_policy.POLICIES',{'fixture':self.policy}):
            (self.root/r.NAME).write_text('{}')
            self.assertEqual(self.check()['status'],'unavailable')
