"""Local discovery fixtures. No network or real identities."""
from unittest.mock import patch

from privacy_guardian import original_discovery as discovery
from tests import test_check_back as back
from tests.test_self_search import PERSON

class Originals(back.Setup):
    def test_request_scope_and_saved_pages(self):
        self.email('apollo-privacy')
        self.assertEqual(set(discovery.targets(self.core,self.v,self.pid)), {'apollo.io'})
        self.page('apollo','https://www.apollo.io/people/fictional')
        self.assertEqual(discovery.targets(self.core,self.v,self.pid), {})

    def test_copied_page_restricts_source_and_result(self):
        broker=self.core.broker('apollo')
        person=self.v.get(self.pid)
        name=PERSON['legal_name']
        raw=(f'SourceURL:https://www.apollo.io/search\r\n'
             f'<a href="/people/fictional">{name}</a>'
             f'<a href="https://other.invalid/people/fictional">{name}</a>'
             f'<a href="/people/other?confirm=token">{name}</a>'
             f'<a href="/account/fictional">{name}</a>'
             '<a href="/people/stranger">Unrelated Name</a>').encode()
        self.assertEqual(discovery.browser_candidates(raw,broker,person),
                         [('https://www.apollo.io/people/fictional','Copied broker page')])
        with self.assertRaises(ValueError):
            discovery.browser_candidates(raw.replace(b'apollo.io',b'apollo.io.other.invalid'),broker,person)

    def test_mailbox_pause_prevents_sign_in(self):
        self.email('apollo-privacy')
        self.core.set_paused(True,confirmed=True)
        with patch('privacy_guardian.mail_transport.connect') as connect:
            with self.assertRaises(ValueError):
                discovery.mailbox_candidates(self.core,self.v,self.pid)
            connect.assert_not_called()
