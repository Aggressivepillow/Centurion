import unittest
from datetime import date,timedelta
from privacy_guardian.agent_requirements import lookup,CATALOG
from privacy_guardian.planning import ROUTES

class AgentReferenceTests(unittest.TestCase):
    def test_reference_never_authorizes(self):
        day=date(2026,12,14)
        for d in ROUTES:
            r=lookup(d,today=day)
            self.assertFalse(r['external_authorized'])
            self.assertEqual(r['status'],'reference_only' if d in CATALOG else 'not_reviewed')
            if d in CATALOG:
                self.assertTrue(r['source'].startswith('https://'))
                self.assertEqual(lookup(d,today=day+timedelta(days=91))['status'],'revalidation_required')
        for invalid in ('https://data-axle.com/','unknown.invalid','DATA-AXLE.COM'):
            with self.assertRaises(ValueError):lookup(invalid,today=day)
