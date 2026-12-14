import tempfile
import unittest
import json
import uuid
from pathlib import Path
from privacy_guardian.outbound import DeliveryLedger
from privacy_guardian.mail_review import review_connection,review_mailbox
from privacy_guardian.google_oauth import sign_in,load_config,SCOPES
class Fake:
    def status(self,*a):return 'OK',[b'INBOX (MESSAGES 10)']
    def fetch(self,seq,query):
        self.seq=seq;self.query=query
        return 'OK',[(b'10 (UID 70 BODY[HEADER] {80}',b'From: privacy@apollo.io\r\nIn-Reply-To: <sample@example.invalid>\r\n\r\n'),b')']
class MailReviewTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.ledger=DeliveryLedger(self.root/'delivery.db')
        self.id=self.ledger.reserve(str(uuid.uuid4()),'apollo-privacy',message_id='<sample@example.invalid>')
    def test_live_header_candidates(self):
        conn=Fake()
        result=review_connection(conn,self.ledger,limit=2)
        self.assertEqual(conn.seq,'9:10')
        self.assertIn('BODY.PEEK',conn.query)
        self.assertEqual(result[0]['request_id'],self.id)
        self.assertFalse(result[0]['sender_authenticated'])
        self.assertEqual(self.ledger.list()[0]['state'],'reserved')
    def test_limits_and_consent(self):
        with self.assertRaises(ValueError):review_connection(Fake(),self.ledger,51)
        with self.assertRaises(ValueError):review_mailbox('gmail','a@example.invalid','token',self.ledger)
    def test_google_config(self):
        p=self.root/'client.json'
        data={'installed':{'client_id':'test.apps.googleusercontent.com','client_secret':'synthetic','auth_uri':'https://accounts.google.com/o/oauth2/auth','token_uri':'https://oauth2.googleapis.com/token'}}
        p.write_text(json.dumps(data))
        seen={}
        class Creds:
            token='synthetic-token'
            granted_scopes=SCOPES
        class Flow:
            def run_local_server(self,**kw):seen.update(kw);return Creds()
        def factory(config,**kw):seen.update(kw);return Flow()
        self.assertEqual(sign_in(p,confirmed=True,factory=factory),'synthetic-token')
        self.assertEqual(seen['host'],'127.0.0.1')
        self.assertTrue(seen['autogenerate_code_verifier'])
        with self.assertRaises(ValueError):sign_in(p,factory=factory)
        data['installed']['token_uri']='https://evil.invalid/token'
        p.write_text(json.dumps(data))
        with self.assertRaises(ValueError):load_config(p)
