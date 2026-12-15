import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import date,timedelta
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.provider_history import record_consent
from privacy_guardian.exposure import active_self
from privacy_guardian import representative_cases as c

class RepresentativeCaseTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup)
        self.v=Vault(Path(t.name)/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic Adult'},'explicit_subject_consent')
        self.j=self.v.put({'legal_name':'Other Synthetic Adult'},'explicit_subject_consent')
        self.day=date(2026,12,14)
        record_consent(self.v,self.i,adult_confirmed=True,subject_confirmed=True,local_only_confirmed=True,today=self.day)
    def grant(self,day=None):
        return c.grant(self.v,self.i,adult_confirmed=True,subject_confirmed=True,scope_confirmed=True,today=day or self.day)
    def record(self,state,day=None):
        return c.record(self.v,self.i,'apollo.io',state,attested=True,today=day or self.day)
    def test_separate_scope_and_transitions(self):
        with self.assertRaises(ValueError):self.record('planned')
        self.grant()
        with self.assertRaises(ValueError):self.record('subject_reported_completed')
        self.record('planned')
        self.record('subject_reported_submitted')
        r=self.record('subject_reported_completed')
        self.assertFalse(r['verified_removal']);self.assertFalse(r['external_authorized'])
        self.assertEqual(len(c.cases(self.v,self.i,today=self.day)),1)
        with self.assertRaises(ValueError):c.cases(self.v,self.j,today=self.day)
        with self.assertRaises(ValueError):active_self(self.v,self.i)
        self.assertNotIn(b'apollo.io',self.v.path.read_bytes())
    def test_withdraw_expire_and_revoke(self):
        self.grant(self.day+timedelta(days=10))
        self.record('planned',self.day+timedelta(days=10))
        self.assertFalse(c.status(self.v,self.i,today=self.day+timedelta(days=90))['current'])
        c.withdraw(self.v,self.i,confirmed=True)
        with self.assertRaises(ValueError):c.cases(self.v,self.i,today=self.day+timedelta(days=10))
        self.grant(self.day+timedelta(days=10))
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):self.record('needs_review',self.day+timedelta(days=10))
        self.assertEqual(c.clear(self.v,self.i,confirmed=True),1)
    def test_reject_unknown_and_unattested(self):
        self.grant()
        with self.assertRaises(ValueError):c.record(self.v,self.i,'unknown.invalid','planned',attested=True,today=self.day)
        with self.assertRaises(ValueError):c.record(self.v,self.i,'apollo.io','planned',today=self.day)

    def test_subject_reported_check(self):
        self.grant()
        def check(outcome,**kw):
            return c.record_check(self.v,self.i,'apollo.io',outcome,**({'attested':True,'subject_confirmed':True,'today':self.day}|kw))
        self.record('planned')
        with self.assertRaises(ValueError):check(c.CHECK_OUTCOMES[0])
        self.record('subject_reported_submitted');self.record('subject_reported_completed')
        with self.assertRaises(ValueError):check(c.CHECK_OUTCOMES[0],subject_confirmed=False)
        r=check(c.CHECK_OUTCOMES[0])
        self.assertFalse(r['verified_removal']);self.assertFalse(r['verified_recurrence'])
        self.assertFalse(r['external_authorized'])
        self.assertEqual(c.case_due(c.cases(self.v,self.i,today=self.day)[0]),self.day+timedelta(days=30))
        check(c.CHECK_OUTCOMES[2],today=self.day+timedelta(days=1))
        with self.assertRaises(ValueError):check(c.CHECK_OUTCOMES[0])
        self.assertEqual(c.case_due(c.cases(self.v,self.i,today=self.day+timedelta(days=1))[0]),self.day+timedelta(days=8))
        before=c.cases(self.v,self.i,today=self.day+timedelta(days=1))
        with self.assertRaisesRegex(ValueError,'Stale observation'):self.record('needs_review',self.day)
        self.assertEqual(c.cases(self.v,self.i,today=self.day+timedelta(days=1)),before)
        self.record('needs_review',self.day+timedelta(days=1))
        self.assertNotIn('listing_check',c.cases(self.v,self.i,today=self.day+timedelta(days=1))[0])
        c.withdraw(self.v,self.i,confirmed=True)
        with self.assertRaises(ValueError):check(c.CHECK_OUTCOMES[0],today=self.day+timedelta(days=1))
