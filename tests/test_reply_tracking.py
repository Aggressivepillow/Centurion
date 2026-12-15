import tempfile
import unittest
from pathlib import Path
from datetime import date,datetime,timedelta,timezone
import sqlite3
from contextlib import closing
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.outbound import DeliveryLedger,build_request,send_approved
from privacy_guardian.replies import correlate

class ReplyTrackingTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.v=Vault(self.root/'id.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic','emails':'test@example.invalid'},'self')
        self.l=DeliveryLedger(self.root/'delivery.db')
        self.msg=[]
    def send(self):
        return send_approved(self.v,self.l,self.i,'apollo-privacy','gmail','sender@example.invalid','token',approve=lambda _:True,dedicated_confirmed=True,transport=lambda *a:self.msg.append(a[3]),today=date(2026,12,13))
    def test_apollo(self):
        result=self.send()
        self.assertEqual(result['state'],'smtp_accepted')
        self.assertEqual(str(self.msg[0]['To']),'privacy@apollo.io')
        self.assertIn('business contact database',self.msg[0].get_content())
        self.assertNotIn('influencer database',self.msg[0].get_content())
    def test_correlation_not_verification(self):
        result=self.send()
        mid=str(self.msg[0]['Message-ID'])
        raw=f'From: privacy@apollo.io\r\nIn-Reply-To: {mid}\r\nSubject: Done\r\n\r\n'.encode()
        r=correlate(raw,self.l)
        self.assertEqual(r['request_id'],result['id'])
        self.assertFalse(r['sender_authenticated'])
        self.assertFalse(r['state_changed'])
        self.assertEqual(self.l.list()[0]['state'],'smtp_accepted')
        self.assertEqual(correlate(raw.replace(b'apollo.io',b'evil.invalid'),self.l)['classification'],'unmatched')
    def test_review(self):
        result=self.send()
        now=datetime.fromisoformat(self.l.list()[0]['updated'])+timedelta(seconds=1)
        with self.assertRaises(ValueError):self.l.review(result['id'],'completion_claimed',attested=True,now=now-timedelta(days=1))
        with self.assertRaises(ValueError):self.l.review(result['id'],'completion_claimed')
        self.l.review(result['id'],'completion_claimed',attested=True,now=now)
        self.assertEqual(self.l.due(now),[])
        self.assertEqual(len(self.l.due(now+timedelta(days=30))),1)
        self.l.review(result['id'],'recurrence',attested=True,now=now+timedelta(days=30))
        self.assertEqual(len(self.l.due(now+timedelta(days=30))),1)
        with self.assertRaises(ValueError):self.send()
    def test_legacy_migration(self):
        p=self.root/'legacy.db'
        with closing(sqlite3.connect(p)) as db, db:
            db.execute('CREATE TABLE delivery(id TEXT PRIMARY KEY, profile_id TEXT NOT NULL, procedure_id TEXT NOT NULL, state TEXT NOT NULL, created TEXT NOT NULL, updated TEXT NOT NULL, next_review TEXT, UNIQUE(profile_id,procedure_id))')
        l=DeliveryLedger(p)
        self.assertEqual(l.list(),[])
        l.reserve(self.i,'apollo-privacy',message_id='<test@example.invalid>')
        self.assertIsNotNone(l.by_message('<test@example.invalid>'))
        self.assertIsNone(l.by_message('<other@example.invalid>'))
