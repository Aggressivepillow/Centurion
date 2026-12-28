"""End-to-end evidence checks with a fictional mailbox, listings and status transport."""
from datetime import timedelta
from unittest.mock import Mock
from privacy_guardian import check_back,listing_tracking,mail_evidence,recheck,reply_sort,today
from privacy_guardian.migration_inventory import validate_ledger
from tests import test_check_back as base

class Evidence(base.Setup):
    def test_outgoing_thread_copies_never_become_replies(self):
        req=self.email()
        conn=Mock(capabilities=(b'X-GM-EXT-1',))
        conn.list.return_value=('OK',[b'(\\Sent) "/" Sent',b'(\\All) "/" All'])
        conn.select.return_value=('OK',[b'5'])
        def header(uid,gid,sender):
            meta=f'1 (X-GM-MSGID {gid} UID {uid} BODY[HEADER]'.encode()
            raw=(f'From: {sender}\r\nReferences: <privacy-peoplelooker-com@example.invalid>\r\n'
                 'Message-ID: <same@example.invalid>\r\n\r\n').encode()
            return meta,raw
        alias='alias@peoplelooker.com'
        conn.fetch.side_effect=[
            ('OK',[header(1,101,alias)]),
            ('OK',[header(8,101,alias),header(9,102,'Me <SENDER@example.invalid>'),
                   header(1,103,'support@peoplelooker.com'),header(4,104,'mailer-daemon@example.invalid'),
                   header(5,105,'help@vendor.invalid')])]
        rows=mail_evidence.scan(conn,self.core.delivery,self.v,'sender@example.invalid',self.now,lambda:None)
        self.assertEqual([(r['uid'],r.get('review_only',False)) for r in rows],
                         [('1',False),('4',True),('5',True)])
        self.assertTrue(all(r['request_id']==req for r in rows))
        self.assertTrue(all('X-GM-MSGID' in call.args[1] for call in conn.fetch.call_args_list))

    def test_own_reply_without_sent_folder_or_gmail_id(self):
        self.email()
        conn=Mock(capabilities=('X-GM-EXT-1',))
        conn.list.return_value=('OK',[])
        conn.select.return_value=('OK',[b'1'])
        raw=b'From: sender@example.invalid\r\nIn-Reply-To: <privacy-peoplelooker-com@example.invalid>\r\n\r\n'
        conn.fetch.return_value=('OK',[(b'1 (UID 2 BODY[HEADER]',raw)])
        self.assertEqual(mail_evidence.scan(conn,self.core.delivery,self.v,'sender@example.invalid',self.now,lambda:None),[])

    def test_sent_archive_claim_observation_return(self):
        req=self.email('apollo-privacy',days=35)
        conn=Mock(capabilities=(b'X-GM-EXT-1',))
        conn.list.return_value=('OK',[b'(\\Sent) "/" "Sent Mail"',b'(\\All) "/" "All Mail"'])
        conn.select.return_value=('OK',[b'1'])
        def headers(s):return 'OK',[(b'1 (UID 8 BODY[HEADER]',(s+'\r\n\r\n').encode())]
        conn.fetch.side_effect=[headers('From: sender@example.invalid\r\nTo: privacy@apollo.io\r\nMessage-ID: <apollo-privacy@example.invalid>'),
                                headers('From: privacy@apollo.io\r\nIn-Reply-To: <apollo-privacy@example.invalid>')]
        result=mail_evidence.scan(conn,self.core.delivery,self.v,'sender@example.invalid',self.now,lambda:None)
        self.assertEqual(result[0]['request_id'],req)
        self.assertTrue(all(call.kwargs['readonly'] for call in conn.select.call_args_list))
        self.assertTrue(all('PEEK' in call.args[1] for call in conn.fetch.call_args_list))
        self.assertTrue(self.rows()['email:'+req]['request']['sent_copy'])
        i=self.page('apollo','https://www.apollo.io/person/fictional',days=36)
        reply_sort.record(self.core.delivery,self.v,self.request(req),'erasure',attested=True)
        self.assertEqual(self.rows(1)[i]['request']['status'],'Deletion claimed')
        self.assertEqual(today.standing(self.rows(1),{},{})['removed'],0)
        self.look(i,'gone',2)
        self.assertEqual(today.standing(self.rows(3),{},{})['removed'],1)
        self.look(i,'still',4)
        self.assertEqual(self.rows(4)[i]['listing'],check_back.BACK)
        validate_ledger(self.core.root/'delivery.db')
    def test_reference_only_queues_review_and_other_sent_copy_rejected(self):
        req=self.email()
        conn=Mock(capabilities=('X-GM-EXT-1',))
        conn.list.return_value=('OK',[b'(\\Sent) "/" Sent',b'(\\All) "/" All'])
        conn.select.return_value=('OK',[b'1'])
        head=b'From: vendor@example.invalid\r\nIn-Reply-To: <privacy-peoplelooker-com@example.invalid>\r\nMessage-ID: <privacy-peoplelooker-com@example.invalid>\r\n\r\n'
        conn.fetch.return_value=('OK',[(b'1 (UID 9 BODY[HEADER]',head)])
        result=mail_evidence.scan(conn,self.core.delivery,self.v,'sender@example.invalid',self.now,lambda:None)
        self.assertEqual(result,[dict(request_id=req,uid='9',classification='possible_reply',review_only=True)])
        self.assertFalse(mail_evidence.receipts(self.core.delivery))
    def test_manual_email_refusal_and_duplicate(self):
        pid='mylife-deletion'
        args=(pid,self.ago(7),self.ago(6),self.ago(5))
        self.core.operations.import_manual_email(*args,confirmed=True)
        with self.assertRaises(ValueError):self.core.operations.import_manual_email(*args,confirmed=True)
        def track(url):return listing_tracking.track(self.core,self.v,self.pid,'form',pid,url,confirmed=True)
        url='https://www.mylife.com/site/ob/init/ps-bgc.pubview?epid=fictional'
        i=track(url);self.assertEqual(i,track(url))
        with self.assertRaises(ValueError):track('https://example.invalid/a')
        recheck._table(self.core.delivery)
        with self.core.delivery.connect() as db:
            db.execute('INSERT INTO listing_rechecks(exposure_id,checked,result,http_status) VALUES(?,?,?,?)',(i,self.now.isoformat(),'unknown',403))
        row=self.rows()[i]
        self.assertTrue(row['request']['manual_email'] and row['blocked'] and row['now'])
        self.assertEqual(row['listing'],check_back.NOT_LOOKED)
        listing,=recheck.listings(*self.args)
        self.assertEqual((listing['last_result'],listing['manual_only'],listing['due']),('blocked',True,False))
        self.assertEqual(today.standing(self.rows(),{},{})['removed'],0)
        probe=Mock()
        recheck.run_with_vault(self.core.root,self.v,transport=probe,now=self.now+timedelta(days=60))
        probe.assert_not_called()
    def test_dedupe_multiple_pages_and_unlinked_recheck(self):
        self.email('apollo-privacy',days=35)
        ids=[self.page('apollo','https://www.apollo.io/person/'+n,days=36) for n in ('a','b')]
        self.assertEqual(sum(today.standing(self.rows(),{},{}).values()),1)
        self.look(ids[0],'gone')
        self.assertEqual(today.standing(self.rows(),{},{})['removed'],0)
        calls=[]
        result=recheck.run_with_vault(self.core.root,self.v,transport=lambda url:calls.append(url) or 404,now=self.now,sleep=lambda n:None)
        self.assertEqual(result['checked'],2)
        self.assertEqual(len(calls),2)
        self.assertEqual(today.standing(self.rows(),{},{})['removed'],0)
    def test_bounce_and_suppression(self):
        a=self.email();b=self.email('apollo-privacy')
        reply_sort.record(self.core.delivery,self.v,self.request(a),'bounced',attested=True)
        reply_sort.record(self.core.delivery,self.v,self.request(b),'suppression',attested=True)
        rows=self.rows(40)
        self.assertFalse(any(r['followup'] for r in rows.values()))
        self.assertEqual(today.standing(rows,{},{}),dict(needs=1,removed=0,claims=1,unsent=0,waiting=0))
