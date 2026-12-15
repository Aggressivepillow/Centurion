import unittest
from datetime import date
from privacy_guardian.research_handoff import lead
from privacy_guardian.planning import ROUTES
from privacy_guardian.operations import PROCEDURES
from privacy_guardian.browser_assist import FORM_HOSTS
from privacy_guardian.procedure_research import public_url

class PrivateResearchExpansionTests(unittest.TestCase):
    def test_new_socialcatfish_lead_is_not_submission_route(self):
        row=lead('socialcatfish.com')
        self.assertEqual(row['classification'],'unverified_research_lead')
        self.assertFalse(row['submission_enabled'])
        self.assertFalse(row['live_form_verified'])
        self.assertEqual(row['evidence_level'],'secondary_corroborated')
        self.assertEqual(date.fromisoformat(row['research_date']),date(2026,12,14))
        self.assertEqual(public_url('socialcatfish.com',row['form']),row['form'])
        self.assertNotIn('socialcatfish.com',ROUTES)
        self.assertNotIn('socialcatfish.com',FORM_HOSTS.values())
    def test_unverified_existing_routes_remain_research_only(self):
        for domain in ('spokeo.com','peoplefinders.com','whitepages.com','nuwber.com','beenverified.com'):
            self.assertFalse(lead(domain)['submission_enabled'])
            self.assertNotIn(domain,ROUTES)
    def test_peekyou_not_promoted_from_stale_guides(self):
        self.assertIsNone(lead('peekyou.com'))
        self.assertNotIn('peekyou.com',ROUTES)
