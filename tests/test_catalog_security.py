"""Cross-catalog invariants and fail-closed browser handoffs; no network."""
import unittest
from datetime import date,timedelta
from unittest.mock import patch
from urllib.parse import urlsplit
from privacy_guardian import browser_assist as browser
from privacy_guardian.operations import PROCEDURES as FORMS
from privacy_guardian.outbound import PROCEDURES as EMAILS,NO_EMAIL,address,procedure
from privacy_guardian.planning import ROUTES
from privacy_guardian.playwright_assist import SUPPORTED
from privacy_guardian.research_handoff import LEADS

class CatalogSecurityTests(unittest.TestCase):
    def test_catalog_routes_and_host_allowlist(self):
        self.assertEqual(set(browser.FORM_HOSTS),set(FORMS))
        self.assertTrue(set(FORMS).isdisjoint(EMAILS))
        self.assertTrue(set(LEADS).isdisjoint(ROUTES))
        self.assertTrue(set(SUPPORTED)<=set(FORMS))
        for domain,(kind,pid) in ROUTES.items():
            self.assertIn(kind,('email','form'))
            self.assertIn(pid,EMAILS if kind=='email' else FORMS)
        for pid,p in FORMS.items():
            day=date.fromisoformat(p['reviewed'])
            self.assertEqual(browser.reviewed_url(pid,day),p['form'])
            self.assertEqual(browser.reviewed_url(pid,day+timedelta(days=90)),p['form'])
            with self.assertRaises(ValueError):browser.reviewed_url(pid,day-timedelta(days=1))
            with self.assertRaises(ValueError):browser.reviewed_url(pid,day+timedelta(days=91))
            self.assertEqual(urlsplit(p['guide']).scheme,'https')
        for pid,p in EMAILS.items():
            self.assertEqual(address(p['recipient']).split('@')[1],p['sender_domain'])
            day=date.fromisoformat(p['reviewed'])
            if pid in NO_EMAIL:
                with self.assertRaisesRegex(ValueError,'does not take this request by email'):procedure(pid,day)
                continue
            self.assertEqual(procedure(pid,day),p)
            self.assertEqual(procedure(pid,day+timedelta(days=90)),p)
            with self.assertRaises(ValueError):procedure(pid,day-timedelta(days=1))
            with self.assertRaises(ValueError):procedure(pid,day+timedelta(days=91))

    def test_mutated_destination_never_opens(self):
        pid='epsilon-dms';p=FORMS[pid]
        day=date.fromisoformat(p['reviewed'])
        for url in ('https://evil.invalid/optout','https://www.epsilon.com.evil.invalid/form',
                    'https://www.epsilon.com@evil.invalid/form','https://@www.epsilon.com/form',
                    'https://www.epsilon.com:444/form','http://www.epsilon.com/form',
                    'https://www.epsilon.com/form?email=synthetic@example.invalid',
                    'https://www.epsilon.com/form#fragment','https://www.epsilon.com/form\n',
                    'https://www.lushaprivacy.com/removal-form/'):
            with self.subTest(url=url),patch.dict(FORMS,{pid:dict(p,form=url)}):
                with self.assertRaises(ValueError):
                    browser.open_procedure(pid,confirmed=True,today=day,opener=lambda _:self.fail('Unexpected external action'))
        with self.assertRaises(ValueError):
            browser.open_procedure(pid,confirmed=1,today=day,opener=lambda _:self.fail('Nonliteral consent'))
    def test_new_procedure_without_allowlist_fails_closed(self):
        pid='synthetic-new'
        with patch.dict(FORMS,{pid:dict(FORMS['epsilon-dms'])}):
            with self.assertRaises(ValueError):
                browser.reviewed_url(pid,date(2026,12,14))

    def test_fixed_portal_query_is_exact_and_never_dynamic(self):
        pid='adstra-privacy';p=FORMS[pid];day=date.fromisoformat(p['reviewed'])
        expected='https://privacy.adstradata.com/?multibrand-group=adstra-llc'
        self.assertEqual(browser.reviewed_url(pid,day),expected)
        for url in (expected+'&email=synthetic@example.invalid',expected+'&next=https://evil.invalid',
                    expected.replace('adstra-llc','other-brand'),expected.replace('/?','/other?'),
                    expected.replace('https://','http://'),expected+'#fragment',
                    'https://privacy.adstradata.com/',expected.replace('adstra-llc','adstra%2Dllc'),
                    expected.replace('privacy.adstradata.com','privacy.adstradata.com:443')):
            with self.subTest(url=url),patch.dict(FORMS,{pid:dict(p,form=url)}):
                with self.assertRaises(ValueError):browser.open_procedure(pid,confirmed=True,today=day,opener=lambda _:self.fail())
        self.assertNotIn(pid,SUPPORTED)

    def test_corroborated_research_not_promoted(self):
        from privacy_guardian.research_handoff import lead
        for domain in ('spokeo.com','peoplefinders.com','familytreenow.com','rocketreach.co'):
            row=lead(domain)
            self.assertEqual(row['evidence_level'],'secondary_corroborated')
            self.assertEqual(row['official_policy_access'],'unavailable')
            self.assertFalse(row['live_form_verified'])
            self.assertFalse(row['submission_enabled'])
            self.assertEqual(row['classification'],'unverified_research_lead')
            self.assertNotIn(domain,ROUTES)
            self.assertEqual(urlsplit(row['form']).hostname.removeprefix('www.'),domain)
            for field in ('source','secondary'):
                self.assertEqual(urlsplit(row[field]).scheme,'https')
