import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian import phone_privacy as p
from privacy_guardian.review_desk import Desk
from privacy_guardian.service_review import review
from privacy_guardian.profile_report import report
from privacy_guardian.provider_history import record_consent,import_history,HEADER

class PhoneQueueReportTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.a=self.v.put({'legal_name':'Synthetic A','phones':'2025550147'},'self')
        self.b=self.v.put({'legal_name':'Synthetic B','phones':'2025550148'},'self')
        self.now=datetime(2026,12,14,tzinfo=timezone.utc)
        p.record(self.v,self.a,'2025550147','federal','pending_confirmation',attested=True,now=self.now)
        self.d=Desk(self.root,self.v,self.c.registry,self.c.delivery,self.c.operations)
    def test_due_and_read_only_service_parity(self):
        later=self.now+timedelta(days=1)
        self.assertEqual(self.d.items(self.now),[])
        items=self.d.items(later);self.assertEqual(len(items),1)
        self.assertNotIn('2025550147',str(items));self.assertNotIn(self.a,str(items))
        self.assertEqual(review(self.root,self.v.key,later)['phone_privacy_review'],1)
        self.assertEqual(self.c.operational_report(self.v,now=later)['due_reviews']['phone_privacy_review'],1)
        snap=self.d.snapshot(items[0]['kind'],items[0]['id'],now=later)
        seen=[];self.d.visit(snap,'phone_guide',confirmed=True,now=later,opener=lambda u:seen.append(u) or True)
        self.assertEqual(seen,[p.LINKS['federal']])
        self.d.record(snap,'registration_confirmed',attested=True,now=later)
        self.assertEqual(self.d.items(later),[])
        with self.assertRaises(ValueError):self.d.record(snap,'not_registered',attested=True,now=later)
    def test_profiles_and_revocation(self):
        later=self.now+timedelta(days=1)
        a=report(self.root,self.v,self.a,self.c.delivery,now=later)
        b=report(self.root,self.v,self.b,self.c.delivery,now=later)
        self.assertEqual(a['phone_privacy']['due'],1);self.assertEqual(b['phone_privacy']['due'],0)
        self.assertNotIn('2025550147',str(a));self.assertNotIn(self.a,str(a))
        self.v.revoke(self.a)
        self.assertEqual(self.d.items(later),[])
        self.assertEqual(review(self.root,self.v.key,later)['phone_privacy_review'],0)
        with self.assertRaises(ValueError):report(self.root,self.v,self.a,self.c.delivery,now=later)
    def test_representative_local_history_only(self):
        i=self.v.put({'legal_name':'Synthetic Adult'},'explicit_subject_consent')
        with self.assertRaises(ValueError):report(self.root,self.v,i,self.c.delivery,now=self.now)
        record_consent(self.v,i,adult_confirmed=True,subject_confirmed=True,local_only_confirmed=True,today=self.now.date())
        import_history(self.v,i,','.join(HEADER)+'\nincogni,example.com,2026-12-13,reported_removed',confirmed=True,today=self.now.date())
        r=report(self.root,self.v,i,self.c.delivery,now=self.now)
        self.assertEqual(r['provider_reported_history']['reported_removed'],1)
        self.assertEqual(set(r),{'provider_reported_history','verification'})
