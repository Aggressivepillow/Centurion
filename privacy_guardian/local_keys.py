"""Passphrase-wrapped local vault key. No plaintext key persisted."""
import os
import stat
from pathlib import Path
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from .vault import generate_key

MAGIC=b'PGK1'
AAD=b'privacy-guardian:wrapped-key:v1'
def derive(passphrase,salt):
    if not isinstance(passphrase,str) or not 12<=len(passphrase)<=1024:
        raise ValueError('Use a unique passphrase of at least 12 characters')
    return Scrypt(salt=salt,length=32,n=2**17,r=8,p=1).derive(passphrase.encode('utf-8'))

def create(path,passphrase):
    p=Path(path)
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    salt=os.urandom(16)
    nonce=os.urandom(12)
    key=generate_key()
    wrapped=MAGIC+salt+nonce+AESGCM(derive(passphrase,salt)).encrypt(nonce,key,AAD)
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
    if p.is_symlink(): raise ValueError('Symlink key file rejected')
    if os.name=='posix' and stat.S_IMODE(p.stat().st_mode)&0o077:
        raise ValueError('Key file must not be accessible to group or other users')
    with p.open('rb') as f: raw=f.read(81)
    if len(raw)!=80 or raw[:4]!=MAGIC: raise ValueError('Invalid wrapped key file')
    return AESGCM(derive(passphrase,raw[4:20])).decrypt(raw[20:32],raw[32:],AAD)
