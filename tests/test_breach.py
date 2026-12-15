import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from privacy_guardian.breach import assess,open_guide,request_range,MAX_RESPONSE
from privacy_guardian.controls import set_paused

class BreachTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.secret='Synthetic-only-password!'
        self.hash=hashlib.sha1(self.secret.encode(),usedforsecurity=False).hexdigest().upper()
    def test_positive_and_no_persistence(self):
        def transport(prefix):
            self.assertEqual(prefix,self.hash[:5])
            self.assertEqual(len(prefix),5)
            return (self.hash[5:]+':42\r\n'+'0'*35+':0\r\n').encode()
        r=assess(self.root,self.secret,confirmed=True,transport=transport)
        self.assertEqual(r['status'],'known_exposed_password')
        self.assertEqual(r['occurrences'],42)
        self.assertFalse(r['account_breach_verified'])
        self.assertNotIn(self.hash,str(r));self.assertNotIn(self.secret,str(r))
        self.assertEqual(list(self.root.iterdir()),[])
    def test_negative_padding(self):
        r=assess(self.root,self.secret,confirmed=True,transport=lambda p:(self.hash[5:]+':0').encode())
        self.assertEqual(r['status'],'not_found_in_returned_range')
        self.assertFalse(r['password_safe_verified'])
    def test_invalid_response(self):
        for raw in (b'',b'bad',b'x'*(MAX_RESPONSE+1),(self.hash[5:]+':0\n'+self.hash[5:]+':1').encode(),b'0'*35+b':-1'):
            with self.assertRaises(ValueError):assess(self.root,self.secret,confirmed=True,transport=lambda p:raw)
    def test_consent_and_pause(self):
        with self.assertRaises(ValueError):assess(self.root,self.secret,transport=lambda p:self.fail())
        set_paused(self.root,True,confirmed=True)
        with self.assertRaises(ValueError):assess(self.root,self.secret,confirmed=True,transport=lambda p:self.fail())
        with self.assertRaises(ValueError):open_guide(self.root,'notifications',confirmed=True,opener=lambda u:self.fail())
    def test_fixed_guide(self):
        urls=[]
        self.assertTrue(open_guide(self.root,'notifications',confirmed=True,opener=lambda u:urls.append(u) or True))
        self.assertEqual(urls,['https://haveibeenpwned.com/NotifyMe'])
        with self.assertRaises(ValueError):open_guide(self.root,'https://example.invalid',confirmed=True)
    def test_transport_prefix_validation(self):
        with patch('privacy_guardian.breach.build_opener') as op:
            with self.assertRaises(ValueError):request_range('invalid')
            op.assert_not_called()

    def test_missing_root_blocks_external_handoffs(self):
        missing=self.root/'not-created'
        with self.assertRaises(ValueError):open_guide(missing,'notifications',confirmed=True,opener=lambda u:self.fail())
        from privacy_guardian.release_check import check
        with self.assertRaises(ValueError):check(missing,confirmed=True,transport=lambda:self.fail())
        self.assertFalse(missing.exists())
    def test_linked_root_blocks_external_handoffs(self):
        target=self.root/'real';target.mkdir()
        link=self.root/'alias'
        try:link.symlink_to(target,target_is_directory=True)
        except (OSError,NotImplementedError):self.skipTest('Directory links unavailable')
        with self.assertRaises(ValueError):open_guide(link,'notifications',confirmed=True,opener=lambda u:self.fail())
