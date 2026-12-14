import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.guided_review import Session

class GuidedTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.c=DesktopCore(self.root);self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic Person'},'self')
        self.now=datetime(2026,12,14,tzinfo=timezone.utc)
    def session(self):
        return Session(self.root,self.v,self.c.registry,self.i,confirmed=True,now=self.now)
    def test_due_first_and_no_implicit_enrollment(self):
        watch=self.c.discovery_watch(self.v)
        w=watch.add(self.i,self.c.broker('apollo'),confirmed=True,now=self.now-timedelta(days=1))
        s=self.session();self.assertEqual(s.items()[0]['id'],'apollo')
        self.assertLessEqual(len(s.items()),5)
        self.assertEqual(len(watch.list(self.now)),1)
        with self.assertRaises(ValueError):s.record('apollo','no_results',attested=True,now=self.now)
        seen=[]
        self.assertTrue(s.launch('apollo','google',confirmed=True,now=self.now,opener=lambda u:seen.append(u) or True))
        self.assertEqual(len(seen),1)
        result=s.record('apollo','no_results',attested=True,now=self.now)
        self.assertFalse(result['removal_verified']);self.assertFalse(result['exposure_verified'])
        self.assertEqual(watch.get(w)['last_outcome'],'no_results')
        self.assertEqual(self.c.exposure_ledger(self.v).list(self.v),[])
        with self.assertRaises(ValueError):s.record('apollo','deferred',attested=True,now=self.now)
    def test_defer_and_revocation(self):
        s=self.session();bid=s.items()[0]['id']
        with self.assertRaises(ValueError):s.record(bid,'deferred',now=self.now)
        s.record(bid,'deferred',attested=True,now=self.now)
        self.assertEqual(len(self.c.discovery_watch(self.v).list(self.now)),1)
        other=s.items()[1]['id'];self.v.revoke(self.i)
        with self.assertRaises(ValueError):s.launch(other,'google',confirmed=True,now=self.now,opener=lambda u:self.fail())
    def test_stale_watch(self):
        watch=self.c.discovery_watch(self.v)
        w=watch.add(self.i,self.c.broker('apollo'),confirmed=True,now=self.now-timedelta(days=1))
        s=self.session();watch.record(w,'deferred',attested=True,now=self.now)
        with self.assertRaises(ValueError):s.launch('apollo','google',confirmed=True,now=self.now,opener=lambda u:self.fail())
