import tempfile
import unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from privacy_guardian.service_runs import Runs,scheduled

class RunTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.r=Runs(self.root)
        self.now=datetime(2026,12,14,tzinfo=timezone.utc)
        self.result={'format':'PG-SERVICE-REVIEW-1','checked_at':self.now.isoformat(),'status':'unavailable','due_counts':None}
    def test_fenced_expiry_and_persistence(self):
        i=self.r.claim(self.now)
        self.assertIsNone(Runs(self.root).claim(self.now))
        later=self.now+timedelta(minutes=5)
        j=Runs(self.root).claim(later)
        self.assertNotEqual(i,j)
        with self.assertRaises(ValueError):self.r.finish(i,self.result,later)
        self.assertFalse((self.root/'service-review-status.json').exists())
        self.r.finish(j,self.result,later)
        self.assertEqual(self.r.summary(),{'expired':1,'unavailable':1})
        self.assertTrue((self.root/'service-review-status.json').is_file())
    def test_busy_and_missing_credential(self):
        i=self.r.claim(self.now)
        self.assertEqual(scheduled(self.root,clock=lambda:self.now)['status'],'busy')
        self.r.finish(i,self.result,self.now)
        self.assertEqual(scheduled(self.root,clock=lambda:self.now)['status'],'unavailable')
        self.assertEqual(self.r.summary(),{'unavailable':2})
    def test_rollback_and_retention(self):
        i=self.r.claim(self.now);self.r.finish(i,self.result,self.now)
        with self.assertRaises(ValueError):self.r.claim(self.now-timedelta(seconds=1))
        later=self.now+timedelta(days=31)
        j=self.r.claim(later);self.r.finish(j,self.result,later)
        self.assertEqual(self.r.summary(),{'unavailable':1})
