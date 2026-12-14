"""Bounded concurrent synthetic operations. Never contact real providers."""
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date,datetime,timezone,timedelta
from pathlib import Path
from threading import Barrier,Lock
from unittest.mock import patch
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.outbound import send_approved
from privacy_guardian.local_storage import connect_local
from privacy_guardian.monitor import status

class ConcurrentLedgerTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.core=DesktopCore(self.root)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.attrs={'legal_name':'Synthetic Person','emails':'synthetic@example.invalid','phones':'5555550100'}
        self.i=self.v.put(self.attrs,'self')
        self.delivery=self.core.delivery
        self.now=datetime(2026,12,14,tzinfo=timezone.utc)
        self.sent=[];self.lock=Lock()

    def transport(self,*args):
        with self.lock:self.sent.append(1)

    def send(self,approve=lambda _:True):
        return send_approved(self.v,self.delivery,self.i,'apollo-privacy','gmail','sender@example.invalid','synthetic-token',
                             approve=approve,dedicated_confirmed=True,transport=self.transport,today=date(2026,12,14))

    def parallel(self,fn,n=8):
        with ThreadPoolExecutor(max_workers=n) as pool:
            futures=[pool.submit(fn,k) for k in range(n)]
            return [f.result(timeout=30) for f in futures]

    def test_competing_approved_requests_send_at_most_once(self):
        barrier=Barrier(8,timeout=15)
        def worker(_):
            def approve(msg):
                barrier.wait()
                return True
            try:return self.send(approve)['state']
            except ValueError:return 'refused'
        results=self.parallel(worker)
        self.assertEqual(results.count('smtp_accepted'),1)
        self.assertEqual(results.count('refused'),7)
        self.assertEqual(self.sent,[1])
        rows=self.delivery.list()
        self.assertEqual(len(rows),1)
        self.assertEqual([r['state'] for r in self.delivery.history(rows[0]['id'])],['reserved','smtp_accepted'])

    def test_failed_finalization_preserves_reservation_without_retry(self):
        with patch.object(self.delivery,'finish',side_effect=sqlite3.OperationalError('synthetic database failure')):
            with self.assertRaises(sqlite3.OperationalError):self.send()
        self.assertEqual(self.delivery.list()[0]['state'],'reserved')
        with self.assertRaises(ValueError):self.send()
        self.assertEqual(self.sent,[1])
        self.assertEqual(status(self.root)['delivery_review'],1)

    def test_write_contention_does_not_reach_transport(self):
        db=connect_local(self.delivery.path)
        try:
            db.execute('BEGIN IMMEDIATE')
            def short_connection(path):
                other=connect_local(path)
                other.execute('PRAGMA busy_timeout=50')
                return other
            with patch('privacy_guardian.outbound.connect_local',side_effect=short_connection):
                with self.assertRaises(sqlite3.OperationalError):self.send()
            self.assertEqual(self.sent,[])
        finally:
            db.rollback();db.close()
        self.assertEqual(self.delivery.list(),[])
        self.assertEqual(self.send()['state'],'smtp_accepted')

    def test_concurrent_same_listing_and_stale_observation(self):
        ledger=self.core.exposure_ledger(self.v)
        broker=self.core.broker('spokeo')
        barrier=Barrier(8,timeout=15)
        def add(_):
            barrier.wait()
            return ledger.add(self.v,self.i,broker,'https://spokeo.com/synthetic',self.attrs,attested=True,now=self.now)
        ids=self.parallel(add)
        self.assertEqual(len(set(ids)),1)
        self.assertEqual(len(ledger.history(self.v,ids[0])),1)
        before=ledger.get(ids[0]);barrier=Barrier(2,timeout=15)
        def record(k):
            barrier.wait()
            try:
                return ledger.record(self.v,ids[0],('explicit_absence','blocked')[k],attested=True,now=self.now+timedelta(days=1),expected=before)
            except ValueError:return 'refused'
        results=self.parallel(record,2)
        self.assertEqual(results.count('refused'),1)
        self.assertEqual(len(ledger.history(self.v,ids[0])),2)

    def test_due_query_and_stale_delivery_finish(self):
        i=self.delivery.reserve(self.i,'apollo-privacy',self.now)
        with self.assertRaises(ValueError):self.delivery.finish(i,'smtp_accepted',self.now-timedelta(seconds=1))
        self.assertEqual(self.delivery.due(self.now)[0]['state'],'reserved')
        self.delivery.finish(i,'smtp_accepted',self.now)
        self.assertEqual(self.delivery.due(self.now),[])
        self.assertEqual(self.delivery.due(self.now+timedelta(days=14))[0]['id'],i)
        with self.delivery.connect() as db:
            plan=db.execute('EXPLAIN QUERY PLAN SELECT state FROM delivery_events WHERE request_id=? ORDER BY id',(i,)).fetchall()
            self.assertTrue(any('delivery_events_request' in row[3] for row in plan))
