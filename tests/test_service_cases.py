import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.service_cases import ServiceCases
from privacy_guardian.review_queue import queue
from privacy_guardian.rotation import stage
from privacy_guardian.local_keys import unlock
from privacy_guardian.vault import Vault
from privacy_guardian.service_review import review

class ServiceCaseTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name)/'active';self.c=DesktopCore(self.root)
        self.secret='synthetic-passphrase-only';self.v=self.c.initialize_vault(self.secret)
        self.i=self.v.put({'legal_name':'Synthetic Person'},'self')
        self.now=datetime(2026,12,13,tzinfo=timezone.utc)
        self.s=ServiceCases(self.root,self.v)
    def add(self,kind='google',**kwargs):
        return self.s.add(self.i,kind,'https://example.invalid/fictional',**({'confirmed':True,'now':self.now}|kwargs))
    def test_distinct_outcomes(self):
        i=self.add()
        self.assertEqual(i,self.add())
        self.s.record(i,'submitted',attested=True,now=self.now)
        with self.assertRaises(ValueError):self.s.record(i,'observed_listing_absent',attested=True,now=self.now)
        self.s.record(i,'observed_search_absent',attested=True,now=self.now)
        r=self.c.operational_report(self.v,now=self.now)
        self.assertEqual(r['privacy_services']['states']['observed_search_absent'],1)
        self.assertEqual(r['independently_verified_backend_deletions'],0)
    def test_consent_and_target(self):
        with self.assertRaises(ValueError):self.add('account')
        i=self.add('account',consequences_reviewed=True)
        with self.assertRaises(ValueError):self.s.record(i,'account_closure_claimed',now=self.now)
        with self.assertRaises(ValueError):self.s.add(self.i,'google','https://example.invalid/?secret=x',confirmed=True)
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):self.s.get(i)
        self.assertFalse(self.s.list(self.now)[0]['due'])
    def test_due_and_guide(self):
        i=self.add()
        self.assertEqual([r['kind'] for r in queue(self.root,self.v,self.now)],['privacy_service_review'])
        self.assertEqual(review(self.root,self.v.key,self.now)['privacy_service_review'],1)
        urls=[]
        self.s.guide(i,confirmed=True,opener=lambda u:urls.append(u) or True)
        self.assertTrue(urls[0].startswith('https://support.google.com/'))
        self.assertNotIn('example.invalid',urls[0])
        self.c.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):self.s.guide(i,confirmed=True,opener=lambda u:self.fail())
    def test_rotation_preserves_encrypted_case_and_index(self):
        i=self.add()
        self.assertNotIn(b'example.invalid',(self.root/'exposures.vault').read_bytes())
        dest=self.root.parent/'rotated';new='new-synthetic-passphrase'
        stage(self.root,dest,self.secret,new,confirmed=True)
        v=Vault(dest/'identity.vault',unlock(dest/'identity.key',new));s=ServiceCases(dest,v)
        self.assertEqual(s.get(i),self.s.get(i))
        self.assertEqual(s.add(self.i,'google','https://example.invalid/fictional',confirmed=True,now=self.now),i)
