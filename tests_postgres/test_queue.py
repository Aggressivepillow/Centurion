"""Integration suite: runs only against the dedicated disposable CI database."""
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone,timedelta
from privacy_guardian.postgres_lab import Queue

class QueueIntegration(unittest.TestCase):
    def setUp(self):
        self.q=Queue(os.environ['PG_LAB_DSN'],synthetic_confirmed=True)
        self.q.initialize()
        with self.q.db() as db:
            db.execute('TRUNCATE guardian_lab.outbox_events,guardian_lab.outbox,guardian_lab.events,guardian_lab.tasks,guardian_lab.broker_limits')
            db.execute('UPDATE guardian_lab.control SET paused=false WHERE id=1')
        self.due=datetime.now(timezone.utc)-timedelta(minutes=1)
    def add(self,n,broker='a',attempts=4):
        return self.q.enqueue('synthetic-job-'+n,'synthetic-broker-'+broker,'synthetic-case-'+n,'verification',self.due,attempts)
    def test_duplicate_and_collision(self):
        i=self.add('a');self.assertEqual(i,self.add('a'))
        with self.assertRaises(ValueError):self.add('a','b')
        self.assertEqual(self.q.history(i),['enqueued'])
    def test_concurrent_claims_and_broker_serialization(self):
        self.add('a');self.add('b');self.add('c','b')
        with ThreadPoolExecutor(max_workers=6) as pool:
            leases=[l for l in pool.map(lambda _:self.q.claim(),range(6)) if l]
        self.assertEqual(len(leases),2)
        self.assertEqual(len({l.broker_id for l in leases}),2)
        for l in leases:self.assertEqual(self.q.finish(l,'completed'),'completed')
        self.assertIsNone(self.q.claim())
    def test_pause_and_fenced_expiry(self):
        i=self.add('a');self.q.pause()
        self.assertIsNone(self.q.claim());self.q.pause(False)
        old=self.q.claim()
        with self.q.db() as db:
            db.execute("UPDATE guardian_lab.tasks SET lease_until=clock_timestamp()-interval '1 second' WHERE id=%s",(i,))
            db.execute("UPDATE guardian_lab.broker_limits SET next_allowed=clock_timestamp()-interval '1 second'")
        new=self.q.claim()
        self.assertEqual(new.task_id,i);self.assertNotEqual(old.token,new.token)
        with self.assertRaises(ValueError):self.q.finish(old,'completed')
        self.assertEqual(self.q.finish(new,'completed'),'completed')
        self.assertEqual(self.q.history(i),['enqueued','claimed','lease_expired','claimed','completed'])
    def test_retry_and_attempt_cap(self):
        i=self.add('a',attempts=2)
        l=self.q.claim();self.assertEqual(self.q.finish(l,'retry'),'queued')
        self.assertIsNone(self.q.claim())
        with self.q.db() as db:
            db.execute("UPDATE guardian_lab.tasks SET due=clock_timestamp()-interval '1 second'")
            db.execute("UPDATE guardian_lab.broker_limits SET next_allowed=clock_timestamp()-interval '1 second'")
        l=self.q.claim();self.assertEqual(l.attempts,2)
        self.assertEqual(self.q.finish(l,'retry'),'manual_required')
        self.assertIsNone(self.q.claim())
        self.assertEqual(self.q.status()['counts'],{'manual_required':1})
    def test_constraints_and_atomic_rollback(self):
        import psycopg
        i=self.add('a')
        with self.assertRaises(psycopg.errors.CheckViolation):
            with self.q.db() as db:
                db.execute("UPDATE guardian_lab.tasks SET state='running' WHERE id=%s",(i,))
        self.assertEqual(self.q.status()['counts'],{'queued':1})
        self.assertEqual(self.q.history(i),['enqueued'])
