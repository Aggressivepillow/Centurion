"""Passphrase-wrapped local vault key. No plaintext key persisted."""
import os
import stat
import tempfile
import hmac
from pathlib import Path
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from .vault import generate_key
from .local_storage import checked_file,checked_directory

MAGIC=b'PGK1'
AAD=b'privacy-guardian:wrapped-key:v1'
def derive(passphrase,salt):
    if not isinstance(passphrase,str) or not 12<=len(passphrase)<=1024:
        raise ValueError('Use a unique passphrase of at least 12 characters')
    return Scrypt(salt=salt,length=32,n=2**17,r=8,p=1).derive(passphrase.encode('utf-8'))

def wrap(key,passphrase):
    if not isinstance(key,bytes) or len(key)!=32:raise ValueError('Invalid vault key')
    salt=os.urandom(16);nonce=os.urandom(12)
    return MAGIC+salt+nonce+AESGCM(derive(passphrase,salt)).encrypt(nonce,key,AAD)

def create(path,passphrase):
    p=Path(path)
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    checked_directory(p.parent)
    checked_file(p,missing_ok=True)
    key=generate_key()
    wrapped=wrap(key,passphrase)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,'wb') as out:
            out.write(wrapped)
            out.flush()
            os.fsync(out.fileno())
    except Exception:
        p.unlink(missing_ok=True)
        raise
    return key

def unlock(path,passphrase):
    p=Path(path)
    checked_directory(p.parent)
    checked_file(p)
    if os.name=='posix' and stat.S_IMODE(p.stat().st_mode)&0o077:
        raise ValueError('Key file must not be accessible to group or other users')
    with p.open('rb') as f: raw=f.read(81)
    if len(raw)!=80 or raw[:4]!=MAGIC: raise ValueError('Invalid wrapped key file')
    return AESGCM(derive(passphrase,raw[4:20])).decrypt(raw[20:32],raw[32:],AAD)

def change_passphrase(path,old,new,*,confirmed=False,validate=None):
    """Rewrap the SAME data key atomically. Does not rotate database encryption keys."""
    if confirmed is not True:raise ValueError('Explicit passphrase change authorization required')
    if old==new:raise ValueError('Choose a different passphrase')
    p=Path(path)
    checked_directory(p.parent)
    checked_file(p)
    lock=p.with_name(p.name+'.rewrap-lock')
    fd=os.open(lock,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    os.close(fd)
    tmp=None
    try:
        key=unlock(p,old)
        original=p.read_bytes()
        if validate is not None:validate(key)
        wrapped=wrap(key,new)
        fd,name=tempfile.mkstemp(prefix='.rewrap-',suffix='.key',dir=p.parent)
        tmp=Path(name)
        with os.fdopen(fd,'wb') as out:
            out.write(wrapped);out.flush();os.fsync(out.fileno())
        if not hmac.compare_digest(unlock(tmp,new),key):
            raise ValueError('Replacement key verification failed')
        if p.is_symlink() or p.read_bytes()!=original:
            raise ValueError('Key changed during rewrap')
        os.replace(tmp,p)
        tmp=None
    finally:
        if tmp is not None:tmp.unlink(missing_ok=True)
        lock.unlink(missing_ok=True)
