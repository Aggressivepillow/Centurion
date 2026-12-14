import unittest
from unittest.mock import patch
from privacy_guardian import secret_service as s
from privacy_guardian.service_credentials import enroll,load,revoke,NAME
from privacy_guardian.desktop_core import DesktopCore
from datetime import datetime,timezone
from pathlib import Path
import tempfile
import base64

class SecretServiceTests(unittest.TestCase):
    def test_secret_only_on_stdin(self):
        calls=[];store={}
        def invoke(args,*,data=None):
            calls.append((args,data))
            if args[0]=='store':store['value']=data;return b''
            if args[0]=='lookup':return store['value']+b'\n'
            if args[0]=='clear':store.clear();return b''
        raw=b'synthetic-secret';entropy=b'x'*32
        with patch.object(s,'invoke',side_effect=invoke):
            ref=s.protect(raw,entropy)
            self.assertTrue(ref.startswith(s.PREFIX))
            self.assertEqual(s.unprotect(ref,entropy),raw)
            s.delete(ref,entropy)
        self.assertEqual(calls[0][1],base64.b64encode(raw))
        self.assertNotIn(raw.decode(),str([c[0] for c in calls]))
        self.assertEqual(store,{})
    def test_invalid_reference_and_value(self):
        with patch.object(s,'invoke',return_value=b'not base64 !') as invoke:
            with self.assertRaises(ValueError):s.unprotect(b'bad',b'x'*32)
            invoke.assert_not_called()
            with self.assertRaises(ValueError):s.unprotect(s.PREFIX+b'a'*32,b'x'*32)
    def test_enrollment_and_failed_cleanup_disables_local_access(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);c=DesktopCore(root);secret='synthetic-passphrase-only';v=c.initialize_vault(secret)
            now=datetime(2026,12,13,tzinfo=timezone.utc);storage={}
            def invoke(args,*,data=None):
                if args[0]=='store':storage[tuple(args[2:])]=data;return b''
                if args[0]=='lookup':return storage[tuple(args[1:])]+b'\n'
                raise ValueError('keyring locked')
            with patch.object(s,'invoke',side_effect=invoke):
                enroll(root,secret,confirmed=True,now=now,backend=s)
                self.assertTrue((root/NAME).read_bytes().startswith(s.PREFIX))
                self.assertEqual(load(root,now=now,backend=s),v.key)
                result=revoke(root,confirmed=True,backend=s)
                self.assertEqual(result['keyring_cleanup'],'keyring_cleanup_failed_manual_removal_required')
                self.assertFalse((root/NAME).exists())
                with self.assertRaises(ValueError):load(root,now=now,backend=s)
    def test_enrollment_failure_cleans_reference(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);c=DesktopCore(root);secret='synthetic-passphrase-only';c.initialize_vault(secret)
            with patch.object(s,'invoke',side_effect=ValueError('unavailable')):
                with self.assertRaises(ValueError):enroll(root,secret,confirmed=True,backend=s)
            self.assertFalse((root/NAME).exists())
