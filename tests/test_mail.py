import unittest
from privacy_guardian.mail import MailPolicy,assess

class MailTests(unittest.TestCase):
    def setUp(self):
        self.rule=MailPolicy('privacy@demo.invalid','demo.invalid','/confirm')
    def message(self,body,subject='Update',sender='privacy@demo.invalid'):
        return ('From: '+sender+'\r\nSubject: '+subject+'\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n'+body).encode()
    def check(self,raw):
        return assess(raw,self.rule,transport_authenticated=True,case_correlated=True)
    def test_sender_and_correlation(self):
        raw=self.message('request completed')
        self.assertEqual(assess(raw,self.rule).classification,'unverified_message')
        self.assertEqual(assess(raw,self.rule,transport_authenticated=True).classification,'unverified_message')
        self.assertEqual(self.check(self.message('request completed',sender='privacy@evil.invalid')).classification,'untrusted_sender')
    def test_claim_not_verification(self):
        a=self.check(self.message('your information has been removed'))
        self.assertEqual(a.classification,'broker_claimed_completion')
        self.assertTrue(a.review_required)
    def test_confirmation_allowlist(self):
        a=self.check(self.message('confirm your request https://demo.invalid/confirm/abc https://demo.invalid.evil.invalid/confirm/a https://demo.invalid/other/a'))
        self.assertEqual(a.classification,'confirmation_required')
        self.assertEqual(a.eligible_links,('https://demo.invalid/confirm/abc',))
    def test_unsafe_links(self):
        for url in ('http://demo.invalid/confirm/a','https://demo.invalid@evil.invalid/confirm/a','https://demo.invalid:444/confirm/a','https://demo.invalid/confirm/../other','https://demo.invalid/confirm/%2e%2e/x','https://demo.invalid/confirm/a#x','https://demo.invalid/confirmation'):
            self.assertFalse(self.rule.permits(url),url)
    def test_conflicting_and_oversized(self):
        self.assertEqual(self.check(self.message('request completed but request denied')).classification,'ambiguous')
        self.assertEqual(self.check(b'x'*(512*1024+1)).classification,'invalid_message')
    def test_information_and_rejection(self):
        self.assertEqual(self.check(self.message('additional information required')).classification,'information_required')
        self.assertEqual(self.check(self.message('request rejected')).classification,'rejected')
