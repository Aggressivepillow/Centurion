import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.service_cases import ServiceCases
from privacy_guardian.removal_workbench import snapshot

class RemovalWorkbenchTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic Owner'},'self')
        self.j=self.v.put({'legal_name':'Synthetic Other'},'self')
        self.now=datetime(2026,12,14,tzinfo=timezone.utc)
    def read(self,now=None):
        return snapshot(self.root,self.v,self.c.registry,self.c.delivery,self.i,now=now or self.now)
    def test_due_and_scope(self):
        i=self.c.delivery.reserve(self.i,'apollo-privacy',now=self.now)
        j=self.c.delivery.reserve(self.j,'apollo-privacy',now=self.now)
        self.c.delivery.finish(i,'delivery_uncertain',now=self.now)
        cases=ServiceCases(self.root,self.v)
        k=cases.add(self.i,'broker-form','https://example.invalid/synthetic',confirmed=True,now=self.now)
        cases.add(self.j,'broker-form','https://other.invalid/synthetic',confirmed=True,now=self.now)
        cases.add(self.i,'website','https://unrelated.invalid/synthetic',confirmed=True,now=self.now)
        before=self.c.delivery.list()
        r=self.read()
        self.assertEqual([x['id'] for x in r['rows']],[i,k])
        self.assertEqual(r['due_rows'],2)
        self.assertNotIn(j,str(r))
        self.assertNotIn('/synthetic',str(r))
        self.assertEqual(r['external_requests'],0)
        self.assertFalse(r['backend_deletion_verified'])
        self.assertEqual(self.c.delivery.list(),before)
    def test_claim_and_exact_listing_followup(self):
        l=self.c.exposure_ledger(self.v)
        i=l.add(self.v,self.i,self.c.broker('apollo'),'https://apollo.io/synthetic',{'legal_name':'Synthetic Owner'},attested=True,now=self.now)
        cases=ServiceCases(self.root,self.v)
        k=cases.add(self.i,'broker-form','https://apollo.io/synthetic',confirmed=True,now=self.now)
        cases.record(k,'submitted',attested=True,now=self.now)
        cases.record(k,'provider_claimed',attested=True,now=self.now)
        r=self.read(self.now+timedelta(days=1))
        self.assertEqual([x['kind'] for x in r['rows']],['exact_listing','broker_form'])
        self.assertEqual(r['rows'][0]['id'],i)
        self.assertTrue(r['rows'][0]['due'])
        self.assertFalse(r['rows'][1]['due'])
    def test_revocation_and_empty(self):
        self.assertEqual(self.read()['rows'],[])
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):self.read()

    def test_changed_case_snapshot_fails_closed(self):
        from unittest.mock import patch
        cases=ServiceCases(self.root,self.v)
        k=cases.add(self.i,'broker-form','https://example.invalid/synthetic',confirmed=True,now=self.now)
        original=ServiceCases.get
        def changed(instance,case_id):
            row=original(instance,case_id)
            if case_id==k:return dict(row,state='submitted')
            return row
        with patch.object(ServiceCases,'get',changed):
            with self.assertRaisesRegex(ValueError,'Case changed'):
                self.read()
        self.assertEqual(self.read()['rows'][0]['state'],'planned')
