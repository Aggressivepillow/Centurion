import tempfile
import unittest
from pathlib import Path
from datetime import date,datetime,timedelta,timezone
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.outbound import DeliveryLedger,send_approved,build_request,procedure,smtp_send
from privacy_guardian.monitor import status

class OutboundTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic Person','emails':'person@example.invalid','phones':'5555550100'},'self')
        self.l=DeliveryLedger(self.root/'delivery.db')
        self.d=date(2026,12,13)
        self.sent=[]
    def send(self,approve=lambda _:True,transport=None):
        return send_approved(self.v,self.l,self.i,'traackr-influencer','gmail','sender@example.invalid','test-token',approve=approve,dedicated_confirmed=True,transport=transport or (lambda *args:self.sent.append(args)),today=self.d)
    def test_cancel(self):
        self.assertEqual(self.send(lambda _:False)['state'],'cancelled')
        self.assertEqual(self.l.list(),[])
        self.assertEqual(self.sent,[])
    def test_accepted_and_duplicate(self):
        self.assertEqual(self.send()['state'],'smtp_accepted')
        self.assertEqual(len(self.sent),1)
        with self.assertRaises(ValueError):self.send()
        self.assertEqual(len(self.sent),1)
        self.assertNotIn(b'person@example.invalid',(self.root/'delivery.db').read_bytes())
    def test_uncertain(self):
        def fail(*a):raise OSError('connection lost')
        self.assertEqual(self.send(transport=fail)['state'],'delivery_uncertain')
        with self.assertRaises(ValueError):self.send()
        self.assertEqual(status(self.root)['delivery_review'],1)
    def test_revoke_during_approval(self):
        def revoke(_):self.v.revoke(self.i);return True
        with self.assertRaises(ValueError):self.send(revoke)
        self.assertEqual(self.sent,[])
    def test_minimization_and_stale(self):
        msg=build_request(self.v,self.i,'traackr-influencer','sender@example.invalid',today=self.d)
        self.assertEqual(str(msg['To']),'datarequest@traackr.com')
        self.assertNotIn('5555550100',msg.get_content())
        with self.assertRaises(ValueError):procedure('traackr-influencer',date(2027,4,1))
    def test_due(self):
        now=datetime(2026,12,13,tzinfo=timezone.utc)
        i=self.l.reserve(self.i,'traackr-influencer',now)
        self.assertEqual(len(self.l.due(now)),1)
        self.l.finish(i,'smtp_accepted',now)
        self.assertEqual(self.l.due(now),[])
        self.assertEqual(len(self.l.due(now+timedelta(days=14))),1)
    def test_smtp_tls(self):
        msg=build_request(self.v,self.i,'traackr-influencer','sender@example.invalid',today=self.d)
        seen=[]
        class Fake:
            def __init__(self,host,port,timeout):seen.append((host,port))
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def ehlo(self):seen.append('ehlo')
            def starttls(self,context):assert context.check_hostname;seen.append('tls')
            def auth(self,mechanism,callback,initial_response_ok):assert mechanism=='XOAUTH2';assert 'Bearer test-token' in callback();seen.append('auth')
            def send_message(self,message,from_addr,to_addrs):assert to_addrs==['datarequest@traackr.com'];seen.append('send');return {}
        smtp_send('gmail','sender@example.invalid','test-token',msg,factory=Fake)
        self.assertEqual(seen,[('smtp.gmail.com',587),'ehlo','tls','ehlo','auth','send'])

    def test_literal_approval_and_credential_callback_revocation(self):
        self.assertEqual(self.send(lambda _:1)['state'],'cancelled')
        self.assertEqual(self.l.list(),[])
        def send(**kw):
            return send_approved(self.v,self.l,self.i,'traackr-influencer','gmail','sender@example.invalid','test-token',approve=lambda _:True,transport=lambda *a:self.fail('Unexpected disclosure'),today=self.d,**kw)
        with self.assertRaises(ValueError):send(dedicated_confirmed=1)
        with self.assertRaises(ValueError):send(dedicated_confirmed=True,credential_guard=lambda:self.v.revoke(self.i))
        self.assertEqual(self.l.list(),[])

    def test_credential_callback_pause(self):
        from privacy_guardian.controls import set_paused
        with self.assertRaises(ValueError):
            send_approved(self.v,self.l,self.i,'traackr-influencer','gmail','sender@example.invalid','test-token',approve=lambda _:True,dedicated_confirmed=True,credential_guard=lambda:set_paused(self.root,True,confirmed=True),transport=lambda *a:self.fail('Unexpected disclosure'),today=self.d)
        self.assertEqual(self.l.list(),[])
