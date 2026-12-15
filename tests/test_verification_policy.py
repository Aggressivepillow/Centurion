import unittest
from datetime import date,datetime,timedelta,timezone
from dataclasses import replace
from privacy_guardian.registry import Broker
from privacy_guardian.removal import stamp
from privacy_guardian.verification_enrollment import SCOPE
from privacy_guardian.verification_policy import VerificationPolicy,evaluate,POLICIES

class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.now=datetime(2026,12,14,tzinfo=timezone.utc)
        self.broker=Broker('fixture','Synthetic broker','fixture.invalid','people_search')
        self.data={'profile_id':'profile','broker_id':'fixture','url':'https://fixture.invalid/record','confidence':'high_confidence','updated':stamp(self.now),'next_review':stamp(self.now)}
        self.profile={'authorization':'self','verification_enrollments':{'listing':{'broker_id':'fixture','domain':'fixture.invalid','url':self.data['url'],'scope':SCOPE,'recorded':stamp(self.now),'expires':stamp(self.now+timedelta(days=30))}}}
        self.policy=VerificationPolicy('fixture','fixture.invalid',('fixture.invalid',),'https://fixture.invalid/terms',date(2026,12,13),date(2027,1,13))
    def check(self,policy=None,**kw):
        return evaluate('profile',self.profile,'listing',self.data,self.broker,**({'now':self.now,'policies':{} if policy is None else {'fixture':policy}}|kw))
    def test_default_denial_and_fixture_candidate(self):
        self.assertEqual(len(POLICIES),0)
        self.assertEqual(self.check(policies=None)['reason'],'no_reviewed_policy')
        result=self.check(self.policy)
        self.assertTrue(result['policy_candidate'])
        self.assertFalse(result['external_authorized'])
        self.assertFalse(result['backend_deletion_verified'])
    def test_invalid_policy(self):
        for changes in ({'method':'GET'},{'interval_days':1},{'domain':'other.invalid'},{'hosts':('other.invalid',)},{'source_url':'https://other.invalid/terms'},{'source_url':'https://fixture.invalid/'},{'expires_on':self.now.date()},{'reviewed_on':self.now.date()+timedelta(days=1)}):
            with self.subTest(changes=changes):
                self.assertEqual(self.check(replace(self.policy,**changes))['reason'],'policy_invalid_or_expired')
    def test_interval_and_clock(self):
        self.assertEqual(self.check(self.policy,last_attempt=self.now-timedelta(days=6))['reason'],'interval_not_elapsed')
        self.assertTrue(self.check(self.policy,last_attempt=self.now-timedelta(days=7))['policy_candidate'])
        self.assertEqual(self.check(self.policy,last_attempt=self.now+timedelta(seconds=1))['reason'],'clock_rollback')
        self.assertEqual(self.check(self.policy,last_attempt=datetime(2026,12,1))['reason'],'invalid_attempt_time')
    def test_enrollment_and_host(self):
        self.assertEqual(self.check(replace(self.policy,hosts=('www.fixture.invalid',)))['reason'],'host_not_permitted')
        self.profile['authorization']='revoked'
        self.assertEqual(self.check(self.policy)['reason'],'enrollment_not_due_or_current')
