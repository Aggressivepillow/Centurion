import tempfile
import unittest
from pathlib import Path
from datetime import date
from privacy_guardian.outbound import DeliveryLedger,send_approved
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.inbox_review import review_inbox
from privacy_guardian.desktop_core import DesktopCore

class Fake:
    raw=b''
    def __init__(self,*args,**kwargs):pass
    def authenticate(self,kind,callback):callback(b'');return 'OK',[]
    def select(self,box,readonly=False):
        assert readonly
        return 'OK',[b'1']
    def status(self,*args):return 'OK',[b'INBOX (MESSAGES 1)']
    def fetch(self,seq,query):
        assert 'BODY.PEEK' in query and 'IN-REPLY-TO' in query
        return 'OK',[(b'1 (UID 19 BODY[HEADER.FIELDS] {80}',self.raw)]
    def logout(self):pass

class InboxIntegrationTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic','emails':'person@example.invalid'},'self')
        self.l=DeliveryLedger(self.root/'delivery.db');self.sent=[]
    def send(self,approve=lambda _:True):
        return send_approved(self.v,self.l,self.i,'apollo-privacy','gmail','sender@example.invalid','token',approve=approve,dedicated_confirmed=True,transport=lambda *a:self.sent.append(a[3]),today=date(2026,12,13))
    def test_reject_mutated_approval(self):
        def mutate(m):m.replace_header('To','unexpected@example.invalid');return True
        with self.assertRaises(ValueError):self.send(mutate)
        self.assertEqual(self.sent,[])
        self.assertEqual(self.l.list(),[])
    def test_inbox_matches_without_changing_state(self):
        result=self.send()
        mid=self.sent[0]['Message-ID']
        class Mail(Fake):raw=f'From: privacy@apollo.io\r\nIn-Reply-To: {mid}\r\nSubject: Done\r\n\r\n'.encode()
        rows=review_inbox(self.l,'gmail','sender@example.invalid','token',dedicated_confirmed=True,factory=Mail)
        self.assertEqual(rows[0]['correlation']['request_id'],result['id'])
        self.assertFalse(rows[0]['sender_verified'])
        self.assertEqual(self.l.list()[0]['state'],'smtp_accepted')
    def test_truncated_header(self):
        self.send()
        class Mail(Fake):raw=b'From: privacy@apollo.io\r\nSubject: truncated'
        rows=review_inbox(self.l,'gmail','sender@example.invalid','token',dedicated_confirmed=True,factory=Mail)
        self.assertEqual(rows[0]['correlation']['classification'],'incomplete_header')
    def test_history_and_desktop(self):
        i=self.send()['id']
        c=DesktopCore(self.root)
        self.assertEqual(c.outbound_rows()[0]['id'],i)
        self.assertNotIn('profile_id',c.outbound_rows()[0])
        with self.assertRaises(ValueError):c.outbound_review(i,'completion_claimed')
        c.outbound_review(i,'completion_claimed',confirmed=True)
        self.assertEqual([x['state'] for x in c.delivery.history(i)],['reserved','smtp_accepted','completion_claimed'])
    def test_uncorrelated_no_state_change(self):
        self.send()
        class Mail(Fake):raw=b'From: privacy@apollo.io\r\nIn-Reply-To: <other@example.invalid>\r\n\r\n'
        rows=review_inbox(self.l,'gmail','sender@example.invalid','token',dedicated_confirmed=True,factory=Mail)
        self.assertEqual(rows[0]['correlation']['classification'],'unmatched')
        self.assertEqual(self.l.list()[0]['state'],'smtp_accepted')
