import tempfile
import unittest
from datetime import date,timedelta
from pathlib import Path
from privacy_guardian.registry import Registry,Broker
from privacy_guardian.procedure_research import Research
from privacy_guardian.procedure_queue import catalog

class ProcedureQueueTests(unittest.TestCase):
    def test_inventory_priorities_and_revalidation(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);reg=Registry(root/'registry.db');reg.seed()
            reg.save(Broker('research-spokeo-alias','Alias','spokeo.com','people_search'))
            today=date(2026,12,14)
            def read(day=today):return catalog(root,reg,today=day)
            def row(result,domain):return next(x for x in result['rows'] if x['domain']==domain)
            before=read()
            self.assertEqual(before['counts']['directory_entries'],before['counts']['unique_domains']+1)
            self.assertEqual(row(before,'spokeo.com')['broker_id'],'spokeo')
            self.assertEqual(row(before,'spokeo.com')['action'],'research_candidate')
            self.assertTrue(row(before,'spokeo.com')['current_curated_lead'])
            self.assertEqual(row(before,'apollo.io')['mapped_status'],'mapped_current')
            self.assertFalse((root/'procedure-research.db').exists())
            r=Research(root,reg)
            r.record('spokeo',policy='https://spokeo.com/privacy',form='https://spokeo.com/optout',scope='listing_suppression',outcome='policy_and_form_observed',attested=True,today=today)
            r.record('nuwber',outcome='blocked',attested=True,today=today)
            result=read()
            self.assertEqual(result['counts']['operator_reviewed_domains'],2)
            self.assertEqual(row(result,'spokeo.com')['action'],'review_for_possible_integration')
            self.assertEqual(row(result,'spokeo.com')['mapped_status'],'unmapped')
            self.assertEqual(row(result,'nuwber.com')['action'],'await_local_retry')
            self.assertEqual(row(read(today+timedelta(days=7)),'nuwber.com')['research_status'],'retry_due')
            self.assertEqual(row(read(today+timedelta(days=91)),'spokeo.com')['research_status'],'observation_revalidation_due')
            self.assertEqual(row(read(today+timedelta(days=91)),'apollo.io')['action'],'revalidate_mapped_procedure')
            self.assertEqual(row(read(today-timedelta(days=1)),'spokeo.com')['research_status'],'review_date_invalid')
            self.assertFalse(result['automatic_promotion'])
            self.assertEqual(result['external_actions'],0)
            self.assertNotIn('policy',row(result,'spokeo.com'))
            self.assertFalse((root/'identity.vault').exists())
