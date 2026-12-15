import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from privacy_guardian.registry import Registry
from privacy_guardian.research import import_research
from privacy_guardian.planning import ROUTES
from privacy_guardian.operations import PROCEDURES
from privacy_guardian.browser_assist import reviewed_url,open_procedure,FORM_HOSTS
from privacy_guardian.discovery_workbench import routes
from privacy_guardian.research_handoff import lead
from privacy_guardian.verification_policy import POLICIES

class SyncMERouteTests(unittest.TestCase):
    def test_reviewed_manual_route_and_research_distinction(self):
        day=date(2026,12,15);pid='syncme-remove-info'
        self.assertEqual(ROUTES['sync.me'],('form',pid))
        self.assertEqual(PROCEDURES[pid]['scope'],'service_information_removal')
        self.assertEqual(FORM_HOSTS[pid],'sync.me')
        seen=[]
        with self.assertRaises(ValueError):open_procedure(pid,today=day,opener=lambda u:self.fail())
        self.assertTrue(open_procedure(pid,confirmed=True,today=day,opener=lambda u:seen.append(u) or True))
        self.assertEqual(seen,['https://sync.me/unsubscribe/'])
        for stale in (date(2026,12,14),date(2027,3,16)):
            with self.assertRaises(ValueError):reviewed_url(pid,stale)
        with TemporaryDirectory() as tmp:
            registry=Registry(Path(tmp)/'registry.db');registry.seed();import_research(registry)
            mapped={b.domain for b in routes(registry,today=day)}
            research={b.domain for b in routes(registry,today=day,include_research=True)}
            self.assertIn('sync.me',mapped)
            for domain in ('peoplewhiz.com','usa-people-search.com'):
                self.assertNotIn(domain,mapped)
                self.assertIn(domain,research)
                self.assertFalse(lead(domain)['submission_enabled'])
            self.assertNotIn('thepublicindex.org',ROUTES)
        self.assertFalse(POLICIES)
