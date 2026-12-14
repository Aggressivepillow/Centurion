import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.review_queue import queue
from privacy_guardian.backup_set import check_db
from privacy_guardian.registry import Broker
from cryptography.exceptions import InvalidTag

class WatchTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic Person'},'self')
        self.w=self.c.discovery_watch(self.v);self.b=self.c.broker('apollo')
        self.now=datetime(2026,12,13,tzinfo=timezone.utc)
    def add(self):
        return self.w.add(self.i,self.b,confirmed=True,now=self.now)
    def test_enroll_and_schedule(self):
        i=self.add();self.assertEqual(i,self.add())
        self.assertTrue(self.w.list(self.now)[0]['due'])
        self.assertEqual(queue(self.root,self.v,self.now)[0]['kind'],'discovery_review')
        with self.assertRaises(ValueError):self.w.record(i,'reviewed',now=self.now)
        self.w.record(i,'reviewed',attested=True,now=self.now)
        self.assertFalse(self.w.list(self.now)[0]['due'])
        self.assertTrue(self.w.list(self.now+timedelta(days=30))[0]['due'])
        self.assertEqual(self.c.exposure_ledger(self.v).list(self.v),[])
    def test_launch_and_pause(self):
        i=self.add();urls=[]
        self.assertTrue(self.w.launch(i,self.c.registry,confirmed=True,opener=lambda u:urls.append(u) or True))
        self.assertIn('apollo.io',urls[0])
        self.assertTrue(self.w.list(self.now)[0]['due'])
        self.c.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):self.w.launch(i,self.c.registry,confirmed=True,opener=lambda _:self.fail())
    def test_revocation_and_removal(self):
        i=self.add();self.v.revoke(self.i)
        self.assertFalse(self.w.list(self.now)[0]['due'])
        self.assertEqual(queue(self.root,self.v,self.now),[])
        with self.assertRaises(ValueError):self.w.record(i,'reviewed',attested=True,now=self.now)
        self.assertTrue(self.w.remove(i,confirmed=True))
    def test_domain_change(self):
        i=self.add();self.c.registry.save(Broker('apollo','Synthetic changed','example.invalid','professional'))
        with self.assertRaises(ValueError):self.w.launch(i,self.c.registry,confirmed=True,opener=lambda _:self.fail())
    def test_encryption_and_backup_integrity(self):
        self.add();p=self.root/'exposures.vault'
        self.assertNotIn(b'apollo.io',p.read_bytes())
        check_db(p,self.v.key,True)
        with self.w.ledger.db() as db:db.execute("UPDATE discovery_watch SET payload=zeroblob(length(payload))")
        with self.assertRaises((ValueError,InvalidTag)):check_db(p,self.v.key,True)
