import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timezone, timedelta
from privacy_guardian.engine import initialize, run_due, snapshot, set_observation

class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db=Path(self.tmp.name)/'demo.db'
        self.now=datetime(2026,1,1,tzinfo=timezone.utc)
        initialize(self.db,self.now)
    def state(self, broker='demo-a'):
        return next(r['state'] for r in snapshot(self.db)['cases'] if r['broker_id']==broker)
    def test_initial_scan_and_idempotence(self):
        self.assertEqual(run_due(self.db,self.now),3)
        self.assertEqual(self.state(),'simulated_request')
        self.assertEqual(self.state('demo-c'),'simulated_no_match')
        self.assertEqual(run_due(self.db,self.now),0)
        initialize(self.db,self.now)
        self.assertEqual(len(snapshot(self.db)['events']),3)
    def test_verified_and_recurrence(self):
        run_due(self.db,self.now)
        t=self.now+timedelta(days=1)
        set_observation(self.db,'demo-a',False,t)
        run_due(self.db,t)
        self.assertEqual(self.state(),'simulated_verified_absent')
        t+=timedelta(days=30)
        set_observation(self.db,'demo-a',True,t)
        run_due(self.db,t)
        self.assertEqual(self.state(),'recurrence_detected')
        run_due(self.db,t+timedelta(days=1))
        self.assertEqual(self.state(),'simulated_request')
    def test_followup(self):
        run_due(self.db,self.now)
        run_due(self.db,self.now+timedelta(days=7))
        self.assertEqual(self.state(),'simulated_request')
        self.assertTrue(any(x['event']=='simulated_followup_due' for x in snapshot(self.db)['events']))
    def test_unknown_broker(self):
        with self.assertRaises(ValueError): set_observation(self.db,'other',True,self.now)
    def test_not_due(self):
        self.assertEqual(run_due(self.db,self.now-timedelta(seconds=1)),0)

if __name__=='__main__': unittest.main()
