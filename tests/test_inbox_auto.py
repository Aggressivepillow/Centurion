"""Phase 2 automatic inbox handling. Fictional profile, fake read-only IMAP, fake link opener; no network."""
import json
import tempfile
import unittest
from datetime import datetime,timezone,timedelta
from email import policy
from email.message import EmailMessage
from pathlib import Path
from unittest import mock
from privacy_guardian import confirm_links,inbox_auto
from privacy_guardian.controls import set_paused
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.google_oauth import SCOPES,TOKEN
from privacy_guardian.migration_inventory import validate_ledger
from privacy_guardian.oauth_store import OAuthStore
from privacy_guardian.outbound import PROCEDURES
from privacy_guardian.service_credentials import enroll as enroll_key
from tests.test_service_review import Fake

GOOD_AUTH='mx.google.com;\r\n       dkim=pass header.i=@apollo.io;\r\n       spf=pass smtp.mailfrom=apollo.io;\r\n       dmarc=pass (p=REJECT sp=REJECT dis=NONE) header.from=apollo.io'

class FakeMailbox:
    """Read-only IMAP double: every message is fetched with PEEK, nothing is stored or flagged."""
    def __init__(self,messages):self.messages=messages;self.commands=[]
    def authenticate(self,*a):return 'OK',[]
    def select(self,*a,**kw):assert kw['readonly'];return 'OK',[]
    def logout(self):pass
    def status(self,*a):return 'OK',[b'INBOX (MESSAGES %d)'%len(self.messages)]
    def fetch(self,rng,query):
        assert 'PEEK' in query;self.commands.append('fetch')
        rows=[]
        for n,raw in enumerate(self.messages,1):
            head=raw.split(b'\r\n\r\n',1)[0]+b'\r\n\r\n'
            rows.append((b'%d (UID %d BODY[HEADER.FIELDS] {1}'%(n,n+100),head))
        return 'OK',rows
    def uid(self,command,uid,query):
        assert command=='FETCH' and 'BODY.PEEK[]' in query;self.commands.append('uid')
        raw=self.messages[int(uid)-101]
        return 'OK',[(b'1 (UID %s RFC822.SIZE %d BODY[]<0>'%(uid.encode(),len(raw)),raw)]

class InboxAutoTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name).resolve();self.c=DesktopCore(self.root);self.secret='synthetic-inbox-passphrase'
        self.v=self.c.initialize_vault(self.secret)
        self.i=self.v.put({'legal_name':'Fictional Inbox Person','emails':'inbox@example.invalid'},'self')
        self.now=datetime.now(timezone.utc).replace(microsecond=0)+timedelta(minutes=5)
        OAuthStore(self.root,self.v).write('gmail',{'mailbox':'mail@example.invalid','credentials':{'scopes':SCOPES,'token_uri':TOKEN,'token':'old'}})
        self.ref='<sent-apollo@example.invalid>'
        self.req=self.c.delivery.reserve(self.i,'apollo-privacy',message_id=self.ref)
        self.c.delivery.finish(self.req,'smtp_accepted')
        confirm_links.disable(self.root)  # tests/test_confirm_links.py covers links that have no reviewed route
        self.opened=[];self.shown=[];self._enrolled=False
    def message(self,body,*,auth=GOOD_AUTH,sender='privacy@apollo.io',ref=None,extra_auth=None,html=None):
        m=EmailMessage()
        m['From']=sender;m['To']='mail@example.invalid';m['Subject']='Your privacy request'
        m['Message-ID']='<reply-%d@apollo.io>'%len(body);m['In-Reply-To']=ref or self.ref
        m.set_content(body)
        if html:m.add_alternative(html,subtype='html')
        # Prepend like a receiving server does (topmost first), keeping real header folding.
        top=b''.join(b'Authentication-Results: '+a.encode()+b'\r\n' for a in (auth,extra_auth) if a)
        return top+m.as_bytes(policy=policy.SMTP)
    def handle(self,messages,*,enable=True,opener=None,**kw):
        if enable and not inbox_auto.enabled(self.root,self.v):inbox_auto.enable(self.root,self.v,confirmed=True)
        if not getattr(self,'_enrolled',False):
            enroll_key(self.root,self.secret,confirmed=True,now=self.now,backend=Fake);self._enrolled=True
        self.box=FakeMailbox(messages)
        return inbox_auto.run_once(self.root,backend=Fake,refresh_google=lambda d:('fresh',dict(d,token='fresh')),
                                   mail_factory=lambda *a,**k:self.box,opener=opener or (lambda u:self.opened.append(u) or 200),
                                   clock=lambda:self.now,show=self.shown.append,**kw)
    def state(self):return self.c.delivery.list()[0]['state']

    def test_off_by_default_and_tampered_setting_is_off(self):
        self.assertEqual(inbox_auto.run_once(self.root,backend=Fake)['status'],'not_enabled')
        inbox_auto.enable(self.root,self.v,confirmed=True)
        p=self.root/inbox_auto.SETTINGS;d=json.loads(p.read_text());d['settings']['granted']='2000-01-01T00:00:00+00:00';p.write_text(json.dumps(d))
        self.assertFalse(inbox_auto.enabled(self.root,self.v))
        with self.assertRaises(ValueError):inbox_auto.enable(self.root,self.v)
        inbox_auto.disable(self.root);self.assertFalse(inbox_auto.enabled(self.root,self.v))

    def test_disable_while_fetching(self):
        original=inbox_auto._fetch
        def fetch(*args):
            raw=original(*args)
            inbox_auto.disable(self.root)
            return raw
        with mock.patch.object(inbox_auto,'_fetch',fetch):
            r=self.handle([self.message('Deletion completed for this profile.')])
        self.assertEqual(r['status'],'unavailable')
        self.assertEqual(self.state(),'smtp_accepted')
        self.assertFalse(self.opened)
        self.assertFalse(inbox_auto.findings(self.c.delivery))

    def test_each_class_of_authenticated_reply(self):
        r=self.handle([self.message('We have received your request. Your request is being processed.')])
        self.assertEqual((r['status'],r['recorded'],r['needs_owner']),('ok',1,0))
        self.assertEqual(self.state(),'acknowledged')
        r=self.handle([self.message('Deletion completed for the profile described.')])
        self.assertEqual(r['recorded'],1);self.assertEqual(self.state(),'completion_claimed')
        self.assertEqual([f['action'] for f in inbox_auto.findings(self.c.delivery)],['recorded_completion_claimed','recorded_acknowledged'])
        self.assertIn('not proof',self.shown[-1])

    def test_ticket_receipt_then_explicit_deletion(self):
        r=self.handle([self.message('Your request (123) has been received and is being reviewed by support.')])
        self.assertEqual((r['recorded'],self.state()),(1,'acknowledged'))
        r=self.handle([self.message('We found your data in our system and deleted it.')])
        self.assertEqual((r['recorded'],self.state()),(1,'completion_claimed'))

    def test_conditional_ticket_and_quoted_deletion_need_review(self):
        r=self.handle([self.message('If your request has been received and is being reviewed, wait.'),
                       self.message('Can you rate our service? We found your data in our system and deleted it.')])
        self.assertEqual((r['needs_owner'],self.state()),(2,'smtp_accepted'))

    def test_information_and_denial_go_to_manual_review(self):
        from privacy_guardian.reply_sort import notes
        for body,kind in (('Additional information required to locate your record.','more_info'),('Request denied for this record.','denied')):
            with self.subTest(body=body):
                self.setUp()
                r=self.handle([self.message(body)])
                self.assertEqual((r['recorded'],self.state()),(1,'manual_review'))
                self.assertEqual(list(notes(self.c.delivery).values()),[{'kind':kind,'current':True}])

    def test_unclear_replies_go_to_the_owner(self):
        r=self.handle([self.message('If you have questions, the request is not complete yet.'),self.message('Thanks for writing to us. Regards.')])
        self.assertEqual((r['recorded'],r['needs_owner']),(0,2));self.assertEqual(self.state(),'smtp_accepted')

    def test_spoofed_or_unauthenticated_senders_change_nothing(self):
        lower='mx.google.com; dmarc=pass header.from=apollo.io'
        cases=[self.message('Deletion completed.',auth=None),
               self.message('Deletion completed.',auth='mx.google.com; dmarc=fail header.from=apollo.io'),
               self.message('Deletion completed.',auth='mx.google.com; dmarc=pass header.from=apollo.io.evil.invalid'),
               self.message('Deletion completed.',auth='evil.invalid; dmarc=pass header.from=apollo.io'),
               # Forged header below Gmail's own result: only the topmost one counts.
               self.message('Deletion completed.',auth='mx.google.com; dmarc=none header.from=apollo.io',extra_auth=lower)]
        r=self.handle(cases)
        self.assertEqual((r['recorded'],r['needs_owner']),(0,5));self.assertEqual(self.state(),'smtp_accepted')
        self.assertTrue(all(f['action']=='owner_unauthenticated' for f in inbox_auto.findings(self.c.delivery)))
        r=self.handle([self.message('Deletion completed.',sender='privacy@apollo-io.invalid')])
        self.assertEqual(r['checked'],0)  # wrong sender domain never correlates

    def test_same_message_is_handled_once(self):
        raw=self.message('Your request is being processed.')
        self.handle([raw]);r=self.handle([raw])
        self.assertEqual((r['checked'],r['already_seen']),(0,1))

    def test_pause_stops_everything(self):
        self.handle([]);set_paused(self.root,True,confirmed=True)
        r=self.handle([self.message('Deletion completed.')])
        self.assertEqual(r['status'],'unavailable');self.assertEqual(self.state(),'smtp_accepted')

    def test_confirmation_links_without_reviewed_route_go_to_owner(self):
        r=self.handle([self.message('Please verify your email: https://apollo.io/confirm/abc')])
        self.assertEqual((r['links_opened'],r['needs_owner']),(0,1));self.assertEqual(self.opened,[])
        self.assertFalse(any('confirmation_host' in p for p in PROCEDURES.values()))

    def test_reviewed_confirmation_link_opened_once_and_lookalikes_refused(self):
        route=dict(PROCEDURES['apollo-privacy'],confirmation_host='privacy.apollo.io',confirmation_path='/confirm')
        with mock.patch.dict(PROCEDURES,{'apollo-privacy':route}):
            bad=['https://privacy.apollo.io.evil.invalid/confirm/x','http://privacy.apollo.io/confirm/x','https://privacy.apollo.io/other/x',
                 'https://user@privacy.apollo.io/confirm/x','https://privacy.apollo.io/confirm/../x']
            r=self.handle([self.message('Please verify your email: '+u) for u in bad])
            self.assertEqual((r['links_opened'],r['needs_owner']),(0,5));self.assertEqual(self.opened,[])
            r=self.handle([self.message('Please verify your email address.',html='<a href="https://privacy.apollo.io/confirm/t1">Confirm</a>')])
            self.assertEqual(r['links_opened'],1);self.assertEqual(self.opened,['https://privacy.apollo.io/confirm/t1'])
            r=self.handle([self.message('Please verify your email address: https://privacy.apollo.io/confirm/t2 or https://privacy.apollo.io/confirm/t3')])
            self.assertEqual((r['links_opened'],r['needs_owner']),(0,1))  # more than one candidate link: owner decides
            r=self.handle([self.message('Please verify your email address now: https://privacy.apollo.io/confirm/t4')],opener=lambda u:302)
            self.assertEqual((r['links_opened'],r['needs_owner']),(0,1))  # a redirect is not followed

    def test_no_redirect_opener_refuses_redirects(self):
        import urllib.request
        h=inbox_auto._NoRedirect()
        self.assertIsNone(h.redirect_request(urllib.request.Request('https://a.invalid/'),None,302,'Found',{},'https://b.invalid/'))

    def test_status_and_database_hold_no_message_content(self):
        self.handle([self.message('Deletion completed for Fictional Inbox Person at inbox@example.invalid')])
        status=(self.root/inbox_auto.STATUS).read_bytes()
        for secret in (b'Fictional',b'inbox@example',b'apollo.io',b'mail@example'):self.assertNotIn(secret,status)
        db=(self.root/'delivery.db').read_bytes()
        for secret in (b'Fictional',b'inbox@example',b'Deletion completed',b'reply-'):self.assertNotIn(secret,db)
        self.assertIn('inbox_findings',validate_ledger(self.root/'delivery.db'))
        self.assertEqual(set(self.box.commands),{'fetch','uid'})

    def test_confirmation_review_is_scoped_and_does_not_change_delivery(self):
        messages=[self.message('Please verify your email: https://apollo.io/confirm/abc')]
        self.handle(messages)
        def pending():return inbox_auto.pending_reviews(self.c.delivery,self.v)
        item,=pending()
        self.assertEqual(item['action'],'owner_confirmation')
        self.assertNotIn('/confirm/',str(item))
        with self.assertRaises(ValueError):inbox_auto.mark_reviewed(self.c.delivery,self.v,item)
        inbox_auto.mark_reviewed(self.c.delivery,self.v,item,confirmed=True)
        with self.assertRaises(ValueError):inbox_auto.mark_reviewed(self.c.delivery,self.v,item,confirmed=True)
        self.assertEqual(self.handle(messages)['already_seen'],1)
        self.assertEqual(pending(),[]);self.assertEqual(self.state(),'smtp_accepted')
        self.assertEqual(self.opened,[])

    def test_revocation_hides_review_and_activity(self):
        self.handle([self.message('Please verify your email: https://apollo.io/confirm/abc')])
        item,=inbox_auto.pending_reviews(self.c.delivery,self.v)
        self.v.revoke(self.i)
        self.assertEqual(inbox_auto.pending_reviews(self.c.delivery,self.v),[])
        self.assertEqual(inbox_auto.findings(self.c.delivery,vault=self.v),[])
        with self.assertRaises(ValueError):inbox_auto.mark_reviewed(self.c.delivery,self.v,item,confirmed=True)

    def test_expired_confirmation_policy_never_opens(self):
        route=dict(PROCEDURES['apollo-privacy'],reviewed='2020-01-01',confirmation_host='privacy.apollo.io',confirmation_path='/confirm')
        with mock.patch.dict(PROCEDURES,{'apollo-privacy':route}):
            r=self.handle([self.message('Please verify your email: https://privacy.apollo.io/confirm/abc')])
        self.assertEqual((r['links_opened'],r['needs_owner']),(0,1));self.assertEqual(self.opened,[])

    def test_cap_per_run(self):
        msgs=[self.message('Thanks for writing. '+'x'*n) for n in range(inbox_auto.MAX_MESSAGES+3)]
        r=self.handle(msgs)
        self.assertEqual(r['checked'],inbox_auto.MAX_MESSAGES)
        second=self.handle(msgs)
        self.assertEqual((second['checked'],second['already_seen']),(3,inbox_auto.MAX_MESSAGES))
        self.assertEqual(self.handle(msgs)['checked'],0)
        with self.c.delivery.connect() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM inbox_findings').fetchone()[0],len(msgs))

if __name__=='__main__':unittest.main()
