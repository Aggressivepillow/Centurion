import tempfile
import unittest
from pathlib import Path
from datetime import date
from cryptography.exceptions import InvalidTag
from privacy_guardian.local_keys import create,unlock
from privacy_guardian.vault import Vault
from privacy_guardian.mail_transport import mailbox_review,xoauth2
from privacy_guardian.playwright_assist import prefill,select_email,same_page
from privacy_guardian.browser_assist import reviewed_url

class FakeIMAP:
    def __init__(self,*args,**kwargs):
        self.args=args;self.kwargs=kwargs;self.closed=False
    def authenticate(self,kind,callback):
        self.kind=kind;self.auth=callback(b'');self.second=callback(b'error')
        return 'OK',[]
    def select(self,box,readonly=False):
        self.readonly=readonly
        return 'OK',[b'3']
    def status(self,*args): return 'OK',[b'INBOX (MESSAGES 3)']
    def fetch(self,sequence,query):
        self.query=query;self.sequence=sequence
        return 'OK',[(b'3 (UID 17 BODY[HEADER.FIELDS] {80}',b'From: privacy@demo.invalid\r\nSubject: Request received\r\nDate: Sun, 13 Dec 2026 12:00:00 +0000\r\n\r\n'),b')']
    def logout(self): self.closed=True

class Field:
    def __init__(self,value=''):self.value=value
    def is_editable(self):return True
    def input_value(self):return self.value
    def fill(self,value,timeout):self.value=value
class Locator:
    def __init__(self,n=1):self.n=n;self.first=Field()
    def count(self):return self.n
    def unique(self):
        if self.n!=1:raise ValueError('Strict locator requires one field')
        return self.first
    def is_editable(self):return self.unique().is_editable()
    def input_value(self):return self.unique().input_value()
    def fill(self,value,timeout):self.unique().fill(value,timeout)
    def evaluate(self,script,timeout):
        if self.n!=1:raise ValueError('Strict locator is ambiguous')
        return self.form
class Page:
    def __init__(self,url,n=1):
        self.url=url;self.fields=Locator(n)
        self.fields.form={'action':url,'method':'post','target':'','overrides':False}
    def locator(self,selector):return self.fields

class LocalIntegrationTests(unittest.TestCase):
    def test_key_wrap_and_revocation(self):
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/'identity.key'
            key=create(path,'synthetic-passphrase-only')
            self.assertNotIn(key,path.read_bytes())
            self.assertEqual(unlock(path,'synthetic-passphrase-only'),key)
            with self.assertRaises(InvalidTag): unlock(path,'different-passphrase')
            v=Vault(Path(t)/'v.vault',key)
            i=v.put({'legal_name':'Synthetic','emails':'a@example.invalid'},'self')
            self.assertEqual(v.list_profiles(),[i])
            self.assertEqual(select_email(v.get(i)),'a@example.invalid')
            v.revoke(i)
            with self.assertRaises(ValueError): select_email(v.get(i))
    def test_mail_transport(self):
        instances=[]
        def factory(*args,**kwargs):
            x=FakeIMAP(*args,**kwargs);instances.append(x);return x
        rows=mailbox_review('gmail','a@example.invalid','synthetic-token',dedicated_confirmed=True,limit=2,factory=factory)
        x=instances[0]
        self.assertEqual(x.args,('imap.gmail.com',993))
        self.assertTrue(x.kwargs['ssl_context'].check_hostname)
        self.assertTrue(x.readonly)
        self.assertIn('BODY.PEEK',x.query)
        self.assertEqual(x.sequence,'2:3')
        self.assertEqual(x.second,b'')
        self.assertTrue(x.closed)
        self.assertFalse(rows[0]['sender_verified'])
        self.assertEqual(rows[0]['uid'],'17')
    def test_mail_refusals(self):
        with self.assertRaises(ValueError):mailbox_review('gmail','a@example.invalid','token')
        with self.assertRaises(ValueError):xoauth2('a@example.invalid','bad\x01token')
        with self.assertRaises(ValueError):mailbox_review('other','a@example.invalid','token',dedicated_confirmed=True)
    def test_browser_prefill(self):
        url=reviewed_url('epsilon-dms',date(2026,12,13))
        page=Page(url)
        self.assertEqual(prefill(page,url,'a@example.invalid',confirmed=True),'prefilled_not_submitted')
        self.assertEqual(page.fields.first.value,'a@example.invalid')
        with self.assertRaises(ValueError):prefill(Page(url,2),url,'a@example.invalid',confirmed=True)
        with self.assertRaises(ValueError):prefill(Page(url),url,'a@example.invalid')
        self.assertFalse(same_page('https://www.epsilon.com.evil.invalid/us/privacy/dms/opt-out/email',url))
        self.assertFalse(same_page(url+'?next=other',url))
    def test_nonself_block(self):
        with self.assertRaises(ValueError):select_email({'authorization':'explicit_subject_consent','attributes':{'emails':'a@example.invalid'}})
