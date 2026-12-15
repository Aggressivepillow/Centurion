"""Detached Ed25519 authentication of a package manifest, not Authenticode."""
import argparse
import getpass
import hashlib
import hmac
import json
import os
import re
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from . import package_integrity as integrity

DOMAIN=b'PrivacyGuardian:release-manifest:ed25519:v1\x00'

def bounded(path,limit):
    path=Path(path)
    if integrity.regular(path).st_size>limit:raise ValueError('Oversized release metadata')
    with path.open('rb') as f:raw=f.read(limit+1)
    if not raw or len(raw)>limit:raise ValueError('Invalid release metadata size')
    return raw

def external(root,path):
    root=Path(root).resolve()
    path=Path(path)
    if path.resolve().is_relative_to(root):
        raise ValueError('Keep signing material outside package payload')
    return path

def fingerprint(public):
    return hashlib.sha256(public.public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)).hexdigest()

def exclusive(path,data):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(data);f.flush();os.fsync(f.fileno())
    except BaseException:
        Path(path).unlink(missing_ok=True)
        raise

def generate(private_path,public_path,password):
    private_path=Path(private_path);public_path=Path(public_path)
    if private_path.resolve()==public_path.resolve() or not isinstance(password,bytes) or len(password)<16:
        raise ValueError('Separate key paths and a strong passphrase required')
    key=Ed25519PrivateKey.generate()
    private=key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.BestAvailableEncryption(password))
    public=key.public_key()
    raw=public.public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)
    exclusive(private_path,private)
    try:exclusive(public_path,raw)
    except BaseException:
        private_path.unlink(missing_ok=True)
        raise
    return fingerprint(public)

def manifest(root,commit):
    if not isinstance(commit,str) or not re.fullmatch(r'[a-f0-9]{40}',commit):
        raise ValueError('Expected full source commit required')
    raw=bounded(Path(root)/integrity.MANIFEST,integrity.MAX_MANIFEST)
    digest=hashlib.sha256(raw).hexdigest()
    result=integrity.verify(root,commit,expected_manifest_sha256=digest)
    return raw,result

def sign(root,commit,private_path,password,signature_path,*,confirmed=False):
    if confirmed is not True:raise ValueError('Explicit release signing confirmation required')
    private_path=external(root,private_path)
    signature_path=external(root,signature_path)
    if not isinstance(password,bytes) or not password:raise ValueError('Encrypted signing key required')
    key=serialization.load_pem_private_key(bounded(private_path,16384),password=password)
    if not isinstance(key,Ed25519PrivateKey):raise ValueError('Expected Ed25519 signing key')
    raw,result=manifest(root,commit)
    signature=key.sign(DOMAIN+raw)
    exclusive(signature_path,signature)
    return {'manifest_sha256':result['manifest_sha256'],'source_commit':commit,
            'signing_key_fingerprint':fingerprint(key.public_key()),'signature_created':True}

def verify(root,commit,public_path,signature_path,expected_fingerprint):
    if not isinstance(expected_fingerprint,str) or not re.fullmatch(r'[a-f0-9]{64}',expected_fingerprint):
        raise ValueError('Independently trusted public key fingerprint required')
    public_raw=bounded(external(root,public_path),32)
    signature=bounded(external(root,signature_path),64)
    if len(public_raw)!=32 or len(signature)!=64:raise ValueError('Invalid Ed25519 material')
    public=Ed25519PublicKey.from_public_bytes(public_raw)
    if not hmac.compare_digest(fingerprint(public),expected_fingerprint):raise ValueError('Unexpected signing key')
    raw,result=manifest(root,commit)
    try:public.verify(signature,DOMAIN+raw)
    except InvalidSignature:raise ValueError('Release signature invalid') from None
    return dict(result,signature_verified=True,signing_key_fingerprint=expected_fingerprint,
                authenticode_verified=False,release_approved=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='action',required=True)
    g=sub.add_parser('generate-key');g.add_argument('private_key',type=Path);g.add_argument('public_key',type=Path)
    s=sub.add_parser('sign');s.add_argument('package',type=Path);s.add_argument('commit');s.add_argument('private_key',type=Path);s.add_argument('signature',type=Path)
    v=sub.add_parser('verify');v.add_argument('package',type=Path);v.add_argument('commit');v.add_argument('public_key',type=Path);v.add_argument('signature',type=Path);v.add_argument('--expected-fingerprint',required=True)
    a=p.parse_args()
    try:
        if a.action=='generate-key':
            password=getpass.getpass('New offline signing key passphrase: ').encode()
            if password!=getpass.getpass('Confirm passphrase: ').encode():raise ValueError('Passphrases differ')
            result={'public_key_fingerprint':generate(a.private_key,a.public_key,password)}
        elif a.action=='sign':
            if input('Sign this reviewed package manifest? Type SIGN: ')!='SIGN':raise ValueError('Signing not confirmed')
            result=sign(a.package,a.commit,a.private_key,getpass.getpass('Signing key passphrase: ').encode(),a.signature,confirmed=True)
        else:result=verify(a.package,a.commit,a.public_key,a.signature,a.expected_fingerprint)
        print(json.dumps(result,indent=2))
    except (OSError,ValueError,TypeError):p.exit(2,'Release authentication operation failed. Do not trust the package.\n')
if __name__=='__main__':main()
