import tempfile
import unittest
from pathlib import Path
from datetime import date
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.oauth_store import OAuthStore
from privacy_guardian.google_oauth import SCOPES,TOKEN

class SavedSendTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root);self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic Person','emails':'subject@example.invalid'},'self')
        self.store=OAuthStore(self.root,self.v)
        self.store.write('gmail',{'mailbox':'mail@example.invalid','credentials':{'scopes':SCOPES,'token_uri':TOKEN,'token':'old-token'}})
        self.sent=[]
    def send(self,**kwargs):
        args={'procedure_id':'apollo-privacy','approve':lambda m:True,'confirmed':True,'today':date(2026,12,13),
              'refresh_google':lambda d:('fresh-token',dict(d,token='fresh-token')),
              'transport':lambda *a:self.sent.append(a)}|kwargs
        return self.c.send_saved_gmail(self.v,'initial',self.i,**args)
    def test_approved_send(self):
        self.assertEqual(self.send()['state'],'smtp_accepted')
        provider,sender,token,msg=self.sent[0]
        self.assertEqual((provider,sender,token),('gmail','mail@example.invalid','fresh-token'))
        self.assertEqual(str(msg['From']),sender)
        self.assertEqual(str(msg['To']),'privacy@apollo.io')
        with self.assertRaises(ValueError):self.send()
        self.assertEqual(len(self.sent),1)
    def test_cancel_and_explicit_consent(self):
        with self.assertRaises(ValueError):self.send(confirmed=False)
        self.assertEqual(self.send(approve=lambda m:False)['state'],'cancelled')
        self.assertEqual(self.c.delivery.list(),[])
        self.assertEqual(self.sent,[])
    def test_disconnect_during_approval(self):
        def approve(msg):self.store.disconnect('gmail');return True
        with self.assertRaises(ValueError):self.send(approve=approve)
        self.assertEqual(self.sent,[])
        self.assertEqual(self.c.delivery.list(),[])
    def test_replacement_during_approval(self):
        def approve(msg):
            rev,data=self.store.read('gmail')
            self.store.write('gmail',data,expected=rev)
            return True
        with self.assertRaises(ValueError):self.send(approve=approve)
        self.assertEqual(self.c.delivery.list(),[])
    def test_revoke_during_approval(self):
        def approve(msg):self.v.revoke(self.i);return True
        with self.assertRaises(ValueError):self.send(approve=approve)
        self.assertEqual(self.sent,[])
    def test_uncertain_no_retry(self):
        def fail(*a):raise OSError('synthetic')
        self.assertEqual(self.send(transport=fail)['state'],'delivery_uncertain')
        with self.assertRaises(ValueError):self.send()

    def test_ineligible_renewal_does_not_refresh_credentials(self):
        i=self.c.delivery.reserve(self.i,'apollo-privacy')
        self.c.delivery.finish(i,'smtp_accepted')
        before=self.store.read('gmail')
        with self.assertRaises(ValueError):
            self.c.send_saved_gmail(self.v,'renewal',i,confirmed=True,mailbox_reviewed=True,
                                  approve=lambda _:self.fail('ineligible approval'),
                                  refresh_google=lambda _:self.fail('ineligible token refresh'),
                                  transport=lambda *a:self.fail('ineligible delivery'),
                                  today=date(2026,12,14))
        self.assertEqual(self.store.read('gmail'),before)
        self.assertEqual(self.c.delivery.list()[0]['state'],'smtp_accepted')
        self.assertEqual(self.sent,[])
