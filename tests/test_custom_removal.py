import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import datetime,timezone
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.custom_removal import intake,snapshot,canonical
from privacy_guardian.service_cases import ServiceCases

class CustomRemovalTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.core=DesktopCore(self.root)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic Owner'},'self')
        self.j=self.v.put({'legal_name':'Synthetic Other'},'self')
        self.now=datetime(2026,12,14,tzinfo=timezone.utc)
    def add(self,url,**kwargs):
        return intake(self.root,self.v,self.core.registry,self.i,url,now=self.now,**kwargs)
    def view(self,i):
        return snapshot(self.root,self.v,self.core.registry,i,now=self.now)
    def test_planned_intake_duplicate_scope_and_pause(self):
        self.core.set_paused(True,confirmed=True)
        url='https://example.invalid/private-listing-123'
        with self.assertRaises(ValueError):self.add(url)
        a=self.add(url,confirmed=True)
        self.assertEqual(a['status'],'planned_case')
        self.assertEqual(a['route'],'unknown_site_manual_research')
        self.assertEqual(self.add(url,confirmed=True)['id'],a['id'])
        rows=self.view(self.i)
        self.assertEqual(len(rows['rows']),1)
        self.assertEqual(rows['rows'][0]['state'],'planned')
        self.assertNotIn('/private-listing-123',str(rows))
        self.assertEqual(rows['external_actions'],0)
        self.assertEqual(self.view(self.j)['rows'],[])
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):self.view(self.i)
    def test_existing_exposure_and_overlap(self):
        url='https://apollo.io/person/synthetic'
        i=self.core.exposure_ledger(self.v).add(self.v,self.i,self.core.broker('apollo'),url,{'legal_name':'Synthetic Owner'},attested=True,now=self.now)
        r=self.add(url,confirmed=True)
        self.assertEqual((r['status'],r['kind'],r['id']),('existing','exposure',i))
        self.assertEqual(r['route'],'documented_route_review_required')
        ServiceCases(self.root,self.v).add(self.i,'broker-form',url,confirmed=True,now=self.now)
        self.assertEqual(self.add(url,confirmed=True)['status'],'overlap_review_required')
        self.assertTrue(all(r['overlap'] for r in self.view(self.i)['rows']))
    def test_reject_nonpage_and_sensitive_url_syntax(self):
        for url in ('http://example.invalid/a','https://example.invalid/','https://example.invalid/a?x=1','https://example.invalid/a#x','https://u@example.invalid/a','https://127.0.0.1/a','https://foo.local/a','https://example.invalid:8443/a'):
            with self.subTest(url=url),self.assertRaises(ValueError):canonical(url)
