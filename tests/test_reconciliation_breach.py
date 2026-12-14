import tempfile
import unittest
from pathlib import Path
from datetime import date
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.listing_requests import start
from privacy_guardian.service_cases import ServiceCases
from privacy_guardian.breach_mail import classify

class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root);self.v=Vault(self.root/'identity.vault',generate_key())
        self.attrs={'legal_name':'Synthetic Person','emails':'test@example.invalid','phones':'5555550100'}
        self.i=self.v.put(self.attrs,'self');self.today=date(2026,12,13)
    def exposure(self,broker,path,profile=None):
        b=self.c.broker(broker)
        return self.c.add_listing(self.v,profile or self.i,b.id,'https://'+b.domain+'/'+path,self.attrs,confirmed=True)
    def detail(self,i):return self.c.inspect_plan_item(self.v,i,today=self.today)
    def track(self,i):
        return start(self.root,self.v,self.c.registry,i,confirmed=True)
    def test_planned_vs_submitted(self):
        i=self.exposure('apollo','fictional')
        case=self.track(i)
        self.assertEqual(self.detail(i)['recommended_action'],'review_email_request')
        ServiceCases(self.root,self.v).record(case,'submitted',attested=True)
        detail=self.detail(i)
        self.assertEqual(detail['recommended_action'],'reconcile_listing_requests')
        self.assertTrue(detail['listing_requests'][0]['directly_linked'])
        with self.assertRaises(ValueError):
            self.c.send_plan_item(self.v,i,'gmail','sender@example.invalid','token',approve=lambda _:True,dedicated_confirmed=True,today=self.today,transport=lambda *a:self.fail())
        self.assertEqual(self.c.delivery.list(),[])
    def test_related_brands_and_profile_isolation(self):
        a=self.exposure('intelius','a');b=self.exposure('truthfinder','b')
        other=self.v.put(self.attrs,'self');c=self.exposure('truthfinder','b',other)
        ServiceCases(self.root,self.v).record(self.track(a),'submitted',attested=True)
        self.assertEqual(self.detail(b)['recommended_action'],'reconcile_listing_requests')
        self.assertFalse(self.detail(b)['listing_requests'][0]['directly_linked'])
        self.assertEqual(self.detail(c)['recommended_action'],'review_official_form')
        self.assertEqual(self.detail(c)['listing_requests'],[])
    def test_legacy_unattributed(self):
        i=self.exposure('intelius','a')
        self.c.operations.start('peopleconnect-suppression')
        r=self.detail(i)
        self.assertEqual(r['recommended_action'],'review_existing_manual_tracker')
        self.assertFalse(r['legacy_manual_requests'][0]['subject_attributed'])

class BreachHeaderTests(unittest.TestCase):
    def test_possible_not_verified(self):
        r=classify(b'From: notices@haveibeenpwned.com\r\nSubject: Data breach notification\r\n\r\n')
        self.assertEqual(r['classification'],'possible_breach_notice')
        self.assertFalse(r['sender_authenticated']);self.assertFalse(r['breach_verified']);self.assertFalse(r['state_changed'])
    def test_reject_ambiguous_or_partial(self):
        for raw in (b'From: notices@haveibeenpwned.com.evil.invalid\r\nSubject: Breach\r\n\r\n',b'From: notices@haveibeenpwned.com\r\nFrom: other@example.invalid\r\nSubject: Breach\r\n\r\n',b'From: notices@haveibeenpwned.com\r\nSubject: Breach',b'From: notices@haveibeenpwned.com\r\nSubject: Hello\r\n\r\n'):
            self.assertEqual(classify(raw)['classification'],'unmatched')
