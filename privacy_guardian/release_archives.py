"""Offline authentication of exact desktop and installer ZIPs before extraction."""
import argparse
import getpass
import hashlib
import hmac
import json
import re
import stat
import zipfile
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey,Ed25519PublicKey
from .release_signature import bounded,exclusive,fingerprint
from . import package_integrity as integrity

DOMAIN=b'PrivacyGuardian:release-archives:ed25519:v1\x00'
LIMIT=512*1024*1024
METADATA_LIMIT=32768
MANIFEST=integrity.MANIFEST

def hex_value(value,length):
    if not isinstance(value,str) or not re.fullmatch('[0-9a-f]{'+str(length)+'}',value):
        raise ValueError('Expected lowercase hexadecimal identity')
    return value

def json_bytes(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode('ascii')

def strict_json(raw):
    def pairs(items):
        result={}
        for k,v in items:
            if k in result:raise ValueError('Duplicate JSON key')
            result[k]=v
        return result
    return json.loads(raw,object_pairs_hook=pairs)

def safe_path(name):
    if not isinstance(name,str) or not name.isprintable() or len(name)>1024:
        raise ValueError('Unsafe archive path')
    for part in name.split('/'):
        if not part or part in ('.','..') or part.endswith(('.', ' ')) or re.search(r'[\\:*?"<>|]',part) or re.fullmatch(r'(CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])',part.split('.')[0],re.I):
            raise ValueError('Unsafe Windows archive path')
    return name

def digest_file(path):
    path=Path(path);before=integrity.regular(path)
    if not 0<before.st_size<=LIMIT:raise ValueError('Archive size outside limit')
    with path.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
    after=integrity.regular(path)
    if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError('Archive changed')
    return {'bytes':before.st_size,'sha256':digest}

def inspect_archive(path,role,commit,expected_digest,manifest_digest):
    path=Path(path)
    actual=digest_file(path)
    if actual['sha256']!=hex_value(expected_digest,64):raise ValueError('Archive digest mismatch')
    prefix='' if role=='desktop' else 'payload/'
    with zipfile.ZipFile(path) as z:
        entries=z.infolist()
        if not 1<=len(entries)<=integrity.MAX_FILES+2 or sum(x.file_size for x in entries)>LIMIT:raise ValueError('Archive size or count outside limit')
        seen=set();names={}
        for item in entries:
            name=safe_path(item.orig_filename)
            if name!=item.filename or name.casefold() in seen or item.is_dir() or item.flag_bits&1 or stat.S_IFMT(item.external_attr>>16) not in (0,stat.S_IFREG) or item.external_attr&0x400:
                raise ValueError('Unsafe or duplicate archive member')
            seen.add(name.casefold());names[name]=item
        # The ZIP contains files only. Check all implicit directories as well:
        # a file must never be an ancestor of another file, even on a
        # case-insensitive filesystem. Reject inconsistent directory casing.
        directories={}
        for name in names:
            parts=name.split('/')
            for i in range(1,len(parts)):
                parent='/'.join(parts[:i])
                folded=parent.casefold()
                if folded in seen or (folded in directories and directories[folded]!=parent):
                    raise ValueError('Conflicting archive directory path')
                directories[folded]=parent
        manifest_name=prefix+MANIFEST
        if manifest_name not in names or names[manifest_name].file_size>integrity.MAX_MANIFEST:raise ValueError('Missing or oversized manifest')
        raw=z.read(manifest_name)
        if hashlib.sha256(raw).hexdigest()!=hex_value(manifest_digest,64):raise ValueError('Manifest digest mismatch')
        m=strict_json(raw)
        if not isinstance(m,dict) or m.get('format')!='PG-PACKAGE-1' or m.get('source_commit')!=hex_value(commit,40) or not isinstance(m.get('version'),str) or not re.fullmatch(r'[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}',m['version']):
            raise ValueError('Unexpected package identity')
        files=m.get('files')
        if not isinstance(files,dict) or not 1<=len(files)<=integrity.MAX_FILES or 'PrivacyGuardian.exe' not in files:raise ValueError('Invalid manifest inventory')
        expected={prefix+safe_path(n) for n in files}|{manifest_name}
        if role=='installer':expected.add('manage-install.ps1')
        if set(names)!=expected or any(n.casefold()==MANIFEST.casefold() for n in files):
            raise ValueError('Unexpected archive file set')
        for name,record in files.items():
            if not isinstance(record,dict) or set(record)!={'bytes','sha256'} or type(record['bytes']) is not int or record['bytes']<0 or names[prefix+name].file_size!=record['bytes']:raise ValueError('Invalid inventory size')
            with z.open(prefix+name) as stream:sha=hashlib.file_digest(stream,'sha256').hexdigest()
            if sha!=hex_value(record['sha256'],64):raise ValueError('Payload digest mismatch')
        if role=='installer':
            if not 0<names['manage-install.ps1'].file_size<=1024*1024:raise ValueError('Invalid installer script')
            actual['installer_script_sha256']=hashlib.sha256(z.read('manage-install.ps1')).hexdigest()
    if digest_file(path)!={k:actual[k] for k in ('bytes','sha256')}:raise ValueError('Archive changed during inspection')
    return actual,m['version']

def descriptor(desktop,installer,commit,desktop_sha,installer_sha,manifest_sha):
    commit=hex_value(commit,40);manifest_sha=hex_value(manifest_sha,64)
    a,v=inspect_archive(desktop,'desktop',commit,desktop_sha,manifest_sha)
    b,w=inspect_archive(installer,'installer',commit,installer_sha,manifest_sha)
    if v!=w:raise ValueError('Edition mismatch')
    return {'format':'PG-RELEASE-ARCHIVES-1','source_commit':commit,'version':v,'manifest_sha256':manifest_sha,'desktop':a,'installer':b}

def sign(desktop,installer,commit,desktop_sha,installer_sha,manifest_sha,private_path,password,output,*,confirmed=False):
    if confirmed is not True:raise ValueError('Explicit archive signing approval required')
    if not isinstance(password,bytes) or not password:raise ValueError('Encrypted signing key required')
    data=descriptor(desktop,installer,commit,desktop_sha,installer_sha,manifest_sha)
    key=serialization.load_pem_private_key(bounded(private_path,16384),password=password)
    if not isinstance(key,Ed25519PrivateKey):raise ValueError('Expected Ed25519 signing key')
    envelope={'descriptor':data,'signature':key.sign(DOMAIN+json_bytes(data)).hex()}
    exclusive(output,json_bytes(envelope)+b'\n')
    return {'source_commit':commit,'signing_key_fingerprint':fingerprint(key.public_key()),'signature_created':True,'release_approved':False}

def verify(desktop,installer,commit,public_path,envelope_path,expected_fingerprint):
    commit=hex_value(commit,40);expected_fingerprint=hex_value(expected_fingerprint,64)
    public=Ed25519PublicKey.from_public_bytes(bounded(public_path,32))
    if not hmac.compare_digest(fingerprint(public),expected_fingerprint):raise ValueError('Unexpected signing key')
    envelope=strict_json(bounded(envelope_path,METADATA_LIMIT))
    if not isinstance(envelope,dict) or set(envelope)!={'descriptor','signature'}:raise ValueError('Invalid signed envelope')
    data=envelope['descriptor']
    if not isinstance(data,dict) or data.get('source_commit')!=commit:raise ValueError('Unexpected source commit')
    try:public.verify(bytes.fromhex(hex_value(envelope['signature'],128)),DOMAIN+json_bytes(data))
    except InvalidSignature:raise ValueError('Invalid archive signature') from None
    # Only inspect archives after authenticating their signed expected identities.
    if set(data)!={'format','source_commit','version','manifest_sha256','desktop','installer'} or data['format']!='PG-RELEASE-ARCHIVES-1':raise ValueError('Invalid descriptor')
    if not isinstance(data['desktop'],dict) or not isinstance(data['installer'],dict):raise ValueError('Invalid archive identities')
    measured=descriptor(desktop,installer,commit,data['desktop'].get('sha256'),data['installer'].get('sha256'),data['manifest_sha256'])
    if json_bytes(data)!=json_bytes(measured):raise ValueError('Archive descriptor mismatch')
    return {'source_commit':commit,'manifest_sha256':data['manifest_sha256'],'signature_verified':True,'archives_verified':True,'signing_key_fingerprint':expected_fingerprint,'authenticode_verified':False,'release_approved':False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='action',required=True)
    for action in ('sign','verify'):
        a=sub.add_parser(action)
        a.add_argument('desktop',type=Path);a.add_argument('installer',type=Path);a.add_argument('commit')
        if action=='sign':
            a.add_argument('private_key',type=Path);a.add_argument('envelope',type=Path)
            for opt in ('desktop-sha256','installer-sha256','manifest-sha256'):a.add_argument('--'+opt,required=True)
        else:
            a.add_argument('public_key',type=Path);a.add_argument('envelope',type=Path);a.add_argument('--expected-fingerprint',required=True)
    args=p.parse_args()
    try:
        if args.action=='sign':
            if input('Sign both independently reviewed exact ZIP archives? Type SIGN: ')!='SIGN':raise ValueError('Signing not confirmed')
            result=sign(args.desktop,args.installer,args.commit,args.desktop_sha256,args.installer_sha256,args.manifest_sha256,args.private_key,getpass.getpass('Offline signing key passphrase: ').encode(),args.envelope,confirmed=True)
        else:result=verify(args.desktop,args.installer,args.commit,args.public_key,args.envelope,args.expected_fingerprint)
        print(json.dumps(result,indent=2))
    except (ValueError,OSError,TypeError,KeyError,zipfile.BadZipFile,RuntimeError):p.exit(2,'Archive authentication failed. Do not extract or execute either archive.\n')

if __name__=='__main__':main()
