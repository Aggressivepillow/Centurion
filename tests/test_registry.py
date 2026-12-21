import tempfile
import unittest
from pathlib import Path
from datetime import date,timedelta
from privacy_guardian.registry import Broker,Registry

class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.r=Registry(Path(self.tmp.name)/'registry.db')
    def test_index_lookup(self):
        self.r.seed()
        self.assertEqual(self.r.find('apollo').domain,'apollo.io')
        self.assertIsNone(self.r.find('absent'))
        self.r._execute("UPDATE broker_registry SET id='changed' WHERE id='apollo'")
        with self.assertRaises(ValueError):self.r.find('changed')

    def test_seed_idempotent(self):
        self.r.seed()
        self.r.seed()
        self.assertEqual(self.r.coverage(),{'known':30,'documented':0,'live_integrations':0,'unverified':30})
    def test_unverified_import_no_privilege(self):
        row={'id':'test','name':'Test','domain':'example.invalid','category':'demo','adapter':'evil','verified_on':date.today().isoformat()}
        self.assertEqual(self.r.import_candidates([row]),1)
        self.assertEqual(self.r.import_candidates([row]),0)
        b=self.r.list()[0]
        self.assertEqual(b.readiness(),'unverified')
        self.assertEqual(b.adapter,'')
    def test_bad_url(self):
        for url in ('http://example.invalid/a','https://example.invalid.evil.invalid','https://example.invalid@evil.invalid','https://example.invalid:444/a'):
            with self.assertRaises(ValueError): Broker('test','Test','example.invalid','demo',opt_out_url=url).validate()
    def test_verified_requires_provenance(self):
        with self.assertRaises(ValueError): Broker('test','Test','example.invalid','demo',verified_on=date.today().isoformat()).validate()
    def test_expiry_and_coverage(self):
        b=Broker('test','Test','example.invalid','demo',method='web_form',opt_out_url='https://example.invalid/optout',source_url='https://example.invalid/privacy',verified_on=date.today().isoformat(),adapter='future')
        self.r.save(b)
        self.assertEqual(b.readiness(),'adapter_review_required')
        self.assertEqual(b.readiness(date.today()+timedelta(days=91)),'revalidation_required')
        self.assertEqual(self.r.coverage()['live_integrations'],0)
    def test_import_atomic_validation(self):
        good={'id':'test','name':'Test','domain':'example.invalid','category':'demo'}
        with self.assertRaises(ValueError): self.r.import_candidates([good,dict(good,id='../bad')])
        self.assertEqual(self.r.list(),[])
