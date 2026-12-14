import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timedelta,timezone
from privacy_guardian.scheduler import Scheduler
from privacy_guardian.removal import CaseStore
from privacy_guardian.vault import generate_key
from privacy_guardian.registry import Broker
from privacy_guardian.discovery import Listing
from privacy_guardian.worker import schedule_due_cases,run_fixture_once

class SchedulerTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.s=Scheduler(self.root/'queue.db')
        self.now=datetime(2026,1,1,tzinfo=timezone.utc)
    def enqueue(self,key='k',broker='b',max_attempts=4):
        return self.s.enqueue(key,broker,'case-1','verification',self.now,max_attempts)
    def test_persistence_and_dedup(self):
        i=self.enqueue()
        self.assertEqual(i,self.enqueue())
        with self.assertRaises(ValueError): self.enqueue(broker='other')
        s=Scheduler(self.root/'queue.db')
        lease=s.claim(self.now)
        self.assertEqual(lease.task_id,i)
        self.assertEqual(s.finish(lease,'completed',self.now),'completed')
        self.assertEqual(s.status()['counts'],{'completed':1})
    def test_pause(self):
        self.enqueue()
        self.s.pause()
        self.assertIsNone(self.s.claim(self.now))
        self.s.pause(False)
        self.assertIsNotNone(self.s.claim(self.now))
    def test_broker_limits(self):
        self.enqueue('a')
        self.enqueue('b')
        self.enqueue('c','different')
        a=self.s.claim(self.now)
        b=self.s.claim(self.now)
        self.assertNotEqual(a.broker_id,b.broker_id)
        self.assertIsNone(self.s.claim(self.now))
        self.s.finish(a,'completed',self.now)
        self.s.finish(b,'completed',self.now)
        self.assertIsNone(self.s.claim(self.now+timedelta(seconds=59)))
        self.assertIsNotNone(self.s.claim(self.now+timedelta(seconds=60)))
    def test_expired_lease_recovery(self):
        self.enqueue()
        a=self.s.claim(self.now,lease_seconds=10,broker_gap_seconds=1)
        t=self.now+timedelta(seconds=10)
        b=self.s.claim(t)
        self.assertEqual(a.task_id,b.task_id)
        self.assertNotEqual(a.token,b.token)
        with self.assertRaises(ValueError): self.s.finish(a,'completed',t)
        self.s.finish(b,'completed',t)
    def test_backoff_and_budget(self):
        self.enqueue(max_attempts=2)
        a=self.s.claim(self.now)
        self.assertEqual(self.s.finish(a,'retry',self.now),'queued')
        self.assertIsNone(self.s.claim(self.now+timedelta(seconds=59)))
        t=self.now+timedelta(seconds=60)
        b=self.s.claim(t)
        self.assertEqual(self.s.finish(b,'retry',t),'manual_required')
        self.assertEqual(len(self.s.manual_queue()),1)
    def test_expired_final_attempt(self):
        self.enqueue(max_attempts=1)
        self.s.claim(self.now,lease_seconds=1,broker_gap_seconds=1)
        self.assertIsNone(self.s.claim(self.now+timedelta(seconds=1)))
        self.assertEqual(self.s.status()['counts'],{'manual_required':1})
    def test_fixture_integration(self):
        store=CaseStore(self.root/'cases.db',generate_key())
        p={'authorization':'self','attributes':{'legal_name':'Synthetic Person','emails':['a@example.invalid'],'phones':['5555550100']}}
        b=Broker('demo','Demo','demo.invalid','demo')
        listing=Listing('demo','record','https://demo.invalid/listing',p['attributes'])
        i=store.discover('profile',p,b,listing,self.now)
        store.transition(i,'approve',self.now,subject_authorized=True,reviewed=True)
        store.transition(i,'simulate_submit',self.now,subject_authorized=True)
        t=self.now+timedelta(days=7)
        self.assertEqual(schedule_due_cases(store,self.s,self.now),[])
        self.assertEqual(schedule_due_cases(store,self.s,t),schedule_due_cases(store,self.s,t))
        self.assertEqual(run_fixture_once(store,self.s,{i:'absent'},t),'completed')
        self.assertEqual(store.get(i)['state'],'verified_absent')
        t+=timedelta(days=30)
        schedule_due_cases(store,self.s,t)
        self.assertEqual(run_fixture_once(store,self.s,{i:'absent'},t),'completed')
        self.assertEqual(store.get(i)['state'],'verified_absent')
        self.assertEqual(schedule_due_cases(store,self.s,t),[])
        t+=timedelta(days=30)
        schedule_due_cases(store,self.s,t)
        self.assertEqual(run_fixture_once(store,self.s,{i:'present'},t),'completed')
        self.assertEqual(store.get(i)['state'],'recurrence')
    def test_missing_observation_manual(self):
        self.enqueue()
        store=CaseStore(self.root/'cases.db',generate_key())
        self.assertEqual(run_fixture_once(store,self.s,{},self.now),'manual_required')
