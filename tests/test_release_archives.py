import hashlib
import json
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from privacy_guardian import package_integrity as integrity,release_signature as keys,release_archives as archives

class ReleaseArchiveTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name);self.root=self.base/'payload';self.root.mkdir()
        (self.root/'PrivacyGuardian.exe').write_bytes(b'fictional executable')
        self.commit='a'*40;integrity.create(self.root,self.commit)
        self.desktop=self.base/'desktop.zip';self.installer=self.base/'installer.zip'
        with zipfile.ZipFile(self.desktop,'w') as z:
            for p in self.root.iterdir():z.write(p,p.name)
        with zipfile.ZipFile(self.installer,'w') as z:
            for p in self.root.iterdir():z.write(p,'payload/'+p.name)
            z.writestr('manage-install.ps1','synthetic installer')
        self.private=self.base/'private.pem';self.public=self.base/'public.key'
        self.password=b'fictional-passphrase-only';self.fp=keys.generate(self.private,self.public,self.password)
        self.envelope=self.base/'signed.json'
        self.hashes=[self.sha(self.desktop),self.sha(self.installer),self.sha(self.root/integrity.MANIFEST)]
    def sha(self,p):return hashlib.sha256(p.read_bytes()).hexdigest()
    def sign(self,**kw):return archives.sign(self.desktop,self.installer,self.commit,*self.hashes,self.private,self.password,self.envelope,**kw)
    def verify(self,**kw):return archives.verify(self.desktop,self.installer,kw.get('commit',self.commit),self.public,self.envelope,kw.get('fp',self.fp))
    def test_roundtrip_and_installer_tamper(self):
        self.sign(confirmed=True);r=self.verify()
        self.assertTrue(r['archives_verified']);self.assertFalse(r['release_approved'])
        with self.assertRaises(FileExistsError):self.sign(confirmed=True)
        with self.installer.open('ab') as f:f.write(b'tamper')
        with self.assertRaises(ValueError):self.verify()
    def test_wrong_identity_confirmation_and_signature(self):
        with self.assertRaises(ValueError):self.sign()
        self.sign(confirmed=True)
        with self.assertRaises(ValueError):self.verify(commit='b'*40)
        with self.assertRaises(ValueError):self.verify(fp='b'*64)
        data=json.loads(self.envelope.read_text());data['descriptor']['version']='9.9.9'
        self.envelope.write_text(json.dumps(data))
        with self.assertRaises(ValueError):self.verify()
    def test_refuse_unsafe_or_extra_file_even_with_matching_zip_hash(self):
        for name in ('../escape','CON.txt','_internal/trailing.','Privacyguardian.exe','extra.txt'):
            with self.subTest(name=name):
                bad=self.base/'bad.zip'
                with zipfile.ZipFile(bad,'w') as z:
                    for p in self.root.iterdir():z.write(p,p.name)
                    z.writestr(name,'synthetic')
                with self.assertRaises(ValueError):archives.descriptor(bad,self.installer,self.commit,self.sha(bad),*self.hashes[1:])
    def test_independent_digest_required(self):
        self.hashes[0]='0'*64
        with self.assertRaises(ValueError):self.sign(confirmed=True)
        self.assertFalse(self.envelope.exists())
    def test_rebuilt_installer_payload_rejected(self):
        with zipfile.ZipFile(self.installer,'w') as z:
            z.write(self.root/integrity.MANIFEST,'payload/package-manifest.json')
            z.writestr('payload/PrivacyGuardian.exe','malicious replacement')
            z.writestr('manage-install.ps1','synthetic')
        self.hashes[1]=self.sha(self.installer)
        with self.assertRaises(ValueError):self.sign(confirmed=True)

    def test_implicit_directory_collisions_rejected_even_with_matching_inventory(self):
        # Build self-consistent archives: a mere mismatch of the manifest
        # would not exercise the implicit-directory validation.
        for paths in (('node','node/child.dll'),
                      ('Node','node/child.dll'),
                      ('Dir/first.dll','dir/second.dll'),
                      ('Dir/Nested/first.dll','Dir/nested/second.dll')):
            with self.subTest(paths=paths):
                payload={'PrivacyGuardian.exe':b'fictional executable',
                         **{name:b'fictional member' for name in paths}}
                manifest={'format':'PG-PACKAGE-1','version':'0.68.0',
                          'source_commit':self.commit,
                          'files':{name:{'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
                                   for name,data in payload.items()}}
                raw=json.dumps(manifest).encode()
                for role in ('desktop','installer'):
                    with self.subTest(role=role):
                        bad=self.base/'conflict.zip'
                        prefix='' if role=='desktop' else 'payload/'
                        with zipfile.ZipFile(bad,'w') as z:
                            for name,data in payload.items():z.writestr(prefix+name,data)
                            z.writestr(prefix+integrity.MANIFEST,raw)
                            if role=='installer':z.writestr('manage-install.ps1','synthetic')
                        with self.assertRaisesRegex(ValueError,'Conflicting archive directory path'):
                            archives.inspect_archive(bad,role,self.commit,self.sha(bad),hashlib.sha256(raw).hexdigest())

    def test_consistently_named_shared_directories_accepted(self):
        nested=self.root/'Dir'/'Nested';nested.mkdir(parents=True)
        for name in ('one.dll','two.dll'):(nested/name).write_bytes(b'fictional')
        (self.root/integrity.MANIFEST).unlink()
        integrity.create(self.root,self.commit)
        for role,target in (('desktop',self.desktop),('installer',self.installer)):
            prefix='' if role=='desktop' else 'payload/'
            with zipfile.ZipFile(target,'w') as z:
                for p in self.root.rglob('*'):
                    if p.is_file():z.write(p,prefix+p.relative_to(self.root).as_posix())
                if role=='installer':z.writestr('manage-install.ps1','synthetic')
            archives.inspect_archive(target,role,self.commit,self.sha(target),self.sha(self.root/integrity.MANIFEST))
