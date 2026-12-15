import tempfile
import unittest
from pathlib import Path
from datetime import date,datetime,timezone,timedelta
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.service_cases import ServiceCases
from privacy_guardian.listing_requests import start
from privacy_guardian.research_handoff import selected,open_lead
from privacy_guardian.review_queue import queue

class ListingRequestTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root);self.v=Vault(self.root/'identity.vault',generate_key())
        self.attrs={'legal_name':'Synthetic Person','emails':'test@example.invalid','phones':'5555550100'}
        self.i=self.v.put(self.attrs,'self')
        self.now=datetime(2026,12,13,tzinfo=timezone.utc);self.today=self.now.date()
        self.args=(self.root,self.v,self.c.registry)
    def exposure(self,path,broker='spokeo',attrs=None):
        b=self.c.broker(broker)
        return self.c.exposure_ledger(self.v).add(self.v,self.i,b,'https://'+b.domain+'/'+path,attrs or self.attrs,attested=True,now=self.now)
    def test_separate_encrypted_listing_cases(self):
        a=self.exposure('fictional-a');b=self.exposure('fictional-b')
        first=start(*self.args,a,confirmed=True,now=self.now)
        second=start(*self.args,b,confirmed=True,now=self.now)
        self.assertNotEqual(first,second)
        self.assertEqual(first,start(*self.args,a,confirmed=True,now=self.now))
        s=ServiceCases(self.root,self.v)
        s.record(first,'submitted',attested=True,now=self.now)
        s.record(first,'provider_claimed',attested=True,now=self.now)
        with self.assertRaises(ValueError):s.record(first,'observed_listing_absent',attested=True,now=self.now)
        self.assertEqual(s.get(second)['state'],'planned')
        self.assertEqual(self.c.operations.status()['cases'],[])
        self.assertEqual(self.c.delivery.list(),[])
        self.assertNotIn(b'fictional-a',(self.root/'exposures.vault').read_bytes())
        self.assertTrue(any(r['kind']=='privacy_service_review' and r['id']==second for r in queue(self.root,self.v,self.now)))
    def test_lead_handoff_no_disclosure(self):
        i=self.exposure('fictional')
        from privacy_guardian.research_handoff import lead
        reviewed=date.fromisoformat(lead('spokeo.com')['research_date'])
        with self.assertRaises(ValueError):selected(*self.args,i,today=reviewed-timedelta(days=1))
        r=selected(*self.args,i,today=reviewed)
        self.assertFalse(r['submission_enabled'])
        self.assertEqual(r['classification'],'unverified_research_lead')
        urls=[]
        self.assertTrue(open_lead(*self.args,i,'form',confirmed=True,today=reviewed,opener=lambda u:urls.append(u) or True))
        self.assertEqual(urls,['https://www.spokeo.com/optout'])
        self.assertNotIn('spokeo.com',str(self.c.delivery.list()))
        with self.assertRaises(ValueError):open_lead(*self.args,i,'form',confirmed=True,today=reviewed+timedelta(days=91),opener=lambda u:self.fail())
    def test_refusal(self):
        i=self.exposure('fictional',attrs={'legal_name':'Synthetic Person'})
        with self.assertRaises(ValueError):start(*self.args,i,confirmed=True,now=self.now)
        j=self.exposure('second')
        with self.assertRaises(ValueError):start(*self.args,j)
        self.c.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):open_lead(*self.args,j,'source',confirmed=True,today=self.today,opener=lambda u:self.fail())
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):start(*self.args,j,confirmed=True,now=self.now)
