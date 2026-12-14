"""Synthetic per-subject key envelopes stored only on the client.

The subject UUID is authenticated as AAD, not a secret. No server key storage.
"""
import os
import stat
import uuid
import hmac
import tempfile
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from .local_keys import derive
from .vault import generate_key

MAGIC=b'PGSK1'
SIZE=97

def identity(subject):
    return uuid.UUID(str(subject))

def path_for(directory,subject):
    directory=Path(directory)
    if directory.is_symlink() or not directory.is_dir():raise ValueError('Existing private key directory required')
    if os.name=='posix' and stat.S_IMODE(directory.stat().st_mode)&0o077:raise ValueError('Private key directory permissions required')
    return directory/('subject-'+str(identity(subject))+'.key')

def wrap(subject,key,passphrase):
    if not isinstance(key,bytes) or len(key)!=32:raise ValueError('Invalid subject key')
    salt=os.urandom(16);nonce=os.urandom(12)
    header=MAGIC+identity(subject).bytes
    return header+salt+nonce+AESGCM(derive(passphrase,salt)).encrypt(nonce,key,header)

def read(path,subject,passphrase):
    path=Path(path);info=path.lstat()
    if not stat.S_ISREG(info.st_mode) or getattr(info,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0):
        raise ValueError('Invalid subject key file')
    if os.name=='posix' and stat.S_IMODE(info.st_mode)&0o077:raise ValueError('Private key permissions required')
    with path.open('rb') as f:raw=f.read(SIZE+1)
    header=MAGIC+identity(subject).bytes
    if len(raw)!=SIZE or raw[:21]!=header:raise ValueError('Wrong subject key envelope')
    key=AESGCM(derive(passphrase,raw[21:37])).decrypt(raw[37:49],raw[49:],header)
    return key,raw

def create(directory,subject,passphrase,*,confirmed=False):
    if confirmed is not True:raise ValueError('Explicit synthetic key creation required')
    p=path_for(directory,subject);key=generate_key()
    raw=wrap(subject,key,passphrase)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    except Exception:p.unlink(missing_ok=True);raise
    return key

def unlock(directory,subject,passphrase):
    return read(path_for(directory,subject),subject,passphrase)[0]

def rewrap(directory,subject,old,new,*,confirmed=False):
    if confirmed is not True or old==new:raise ValueError('Explicit approval and distinct passphrase required')
    p=path_for(directory,subject)
    lock=p.with_name(p.name+'.rewrap-lock')
    fd=os.open(lock,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);os.close(fd)
    tmp=None
    try:
        key,prior=read(p,subject,old)
        fd,name=tempfile.mkstemp(prefix='.subject-rewrap-',suffix='.key',dir=p.parent);tmp=Path(name)
        with os.fdopen(fd,'wb') as f:f.write(wrap(subject,key,new));f.flush();os.fsync(f.fileno())
        if not hmac.compare_digest(read(tmp,subject,new)[0],key):raise ValueError('Rewrap verification failed')
        if p.is_symlink() or p.read_bytes()!=prior:raise ValueError('Key changed during rewrap')
        os.replace(tmp,p);tmp=None
    finally:
        if tmp is not None:tmp.unlink(missing_ok=True)
        lock.unlink(missing_ok=True)
