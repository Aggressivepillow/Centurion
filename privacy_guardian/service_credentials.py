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
    p=Path(root)/NAME
    return p.is_file() and not p.is_symlink()

def select_backend():
    if sys.platform=='win32':return dpapi
    if sys.platform=='linux':return secret_service
    raise ValueError('No supported OS credential provider')

def enroll(root,passphrase,*,confirmed=False,now=None,backend=None):
    if confirmed is not True:raise ValueError('Explicit service key enrollment required')
    root=Path(root).resolve();require_running(root)
    backend=backend if backend is not None else select_backend()
    now=utc(now)
    wrapped=regular(root/'identity.key')
    prior=digest(wrapped);key=unlock(wrapped,passphrase)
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

def load(root,*,now=None,backend=None):
    root=Path(root).resolve();require_running(root)
    backend=backend if backend is not None else select_backend()
    now=utc(now);p=regular(root/NAME)
    with p.open('rb') as f:blob=f.read(MAX_BYTES+1)
    if not 1<=len(blob)<=MAX_BYTES:raise ValueError('Invalid credential')
    data=json.loads(backend.unprotect(blob,context(root)))
    if data.get('format')!='PG-LOCAL-REVIEW-1':raise ValueError('Invalid credential')
    issued=datetime.fromisoformat(data['issued']);expires=datetime.fromisoformat(data['expires'])
    if issued.tzinfo is None or expires.tzinfo is None or expires-issued!=LIFETIME or not issued<=now<expires:
        raise ValueError('Credential expired or clock changed')
    if not hmac.compare_digest(data['wrapped_digest'],digest(root/'identity.key')):raise ValueError('Vault wrapping key changed; reenroll')
    key=bytes.fromhex(data['key'])
    if len(key)!=32:raise ValueError('Invalid service key')
    check_db(root/'identity.vault',key)
    require_running(root)
    if not available(root) or p.read_bytes()!=blob:raise ValueError('Credential changed or revoked')
    return key

def revoke(root,*,confirmed=False,backend=None):
    if confirmed is not True:raise ValueError('Explicit revocation required')
    root=Path(root).resolve();p=root/NAME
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
