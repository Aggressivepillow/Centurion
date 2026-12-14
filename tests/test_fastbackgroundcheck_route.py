import unittest
from datetime import date
from privacy_guardian.operations import PROCEDURES
from privacy_guardian.planning import ROUTES
from privacy_guardian.browser_assist import open_procedure
from privacy_guardian.playwright_assist import SUPPORTED
from privacy_guardian.direct_discovery import HOMES

class FastBackgroundCheckRouteTests(unittest.TestCase):
    def test_manual_only_scope(self):
        kind,pid=ROUTES['fastbackgroundcheck.com']
        self.assertEqual(kind,'form')
        self.assertEqual(PROCEDURES[pid]['scope'],'sale_sharing_opt_out')
        self.assertNotIn(pid,SUPPORTED)
        self.assertEqual(HOMES['fastbackgroundcheck.com'],'https://www.fastbackgroundcheck.com/')
        seen=[]
        with self.assertRaises(ValueError):open_procedure(pid,today=date(2026,12,14),opener=seen.append)
        self.assertEqual(seen,[])
        self.assertTrue(open_procedure(pid,confirmed=True,today=date(2026,12,14),opener=lambda u:seen.append(u) or True))
        self.assertEqual(seen,['https://www.fastbackgroundcheck.com/optout'])
