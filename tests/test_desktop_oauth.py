import tempfile
import unittest
from pathlib import Path
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.oauth_store import OAuthStore

class DesktopOAuthTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.core=DesktopCore(self.root);self.v=Vault(self.root/'identity.vault',generate_key())
    def test_status_and_disconnect(self):
        self.assertEqual(self.core.oauth_status(self.v),{'gmail':False,'outlook':False})
        s=OAuthStore(self.root,self.v)
        s.write('gmail',{'mailbox':'synthetic@example.invalid','credentials':{'token':'test-token'}})
        self.assertTrue(self.core.oauth_status(self.v)['gmail'])
        with self.assertRaises(ValueError):self.core.oauth_disconnect(self.v,'gmail')
        self.core.oauth_disconnect(self.v,'gmail',confirmed=True)
        self.assertFalse(self.core.oauth_status(self.v)['gmail'])
    def test_review_requires_approval(self):
        with self.assertRaises(ValueError):self.core.oauth_review(self.v,'gmail')
    def test_enroll_requires_approval(self):
        with self.assertRaises(ValueError):self.core.oauth_enroll(self.v,'gmail','synthetic@example.invalid','no-file.json')
