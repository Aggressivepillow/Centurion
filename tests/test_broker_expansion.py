import tempfile
import unittest
from pathlib import Path
from datetime import date,datetime,timezone
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.registry import Broker
from privacy_guardian.operations import PROCEDURES
from privacy_guardian.planning import plan
from privacy_guardian.browser_assist import reviewed_url

ROUTES={
 'acxiom.com':'acxiom-us-privacy',
 'liveramp.com':'liveramp-us-optout',
 'atdata.com':'atdata-optout',
 'transunion.com':'transunion-privacy',
}
class BrokerExpansionTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.attrs={'legal_name':'Synthetic Person','emails':'synthetic@example.invalid','phones':'5555550100'}
        self.profile=self.v.put(self.attrs,'self')
        self.today=date(2026,12,13)
    def test_reviewed_routes(self):
        for n,(domain,pid) in enumerate(ROUTES.items()):
            b=Broker('test-broker-'+str(n),'Synthetic Broker',domain,'marketing')
            self.c.registry.save(b)
            i=self.c.add_listing(self.v,self.profile,b.id,'https://'+domain+'/fictional',self.attrs,confirmed=True)
            detail=self.c.inspect_plan_item(self.v,i,today=self.today)
            self.assertEqual(detail['procedure_id'],pid)
            self.assertEqual(detail['recommended_action'],'review_official_form')
            seen=[]
            self.assertTrue(self.c.open_plan_form(self.v,i,confirmed=True,today=self.today,opener=lambda url:seen.append(url) or True))
            self.assertEqual(seen,[PROCEDURES[pid]['form']])
        self.assertEqual(self.c.operations.status()['cases'],[])
    def test_expired_procedures(self):
        for pid in ROUTES.values():
            with self.assertRaises(ValueError):reviewed_url(pid,date(2027,4,1))
    def test_scope_distinctions(self):
        self.assertEqual(PROCEDURES['liveramp-us-optout']['scope'],'sale_sharing_opt_out')
        self.assertIn('not a credit report deletion',PROCEDURES['transunion-privacy']['note'])
        self.assertIn('not proof of backend deletion',PROCEDURES['liveramp-us-optout']['note'])
    def test_unverified_leads_stay_unavailable(self):
        for pid in ('spokeo-public-listing','rocketreach-remove-profile'):
            with self.assertRaises(ValueError):reviewed_url(pid,self.today)
