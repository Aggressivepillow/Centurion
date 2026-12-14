import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian import phone_privacy as p
from privacy_guardian.controls import set_paused

class PhonePrivacyTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic','phones':['202-555-0147','202-555-0148']},'self')
        self.j=self.v.put({'legal_name':'Synthetic Other','phones':'202-555-0147'},'explicit_subject_consent')
        self.now=datetime(2026,12,14,tzinfo=timezone.utc)
    def test_status_is_per_number_and_registry(self):
        args=(self.v,self.i,'2025550147','federal')
        with self.assertRaises(ValueError):p.record(*args,'registration_confirmed',now=self.now)
        first=p.record(*args,'pending_confirmation',attested=True,now=self.now)
        self.assertEqual(datetime.fromisoformat(first['next_check']),self.now+timedelta(days=1))
        r=p.record(*args,'registration_confirmed',attested=True,now=self.now+timedelta(days=1))
        self.assertEqual(datetime.fromisoformat(r['next_check']),self.now+timedelta(days=32))
        rows=p.rows(self.v,self.i,now=self.now+timedelta(days=32))
        self.assertEqual(len(rows),4)
        self.assertEqual(sum(x['due'] for x in rows),1)
        self.assertEqual(sum(x['state']=='not_reviewed' for x in rows),3)
        self.assertNotIn(b'2025550147',self.v.path.read_bytes())
        with self.assertRaises(ValueError):p.record(self.v,self.i,'2025550199','federal','registration_confirmed',attested=True)
        with self.assertRaises(ValueError):p.rows(self.v,self.j)
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):p.rows(self.v,self.i)
        p.clear(self.v,self.i,confirmed=True)
    def test_fixed_url_pause_and_consent(self):
        seen=[]
        with self.assertRaises(ValueError):p.open_guide(self.root,'federal',opener=seen.append)
        self.assertTrue(p.open_guide(self.root,'federal',confirmed=True,opener=lambda u:seen.append(u) or True))
        self.assertEqual(seen,['https://www.donotcall.gov/'])
        set_paused(self.root,True,confirmed=True)
        with self.assertRaises(ValueError):p.open_guide(self.root,'federal',confirmed=True,opener=seen.append)
