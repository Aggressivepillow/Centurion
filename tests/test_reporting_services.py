import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone
from privacy_guardian.engine import initialize,run_due
from privacy_guardian.registry import Registry
from privacy_guardian.scheduler import Scheduler
from privacy_guardian.reporting import report,export_json
from privacy_guardian.services import CATALOG,draft,validate_target

class ReportingServicesTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.now=datetime(2026,1,1,tzinfo=timezone.utc)
        self.db=self.root/'demo.db'
        initialize(self.db,self.now)
        self.r=Registry(self.root/'registry.db')
        self.r.seed()
        self.s=Scheduler(self.root/'queue.db')
    def test_report_scope(self):
        run_due(self.db,self.now)
        r=report(self.db,self.r,self.s,self.now)
        self.assertEqual(r['mode'],'synthetic-only')
        self.assertEqual(r['real_removals_verified'],0)
        self.assertEqual(r['broker_coverage']['known'],30)
        self.assertEqual(r['broker_coverage']['live_integrations'],0)
        self.assertEqual(r['demo_case_count'],3)
        self.assertEqual(sum(r['demo_states'].values()),3)
        self.assertEqual(sum(r['recent_event_counts_by_day'].values()),3)
        self.assertNotIn('profile_id',export_json(r))
    def test_queue_summary(self):
        self.s.enqueue('j','demo','opaque','verification',self.now)
        lease=self.s.claim(self.now)
        self.s.finish(lease,'manual_required',self.now)
        self.s.pause()
        r=report(self.db,self.r,self.s,self.now)
        self.assertTrue(r['scheduler']['paused'])
        self.assertEqual(r['manual_task_count'],1)
        self.assertNotIn('opaque',export_json(r))
    def test_distinct_service_scopes(self):
        self.assertEqual(len(CATALOG),25)
        self.assertEqual(len({item.id for item in CATALOG}),25)
        self.assertIn('specialty_report_freeze',{item.scope for item in CATALOG})
        self.assertIn('centralized_deletion_request',{item.scope for item in CATALOG})
        self.assertEqual(draft('google',authorized=True)['scope'],'search_deindexing')
        self.assertEqual(draft('website',authorized=True)['scope'],'public_listing_removal')
        self.assertEqual(draft('marketing',authorized=True)['scope'],'sale_opt_out')
        self.assertFalse(draft('bing',authorized=True)['submitted'])
    def test_authorization_and_account_closure(self):
        with self.assertRaises(ValueError): draft('google')
        with self.assertRaises(ValueError): draft('account',authorized=True)
        self.assertFalse(draft('account',authorized=True,confirmed=True)['submitted'])
        with self.assertRaises(ValueError): draft('unknown',authorized=True)
    def test_target_syntax_only(self):
        self.assertEqual(validate_target('https://example.invalid/a'),'https://example.invalid/a')
        for v in ('file:///etc/passwd','http://example.invalid','https://a@b.invalid','https://a.invalid:444','https://a.invalid/\n'):
            with self.assertRaises(ValueError): validate_target(v)
