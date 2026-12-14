import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.outbound import DeliveryLedger
from privacy_guardian.reply_detail import preview
from privacy_guardian.reply_review import prepare,record

class ReplyReviewTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.v=Vault(self.root/'identity.vault',generate_key());self.p=self.v.put({'legal_name':'Synthetic','emails':'a@example.invalid'},'self')
        self.l=DeliveryLedger(self.root/'delivery.db');self.now=datetime(2026,12,14,tzinfo=timezone.utc)
        self.i=self.l.reserve(self.p,'apollo-privacy',self.now,message_id='<synthetic@example.invalid>')
        self.l.finish(self.i,'smtp_accepted',self.now)
        self.preview=preview(b'From: privacy@apollo.io\r\nIn-Reply-To: <synthetic@example.invalid>\r\nSubject: Privacy\r\n\r\nYour information has been removed.',self.l,self.i)
    def test_explicit_independent_review(self):
        p=prepare(self.v,self.l,self.preview)
        self.assertEqual(self.l.list()[0]['state'],'smtp_accepted')
        with self.assertRaises(ValueError):record(self.v,self.l,p,'completion_claimed',attested=True,now=self.now)
        r=record(self.v,self.l,p,'completion_claimed',attested=True,independently_reviewed=True,now=self.now)
        self.assertFalse(r['removal_verified']);self.assertEqual(self.l.list()[0]['state'],'completion_claimed')
    def test_stale_and_revoked(self):
        p=prepare(self.v,self.l,self.preview)
        self.l.review(self.i,'acknowledged',attested=True,now=self.now)
        with self.assertRaises(ValueError):record(self.v,self.l,p,'completion_claimed',attested=True,independently_reviewed=True,now=self.now)
        self.v.revoke(self.p)
        with self.assertRaises(ValueError):prepare(self.v,self.l,self.preview)
