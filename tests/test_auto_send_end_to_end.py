"""The whole automatic email path against a simulated mail server on this computer: real TLS and SMTP client code, the
real Google client where installed (the Windows app; a stand-in elsewhere), fictional data, no outside network. Checks what is sent, to whom, how often, and what is left on disk."""
import base64
import importlib.util
import contextlib
import ipaddress
import json
import socket
import ssl
import tempfile
import threading
import unittest
from datetime import datetime,timedelta,timezone
from email import message_from_bytes,policy
from pathlib import Path
from unittest import mock
from cryptography import x509
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from privacy_guardian import auto_send,outbound
from privacy_guardian.controls import set_paused
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.google_oauth import SCOPES,TOKEN
from privacy_guardian.oauth_store import OAuthStore
from privacy_guardian.service_credentials import enroll as enroll_key
from tests.test_service_review import Fake

GOOGLE=importlib.util.find_spec('google') is not None and importlib.util.find_spec('google.auth') is not None
REAL_SMTP=outbound.smtplib.SMTP;REAL_CONTEXT=ssl.create_default_context
MAILBOX='sender@example.invalid';ACCESS='fictional-access-token';REFRESH='fictional-refresh-token'

class MailServer:
    """One fault at a time: no_tls, auth, recipient, or drop (closes after taking the message)."""
    def __init__(self,folder,fault=None):
        key=ec.generate_private_key(ec.SECP256R1());name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'localhost')]);now=datetime.now(timezone.utc)
        cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(1)
              .not_valid_before(now-timedelta(days=1)).not_valid_after(now+timedelta(days=1))
              .add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost'),x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]),False)
              .add_extension(x509.BasicConstraints(ca=True,path_length=None),True).sign(key,hashes.SHA256()))
        self.pem=Path(folder)/'server.pem'
        self.pem.write_bytes(cert.public_bytes(serialization.Encoding.PEM)+key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
        self.context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);self.context.load_cert_chain(self.pem)
        self.fault=fault;self.open=None;self.messages=[];self.recipients=[];self.auth=[];self.plain=[]
        self.socket=socket.create_server(('127.0.0.1',0));self.port=self.socket.getsockname()[1]
        threading.Thread(target=self.serve,daemon=True).start()
    def close(self):self.socket.close()
    def serve(self):
        while True:
            try:conn,_=self.socket.accept()
            except OSError:return
            conn.settimeout(10)
            try:self.session(conn)
            except (OSError,ValueError):pass
            finally:
                for c in (self.open,conn):
                    if c is not None:c.close()
                self.open=None
    def session(self,conn):
        secure=False;f=conn.makefile('rwb')
        def say(text):f.write(text.encode()+b'\r\n');f.flush()
        say('220 simulated')
        while line:=f.readline():
            text=line.decode().strip();word=text.split(' ')[0].upper()
            if not secure:self.plain.append(text)
            if word=='EHLO':
                more=['AUTH XOAUTH2'] if secure else [] if self.fault=='no_tls' else ['STARTTLS']
                say('250-localhost') if more else None
                say('250 '+(more[0] if more else 'localhost'))
            elif word=='STARTTLS':
                say('220 go');conn=self.context.wrap_socket(conn,server_side=True);self.open=conn;f=conn.makefile('rwb');secure=True
            elif word=='AUTH':
                self.auth.append(base64.b64decode(text.split(' ')[2]).decode())
                if self.fault=='auth':
                    say('334 '+base64.b64encode(b'{"status":"400"}').decode());f.readline();say('535 rejected')
                else:say('235 ok')
            elif word=='RCPT':
                self.recipients.append(text[8:])
                say('550 unknown' if self.fault=='recipient' else '250 ok')
            elif word=='DATA':
                say('354 go');body=b''
                while (part:=f.readline())!=b'.\r\n':
                    if not part:return
                    body+=part[1:] if part.startswith(b'..') else part
                self.messages.append(message_from_bytes(body,policy=policy.default))
                if self.fault=='drop':return
                say('250 ok')
            elif word=='QUIT':say('221 bye');return
            else:say('250 ok')

class GoogleReply:
    def __init__(self,status,data):self.status=status;self.data=json.dumps(data).encode();self.headers={}

class EndToEndTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);base=Path(t.name).resolve()
        self.outside=base/'server';self.outside.mkdir();self.root=base/'data'
        self.c=DesktopCore(self.root);self.secret='synthetic-end-to-end-passphrase';self.v=self.c.initialize_vault(self.secret)
        self.i=self.v.put({'legal_name':'Fictional Zoë End','emails':'person@example.invalid','phones':'5555550199',
                           'addresses':['77 Hidden Street, Example City, TX 75001']},'self')
        self.now=datetime.now(timezone.utc).replace(microsecond=0)
        self.store=OAuthStore(self.root,self.v)
        self.store.write('gmail',{'mailbox':MAILBOX,'credentials':{'token':'old-token','refresh_token':REFRESH,'token_uri':TOKEN,'scopes':SCOPES,
            'client_id':'fictional.apps.googleusercontent.com','client_secret':'fictional-client-secret','expiry':(self.now-timedelta(days=1)).replace(tzinfo=None).isoformat()+'Z'}})
        enroll_key(self.root,self.secret,confirmed=True,now=self.now-timedelta(minutes=1),backend=Fake)
        self.google=GoogleReply(200,{'access_token':ACCESS,'expires_in':3599,'scope':SCOPES[0],'token_type':'Bearer'});self.shown=[]
    def server(self,fault=None):
        s=MailServer(self.outside,fault);self.addCleanup(s.close);return s
    def grant(self,*pids):
        rows={r['procedure_id']:r for r in auto_send.initial_candidates(self.root,self.v,self.c.delivery,self.store,self.i)}
        pids=pids or tuple(rows)
        auto_send.grant_initial(self.root,self.v,self.c.delivery,self.store,self.i,{p:rows[p]['digest'] for p in pids},confirmed=True,now=self.now)
        return {p:rows[p]['message'] for p in pids}
    def run_once(self,server,*,trusted=True,show=None):
        def smtp(host,port,timeout):
            self.assertEqual((host,port),('smtp.gmail.com',587))
            return REAL_SMTP('localhost',server.port,timeout=timeout)
        context=lambda:REAL_CONTEXT(cafile=str(server.pem)) if trusted else REAL_CONTEXT()
        def stand_in(data):
            if self.google.status!=200:raise ValueError('sign-in ended')
            return json.loads(self.google.data)['access_token'],data
        google=mock.patch('google.auth.transport.requests.Request',return_value=lambda **k:self.google) if GOOGLE else contextlib.nullcontext()
        with mock.patch.object(outbound.smtplib,'SMTP',smtp),mock.patch.object(outbound.ssl,'create_default_context',context),\
             google:
            return auto_send.run_once(self.root,backend=Fake,refresh_google=None if GOOGLE else stand_in,clock=lambda:datetime.now(timezone.utc),show=show or self.shown.append)
    def pending(self):return [a['procedure_id'] for a in auto_send.pending(self.root,self.v)]
    def states(self):return [r['state'] for r in self.c.delivery.list()]

    def test_one_included_email_is_the_only_one_sent(self):
        s=self.server();expected=self.grant('privacy-pipl-com')['privacy-pipl-com'];r=self.run_once(s)
        self.assertEqual((r['status'],r['sent']),('ok',1),r)
        m,=s.messages
        self.assertEqual(s.recipients,['<privacy@pipl.com>'])
        self.assertEqual([str(m[h]) for h in ('From','To','Subject')],[str(expected[h]) for h in ('From','To','Subject')])
        self.assertEqual(m.get_content().replace('\r\n','\n'),expected.get_content())
        self.assertIn('Zoë',m.get_content());self.assertIn('Example City, TX',m.get_content())
        for private in ('Hidden Street','75001','5555550199'):self.assertNotIn(private,m.as_string())
        self.assertEqual(s.auth,['user='+MAILBOX+'\x01auth=Bearer '+ACCESS+'\x01\x01'])
        self.assertNotIn('AUTH',' '.join(s.plain))
        self.assertEqual(self.run_once(s)['sent'],0);self.assertEqual(len(s.messages),1)

    def test_three_a_day_even_when_run_again(self):
        s=self.server();self.grant()
        self.assertEqual([self.run_once(s)['sent'] for _ in range(3)],[3,0,0])
        self.assertEqual(len(s.messages),3);self.assertEqual(len(set(s.recipients)),3)
        self.assertEqual(len(self.pending()),len(auto_send.DESTINATIONS)-3)

    def test_failures_before_handover_keep_the_approval_and_can_recover(self):
        for fault,trusted in (('auth',True),('no_tls',True),(None,False)):
            with self.subTest(fault=fault,trusted=trusted):
                s=self.server(fault);self.grant('privacy-pipl-com','apollo-privacy');r=self.run_once(s,trusted=trusted)
                self.assertEqual((r['problem'],r['sent'],r['uncertain'],r['skipped']),('mail_server',0,0,0))
                self.assertEqual((s.messages,s.recipients,self.states()),([],[],[]))
                self.assertEqual(sorted(self.pending()),['apollo-privacy','privacy-pipl-com'])
                if fault!='auth':self.assertEqual(s.auth,[])
        s=self.server();self.assertEqual(self.run_once(s)['sent'],2);self.assertEqual(len(s.messages),2)

    def test_ended_google_sign_in_keeps_the_approval(self):
        s=self.server();self.grant('privacy-pipl-com');good=self.google
        self.google=GoogleReply(400,{'error':'invalid_grant','error_description':'Token has been expired or revoked.'})
        r=self.run_once(s);self.assertEqual((r['problem'],r['sent']),('sign_in',0));self.assertEqual(s.auth,[])
        self.assertIn('Gmail sign-in failed',self.shown[-1]);self.assertEqual(self.pending(),['privacy-pipl-com'])
        self.google=good;self.assertEqual(self.run_once(s)['sent'],1)

    def test_lost_connection_after_handover_is_never_repeated(self):
        for fault in ('drop','recipient'):
            with self.subTest(fault=fault):
                s=self.server(fault);first,second=('privacy-pipl-com','apollo-privacy') if fault=='drop' else ('privacy-clay-com','privacy-snov-io')
                self.grant(first,second);before=len(self.states());r=self.run_once(s)
                self.assertEqual((r['sent'],r['uncertain']),(0,1));self.assertEqual(len(s.recipients),1)
                self.assertEqual(self.states()[before:],['delivery_uncertain']);self.assertEqual(len(self.pending()),1)
                auto_send.revoke(self.root,self.v,confirmed=True)
                used={x['procedure_id'] for x in self.c.delivery.list()}
                offered={x['procedure_id'] for x in auto_send.initial_candidates(self.root,self.v,self.c.delivery,self.store,self.i)}
                self.assertFalse(used&offered)

    def test_crash_after_sending_never_repeats(self):
        s=self.server();self.grant('privacy-pipl-com')
        with mock.patch.object(outbound.DeliveryLedger,'finish',side_effect=KeyboardInterrupt),self.assertRaises(KeyboardInterrupt):self.run_once(s)
        self.assertEqual((len(s.messages),self.states(),self.pending()),(1,['reserved'],['privacy-pipl-com']))
        self.assertEqual(self.run_once(s)['sent'],0);self.assertEqual(len(s.messages),1);self.assertEqual(self.pending(),[])

    def next(self,server,**kwargs):
        def smtp(host,port,timeout):return REAL_SMTP('localhost',server.port,timeout=timeout)
        with mock.patch.object(outbound.smtplib,'SMTP',smtp),mock.patch.object(outbound.ssl,'create_default_context',lambda:REAL_CONTEXT(cafile=str(server.pem))):
            return auto_send.send_next(self.root,self.v,confirmed=True,refresh_google=lambda d:(ACCESS,d),**kwargs)

    def test_send_all_needs_a_first_accepted_email_and_consent(self):
        s=self.server();self.grant('privacy-pipl-com','apollo-privacy')
        with self.assertRaises(ValueError):self.next(s)
        with self.assertRaises(ValueError):auto_send.send_next(self.root,self.v)
        i=self.c.delivery.reserve(self.i,'privacy-clay-com');self.c.delivery.finish(i,'delivery_uncertain')
        with self.assertRaises(ValueError):self.next(s)  # an uncertain send proves nothing
        self.assertEqual(s.messages,[])

    def test_send_all_sends_each_approved_email_once(self):
        s=self.server();self.grant();self.assertEqual(self.run_once(s)['sent'],3)
        with mock.patch.object(auto_send,'MANUAL_PER_DAY',len(auto_send.DESTINATIONS)):  # there are more companies than one day allows
            while self.pending():self.assertEqual(self.next(s)['sent'],1)
            self.assertEqual(self.next(s)['sent'],0)
        self.assertEqual(sorted(s.recipients),sorted('<'+x+'>' for x in auto_send.DESTINATIONS.values()))

    def test_records_email_goes_only_to_companies_that_match_by_email(self):
        s=self.server();self.grant('privacy-pipl-com','apollo-privacy')
        set_paused(self.root,True,confirmed=True)
        self.v.edit_profile_fields(self.i,{'records_email':['usual@example.invalid']},confirmed=True,same_subject=True,expected=self.v.get(self.i))
        set_paused(self.root,False,confirmed=True)
        # The earlier Apollo approval does not cover the changed letter; Pipl's letter is the same.
        r=self.run_once(s);self.assertEqual((r['sent'],r['skipped']),(1,1));self.assertEqual(s.recipients,['<privacy@pipl.com>'])
        rows={x['procedure_id']:x['message'] for x in auto_send.initial_candidates(self.root,self.v,self.c.delivery,self.store,self.i)}
        self.assertEqual({p for p,m in rows.items() if 'usual@example.invalid' in m.get_content()},set(outbound.BY_EMAIL))
        self.assertTrue(outbound.BY_EMAIL<=set(auto_send.DESTINATIONS))
        for m in rows.values():self.assertNotIn('usual@',str(m['From'])+str(m['To']))

    def test_approval_for_a_company_taken_off_the_list_is_never_sent(self):
        s=self.server();self.grant('privacy-pipl-com','apollo-privacy')
        with mock.patch.dict(auto_send.DESTINATIONS):
            del auto_send.DESTINATIONS['privacy-pipl-com']
            self.assertEqual(self.pending(),['apollo-privacy']);self.assertEqual(auto_send.waiting(self.root),1)
            r=self.run_once(s);self.assertEqual((r['sent'],r['skipped']),(1,1))
        self.assertEqual(s.recipients,['<privacy@apollo.io>'])

    def test_send_all_cap_counts_earlier_emails_and_leaves_the_daily_limit(self):
        s=self.server();self.grant();self.run_once(s)
        with mock.patch.object(auto_send,'MANUAL_PER_DAY',5):self.assertEqual([self.next(s)['sent'] for _ in range(3)],[1,1,0])
        self.assertEqual(self.run_once(s)['sent'],0);self.assertEqual(len(s.messages),5)

    def test_result_is_saved_before_the_reminder_opens(self):
        s=self.server();self.grant('privacy-pipl-com');seen=[]
        self.run_once(s,show=lambda text:seen.append(json.loads((self.root/auto_send.STATUS).read_text())['sent']))
        self.assertEqual(seen,[1])

    def test_nothing_private_is_left_readable(self):
        s=self.server();self.grant('privacy-pipl-com','apollo-privacy');self.run_once(s)
        secrets=[x.encode() for x in ('Zoë','Fictional','Hidden Street','Example City','person@example.invalid',MAILBOX,'5555550199',ACCESS,REFRESH,'old-token','fictional-client-secret')]
        files=[p for p in self.root.rglob('*') if p.is_file()];self.assertGreater(len(files),4)
        for p in files:
            raw=p.read_bytes()
            for secret in secrets:self.assertNotIn(secret,raw,p.name)
        self.assertEqual([p.name for p in files if p.suffix=='.tmp'],[])
        for secret in secrets:self.assertNotIn(secret.decode(),' '.join(self.shown))

    def test_only_an_unsent_new_reservation_can_be_released(self):
        ledger=self.c.delivery;i=ledger.reserve(self.i,'apollo-privacy');ledger.finish(i,'delivery_uncertain')
        with self.assertRaises(ValueError):ledger.release(i)
        self.assertEqual(self.states(),['delivery_uncertain'])

if __name__=='__main__':unittest.main()
