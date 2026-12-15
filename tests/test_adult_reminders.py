import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.provider_history import record_consent
from privacy_guardian import representative_cases as c
from privacy_guardian.review_desk import Desk
from privacy_guardian.service_review import review
from privacy_guardian.profile_report import report
from privacy_guardian.risk_triage import prioritize

class AdultReminderTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.core=DesktopCore(self.root);self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic Adult'},'explicit_subject_consent')
        self.now=datetime(2026,12,14,tzinfo=timezone.utc);day=self.now.date()
        record_consent(self.v,self.i,adult_confirmed=True,subject_confirmed=True,local_only_confirmed=True,today=day)
        c.grant(self.v,self.i,adult_confirmed=True,subject_confirmed=True,scope_confirmed=True,today=day)
        c.record(self.v,self.i,'apollo.io','planned',attested=True,today=day)
        self.d=Desk(self.root,self.v,self.core.registry,self.core.delivery,self.core.operations)
    def test_due_case_no_external_actions(self):
        later=self.now+timedelta(days=7)
        self.assertEqual(self.d.items(self.now),[])
        rows=self.d.items(later);self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['kind'],'adult_case_review')
        self.assertNotIn('apollo.io',str(rows));self.assertNotIn(self.i,str(rows))
        snap=self.d.snapshot(rows[0]['kind'],rows[0]['id'],now=later)
        self.assertEqual(snap['actions'],());self.assertEqual(snap['visit'],())
        self.assertEqual(review(self.root,self.v.key,later)['adult_case_review'],1)
        data=report(self.root,self.v,self.i,self.core.delivery,now=later)
        self.assertEqual(data['adult_subject_cases']['due'],1)
        self.assertEqual(prioritize(data)['items'][0]['code'],'adult_case_reviews')
        c.withdraw(self.v,self.i,confirmed=True)
        self.assertEqual(self.d.items(later),[])
        self.assertNotIn('adult_subject_cases',report(self.root,self.v,self.i,self.core.delivery,now=later))
    def test_expiry_and_revocation(self):
        later=self.now+timedelta(days=76)
        rows=self.d.items(later)
        self.assertEqual(sum(r['kind']=='adult_consent_review' for r in rows),2)
        expired=self.now+timedelta(days=90)
        rows=self.d.items(expired)
        self.assertEqual(len(rows),2)
        self.assertTrue(all(r['state']=='expired' for r in rows))
        self.assertEqual(review(self.root,self.v.key,expired)['adult_consent_review'],2)
        with self.assertRaises(ValueError):report(self.root,self.v,self.i,self.core.delivery,now=expired)
        self.v.revoke(self.i)
        self.assertEqual(self.d.items(expired),[])

    def test_subject_check_reminder_parity(self):
        day=self.now.date()
        for state in ('subject_reported_submitted','subject_reported_completed'):
            c.record(self.v,self.i,'apollo.io',state,attested=True,today=day)
        c.record_check(self.v,self.i,'apollo.io','subject_reported_possible_reappearance',attested=True,subject_confirmed=True,today=day)
        self.assertEqual(len(self.d.items(self.now)),1)
        self.assertEqual(review(self.root,self.v.key,self.now)['adult_case_review'],1)
        c.record_check(self.v,self.i,'apollo.io','subject_reported_not_found',attested=True,subject_confirmed=True,today=day)
        self.assertEqual(self.d.items(self.now),[])
        later=self.now+timedelta(days=30)
        self.assertEqual(len(self.d.items(later)),1)
        self.assertEqual(review(self.root,self.v.key,later)['adult_case_review'],1)
        self.v.revoke(self.i)
        self.assertEqual(self.d.items(later),[])
