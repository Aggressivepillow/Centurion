import json
import tempfile
import unittest
from pathlib import Path
from privacy_guardian.package_integrity import create,verify,MANIFEST

class PackageTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.sha='a'*40
        (self.root/'PrivacyGuardian.exe').write_bytes(b'synthetic-exe')
        (self.root/'_internal').mkdir()
        (self.root/'_internal'/'library.dll').write_bytes(b'fictional-library')
    def test_roundtrip(self):
        self.assertEqual(create(self.root,self.sha)['files'],2)
        r=verify(self.root,self.sha)
        self.assertTrue(r['integrity_verified'])
        self.assertFalse(r['signature_verified'])
        with self.assertRaises(FileExistsError):create(self.root,self.sha)
        with self.assertRaises(ValueError):verify(self.root,'b'*40)
    def test_tampering(self):
        create(self.root,self.sha)
        (self.root/'PrivacyGuardian.exe').write_bytes(b'changed-exe')
        with self.assertRaises(ValueError):verify(self.root)
    def test_extra_and_missing_files(self):
        create(self.root,self.sha)
        extra=self.root/'unexpected.dll';extra.touch()
        with self.assertRaises(ValueError):verify(self.root)
        extra.unlink()
        (self.root/'_internal'/'library.dll').unlink()
        with self.assertRaises(ValueError):verify(self.root)
    def test_unsafe_manifest(self):
        create(self.root,self.sha)
        p=self.root/MANIFEST;m=json.loads(p.read_text())
        m['files']['../escape']={'bytes':0,'sha256':'0'*64}
        p.write_text(json.dumps(m))
        with self.assertRaises(ValueError):verify(self.root)
    def test_invalid_commit(self):
        with self.assertRaises(ValueError):create(self.root,'not-a-sha')
        self.assertFalse((self.root/MANIFEST).exists())

    def test_independent_digest_rejects_rebuilt_manifest(self):
        import hashlib
        create(self.root,self.sha)
        p=self.root/MANIFEST
        expected=hashlib.sha256(p.read_bytes()).hexdigest()
        self.assertTrue(verify(self.root,self.sha,expected_manifest_sha256=expected)['expected_manifest_digest_matched'])
        self.assertFalse(verify(self.root,self.sha)['expected_manifest_digest_matched'])
        p.unlink()
        (self.root/'PrivacyGuardian.exe').write_bytes(b'replacement')
        create(self.root,self.sha)
        self.assertTrue(verify(self.root,self.sha)['integrity_verified'])
        with self.assertRaises(ValueError):verify(self.root,self.sha,expected_manifest_sha256=expected)
        for bad in ('bad','0'*64,1):
            with self.assertRaises(ValueError):verify(self.root,self.sha,expected_manifest_sha256=bad)

    def test_hardlinked_package_file_rejected(self):
        import os
        alias=self.root.parent/(self.root.name+'-alias')
        try:os.link(self.root/'PrivacyGuardian.exe',alias)
        except (OSError,NotImplementedError):self.skipTest('Hard links unavailable')
        self.addCleanup(alias.unlink,missing_ok=True)
        with self.assertRaises(ValueError):create(self.root,self.sha)
