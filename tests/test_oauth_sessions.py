import tempfile
import unittest
import json
from pathlib import Path
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.oauth_store import OAuthStore
from privacy_guardian.oauth_sessions import enroll,enroll_app_password,reconnect_google,token_for_review,google_data,EnrollmentError
from privacy_guardian.mail_transport import connect,AppPassword
from privacy_guardian.google_oauth import SCOPES,TOKEN

class FakeMail:
    def __init__(self,*args,**kwargs):pass
    def authenticate(self,kind,callback):callback(b'');return 'OK',[]
    def select(self,box,readonly=False):assert readonly;return 'OK',[]
    def logout(self):pass

class Creds:
    token='synthetic-access-token'
    granted_scopes=SCOPES
    def to_json(self):return json.dumps({'token':self.token,'refresh_token':'synthetic-renewal-token','token_uri':TOKEN,'client_id':'demo.apps.googleusercontent.com','client_secret':'synthetic-client','scopes':SCOPES})

class Flow:
    def run_local_server(self,**kwargs):return Creds()

class LoginMail(FakeMail):
    logins=[]
    def authenticate(self,kind,callback):raise AssertionError('app passwords never use XOAUTH2')
    def login(self,user,password):self.logins.append((user,password));return 'OK',[]

class AppPasswordTests(unittest.TestCase):
    PASSWORD='abcd efgh ijkl mnop'  # fictional
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.v=Vault(self.root/'identity.vault',generate_key());self.s=OAuthStore(self.root,self.v);LoginMail.logins=[]
    def save(self,**kw):
        kw={'confirmed':True,'separate_mailbox':True,'mail_factory':LoginMail}|kw
        return enroll_app_password(self.s,'optout@example.invalid',self.PASSWORD,**kw)
    def test_both_approvals_are_needed(self):
        for kw in ({'confirmed':False},{'separate_mailbox':False}):
            with self.assertRaises(ValueError):self.save(**kw)
        self.assertIsNone(self.s.read('gmail'));self.assertEqual(LoginMail.logins,[])
    def test_saved_encrypted_and_used_with_login(self):
        self.save()
        self.assertNotIn(b'abcdefghijklmnop',(self.root/'oauth.vault').read_bytes())
        self.assertEqual(LoginMail.logins,[('optout@example.invalid','abcdefghijklmnop')])
        mailbox,token=token_for_review(self.s,'gmail',confirmed=True)
        self.assertIsInstance(token,AppPassword)
        with connect('gmail',mailbox,token,LoginMail):pass
        self.assertEqual(len(LoginMail.logins),2)
        with self.assertRaises(ValueError):reconnect_google(self.s,confirmed=True)
        with self.assertRaises(ValueError):self.save()
        self.s.disconnect('gmail');self.assertIsNone(self.s.read('gmail'))
    def test_rejected_password_is_not_saved_or_echoed(self):
        class Refused(LoginMail):
            def login(self,user,password):raise RuntimeError('refused '+password)
        with self.assertRaises(EnrollmentError) as cm:self.save(mail_factory=Refused)
        self.assertEqual(cm.exception.code,'PG-MAIL-05')
        self.assertNotIn('abcdefgh',str(cm.exception));self.assertIsNone(self.s.read('gmail'))
    def test_normal_password_is_refused_before_connecting(self):
        with self.assertRaises(ValueError):
            enroll_app_password(self.s,'optout@example.invalid','Fictional-password-1',confirmed=True,separate_mailbox=True,mail_factory=LoginMail)
        self.assertEqual(LoginMail.logins,[])
    def test_smtp_uses_login_only_for_app_passwords(self):
        from email.message import EmailMessage
        from privacy_guardian.outbound import smtp_send
        calls=[]
        class Smtp:
            def __init__(self,*a,**k):pass
            def __enter__(self):return self
            def __exit__(self,*a):return False
            def ehlo(self):pass
            def starttls(self,context):calls.append('tls')
            def login(self,user,password):calls.append(('login',user,password))
            def auth(self,*a,**k):calls.append('xoauth2')
            def send_message(self,*a,**k):return {}
        message=EmailMessage();message['To']='privacy@example.invalid'
        smtp_send('gmail','optout@example.invalid',AppPassword('abcdefghijklmnop'),message,factory=Smtp)
        smtp_send('gmail','optout@example.invalid','synthetic-access-token',message,factory=Smtp)
        self.assertEqual(calls,['tls',('login','optout@example.invalid','abcdefghijklmnop'),'tls','xoauth2'])

class AppPasswordWindowTests(unittest.TestCase):
    def test_connect_stays_off_until_the_separate_address_box_is_ticked(self):
        import tkinter as tk
        from tkinter import ttk
        from privacy_guardian import app_password_ui as ui
        try:w=tk.Tk()
        except tk.TclError:self.skipTest('no display')
        self.addCleanup(w.destroy);seen=[]
        def walk(node):
            for child in node.winfo_children():
                yield child;yield from walk(child)
        def drive():
            d,=[c for c in w.winfo_children() if isinstance(c,tk.Toplevel)]
            found=list(walk(d))
            button=next(c for c in found if isinstance(c,ttk.Button) and c.cget('text')=='Connect')
            seen.append(str(button.cget('state')))
            seen.append(any('WHOLE mailbox' in str(c.cget('text')) for c in found if isinstance(c,ttk.Label)))
            fields=[c for c in found if isinstance(c,ttk.Entry)]
            fields[0].insert(0,'optout@example.invalid');fields[1].insert(0,'abcd efgh ijkl mnop')
            seen.append(fields[1].cget('show'))
            next(c for c in found if isinstance(c,ttk.Checkbutton)).invoke();button.invoke()
        w.after(200,drive)
        self.assertEqual(ui.ask(w),('optout@example.invalid','abcd efgh ijkl mnop'))
        self.assertEqual(seen,['disabled',True,'*'])

class OAuthSessionTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.v=Vault(self.root/'identity.vault',generate_key())
        self.s=OAuthStore(self.root,self.v)
        self.config=self.root/'synthetic-config.json'
        self.config.write_text(json.dumps({'installed':{'client_id':'demo.apps.googleusercontent.com','client_secret':'synthetic-client','auth_uri':'https://accounts.google.com/o/oauth2/auth','token_uri':TOKEN}}))
    def enroll_google(self):
        return enroll(self.s,'gmail','mail@example.invalid',self.config,confirmed=True,google_factory=lambda *a,**k:Flow(),mail_factory=FakeMail)
    def test_encrypted_opt_in(self):
        with self.assertRaises(ValueError):enroll(self.s,'gmail','mail@example.invalid',self.config)
        self.assertTrue(self.enroll_google()['connected'])
        raw=(self.root/'oauth.vault').read_bytes()
        self.assertNotIn(b'synthetic-renewal-token',raw)
        self.assertNotIn(b'mail@example.invalid',raw)
        self.assertEqual(self.s.status(),{'gmail':True,'outlook':False})
        with self.assertRaises(ValueError):self.enroll_google()
    def test_refresh_and_disconnect(self):
        self.enroll_google()
        with self.assertRaises(ValueError):token_for_review(self.s,'gmail')
        mailbox,token=token_for_review(self.s,'gmail',confirmed=True,refresh_google=lambda d:('refreshed-token',dict(d,token='refreshed-token')))
        self.assertEqual((mailbox,token),('mail@example.invalid','refreshed-token'))
        self.assertEqual(self.s.read('gmail')[1]['credentials']['token'],'refreshed-token')
        self.s.disconnect('gmail')
        self.assertFalse(self.s.status()['gmail'])
        with self.assertRaises(ValueError):token_for_review(self.s,'gmail',confirmed=True)
    def test_reconnect_reuses_the_client_and_keeps_the_old_sign_in_until_it_works(self):
        from privacy_guardian.oauth_sessions import EnrollmentError
        with self.assertRaises(ValueError):reconnect_google(self.s,confirmed=True)
        self.enroll_google();before=self.s.read('gmail');self.config.unlink();seen=[]
        class Stopped:
            def run_local_server(self,**kwargs):raise RuntimeError('fictional cancel')
        class New(Creds):token='synthetic-new-token'
        class Works:
            def run_local_server(self,**kwargs):return New()
        def offline(*a,**k):raise OSError('fictional')
        with self.assertRaises(ValueError):reconnect_google(self.s)
        for flow,mail in ((Stopped,FakeMail),(Works,offline)):
            with self.assertRaises(EnrollmentError):reconnect_google(self.s,confirmed=True,google_factory=lambda *a,**k:flow(),mail_factory=mail)
            self.assertEqual(self.s.read('gmail'),before)
        reconnect_google(self.s,confirmed=True,google_factory=lambda config,**k:(seen.append(config),Works())[1],mail_factory=FakeMail)
        self.assertEqual(seen[0]['installed']['client_id'],'demo.apps.googleusercontent.com')
        saved=self.s.read('gmail')[1];self.assertEqual((saved['mailbox'],saved['credentials']['token']),('mail@example.invalid','synthetic-new-token'))
    def test_concurrent_disconnect(self):
        self.enroll_google()
        def refresh(d):
            self.s.disconnect('gmail')
            return 'refreshed-token',d
        with self.assertRaises(ValueError):token_for_review(self.s,'gmail',confirmed=True,refresh_google=refresh)
        self.assertFalse(self.s.status()['gmail'])
    def test_inspection_block(self):
        (self.root/'RECOVERY_REVIEW_REQUIRED').touch()
        with self.assertRaises(ValueError):self.s.status()
    def test_microsoft_cache(self):
        class Cache:
            def serialize(self):return '{"fake":"synthetic-ms-token"}'
            def deserialize(self,raw):assert 'synthetic-ms-token' in raw
        class App:
            def acquire_token_interactive(self,**kwargs):return {'access_token':'interactive'}
            def get_accounts(self,username):return [{'username':username}]
            def acquire_token_silent(self,scopes,account):return {'access_token':'synthetic-ms-token'}
        kwargs={'cache_factory':Cache,'app_factory':lambda *a:App()}
        enroll(self.s,'outlook','mail@example.invalid','00000000-0000-4000-8000-000000000001',confirmed=True,mail_factory=FakeMail,**kwargs)
        self.assertNotIn(b'synthetic-ms-token',(self.root/'oauth.vault').read_bytes())
        self.assertEqual(token_for_review(self.s,'outlook',confirmed=True,**kwargs),('mail@example.invalid','synthetic-ms-token'))

    def test_enrollment_error_codes_and_secret_redaction(self):
        from privacy_guardian.oauth_sessions import EnrollmentError
        import imaplib
        class Reject(FakeMail):
            def authenticate(self,*args):raise imaplib.IMAP4.error('sensitive server reply')
        class MissingRefresh(Creds):
            def to_json(self):return json.dumps({'token':'sensitive token'})
        class BadFlow:
            def run_local_server(self,**kwargs):raise RuntimeError('sensitive token')
        class NoRefresh:
            def run_local_server(self,**kwargs):return MissingRefresh()
        def network(*a,**k):raise OSError('sensitive network details')
        for flow,mail,code in [(BadFlow,FakeMail,'PG-MAIL-01'),(NoRefresh,FakeMail,'PG-MAIL-02'),(Flow,network,'PG-MAIL-03'),(Flow,Reject,'PG-MAIL-04')]:
            with self.subTest(code=code):
                with self.assertRaises(EnrollmentError) as cm:
                    enroll(self.s,'gmail','mail@example.invalid',self.config,confirmed=True,google_factory=lambda *a,**k:flow(),mail_factory=mail)
                self.assertEqual(cm.exception.code,code)
                self.assertNotIn('sensitive',str(cm.exception))
                self.assertFalse(self.s.status()['gmail'])
        def fail_write(*a,**k):raise OSError('sensitive disk details')
        self.s.write=fail_write
        with self.assertRaises(EnrollmentError) as cm:self.enroll_google()
        self.assertEqual(cm.exception.code,'PG-MAIL-06')
        self.assertFalse(self.s.status()['gmail'])
