import tempfile
import unittest
from pathlib import Path
import json
from datetime import date
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.monitor import write_status

class DesktopDeliveryTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.c=DesktopCore(self.root)
        self.v=Vault(self.root/'id.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic Person','emails':'test@example.invalid'},'self')
    def test_desktop_send_and_review(self):
        sent=[]
        result=self.c.send_email(self.v,self.i,'apollo-privacy','gmail','sender@example.invalid','token',approved=lambda _:True,dedicated_confirmed=True,transport=lambda *args:sent.append(args),today=date(2026,12,13))
        self.assertEqual(result['state'],'smtp_accepted')
        self.assertEqual(len(sent),1)
        with self.assertRaises(ValueError):self.c.outbound_review(result['id'],'completion_claimed')
        self.c.outbound_review(result['id'],'completion_claimed',confirmed=True)
        self.assertEqual(self.c.outbound_rows()[0]['state'],'completion_claimed')
    def test_local_summary(self):
        result=write_status(self.root)
        self.assertEqual(result['total'],0)
        saved=json.loads((self.root/'review-status.json').read_text())
        self.assertEqual(saved,result)
        self.assertEqual(saved['mode'],'local_review_only')
        self.assertNotIn('profile_id',saved)
    def test_desktop_mail_consent(self):
        with self.assertRaises(ValueError):self.c.review_mail('gmail','sender@example.invalid','token')
