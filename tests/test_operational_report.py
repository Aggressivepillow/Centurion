import tempfile
import unittest
import json
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key

class OperationalReportTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name)/'active';self.c=DesktopCore(self.root)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.attrs={'legal_name':'Synthetic Report Person','emails':'report@example.invalid','phones':'5555550100'}
        self.i=self.v.put(self.attrs,'self')
        self.now=datetime(2026,12,13,tzinfo=timezone.utc)
    def report(self,**kwargs):
        return self.c.operational_report(self.v,now=kwargs.get('now',self.now))
    def test_empty_and_coverage(self):
        r=self.report()
        self.assertEqual(r['active_self_profiles'],1)
        self.assertEqual(r['exposures']['observed_present_or_recurring'],0)
        self.assertEqual(r['coverage']['current_documented_form_procedures'],12)
        self.assertEqual(r['coverage']['current_documented_email_procedures'],2)
        self.assertFalse((self.root/'exposures.vault').exists())
        self.assertEqual(self.report(now=self.now+timedelta(days=1))['coverage']['current_documented_form_procedures'],23)
        self.assertEqual(self.report(now=self.now+timedelta(days=91))['coverage']['current_documented_form_procedures'],202)
        self.assertEqual(self.report(now=self.now+timedelta(days=92))['coverage']['current_documented_form_procedures'],191)
        self.assertEqual(self.report(now=self.now+timedelta(days=93))['coverage']['current_documented_form_procedures'],190)
    def test_expanded_coverage_and_expiry(self):
        c=self.report(now=self.now+timedelta(days=7))['coverage']
        self.assertEqual(c['current_documented_email_procedures'],47)
        self.assertEqual(c['current_browser_prefill_procedures'],25)
        self.assertEqual(self.report(now=self.now+timedelta(days=98))['coverage']['current_documented_form_procedures'],170)

    def test_claim_and_absence_separate(self):
        l=self.c.exposure_ledger(self.v)
        e=l.add(self.v,self.i,self.c.broker('apollo'),'https://apollo.io/fictional',self.attrs,attested=True,now=self.now)
        req=self.c.delivery.reserve(self.i,'apollo-privacy',self.now,exposure_id=e)
        self.c.delivery.finish(req,'smtp_accepted',self.now)
        self.c.delivery.review(req,'completion_claimed',attested=True,now=self.now)
        r=self.report()
        self.assertEqual(r['email_requests']['states']['completion_claimed'],1)
        self.assertEqual(r['exposures']['observed_present_or_recurring'],1)
        self.assertEqual(r['independently_verified_backend_deletions'],0)
        l.record(self.v,e,'explicit_absence',attested=True,now=self.now)
        r=self.report(now=self.now+timedelta(days=31))
        self.assertEqual(r['exposures']['operator_observed_absent_not_backend_deletion'],1)
        self.assertEqual(r['exposures']['absent_recheck_overdue'],1)
        self.assertEqual(r['independently_verified_backend_deletions'],0)
        self.v.revoke(self.i)
        r=self.report()
        self.assertEqual(r['email_requests']['states']['authorization_unavailable'],1)
        self.assertEqual(r['exposures']['states']['authorization_unavailable'],1)
        self.assertEqual(r['exposures']['operator_observed_absent_not_backend_deletion'],0)
    def test_watch_and_manual_scoping(self):
        self.c.discovery_watch(self.v).add(self.i,self.c.broker('apollo'),confirmed=True,now=self.now)
        self.c.operations.start('epsilon-dms',self.now)
        self.c.operations.record('epsilon-dms','record_submitted',attested=True,now=self.now)
        r=self.report(now=self.now+timedelta(days=15))
        self.assertEqual(r['discovery_watches']['due'],1)
        self.assertEqual(r['due_reviews']['discovery_review'],1)
        self.assertEqual(r['manual_tracker']['states']['submitted'],1)
        self.assertEqual(r['due_reviews']['manual_request'],1)
        self.assertIn('unavailable',r['manual_tracker']['profile_attribution'])
    def test_no_identifiers_and_exclusive_export(self):
        e=self.c.exposure_ledger(self.v).add(self.v,self.i,self.c.broker('apollo'),'https://apollo.io/fictional',self.attrs,attested=True,now=self.now)
        dest=self.root.parent/'report.json'
        with self.assertRaises(ValueError):self.c.export_operational_report(self.v,dest)
        self.c.export_operational_report(self.v,dest,confirmed=True,now=self.now)
        raw=dest.read_text()
        for s in (self.i,e,'Synthetic Report Person','report@example.invalid','5555550100','https://','apollo.io/fictional'):
            self.assertNotIn(s,raw)
        self.assertEqual(json.loads(raw)['format'],'PG-OPERATIONAL-REPORT-1')
        with self.assertRaises(FileExistsError):self.c.export_operational_report(self.v,dest,confirmed=True)
        self.assertEqual(dest.read_text(),raw)
        with self.assertRaises(ValueError):self.c.export_operational_report(self.v,self.root/'report.json',confirmed=True)
    def test_mismatched_root_and_pause(self):
        from privacy_guardian.operational_report import report
        self.c.set_paused(True,confirmed=True)
        self.assertTrue(self.report()['controls']['external_actions_paused'])
        with self.assertRaises(ValueError):report(self.root.parent,self.v,self.c.registry,self.c.delivery,self.c.operations,now=self.now)
