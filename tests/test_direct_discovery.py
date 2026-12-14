import unittest
import tempfile
from datetime import date,datetime,timezone,timedelta
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian import direct_discovery as d

class DirectTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.c=DesktopCore(self.root);self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic Subject','emails':'test@example.invalid','phones':'202-555-0147','addresses':'123 Example St'},'self')
        self.args=(self.root,self.v,self.c.registry,self.i)
        self.today=date(2026,12,14);self.urls=[]
        self.open=lambda u:self.urls.append(u) or True
    def test_homepage_fixed_and_opt_in(self):
        with self.assertRaises(ValueError):d.open_home(*self.args,'whitepages',opener=self.open,today=self.today)
        self.assertTrue(d.open_home(*self.args,'whitepages',confirmed=True,opener=self.open,today=self.today))
        self.assertEqual(self.urls,[d.HOMES['whitepages.com']])
        self.c.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):d.open_home(*self.args,'whitepages',confirmed=True,opener=self.open,today=self.today)
    def test_contact_search_scope(self):
        args=(*self.args,['whitepages'],'phones','2025550147','google')
        with self.assertRaises(ValueError):d.contact_search(*args,confirmed=True,opener=self.open,today=self.today)
        d.contact_search(*args,confirmed=True,contact_confirmed=True,opener=self.open,today=self.today)
        q=parse_qs(urlsplit(self.urls[0]).query)['q'][0]
        self.assertIn('202-555-0147',q);self.assertIn('site:whitepages.com',q)
        for private in ('Synthetic','123 Example','test@example.invalid'):self.assertNotIn(private,q)
        with self.assertRaises(ValueError):d.contact_search(*self.args,['whitepages'],'emails','other@example.invalid','bing',confirmed=True,contact_confirmed=True,opener=self.open,today=self.today)
    def test_outcomes_do_not_verify_exposure(self):
        now=datetime(2026,12,14,tzinfo=timezone.utc)
        with self.assertRaises(ValueError):d.record_outcome(*self.args,'whitepages','no_results',today=self.today,now=now)
        r=d.record_outcome(*self.args,'whitepages','no_results',attested=True,today=self.today,now=now)
        self.assertFalse(r['exposure_verified']);self.assertFalse(r['removal_verified'])
        self.assertEqual(self.c.discovery_watch(self.v).get(r['watch_id'])['last_outcome'],'no_results')
        self.assertEqual(self.c.exposure_ledger(self.v).list(self.v),[])
        r2=d.record_outcome(*self.args,'whitepages','potential_match',attested=True,today=self.today,now=now+timedelta(seconds=1))
        self.assertEqual(r2['watch_id'],r['watch_id'])
        self.assertEqual(datetime.fromisoformat(r2['next_review']),now+timedelta(days=7,seconds=1))
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):d.record_outcome(*self.args,'whitepages','blocked',attested=True,today=self.today,now=now+timedelta(days=1))
