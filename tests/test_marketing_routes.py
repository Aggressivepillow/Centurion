import unittest
from datetime import date,timedelta
from privacy_guardian.operations import PROCEDURES
from privacy_guardian.planning import ROUTES
from privacy_guardian.browser_assist import open_procedure
from privacy_guardian.playwright_assist import SUPPORTED

class MarketingRoutesTests(unittest.TestCase):
    def test_supervised_only(self):
        day=date(2026,12,14)
        for domain,pid,url in (
            ('adstradata.com','adstra-privacy','https://privacy.adstradata.com/?multibrand-group=adstra-llc'),
            ("datonics.com","datonics-privacy","https://www.datonics.com/privacy/privacy-choices"),
            ("lotame.com","lotame-privacy","https://legal.epsilon.com/dsr"),
            ("stirista.com","stirista-privacy","https://unsubscribe.stirista.com/"),
            ("versium.com","versium-optout","https://versium.com/ccpa-opt-out/"),
            ("leadpost.com","leadpost-privacy","https://app.leadpost.com/OptOut/PrivacyRequest"),
        ):
            with self.subTest(domain=domain):
                self.assertEqual(ROUTES[domain],('form',pid))
                self.assertNotIn(pid,SUPPORTED)
                seen=[]
                with self.assertRaises(ValueError):open_procedure(pid,today=day,opener=seen.append)
                self.assertTrue(open_procedure(pid,confirmed=True,today=day,opener=lambda u:seen.append(u) or True))
                self.assertEqual(seen,[url])
                with self.assertRaises(ValueError):open_procedure(pid,confirmed=True,today=day+timedelta(days=91),opener=seen.append)
                self.assertEqual(seen,[url])
