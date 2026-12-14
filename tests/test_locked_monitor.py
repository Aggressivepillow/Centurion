import tempfile
import unittest
import json
import uuid
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.operations import Operations
from privacy_guardian.outbound import DeliveryLedger
from privacy_guardian.monitor import status,write_status,read_status
from privacy_guardian.controls import set_paused

class LockedMonitorTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.now=datetime(2026,12,13,tzinfo=timezone.utc)
    def init(self):
        self.ops=Operations(self.root/'operations.db')
        self.ledger=DeliveryLedger(self.root/'delivery.db')
    def test_no_ledger_creation_or_unlock(self):
        r=write_status(self.root,self.now)
        self.assertEqual(r['status'],'not_initialized')
        self.assertIsNone(r['total'])
        self.assertEqual({p.name for p in self.root.iterdir()},{'review-status.json'})
        self.assertEqual(read_status(self.root,self.now)['status'],'not_initialized')
    def test_due_counts_and_read_only(self):
        self.init()
        i=str(uuid.uuid4())
        self.ledger.reserve(i,'apollo-privacy',self.now)
        self.ops.start('epsilon-dms',self.now)
        self.ops.record('epsilon-dms','record_submitted',attested=True,now=self.now)
        before={n:(self.root/n).read_bytes() for n in ('operations.db','delivery.db')}
        r=write_status(self.root,self.now+timedelta(days=15))
        self.assertEqual((r['manual_due'],r['delivery_review'],r['total']),(1,1,2))
        self.assertFalse(r['authorization_checked'])
        self.assertEqual(r['encrypted_reviews'],'locked_not_checked')
        for n,b in before.items():self.assertEqual((self.root/n).read_bytes(),b)
        self.assertNotIn(i,(self.root/'review-status.json').read_text())
    def test_freshness_and_pause(self):
        self.init()
        set_paused(self.root,True,confirmed=True)
        self.assertTrue(write_status(self.root,self.now)['external_actions_paused'])
        self.assertEqual(read_status(self.root,self.now)['freshness'],'recent')
        self.assertEqual(read_status(self.root,self.now+timedelta(minutes=91))['freshness'],'stale')
        self.assertEqual(read_status(self.root,self.now-timedelta(hours=1))['freshness'],'invalid')
    def test_failure_replaces_old_success(self):
        self.init();write_status(self.root,self.now)
        (self.root/'delivery.db').write_bytes(b'invalid database')
        r=write_status(self.root,self.now+timedelta(minutes=1))
        self.assertEqual(r['status'],'unavailable')
        self.assertIsNone(r['total'])
        self.assertEqual(read_status(self.root,self.now+timedelta(minutes=1))['status'],'unavailable')
    def test_status_validation_and_field_whitelist(self):
        self.init();r=write_status(self.root,self.now)
        path=self.root/'review-status.json'
        r['arbitrary']='private text'
        path.write_text(json.dumps(r))
        self.assertNotIn('private text',str(read_status(self.root,self.now)))
        r['manual_due']=-1
        path.write_text(json.dumps(r))
        self.assertEqual(read_status(self.root,self.now)['freshness'],'invalid')
        path.write_bytes(b'x'*8193)
        self.assertEqual(read_status(self.root,self.now)['freshness'],'invalid')
