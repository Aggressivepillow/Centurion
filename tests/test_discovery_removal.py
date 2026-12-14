import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta,date
from privacy_guardian.discovery import Listing,Match,match,FixtureScanner
from privacy_guardian.registry import Broker
from privacy_guardian.removal import CaseStore,draft_request
from privacy_guardian.vault import generate_key
from cryptography.exceptions import InvalidTag

class DiscoveryRemovalTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.path=Path(t.name)/'cases.db'
        self.key=generate_key()
        self.store=CaseStore(self.path,self.key)
        self.b=Broker('demo','Demo','demo.invalid','demo')
        self.p={'authorization':'self','attributes':{'legal_name':'Synthetic Example','emails':['test@example.invalid'],'phones':['(555) 555-0100'],'addresses':['1 Fictional Lane']}}
        self.now=datetime(2026,1,1,tzinfo=timezone.utc)
    def listing(self,attrs=None,url='https://demo.invalid/private-synthetic-record'):
        return Listing('demo','record-1',url,attrs if attrs is not None else {'legal_name':' SYNTHETIC  EXAMPLE ','emails':['test@example.invalid'],'phones':['+1 555 555 0100']})
    def create(self):
        return self.store.discover('profile-1',self.p,self.b,self.listing(),self.now)
    def test_matching(self):
        self.assertEqual(match(self.p,self.listing()),Match.HIGH)
        self.assertEqual(match(self.p,self.listing({'legal_name':'Other Person'})),Match.NONE)
        self.assertEqual(match(self.p,self.listing({'legal_name':'Synthetic Example'})),Match.REVIEW)
        self.assertEqual(match(self.p,self.listing({'legal_name':'Synthetic Example','emails':['different@example.invalid'],'phones':['5555550100']})),Match.REVIEW)
    def test_fixture_dedup_and_offdomain(self):
        scan=FixtureScanner([self.listing(),self.listing()])
        self.assertEqual(len(scan.scan(self.b,self.p)),1)
        with self.assertRaises(ValueError): self.listing(url='https://demo.invalid.evil.invalid/x').validate(self.b)
        with self.assertRaises(ValueError): scan.scan(Broker('demo','Real','example.com','demo'),self.p)
    def test_discover_dedup_and_encryption(self):
        i=self.create()
        self.assertEqual(i,self.create())
        self.assertEqual(self.store.get(i)['state'],'ready')
        raw=self.path.read_bytes()
        self.assertNotIn(b'private-synthetic-record',raw)
        self.assertNotIn(b'test@example.invalid',raw)
        with self.assertRaises(InvalidTag): CaseStore(self.path,generate_key())
    def test_requires_review_and_authorization(self):
        i=self.create()
        with self.assertRaises(ValueError): self.store.transition(i,'simulate_submit',self.now)
        with self.assertRaises(ValueError): self.store.transition(i,'approve',self.now,subject_authorized=True)
        self.store.transition(i,'approve',self.now,subject_authorized=True,reviewed=True)
        with self.assertRaises(ValueError): self.store.transition(i,'simulate_submit',self.now)
    def test_lifecycle(self):
        i=self.create()
        self.store.transition(i,'approve',self.now,subject_authorized=True,reviewed=True)
        self.store.transition(i,'simulate_submit',self.now,subject_authorized=True)
        with self.assertRaises(ValueError): self.store.transition(i,'simulate_submit',self.now,subject_authorized=True)
        self.assertEqual(self.store.due(self.now),[])
        self.assertEqual(self.store.due(self.now+timedelta(days=7)),[i])
        self.store.transition(i,'confirm',self.now)
        self.assertEqual(self.store.get(i)['state'],'confirmed')
        self.store.transition(i,'absent',self.now)
        self.assertEqual(self.store.get(i)['state'],'verified_absent')
        self.store.transition(i,'present',self.now+timedelta(days=30))
        self.assertEqual(self.store.get(i)['state'],'recurrence')
        self.assertEqual(len(self.store.history(i)),6)
    def test_inaccessible_is_not_absence(self):
        i=self.create()
        self.store.transition(i,'approve',self.now,subject_authorized=True,reviewed=True)
        self.store.transition(i,'simulate_submit',self.now,subject_authorized=True)
        self.store.transition(i,'inaccessible',self.now)
        self.assertEqual(self.store.get(i)['state'],'manual_required')
    def test_no_match_or_unauthorized(self):
        self.assertIsNone(self.store.discover('profile-1',self.p,self.b,self.listing({'legal_name':'Other'}),self.now))
        with self.assertRaises(ValueError): self.store.discover('profile-1',{'attributes':self.p['attributes']},self.b,self.listing(),self.now)
    def test_preview_minimum_fields(self):
        with self.assertRaises(ValueError): draft_request(self.b,self.p)
        b=Broker('demo','Demo','demo.invalid','demo',method='web_form',opt_out_url='https://demo.invalid/optout',source_url='https://demo.invalid/privacy',verified_on=date.today().isoformat(),allowed_fields=('legal_name',))
        preview=draft_request(b,self.p)
        self.assertEqual(preview['mode'],'preview_only')
        self.assertEqual(preview['approved_field_preview'],{'legal_name':'Synthetic Example'})
    def test_attempt_budget(self):
        i=self.create()
        for _ in range(3):
            self.store.transition(i,'approve',self.now,subject_authorized=True,reviewed=True)
            self.store.transition(i,'simulate_submit',self.now,subject_authorized=True)
            self.store.transition(i,'absent',self.now)
            self.store.transition(i,'present',self.now)
        self.store.transition(i,'approve',self.now,subject_authorized=True,reviewed=True)
        with self.assertRaises(ValueError): self.store.transition(i,'simulate_submit',self.now,subject_authorized=True)
