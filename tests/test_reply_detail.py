import tempfile
import unittest
from pathlib import Path
from email.message import EmailMessage
from email import policy
from privacy_guardian.outbound import DeliveryLedger
from privacy_guardian.reply_detail import preview,fetch_selected,review_selected,MAX_MESSAGE
from privacy_guardian.controls import set_paused
import uuid

class FakeConnection:
    def __init__(self,raw,headers):
        self.raw=raw;self.headers=headers;self.fetched=0
    def authenticate(self,*args):return 'OK',[]
    def select(self,*args,**kw):assert kw['readonly'];return 'OK',[]
    def logout(self):pass
    def status(self,*args):return 'OK',[b'INBOX (MESSAGES 1)']
    def fetch(self,*args):return 'OK',[(b'1 (UID 7 BODY[HEADER.FIELDS] {100}',self.headers)]
    def uid(self,command,uid,query):
        assert command=='FETCH' and uid=='7' and 'BODY.PEEK[]' in query
        self.fetched+=1
        return 'OK',[(f'1 (UID 7 RFC822.SIZE {len(self.raw)} BODY[]<0>'.encode(),self.raw)]

class ReplyDetailTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.ledger=DeliveryLedger(self.root/'delivery.db')
        self.ref='<synthetic@example.invalid>'
        self.i=self.ledger.reserve(str(uuid.uuid4()),'apollo-privacy',message_id=self.ref)
        self.headers=b'From: privacy@apollo.io\r\nIn-Reply-To: <synthetic@example.invalid>\r\n\r\n'
        self.candidate={'uid':'7','classification':'possible_reply','request_id':self.i}
    def message(self,body='Your information has been removed.',sender='privacy@apollo.io',ref=None):
        m=EmailMessage();m['From']=sender;m['In-Reply-To']=ref or self.ref;m['Subject']='Privacy request'
        m.set_content(body);return m
    def raw(self,**kwargs):return self.message(**kwargs).as_bytes(policy=policy.SMTP)
    def test_preview_does_not_change_state(self):
        r=preview(self.raw(),self.ledger,self.i)
        self.assertEqual(r['category_hint'],'possible_completion_claim')
        self.assertFalse(r['sender_authenticated'])
        self.assertFalse(r['removal_verified'])
        self.assertEqual(self.ledger.list()[0]['state'],'reserved')
    def test_wrong_sender_and_reference(self):
        for raw in (self.raw(sender='privacy@evil.invalid'),self.raw(ref='<other@example.invalid>')):
            with self.assertRaises(ValueError):preview(raw,self.ledger,self.i)
    def test_html_and_attachment_not_rendered(self):
        m=self.message('request received')
        m.add_alternative('<img src="https://evil.invalid/pixel">',subtype='html')
        m.add_attachment('private attachment',subtype='plain',filename='private.txt')
        r=preview(m.as_bytes(policy=policy.SMTP),self.ledger,self.i)
        self.assertIn('request received',r['plain_text'])
        self.assertNotIn('private attachment',str(r))
        self.assertNotIn('evil.invalid',str(r))
    def test_size_and_correlation(self):
        c=FakeConnection(self.raw(),self.headers)
        self.assertEqual(fetch_selected(c,self.ledger,self.candidate)['request_id'],self.i)
        with self.assertRaises(ValueError):fetch_selected(FakeConnection(b'x'*(MAX_MESSAGE+1),self.headers),self.ledger,self.candidate)
        with self.assertRaises(ValueError):fetch_selected(FakeConnection(self.raw(ref='<other@example.invalid>'),self.headers),self.ledger,self.candidate)
    def test_explicit_selection_and_pause(self):
        c=FakeConnection(self.raw(),self.headers)
        kw={'factory':lambda *a,**k:c,'confirmed':True}
        self.assertIsNone(review_selected('gmail','me@example.invalid','token',self.ledger,choose=lambda _:None,**kw))
        self.assertEqual(c.fetched,0)
        def pause(_):set_paused(self.root,True,confirmed=True);return 0
        with self.assertRaises(ValueError):review_selected('gmail','me@example.invalid','token',self.ledger,choose=pause,**kw)
        self.assertEqual(c.fetched,0)
        set_paused(self.root,False,confirmed=True)
        r=review_selected('gmail','me@example.invalid','token',self.ledger,choose=lambda _:0,**kw)
        self.assertEqual(r['request_id'],self.i)
        self.assertEqual(c.fetched,1)
