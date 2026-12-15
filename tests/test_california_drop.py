import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime,timezone,timedelta,date
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.service_cases import ServiceCases,FIXED_TARGETS
from privacy_guardian.services import draft

class CaliforniaDropTests(unittest.TestCase):
    def test_residency_attestation_fixed_route_and_local_review(self):
        with TemporaryDirectory() as tmp:
            c=DesktopCore(Path(tmp));v=c.initialize_vault('synthetic-drop-passphrase')
            i=v.put({'legal_name':'Fictional Owner'},'self')
            adult=v.put({'legal_name':'Fictional Adult'},'explicit_subject_consent')
            s=ServiceCases(c.root,v);url=FIXED_TARGETS['california-drop']
            now=datetime(2026,12,15,tzinfo=timezone.utc)
            with self.assertRaises(ValueError):draft('california-drop',authorized=True)
            with self.assertRaises(ValueError):s.add(i,'california-drop',url,confirmed=True,now=now)
            with self.assertRaises(ValueError):s.add(adult,'california-drop',url,confirmed=True,consequences_reviewed=True,now=now)
            with self.assertRaises(ValueError):s.add(i,'california-drop','https://example.invalid/',confirmed=True,consequences_reviewed=True,now=now)
            c.set_paused(True,confirmed=True)
            ident=s.add(i,'california-drop',url,confirmed=True,consequences_reviewed=True,now=now)
            with self.assertRaises(ValueError):s.guide(ident,confirmed=True,opener=lambda u:self.fail(),today=now.date())
            s.record(ident,'submitted',attested=True,now=now)
            self.assertEqual(datetime.fromisoformat(s.get(ident)['next_review']),now+timedelta(days=45))
            s.record(ident,'centralized_request_status_reviewed',attested=True,now=now)
            c.set_paused(False,confirmed=True)
            opened=[]
            self.assertTrue(s.guide(ident,confirmed=True,opener=lambda u:opened.append(u) or True,today=now.date()))
            self.assertEqual(opened,[url])
            with self.assertRaises(ValueError):s.guide(ident,confirmed=True,opener=lambda u:self.fail(),today=now.date()+timedelta(days=91))
            v.revoke(i)
            with self.assertRaises(ValueError):s.guide(ident,confirmed=True,opener=lambda u:self.fail(),today=now.date())
