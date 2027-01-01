"""Opt-in, short-lived, current-user protected credential for local review only.

DPAPI protects a full vault key, not a cryptographically scoped read-only key.
Same-account software can potentially decrypt it; no claim of process isolation.
"""
import hashlib
import hmac
import json
import os
import sys
from pathlib import Path
from datetime import datetime,timezone,timedelta
from . import dpapi,secret_service
from .controls import require_running
from .backup_set import regular,check_db,digest
from .local_keys import unlock
from .local_storage import checked_directory,checked_file

NAME='service-credential.vault'
MAX_BYTES=16384
LIFETIME=timedelta(days=30)

def context(root):
    return hashlib.sha256(('PG-LOCAL-REVIEW-1:'+os.path.normcase(str(Path(root).resolve()))).encode('utf-8')).digest()

def utc(now):
    now=now or datetime.now(timezone.utc)
    if now.tzinfo is None:raise ValueError('Timezone required')
    return now.astimezone(timezone.utc)

def available(root):
    try:return checked_file(Path(root)/NAME,missing_ok=True) is not None
    except (OSError,ValueError):return False

def _root(root):
    root=Path(root)
    checked_directory(root)
    return root.resolve()

def _credential(path):
    info=checked_file(path)
    if not 1<=info.st_size<=MAX_BYTES:raise ValueError('Invalid credential')
    with path.open('rb') as f:blob=f.read(MAX_BYTES+1)
    after=checked_file(path)
    if len(blob)!=info.st_size or (info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):
        raise ValueError('Credential changed')
    return blob

def select_backend():
    if sys.platform=='win32':return dpapi
    if sys.platform=='linux':return secret_service
    raise ValueError('No supported OS credential provider')

def enroll(root,passphrase,*,confirmed=False,now=None,backend=None):
    if confirmed is not True:raise ValueError('Explicit service key enrollment required')
    root=_root(root);require_running(root)
    wrapped=regular(root/'identity.key')
    return _enroll(root,unlock(wrapped,passphrase),digest(wrapped),now,backend)

def enroll_unlocked(root,key,*,confirmed=False,now=None,backend=None):
    """The same credential from a vault the owner has already unlocked and agreed for. Replaces one that no longer works, never a working one."""
    if confirmed is not True:raise ValueError('Explicit service key enrollment required')
    root=_root(root);require_running(root)
    if available(root):
        if status(root,now=now,backend=backend)['valid']:return None
        revoke(root,confirmed=True,backend=backend)
    return _enroll(root,key,digest(regular(root/'identity.key')),now,backend)

def _enroll(root,key,prior,now,backend):
    wrapped=root/'identity.key'
    backend=backend if backend is not None else select_backend()
    now=utc(now)
    check_db(root/'identity.vault',key)
    raw=json.dumps({'format':'PG-LOCAL-REVIEW-1','key':key.hex(),'wrapped_digest':prior,
                    'issued':now.isoformat(),'expires':(now+LIFETIME).isoformat()},separators=(',',':')).encode()
    p=root/NAME
    # Reserve the reference before any external keyring write. Partial enrollment is unusable.
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    encrypted=None
    try:
        with os.fdopen(fd,'wb') as f:
            encrypted=backend.protect(raw,context(root))
            if not isinstance(encrypted,bytes) or not 1<=len(encrypted)<=MAX_BYTES:raise ValueError('Invalid credential envelope')
            if not hmac.compare_digest(backend.unprotect(encrypted,context(root)),raw):raise ValueError('Credential validation failed')
            require_running(root)
            if digest(wrapped)!=prior:raise ValueError('Wrapped key changed')
            f.write(encrypted);f.flush();os.fsync(f.fileno())
    except Exception:
        if encrypted is not None and hasattr(backend,'delete'):
            try:backend.delete(encrypted,context(root))
            except Exception:pass
        p.unlink(missing_ok=True)
        raise
    return {'enrolled':True,'expires':(now+LIFETIME).isoformat(),'scope':'local_review_only'}

def renew(root,key,*,confirmed=False,now=None,backend=None):
    """Give an existing credential for this same vault key a new 30 days once half its time is used. Never revives a revoked one,
    or one from before a passphrase change. The caller holds the unlocked key and the owner's standing permission."""
    if confirmed is not True:raise ValueError('Explicit renewal permission required')
    root=_root(root);require_running(root)
    backend=backend if backend is not None else select_backend()
    now=utc(now);p=root/NAME;blob=_credential(p)
    data=json.loads(backend.unprotect(blob,context(root)))
    if not isinstance(data,dict) or data.get('format')!='PG-LOCAL-REVIEW-1':raise ValueError('Invalid credential')
    current=digest(regular(root/'identity.key'))
    if not hmac.compare_digest(str(data.get('key')),key.hex()) or not hmac.compare_digest(str(data.get('wrapped_digest')),current):raise ValueError('Vault key changed; reenroll')
    if datetime.fromisoformat(data['expires'])-now>LIFETIME/2:return False
    check_db(root/'identity.vault',key)
    raw=json.dumps(dict(data,issued=now.isoformat(),expires=(now+LIFETIME).isoformat()),separators=(',',':')).encode()
    fresh=backend.protect(raw,context(root));tmp=root/(NAME+'.new')
    try:
        if not isinstance(fresh,bytes) or not 1<=len(fresh)<=MAX_BYTES or not hmac.compare_digest(backend.unprotect(fresh,context(root)),raw):raise ValueError('Credential validation failed')
        tmp.unlink(missing_ok=True)
        with os.fdopen(os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as f:f.write(fresh);f.flush();os.fsync(f.fileno())
        if not hmac.compare_digest(_credential(p),blob):raise ValueError('Credential changed or revoked')  # missing when revoked meanwhile
        os.replace(tmp,p)
    except Exception:
        tmp.unlink(missing_ok=True)
        if hasattr(backend,'delete') and isinstance(fresh,bytes):
            try:backend.delete(fresh,context(root))
            except Exception:pass
        raise
    if hasattr(backend,'delete'):
        try:backend.delete(blob,context(root))
        except Exception:pass
    return True

def load(root,*,now=None,backend=None):
    root=_root(root);require_running(root)
    backend=backend if backend is not None else select_backend()
    now=utc(now);p=root/NAME
    blob=_credential(p)
    raw=backend.unprotect(blob,context(root))
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_BYTES:raise ValueError('Invalid credential payload')
    data=json.loads(raw)
    if not isinstance(data,dict) or set(data)!={'format','key','wrapped_digest','issued','expires'} or data['format']!='PG-LOCAL-REVIEW-1':
        raise ValueError('Invalid credential')
    if not all(isinstance(data[k],str) for k in ('key','wrapped_digest','issued','expires')):
        raise ValueError('Invalid credential fields')
    issued=datetime.fromisoformat(data['issued']);expires=datetime.fromisoformat(data['expires'])
    if issued.tzinfo is None or expires.tzinfo is None or expires-issued!=LIFETIME or not issued<=now<expires:
        raise ValueError('Credential expired or clock changed')
    if not hmac.compare_digest(data['wrapped_digest'],digest(root/'identity.key')):raise ValueError('Vault wrapping key changed; reenroll')
    key=bytes.fromhex(data['key'])
    if len(key)!=32:raise ValueError('Invalid service key')
    check_db(root/'identity.vault',key)
    require_running(root)
    if not hmac.compare_digest(data['wrapped_digest'],digest(root/'identity.key')) or not hmac.compare_digest(_credential(p),blob):raise ValueError('Credential or wrapped key changed or revoked')
    require_running(root)
    return key

def status(root,*,now=None,backend=None):
    """Whether unattended jobs can unlock the vault, and when the local review key expires (for reminders only)."""
    if not available(root):return {'enrolled':False,'valid':False,'expires':None}
    backend=backend if backend is not None else select_backend()
    try:
        data=json.loads(backend.unprotect(_credential(_root(root)/NAME),context(_root(root))))
        expires=datetime.fromisoformat(data['expires']).isoformat()
    except Exception:
        return {'enrolled':True,'valid':False,'expires':None}
    try:load(root,now=now,backend=backend);valid=True
    except Exception:valid=False
    return {'enrolled':True,'valid':valid,'expires':expires}

def revoke(root,*,confirmed=False,backend=None):
    if confirmed is not True:raise ValueError('Explicit revocation required')
    root=_root(root);p=root/NAME
    blob=None
    if available(root):
        with p.open('rb') as f:blob=f.read(MAX_BYTES+1)
    p.unlink(missing_ok=True)
    (root/'service-review-status.json').unlink(missing_ok=True)
    cleanup='not_applicable'
    if blob and blob.startswith(secret_service.PREFIX):
        cleanup='manual_keyring_verification_required'
        try:(backend if backend is not None else secret_service).delete(blob,context(root))
        except Exception:cleanup='keyring_cleanup_failed_manual_removal_required'
    return {'enrolled':False,'keyring_cleanup':cleanup}
