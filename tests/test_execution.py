import tempfile
import unittest
from pathlib import Path
from datetime import date
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key

class ExecutionTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.attrs={'legal_name':'Synthetic Person','emails':'test@example.invalid','phones':'5555550100'}
        self.i=self.v.put(self.attrs,'self')
        self.today=date(2026,12,13)
    def add(self,broker='apollo',attrs=None):
        b=self.c.broker(broker)
        return self.c.add_listing(self.v,self.i,b.id,'https://'+b.domain+'/fictional',attrs or self.attrs,confirmed=True)
    def send(self,i,approve=lambda _:True,transport=lambda *a:None):
        return self.c.send_plan_item(self.v,i,'gmail','sender@example.invalid','token',approve=approve,dedicated_confirmed=True,transport=transport,today=self.today)
    def test_linked_email(self):
        i=self.add();sent=[]
        r=self.send(i,transport=lambda *a:sent.append(a))
        self.assertEqual(r['state'],'smtp_accepted')
        self.assertEqual(self.c.delivery.list()[0]['exposure_id'],i)
        self.assertEqual(str(sent[0][3]['To']),'privacy@apollo.io')
        detail=self.c.inspect_plan_item(self.v,i,today=self.today)
        self.assertTrue(detail['requests'][0]['directly_linked'])
        self.assertFalse(detail['removal_verified'])
        self.assertEqual(detail['recommended_action'],'review_existing_email')
        with self.assertRaises(ValueError):self.send(i,transport=lambda *a:self.fail())
    def test_cancel_and_uncertainty(self):
        i=self.add()
        self.assertEqual(self.send(i,approve=lambda _:False)['state'],'cancelled')
        self.assertEqual(self.c.delivery.list(),[])
        def fail(*a):raise OSError('synthetic network failure')
        self.assertEqual(self.send(i,transport=fail)['state'],'delivery_uncertain')
        with self.assertRaises(ValueError):self.send(i)
    def test_observation_change_during_approval(self):
        i=self.add()
        def approve(_):
            self.c.exposure_ledger(self.v).record(self.v,i,'explicit_absence',attested=True)
            return True
        with self.assertRaises(ValueError):self.send(i,approve=approve,transport=lambda *a:self.fail())
        self.assertEqual(self.c.delivery.list(),[])
    def test_form_handoff(self):
        i=self.add('intelius');seen=[]
        self.assertTrue(self.c.open_plan_form(self.v,i,confirmed=True,today=self.today,opener=lambda u:seen.append(u) or True))
        self.assertEqual(seen,['https://suppression.peopleconnect.us/login'])
        self.assertEqual(self.c.operations.status()['cases'],[])
        self.c.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):self.c.open_plan_form(self.v,i,confirmed=True,today=self.today,opener=lambda _:self.fail())
    def test_ambiguous_and_unknown(self):
        for i in (self.add('apollo',{'legal_name':'Synthetic Person'}),self.add('spokeo')):
            with self.assertRaises(ValueError):self.send(i,transport=lambda *a:self.fail())
    def test_legacy_request_association(self):
        i=self.add()
        self.c.delivery.reserve(self.i,'apollo-privacy')
        detail=self.c.inspect_plan_item(self.v,i,today=self.today)
        self.assertFalse(detail['requests'][0]['directly_linked'])
        self.assertEqual(detail['recommended_action'],'review_existing_email')
