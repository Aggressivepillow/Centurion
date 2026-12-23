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

    def test_new_research_leads_remain_nonexecuting(self):
        from privacy_guardian.research_handoff import selected,open_lead
        from privacy_guardian.planning import ROUTES as mapped
        from privacy_guardian.discovery_workbench import routes
        today=date(2026,12,14)
        domains={'whitepages.com','peoplefinders.com','familytreenow.com','fastpeoplesearch.com','rocketreach.co'}
        allowed={b.domain:b for b in routes(self.c.registry,today=today,include_research=True)}
        self.assertTrue(domains<=set(allowed))
        self.assertTrue(domains.isdisjoint(mapped))
        self.assertNotIn('rocketreach.co',{b.domain for b in routes(self.c.registry,today=self.today,include_research=True)})
        for domain in sorted(domains):
            b=allowed[domain]
            i=self.c.add_listing(self.v,self.profile,b.id,'https://'+domain+'/fictional',self.attrs,confirmed=True)
            args=(self.root,self.v,self.c.registry,i)
            info=selected(*args,today=today)
            self.assertEqual(info['classification'],'unverified_research_lead')
            self.assertEqual(info['research_date'],'2026-12-14')
            self.assertFalse(info['submission_enabled'])
            with self.assertRaises(ValueError):selected(*args,today=self.today)
            with self.assertRaises(ValueError):selected(*args,today=date(2027,4,1))
            with self.assertRaises(ValueError):open_lead(*args,'form',today=today,opener=lambda u:self.fail())
            seen=[]
            self.assertTrue(open_lead(*args,'form',confirmed=True,today=today,opener=lambda u:seen.append(u) or True))
            self.assertEqual(seen,[info['form']])
            self.assertNotIn('fictional',seen[0])
            # RocketReach, Whitepages and FastPeopleSearch gained manual routes reviewed Dec 21, which are not yet current on this date.
            expected='revalidate_procedure' if domain in ('rocketreach.co','whitepages.com','fastpeoplesearch.com') else 'research_procedure'
            self.assertEqual(self.c.inspect_plan_item(self.v,i,today=today)['recommended_action'],expected)
        self.assertEqual(self.c.delivery.list(),[])

    def test_provider_documented_new_routes(self):
        from privacy_guardian.playwright_assist import SUPPORTED
        from privacy_guardian.discovery_workbench import routes
        today=date(2026,12,14)
        pairs=[["experian","experian.com","experian-consumer-privacy","https://consumerprivacy.experian.com/"],["lusha","lusha.com","lusha-contact-optout","https://www.lusha.com/privacy-center/request-removal/"],["seamless-ai","seamless.ai","seamless-privacy","https://preferences.seamless.ai/"]]
        for bid,domain,pid,url in pairs:
            b=self.c.broker(bid)
            self.assertEqual(b.domain,domain)
            today=date.fromisoformat(PROCEDURES[pid]['reviewed'])
            self.assertEqual(reviewed_url(pid,today),url)
            i=self.c.add_listing(self.v,self.profile,bid,'https://'+domain+'/fictional',self.attrs,confirmed=True)
            self.assertEqual(self.c.inspect_plan_item(self.v,i,today=today)['recommended_action'],'review_official_form')
            self.assertEqual(self.c.inspect_plan_item(self.v,i,today=self.today)['recommended_action'],'revalidate_procedure')
            self.assertNotIn(pid,SUPPORTED)
            seen=[]
            self.assertTrue(self.c.open_plan_form(self.v,i,confirmed=True,today=today,opener=lambda u:seen.append(u) or True))
            self.assertEqual(seen,[url])
            with self.assertRaises(ValueError):self.c.open_plan_form(self.v,i,today=today,opener=lambda u:self.fail())
            with self.assertRaises(ValueError):reviewed_url(pid,date(2027,4,1))
        self.assertTrue({domain for _,domain,_,_ in pairs}<={b.domain for b in routes(self.c.registry,today=date(2026,12,22))})
        self.assertEqual(self.c.delivery.list(),[])
        self.assertEqual(self.c.operations.status()['cases'],[])

    def test_equifax_and_comscore_official_centers(self):
        from privacy_guardian.playwright_assist import SUPPORTED
        from privacy_guardian.discovery_workbench import routes
        today=date(2026,12,14)
        pairs=[
            ('equifax','equifax.com','equifax-consumer-privacy','https://www.equifax.com/personal/my-privacy/'),
            ('comscore','comscore.com','comscore-data-rights','https://www.comscore.com/data-subject-rights'),
        ]
        for bid,domain,pid,url in pairs:
            self.assertEqual(self.c.broker(bid).domain,domain)
            i=self.c.add_listing(self.v,self.profile,bid,'https://'+domain+'/fictional',self.attrs,confirmed=True)
            self.assertEqual(self.c.inspect_plan_item(self.v,i,today=today)['recommended_action'],'review_official_form')
            self.assertEqual(self.c.inspect_plan_item(self.v,i,today=self.today)['recommended_action'],'revalidate_procedure')
            self.assertNotIn(pid,SUPPORTED)
            seen=[]
            self.assertTrue(self.c.open_plan_form(self.v,i,confirmed=True,today=today,opener=lambda u:seen.append(u) or True))
            self.assertEqual(seen,[url])
            with self.assertRaises(ValueError):self.c.open_plan_form(self.v,i,today=today,opener=lambda u:self.fail())
            with self.assertRaises(ValueError):reviewed_url(pid,date(2027,4,1))
        self.assertTrue({domain for _,domain,_,_ in pairs}<={b.domain for b in routes(self.c.registry,today=today)})
        self.assertIn('not a credit report deletion',PROCEDURES['equifax-consumer-privacy']['note'])
        self.assertIn('web tagging or panel',PROCEDURES['comscore-data-rights']['note'])
        self.assertEqual(self.c.delivery.list(),[])
        self.assertEqual(self.c.operations.status()['cases'],[])

    def test_inmar_documented_external_portal(self):
        from privacy_guardian.discovery_workbench import routes
        today=date(2026,12,22)
        i=self.c.add_listing(self.v,self.profile,'inmar','https://inmar.com/fictional',self.attrs,confirmed=True)
        self.assertEqual(self.c.inspect_plan_item(self.v,i,today=today)['recommended_action'],'review_official_form')
        self.assertEqual(self.c.inspect_plan_item(self.v,i,today=self.today)['recommended_action'],'revalidate_procedure')
        seen=[]
        self.assertTrue(self.c.open_plan_form(self.v,i,confirmed=True,today=today,opener=lambda u:seen.append(u) or True))
        self.assertEqual(seen,['https://inmar.bigidprivacy.cloud/consumer/#/N13fbJBDTu/1'])
        self.assertIn('inmar.com',{b.domain for b in routes(self.c.registry,today=today)})
        self.assertEqual(self.c.operations.status()['cases'],[])
        self.assertEqual(self.c.delivery.list(),[])
