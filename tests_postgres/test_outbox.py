import os
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone,timedelta
from privacy_guardian.postgres_lab import Queue,SCHEMA_VERSION
from privacy_guardian.postgres_outbox import Outbox

class OutboxIntegration(unittest.TestCase):
    def setUp(self):
        self.q=Queue(os.environ['PG_LAB_DSN'],synthetic_confirmed=True)
        self.q.initialize();self.o=Outbox(self.q)
        with self.q.db() as db:
            db.execute('TRUNCATE guardian_lab.outbox_events,guardian_lab.outbox,guardian_lab.events,guardian_lab.tasks,guardian_lab.broker_limits')
            db.execute('UPDATE guardian_lab.control SET paused=false WHERE id=1')
        self.task=self.q.enqueue('synthetic-job','synthetic-broker','synthetic-case','verification',datetime.now(timezone.utc)-timedelta(minutes=1))
        self.q.finish(self.q.claim(),'completed')
    def add(self):
        return self.o.approve(self.task,'synthetic-effect',confirmed=True)
    def test_approval_and_single_dispatch(self):
        i=self.add();self.assertEqual(i,self.add())
        def reserve(_):
            try:return self.o.reserve(i,confirmed=True)
            except ValueError:return None
        with ThreadPoolExecutor(max_workers=4) as pool:
            results=[x for x in pool.map(reserve,range(4)) if x]
        self.assertEqual(len(results),1)
        self.assertEqual(self.o.finish(results[0],accepted=True),'accepted')
        with self.assertRaises(ValueError):self.o.reserve(i,confirmed=True)
        self.assertEqual(self.o.status()['counts'],{'accepted':1})
    def test_crash_uncertainty_never_retried(self):
        i=self.add();d=self.o.reserve(i,confirmed=True)
        with self.q.db() as db:
            db.execute("UPDATE guardian_lab.outbox SET dispatch_until=clock_timestamp()-interval '1 second'")
        self.assertEqual(self.o.reconcile_expired(),1)
        self.assertEqual(self.o.reconcile_expired(),0)
        with self.assertRaises(ValueError):self.o.finish(d,accepted=True)
        with self.assertRaises(ValueError):self.o.reserve(i,confirmed=True)
        self.assertEqual(self.o.status()['counts'],{'uncertain':1})
    def test_cancel_pause_and_negative_delivery(self):
        i=self.add()
        self.q.pause()
        with self.assertRaises(ValueError):self.o.reserve(i,confirmed=True)
        self.q.pause(False);self.o.cancel(i,confirmed=True)
        with self.assertRaises(ValueError):self.o.reserve(i,confirmed=True)
        j=self.o.approve(self.task,'synthetic-effect-2',confirmed=True)
        d=self.o.reserve(j,confirmed=True)
        self.assertEqual(self.o.finish(d,accepted=False),'uncertain')
    def test_schema_version_and_role(self):
        import psycopg
        with self.q.db() as db:
            self.assertEqual(db.execute('SELECT version FROM guardian_lab.schema_version').fetchone()['version'],SCHEMA_VERSION)
        # SQL script executes with its explicit transaction on a separate owner connection.
        with psycopg.connect(os.environ['PG_LAB_DSN'],autocommit=True) as db:
            db.execute(Path('deploy/postgres/lab-runtime-role.sql').read_text())
        with self.q.db() as db:
            db.execute('SET LOCAL ROLE guardian_lab_runtime')
            self.assertEqual(db.execute('SELECT count(*) AS n FROM guardian_lab.tasks').fetchone()['n'],1)
            db.execute('UPDATE guardian_lab.control SET paused=false WHERE id=1')
        for sql in ('DELETE FROM guardian_lab.events','UPDATE guardian_lab.schema_version SET version=999','CREATE TABLE guardian_lab.forbidden(id int)'):
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                with self.q.db() as db:
                    db.execute('SET LOCAL ROLE guardian_lab_runtime')
                    db.execute(sql)
    def test_future_schema_refused(self):
        with self.q.db() as db:db.execute('UPDATE guardian_lab.schema_version SET version=999')
        try:
            with self.assertRaises(ValueError):self.q.status()
            with self.assertRaises(ValueError):self.q.initialize()
        finally:
            with self.q.db() as db:db.execute('UPDATE guardian_lab.schema_version SET version=%s',(SCHEMA_VERSION,))
