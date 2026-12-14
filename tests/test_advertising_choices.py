import tempfile
import unittest
from pathlib import Path
from datetime import date,datetime,timezone
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.service_cases import ServiceCases,FIXED_TARGETS
from privacy_guardian.services import draft

class AdvertisingChoicesTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic Person'},'self')
        self.s=ServiceCases(self.root,self.v)
        self.now=datetime(2026,12,13,tzinfo=timezone.utc)
    def add(self,kind):
        return self.s.add(self.i,kind,FIXED_TARGETS[kind],confirmed=True,now=self.now)
    def test_scopes_and_reports(self):
        for kind,state,scope in (('daa-webchoices','browser_choice_observed','browser_advertising_choice'),('gpc','privacy_signal_enabled','privacy_signal'),('prescreen','prescreen_opt_out_claimed','prescreen_opt_out')):
            i=self.add(kind)
            self.assertEqual(i,self.add(kind))
            self.assertEqual(draft(kind,authorized=True)['scope'],scope)
            with self.assertRaises(ValueError):self.s.record(i,'observed_listing_absent',attested=True,now=self.now)
            self.s.record(i,state,attested=True,now=self.now)
            self.assertEqual(self.c.operational_report(self.v,now=self.now)['privacy_services']['states'][state],1)
        self.assertEqual(self.c.operational_report(self.v,now=self.now)['independently_verified_backend_deletions'],0)
    def test_fixed_guide_and_staleness(self):
        i=self.add('prescreen');urls=[]
        self.s.guide(i,confirmed=True,today=self.now.date(),opener=lambda u:urls.append(u) or True)
        self.assertTrue(urls[0].startswith('https://consumer.ftc.gov/'))
        with self.assertRaises(ValueError):self.s.guide(i,confirmed=True,today=date(2027,4,1),opener=lambda u:self.fail())
    def test_target_and_authorization(self):
        with self.assertRaises(ValueError):self.s.add(self.i,'gpc','https://example.invalid/',confirmed=True)
        i=self.add('gpc')
        self.v.revoke(self.i)
        with self.assertRaises(ValueError):self.s.guide(i,confirmed=True,today=self.now.date(),opener=lambda u:self.fail())
    def test_pause(self):
        i=self.add('daa-webchoices')
        self.c.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):self.s.guide(i,confirmed=True,today=self.now.date(),opener=lambda u:self.fail())
