import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.research_handoff import lead
from privacy_guardian.discovery_workbench import routes
from privacy_guardian.planning import ROUTES
from privacy_guardian.operations import PROCEDURES
from privacy_guardian.expanded_routes import MANUAL_FORMS

DOMAINS=["cyberbackgroundchecks.com","truepeoplesearch.com","mylife.com","thatsthem.com","usphonebook.com","searchpeoplefree.com","peoplesearchnow.com"]
PROMOTED={"usphonebook.com","mylife.com","searchpeoplefree.com","peoplesearchnow.com","thatsthem.com","spokeo.com"}

class PeopleSearchLeadsTests(unittest.TestCase):
    def test_research_only_and_time_bounded(self):
        with TemporaryDirectory() as tmp:
            c=DesktopCore(Path(tmp))
            def domains(day,research=False):
                return {b.domain for b in routes(c.registry,today=day,include_research=research)}
            day=date(2026,12,14)
            for d in DOMAINS:
                with self.subTest(domain=d):
                    item=lead(d)
                    self.assertEqual(item['classification'],'unverified_research_lead')
                    self.assertFalse(item['submission_enabled'])
                    self.assertNotIn(d,ROUTES)
                    # Forms inspected December 21 became manual routes. The rest must stay out of the procedures.
                    pids=[k for k,p in PROCEDURES.items() if p['form'].replace('://www.','://')==item['form'].replace('://www.','://')]
                    self.assertEqual(bool(pids),d in PROMOTED)
                    self.assertTrue(set(pids)<=set(MANUAL_FORMS))
                    self.assertIn(d,domains(day,True))
                    self.assertNotIn(d,domains(day))
                    self.assertNotIn(d,domains(date(2026,12,13),True))
                    self.assertNotIn(d,domains(date(2027,3,15),True))
