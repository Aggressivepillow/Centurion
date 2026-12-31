"""Synthetic message routing and per-listing checks. Never touches a real mailbox or website."""
from datetime import timedelta
from email import policy
from email.parser import BytesParser
from unittest.mock import Mock,MagicMock,patch
from privacy_guardian import inbox_auto,mail_routes,mail_evidence,listing_tracking,recheck,listing_probe,today
from tests.test_check_back import Setup

class Routes(Setup):
    def test_verified_siblings_and_missing_reference(self):
        domains=['infotracer.com','recordsfinder.com','staterecords.org']
        pids=['privacy-'+d.replace('.','-') for d in domains]
        ids=[self.email(pid) for pid in pids]
        conn=Mock(capabilities=('X-GM-EXT-1',))
        conn.list.return_value=('OK',[b'(\\Sent) "/" Sent',b'(\\All) "/" All'])
        conn.select.return_value=('OK',[b'3'])
        def message(uid,sender,other):
            return (f'1 (UID {uid} BODY[HEADER]'.encode(),
                    f'From: {sender}\r\nDate: Wed, 23 Dec 2026 15:15:05 +0000\r\n{other}\r\n\r\n'.encode())
        sent=[message(n+1,'sender@example.invalid','To: '+mail_evidence.PROCEDURES[pid]['recipient']+
                      f'\r\nMessage-ID: <{pid}@example.invalid>') for n,pid in enumerate(pids)]
        def reply(n,account='test'):
            sender=mail_routes.HELP if n==1 else 'help@'+domains[n]
            ref='<relay@example.invalid>' if n==1 else f'<{pids[n]}@example.invalid>'
            return message(10+n,sender,f'In-Reply-To: {ref}\r\nSubject: [Request received]\r\nX-Zendesk-From-Account-Id: {account}')
        def scan(middle):
            conn.fetch.side_effect=[('OK',sent),('OK',[reply(0),middle,reply(2)])]
            return mail_evidence.scan(conn,self.core.delivery,self.v,'sender@example.invalid',self.now,lambda:None)
        self.assertEqual(len(scan(reply(1,'different'))),2)
        rows=scan(reply(1))
        self.assertEqual(len(rows),3)
        self.assertEqual(rows[-1]['request_id'],ids[1])
        self.assertTrue(rows[-1]['review_only'])
        self.assertEqual(rows[-1]['route'],'probable_receipt')
        msg=BytesParser(policy=policy.default).parsebytes(b'Authentication-Results: mx.google.com; dmarc=pass header.from=zendesk.com\r\n'+reply(1)[1])
        self.assertEqual(mail_routes.review(msg,rows[-1])[2],'owner_probable')
        self.assertEqual(self.request(ids[1])['state'],'smtp_accepted')

    def test_portal_provider_and_bounce_only_queue_once(self):
        from tests.test_inbox_auto import FakeMailbox
        provider=self.email('privacy-persistent-id')
        portal=self.email('privacy-circana-com')
        original=self.email('privacy-convergemarketing-com')
        def mail(sender,body):
            return (f'From: {sender}\r\nAuthentication-Results: mx.google.com; dmarc=pass header.from={sender.split("@")[1]}\r\n'+body).encode()
        messages=[mail('noreply@trustsuperset.com','\r\nPersistent.id erasure has been completed.'),
                  mail('privacy@iriworldwide.com','Content-Type: text/html\r\n\r\n<b>Circana</b> Confirm your email'),
                  mail('mailer-daemon@example.invalid','References: <routing@example.invalid>\r\nContent-Type: multipart/report; report-type=delivery-status; boundary=b\r\n\r\n--b\r\nContent-Type: message/delivery-status\r\n\r\nReporting-MTA: dns; example.invalid\r\n\r\nFinal-Recipient: rfc822; contact@convergemarketing.com\r\nAction: failed\r\nStatus: 5.4.1\r\n\r\n--b--\r\n')]
        class Gmail(FakeMailbox):
            capabilities=('X-GM-EXT-1',)
            def list(self):return 'OK',[b'(\\Sent) "/" Sent',b'(\\All) "/" All']
            def select(self,box,readonly=False):
                assert readonly
                self.sent=box==b'Sent'
                return 'OK',[b'1' if self.sent else b'3']
            def fetch(self,rng,query):
                if self.sent:return 'OK',[(b'1 (UID 7 BODY[HEADER]',b'From: sender@example.invalid\r\nTo: contact@convergemarketing.com\r\nMessage-ID: <routing@example.invalid>\r\n\r\n')]
                return super().fetch(rng,query)
        def run():
            return inbox_auto.run_with_vault(self.core.root,self.v,mail_factory=lambda *a,**k:Gmail(messages),
                       refresh_google=lambda x:('fresh',dict(x,token='fresh')),opener=lambda u:self.fail('opened'))
        self.assertEqual(run()['needs_owner'],3)
        self.assertEqual(run()['already_seen'],3)
        self.assertEqual({r['request_id']:r['action'] for r in inbox_auto.findings(self.core.delivery)},
                         {provider:'owner_provider',portal:'owner_confirmation',original:'owner_bounce'})
        self.assertTrue(all(self.request(i)['state']=='smtp_accepted' for i in (provider,portal,original)))
        for raw,candidate in [(messages[2],dict(route='report',recipient='other@example.invalid')),
                              (messages[0].replace(b'dmarc=pass',b'dmarc=fail'),dict(route='provider'))]:
            self.assertEqual(mail_routes.review(BytesParser(policy=policy.default).parsebytes(raw),candidate)[2],'owner_unauthenticated')

class Verification(Setup):
    def setUp(self):
        super().setUp()
        self.email()
        self.i=self.page()
        recheck.enable(self.core.root,self.v,confirmed=True)
    def allow(self,allow=True):
        listing_tracking.allow_checks(self.core,self.v,self.i,self.rows()[self.i]['data'],allow=allow,confirmed=True,now=self.now)
    def check(self,hours,code):
        return recheck.run_with_vault(self.core.root,self.v,now=self.now+timedelta(hours=hours),
                                      transport=lambda url:code,today=self.now.date())
    def test_two_separated_checks_and_return(self):
        self.assertEqual(self.check(0,404)['checked'],0)
        self.allow()
        self.assertEqual(self.check(0,404)['url_missing'],1)
        self.assertEqual(self.check(23,410)['checked'],0)
        self.assertEqual(self.check(24,410)['url_confirmed'],1)
        self.assertEqual(self.rows(1)[self.i]['url_evidence'],'url_confirmed')
        self.assertEqual(today.standing(self.rows(1),{},{}).get('removed',0),0)
        self.assertEqual(self.check(31*24,200)['possible_returns'],1)
        self.assertIsNone(self.rows(31)[self.i]['url_evidence'])
    def test_new_completion_claim_brings_forward_next_probe(self):
        self.allow()
        self.assertEqual(self.check(0,200)['checked'],1)
        self.assertEqual(self.check(1,200)['checked'],0)
        request,=self.core.delivery.list()
        self.core.delivery.review(request['id'],'completion_claimed',attested=True,
                                  now=self.now+timedelta(hours=1),vault=self.v)
        self.assertEqual(self.check(2,404)['url_missing'],1)
        self.assertEqual(self.check(25,410)['checked'],0)
        self.assertEqual(self.check(26,410)['url_confirmed'],1)
    def test_get_status_only_and_stale_route(self):
        self.allow()
        opener=MagicMock()
        response=opener.open.return_value.__enter__.return_value
        response.status=410
        with patch('privacy_guardian.listing_probe.build_opener',return_value=opener):
            args=(*self.args[:4],self.i)
            with self.assertRaises(ValueError):listing_probe.verify_status(*args,today=self.now.date()+timedelta(days=120))
            self.assertFalse(opener.open.called)
            result=listing_probe.verify_status(*args,today=self.now.date())
            self.assertEqual(opener.open.call_args.args[0].get_method(),'GET')
            response.read.assert_not_called()
            self.assertFalse(result['absence_established'])
    def test_redirect_reset_block_and_revocation(self):
        self.allow()
        self.assertEqual(self.check(0,404)['url_missing'],1)
        self.assertEqual(self.check(24,302)['unknown'],1)
        self.assertIsNone(self.rows(1)[self.i]['url_evidence'])
        self.assertEqual(self.check(31*24,410)['url_missing'],1)
        self.assertEqual(self.check(32*24,403)['unknown'],1)
        self.assertEqual(self.check(65*24,404)['checked'],0)
        self.assertTrue(self.rows(65)[self.i]['blocked'])
        self.allow(False)
        with self.assertRaises(ValueError):self.allow()
    def test_weak_identity_pause_and_stop(self):
        self.i=self.page(url='https://peoplelooker.com/another',sure=False)
        with self.assertRaises(ValueError):self.allow()
        self.i=self.page(url='https://peoplelooker.com/another-strong')
        self.allow()
        self.core.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):self.check(0,404)
        self.allow(False)
        self.core.set_paused(False,confirmed=True)
        self.assertEqual(self.check(48,404)['checked'],0)
