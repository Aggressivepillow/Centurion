import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.service_cases import ServiceCases,FIXED_TARGETS,OUTCOMES
from privacy_guardian.services import service,draft

class ProactiveServicesTests(unittest.TestCase):
    def test_fixed_handoff_and_distinct_outcomes(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            v=Vault(root/'identity.vault',generate_key())
            p=v.put({'legal_name':'Synthetic Person'},'self')
            ledger=ServiceCases(root,v);now=datetime(2026,12,14,tzinfo=timezone.utc)
            for sid in ["freeze-equifax","freeze-experian","freeze-transunion","credit-report","identity-recovery","ios-tracking","android-tracking","google-ad-privacy","microsoft-ad-privacy"]:
                url=FIXED_TARGETS[sid];seen=[]
                with self.assertRaises(ValueError):ledger.add(p,sid,'https://example.invalid/',confirmed=True,now=now)
                i=ledger.add(p,sid,url,confirmed=True,now=now)
                self.assertEqual(i,ledger.add(p,sid,url,confirmed=True,now=now))
                self.assertFalse(draft(sid,authorized=True)['submitted'])
                with self.assertRaises(ValueError):ledger.guide(i,today=now.date(),opener=seen.append)
                self.assertTrue(ledger.guide(i,confirmed=True,today=now.date(),opener=lambda u:seen.append(u) or True))
                self.assertEqual(seen,[url])
                with self.assertRaises(ValueError):ledger.guide(i,confirmed=True,today=(now+timedelta(days=91)).date(),opener=seen.append)
                with self.assertRaises(ValueError):ledger.record(i,'observed_listing_absent',attested=True,now=now)
                outcome=OUTCOMES[service(sid).scope]
                ledger.record(i,outcome,attested=True,now=now)
                self.assertEqual(ledger.get(i)['state'],outcome)
                if sid.startswith('freeze-'):
                    ledger.record(i,'review_required',attested=True,now=now)
                    self.assertEqual(datetime.fromisoformat(ledger.get(i)['next_review']),now+timedelta(days=1))
            v.revoke(p)
            self.assertTrue(all(row['state']=='authorization_unavailable' for row in ledger.list()))

    def test_expanded_prevention_scope_and_guides(self):
        from privacy_guardian.controls import set_paused
        with TemporaryDirectory() as tmp:
            root=Path(tmp);v=Vault(root/'identity.vault',generate_key())
            p=v.put({'legal_name':'Synthetic Owner'},'self')
            other=v.put({'legal_name':'Other Synthetic'},'explicit_subject_consent')
            ledger=ServiceCases(root,v);now=datetime(2026,12,15,tzinfo=timezone.utc)
            for sid in ["freeze-chexsystems","freeze-nctue","google-security-check","online-tracking-review"]:
                url=FIXED_TARGETS[sid]
                with self.assertRaises(ValueError):ledger.add(other,sid,url,confirmed=True,consequences_reviewed=True,now=now)
                with self.assertRaises(ValueError):ledger.add(p,sid,'https://example.invalid/',confirmed=True,consequences_reviewed=True,now=now)
                if sid.startswith('freeze-'):
                    with self.assertRaises(ValueError):ledger.add(p,sid,url,confirmed=True,now=now)
                i=ledger.add(p,sid,url,confirmed=True,consequences_reviewed=True,now=now)
                self.assertEqual(i,ledger.add(p,sid,url,confirmed=True,consequences_reviewed=True,now=now))
                outcome=OUTCOMES[service(sid).scope]
                self.assertEqual(outcome,'specialty_report_freeze_observed' if sid.startswith('freeze-') else 'device_privacy_reviewed')
                with self.assertRaises(ValueError):ledger.record(i,'credit_freeze_observed',attested=True,now=now)
                ledger.record(i,outcome,attested=True,now=now)
                self.assertEqual(datetime.fromisoformat(ledger.get(i)['next_review']),now+timedelta(days=30))
                if sid.startswith('freeze-'):
                    ledger.record(i,'review_required',attested=True,now=now)
                    self.assertEqual(datetime.fromisoformat(ledger.get(i)['next_review']),now+timedelta(days=1))
                seen=[]
                set_paused(root,True,confirmed=True)
                with self.assertRaises(ValueError):ledger.guide(i,confirmed=True,today=now.date(),opener=lambda u:self.fail())
                set_paused(root,False,confirmed=True)
                self.assertTrue(ledger.guide(i,confirmed=True,today=now.date(),opener=lambda u:seen.append(u) or True))
                self.assertEqual(seen,[url])
                with self.assertRaises(ValueError):ledger.guide(i,confirmed=True,today=now.date()+timedelta(days=91),opener=lambda u:self.fail())
            v.revoke(p)
            with self.assertRaises(ValueError):ledger.guide(i,confirmed=True,today=now.date(),opener=lambda u:self.fail())
