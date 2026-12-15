import tempfile
import unittest
from pathlib import Path
from privacy_guardian import package_integrity as integrity
from privacy_guardian import release_signature as signing

class ReleaseSignatureTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.base=Path(t.name);self.root=self.base/'payload';self.root.mkdir()
        self.exe=self.root/'PrivacyGuardian.exe';self.exe.write_bytes(b'synthetic executable')
        self.commit='a'*40
        integrity.create(self.root,self.commit)
        self.private=self.base/'private.pem';self.public=self.base/'public.key';self.sig=self.base/'manifest.sig'
        self.password=b'synthetic-test-passphrase-only'
        self.fingerprint=signing.generate(self.private,self.public,self.password)
    def sign(self):
        return signing.sign(self.root,self.commit,self.private,self.password,self.sig,confirmed=True)
    def verify(self,**kwargs):
        return signing.verify(self.root,kwargs.get('commit',self.commit),kwargs.get('public',self.public),
                              kwargs.get('signature',self.sig),kwargs.get('fingerprint',self.fingerprint))
    def test_authenticated_roundtrip(self):
        self.sign();r=self.verify()
        self.assertTrue(r['signature_verified'])
        self.assertTrue(r['expected_manifest_digest_matched'])
        self.assertFalse(r['authenticode_verified'])
        self.assertFalse(r['release_approved'])
        with self.assertRaises(FileExistsError):self.sign()
    def test_manifest_replacement(self):
        self.sign();(self.root/integrity.MANIFEST).unlink()
        self.exe.write_bytes(b'replacement');integrity.create(self.root,self.commit)
        self.assertTrue(integrity.verify(self.root,self.commit)['integrity_verified'])
        with self.assertRaises(ValueError):self.verify()
    def test_payload_and_signature_tampering(self):
        self.sign();self.exe.write_bytes(b'tampered')
        with self.assertRaises(ValueError):self.verify()
        self.exe.write_bytes(b'synthetic executable')
        raw=self.sig.read_bytes();self.sig.write_bytes(bytes([raw[0]^1])+raw[1:])
        with self.assertRaises(ValueError):self.verify()
    def test_wrong_key_and_commit(self):
        self.sign()
        other_private=self.base/'other.pem';other_public=self.base/'other.key'
        other=signing.generate(other_private,other_public,self.password)
        with self.assertRaises(ValueError):self.verify(public=other_public)
        with self.assertRaises(ValueError):self.verify(public=other_public,fingerprint=other)
        with self.assertRaises(ValueError):self.verify(commit='b'*40)
        with self.assertRaises(ValueError):self.verify(fingerprint=None)
    def test_confirmation_and_key_protection(self):
        with self.assertRaises(ValueError):
            signing.sign(self.root,self.commit,self.private,self.password,self.sig)
        with self.assertRaises(ValueError):
            signing.sign(self.root,self.commit,self.private,b'wrong',self.sig,confirmed=True)
        with self.assertRaises(ValueError):
            signing.sign(self.root,self.commit,self.private,self.password,self.root/'inside.sig',confirmed=True)
        self.assertFalse(self.sig.exists())
        self.assertIn(b'ENCRYPTED PRIVATE KEY',self.private.read_bytes())
    def test_missing_and_oversized_signature(self):
        with self.assertRaises(OSError):self.verify()
        self.sig.write_bytes(b'x'*65)
        with self.assertRaises(ValueError):self.verify()
