"""Scheduled local aggregate checks using read-only SQLite connections."""
import json
import os
import tempfile
from collections import Counter
from contextlib import closing
from pathlib import Path
from datetime import datetime,timezone
from .backup_set import read_db
from .vault import _open,_aad,CHECK_AAD
from .exposure import aad
from .rotation import derive
from .removal import stamp
from .controls import require_running
from .service_credentials import load,available
from . import dpapi

def review(root,key,now):
    root=Path(root);t=stamp(now);active=set()
    with closing(read_db(root/'identity.vault')) as db:
        row=db.execute("SELECT value FROM metadata WHERE name='key_check'").fetchone()
        if not row or _open(key,row[0],CHECK_AAD)!=b'vault-ready':raise ValueError('Invalid key')
        for i,blob in db.execute('SELECT id,ciphertext FROM profiles'):
            if json.loads(_open(key,blob,_aad(i)))['authorization']=='self':active.add(i)
    counts=Counter()
    with closing(read_db(root/'operations.db')) as db:
        counts['manual_request']=db.execute('SELECT count(*) FROM tracked WHERE due<=?',(t,)).fetchone()[0]
    with closing(read_db(root/'delivery.db')) as db:
        for profile,state,due in db.execute('SELECT profile_id,state,next_review FROM delivery'):
            if state in ('reserved','followup_reserved','delivery_uncertain','manual_review','recurrence') or (due and due<=t):
                counts['email_review' if profile in active else 'authorization_review']+=1
    p=root/'exposures.vault'
    if p.exists() or p.is_symlink():
        k=derive(key,b'pg-exposure-data-v1')
        with closing(read_db(p)) as db:
            row=db.execute("SELECT value FROM exposure_meta WHERE name='keycheck'").fetchone()
            if not row or _open(k,row[0],b'pg-exposure-keycheck-v1')!=b'ready':raise ValueError('Invalid exposure key')
            tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            for table,kind in (('exposures','listing_review'),('discovery_watch','discovery_review'),('service_cases','privacy_service_review')):
                if table not in tables:continue
                for i,blob in db.execute('SELECT id,payload FROM '+table):
                    data=json.loads(_open(k,blob,aad(i)))
                    if data['profile_id'] in active and data['next_review'] and data['next_review']<=t:counts[kind]+=1
    return {n:counts[n] for n in ('manual_request','email_review','authorization_review','listing_review','discovery_review','privacy_service_review')}

def calculate(root,*,now=None,backend=None):
    root=Path(root)
    if not root.is_dir():raise ValueError('Local data directory required')
    now=now or datetime.now(timezone.utc)
    result={'format':'PG-SERVICE-REVIEW-1','checked_at':stamp(now),'status':'unavailable','due_counts':None}
    try:
        key=load(root,now=now,backend=backend)
        counts=review(root,key,now)
        require_running(root)
        if not available(root):raise ValueError('Credential revoked')
        result.update(status='ok',due_counts=counts)
    except Exception:
        # Never expose decryption or database exception text.
        pass
    return result

def publish(root,result):
    root=Path(root)
    fd,name=tempfile.mkstemp(prefix='service-review-',suffix='.tmp',dir=root)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(result,f);f.flush();os.fsync(f.fileno())
        os.replace(name,root/'service-review-status.json')
    finally:Path(name).unlink(missing_ok=True)
    return result

def run(root,*,now=None,backend=None):
    return publish(root,calculate(root,now=now,backend=backend))

def smoke():
    """Real DPAPI round trip, synthetic key, no enrollment or external requests."""
    import secrets
    data=secrets.token_bytes(32);entropy=b'PG-synthetic-smoke'
    blob=dpapi.protect(data,entropy)
    assert dpapi.unprotect(blob,entropy)==data
    try:dpapi.unprotect(blob,b'wrong entropy')
    except ValueError:pass
    else:raise AssertionError('DPAPI entropy mismatch accepted')
