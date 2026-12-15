import tempfile
import unittest
from datetime import datetime,timedelta,timezone
from privacy_guardian.verification_attempts import Attempts

class AttemptTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=t.name;self.a=Attempts(self.root)
        self.now=datetime(2026,12,14,tzinfo=timezone.utc)
        self.listing='a'*64;self.broker='b'*64
    def reserve(self,days=0,**kw):
        return self.a.reserve(**({'listing_key':self.listing,'broker_key':self.broker,
                                  'now':self.now+timedelta(days=days),'interval_days':7}|kw))
    def test_persistence_and_throttle(self):
        i=self.reserve();self.assertIsNotNone(i)
        self.a=Attempts(self.root)
        self.assertIsNone(self.reserve())
        self.assertIsNone(self.reserve(listing_key='c'*64))
        self.assertEqual(self.a.finish(i,'not_found_status_hint',now=self.now),'not_found_status_hint')
        self.assertIsNone(self.reserve(listing_key='c'*64))
        self.assertIsNotNone(self.reserve(listing_key='c'*64,now=self.now+timedelta(hours=1)))
        self.assertIsNone(self.reserve(6))
        self.assertEqual(self.a.last_attempt(self.listing),self.now)
        self.assertIsNotNone(self.reserve(7))
    def test_crash_consumes_interval(self):
        i=self.reserve()
        at=self.now+timedelta(minutes=2)
        self.a=Attempts(self.root)
        with self.assertRaises(ValueError):self.a.finish(i,'reachable_status_only',now=at)
        self.assertEqual(self.a.summary(),{'interrupted':1})
        self.assertIsNone(self.reserve(now=at))
        self.assertIsNotNone(self.reserve(7))
    def test_validation_and_clock_rollback(self):
        with self.assertRaises(ValueError):self.reserve(listing_key='https://example.invalid/listing')
        with self.assertRaises(ValueError):self.reserve(interval_days=1)
        i=self.reserve()
        with self.assertRaises(ValueError):self.a.finish(i,'verified_deleted',now=self.now)
        with self.assertRaises(ValueError):self.reserve(now=self.now-timedelta(seconds=1))
        self.a.finish(i,'cancelled',now=self.now)
        with self.assertRaises(ValueError):self.a.finish(i,'cancelled',now=self.now)
        self.assertIsNone(self.reserve())
