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
        # The official form was reviewed later as a manual route. It must never gain prefill or a scheduled route.
        from privacy_guardian.planning import PLANNING_ROUTES
        from privacy_guardian.playwright_assist import PREFILL
        self.assertEqual(PLANNING_ROUTES['socialcatfish.com'],('form','socialcatfish-optout'))
        self.assertNotIn('socialcatfish-optout',PREFILL)
    def test_unverified_existing_routes_remain_research_only(self):
        for domain in ('spokeo.com','peoplefinders.com','whitepages.com','nuwber.com','beenverified.com'):
            self.assertFalse(lead(domain)['submission_enabled'])
            self.assertNotIn(domain,ROUTES)
    def test_peekyou_not_promoted_from_stale_guides(self):
        self.assertIsNone(lead('peekyou.com'))
        self.assertNotIn('peekyou.com',ROUTES)

    def test_dec15_research_expansion_remains_unmapped_and_time_bounded(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from privacy_guardian.registry import Registry
        from privacy_guardian.discovery_workbench import routes
        from privacy_guardian.procedure_queue import catalog
        from privacy_guardian.verification_policy import POLICIES
        with TemporaryDirectory() as t:
            root=Path(t);registry=Registry(root/'registry.db');registry.seed()
            selected={'radaris.com','peoplelooker.com'}
            for domain in selected:
                row=lead(domain)
                self.assertEqual(row['classification'],'unverified_research_lead')
                self.assertFalse(row['submission_enabled'])
                self.assertFalse(row['live_form_verified'])
                self.assertEqual(row['official_policy_access'],'unavailable')
                self.assertEqual(public_url(domain,row['form']),row['form'])
                self.assertNotIn(domain,ROUTES)
            self.assertNotIn('peoplelooker.com',FORM_HOSTS.values())
            # Radaris's own form was read on December 31, 2026 and is a by-hand form since then.
            self.assertEqual([p for p,h in FORM_HOSTS.items() if h=='radaris.com'],['radaris-removal'])
            def domains(today,include=False):
                return {b.domain for b in routes(registry,today=today,include_research=include)}
            self.assertFalse(selected & domains(date(2026,12,14),True))
            self.assertFalse(selected & domains(date(2026,12,15)))
            self.assertTrue(selected <= domains(date(2026,12,15),True))
            self.assertFalse(selected & domains(date(2027,3,16),True))
            records=[r for r in catalog(root,registry,today=date(2026,12,15))['rows'] if r['domain'] in selected]
            self.assertEqual(len(records),2)
            self.assertTrue(all(r['mapped_status']=='unmapped' and r['action']=='research_candidate' for r in records))
            self.assertFalse(POLICIES)
        self.assertIsNone(lead('clustrmaps.com'))
        self.assertNotIn('clustrmaps.com',ROUTES)
