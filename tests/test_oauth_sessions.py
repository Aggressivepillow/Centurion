import tempfile
import unittest
import json
from pathlib import Path
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.oauth_store import OAuthStore
from privacy_guardian.oauth_sessions import enroll,reconnect_google,token_for_review,google_data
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
