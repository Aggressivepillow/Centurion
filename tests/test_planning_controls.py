import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone,date
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.planning import plan
from privacy_guardian.outbound import build_request,send_approved
from privacy_guardian.oauth_store import OAuthStore

class PlanningTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.attrs={'legal_name':'Synthetic','emails':'test@example.invalid','phones':'5555550100'}
        self.i=self.v.put(self.attrs,'self')
        self.now=datetime(2026,12,13,tzinfo=timezone.utc)
    def add(self,broker='apollo',attrs=None):
        b=self.c.broker(broker)
        return self.c.exposure_ledger(self.v).add(self.v,self.i,b,'https://'+b.domain+'/fictional',attrs or self.attrs,attested=True,now=self.now)
    def plan(self):
        return plan(self.root,self.v,self.c.registry,self.c.delivery,self.c.operations,today=date(2026,12,13))
    def test_plan_and_existing_request(self):
        self.add()
        self.assertEqual(self.plan()[0]['recommended_action'],'review_email_request')
        self.c.delivery.reserve(self.i,'apollo-privacy',self.now)
        self.assertEqual(self.plan()[0]['recommended_action'],'review_existing_email')
        self.assertNotIn('profile_id',self.plan()[0])
    def test_unknown_and_ambiguous(self):
        self.add('nuwber')
        self.add('apollo',{'legal_name':'Synthetic'})
        self.assertEqual({x['recommended_action'] for x in self.plan()},{'research_procedure','identity_or_listing_review'})
    def test_persistent_pause(self):
        self.add()
        self.c.set_paused(True,confirmed=True)
        self.assertTrue(DesktopCore(self.root).is_paused())
        self.assertEqual(self.plan()[0]['recommended_action'],'external_actions_paused')
        with self.assertRaises(ValueError):build_request(self.v,self.i,'apollo-privacy','test@example.invalid',today=date(2026,12,13))
        with self.assertRaises(ValueError):self.c.search_listing(self.v,self.i,'apollo',confirmed=True,opener=lambda _:self.fail())
        with self.assertRaises(ValueError):OAuthStore(self.root,self.v)
        with self.assertRaises(ValueError):self.c.review_mail('gmail','test@example.invalid','token',confirmed=True,factory=lambda *a,**kw:self.fail())
        with self.assertRaises(ValueError):self.c.set_paused(False)
        self.c.set_paused(False,confirmed=True)
        self.assertEqual(self.plan()[0]['recommended_action'],'review_email_request')
    def test_pause_after_approval(self):
        def approve(_):self.c.set_paused(True,confirmed=True);return True
        with self.assertRaises(ValueError):
            send_approved(self.v,self.c.delivery,self.i,'apollo-privacy','gmail','test@example.invalid','token',approve=approve,dedicated_confirmed=True,transport=lambda *a:self.fail(),today=date(2026,12,13))
        self.assertEqual(self.c.delivery.list(),[])
    def test_revocation(self):
        self.add()
        self.v.revoke(self.i)
        self.assertEqual(self.plan()[0]['recommended_action'],'authorization_review')
