"""Authenticated changing attempt checkpoint for synthetic rehearsals only.

Two-file updates are intentionally fail closed, not crash atomic.
"""
import hashlib
import hmac
import json
import os
import tempfile
from contextlib import contextmanager
from datetime import datetime,timezone,timedelta
from pathlib import Path
from . import verification_readiness as readiness
from . import verification_policy
from .backup_set import regular,digest
from .local_keys import unlock
from .rotation import derive
from .removal import stamp
from .verification_attempts import Attempts

NAME='verification-execution-state.json'
LOCK=NAME+'.lock'
LIFETIME=timedelta(hours=24)
MAX_BYTES=32768

def tag(key,data):
    return hmac.new(derive(key,b'pg-verification-execution-state-v1'),readiness.canonical(data),hashlib.sha256).hexdigest()

@contextmanager
def locked(root):
    path=root/LOCK
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    os.close(fd)
    try:yield
    finally:path.unlink(missing_ok=True)

def publish(root,key,data,*,initial=False):
    raw=readiness.canonical({'data':data,'mac':tag(key,data)})
    if len(raw)>MAX_BYTES:raise ValueError('Execution state too large')
    dest=root/NAME
    if initial:
        fd=os.open(dest,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    else:
        fd,name=tempfile.mkstemp(prefix='verification-state-',suffix='.tmp',dir=root)
        try:
            with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
            os.replace(name,dest)
        finally:Path(name).unlink(missing_ok=True)

def require_parent(root,data):
    """Withdrawal or replacement of the original approval invalidates execution."""
    expected=data.get('readiness_digest')
    if not isinstance(expected,str) or not hmac.compare_digest(digest(root/readiness.NAME),expected):
        raise ValueError('Original readiness approval unavailable or changed')

def read(root,key,now):
    path=regular(root/NAME)
    with path.open('rb') as f:raw=f.read(MAX_BYTES+1)
    if not 1<=len(raw)<=MAX_BYTES:raise ValueError('Invalid execution state')
    envelope=json.loads(raw);data=envelope['data']
    if data['format']!='PG-VERIFICATION-FIXTURE-STATE-1' or not hmac.compare_digest(tag(key,data),envelope['mac']):
        raise ValueError('Execution state authentication failed')
    require_parent(root,data)
    t=stamp(now)
    issued=datetime.fromisoformat(data['issued']);expires=datetime.fromisoformat(data['expires'])
    if expires-issued!=LIFETIME or not data['issued']<=data['updated']<=t<data['expires']:
        raise ValueError('Execution state expired or clock changed')
    if type(data['sequence']) is not int or data['sequence']<0:raise ValueError('Invalid sequence')
    ids=sorted(data['snapshot']['policies'])
    if any(not verification_policy.POLICIES[i].domain.endswith('.invalid') for i in ids):
        raise ValueError('Synthetic policies only')
    if readiness.snapshot(root,key,ids,now)!=data['snapshot'] or path.read_bytes()!=raw:
        raise ValueError('Execution state or attempt history changed')
    return data

def prepare(root,passphrase,broker_ids,*,confirmed=False,now=None):
    if confirmed is not True:raise ValueError('Explicit fixture rehearsal approval required')
    root=Path(root).resolve();now=now or datetime.now(timezone.utc)
    key=unlock(regular(root/'identity.key'),passphrase)
    with locked(root):
        if readiness.check(root,key,now=now)['status']!='snapshot_current':
            raise ValueError('Current readiness checkpoint required')
        # Match the exact broker selection approved by readiness.
        snap=readiness.snapshot(root,key,broker_ids,now)
        path=regular(root/readiness.NAME)
        with path.open('rb') as f:raw=f.read(readiness.MAX_BYTES+1)
        if len(raw)>readiness.MAX_BYTES:raise ValueError('Invalid readiness record')
        e=json.loads(raw);d=e['data']
        if not hmac.compare_digest(readiness.mac(key,d),e['mac']) or d['snapshot']!=snap or not d['issued']<=stamp(now)<d['expires']:
            raise ValueError('Readiness selection changed')
        if any(not verification_policy.POLICIES[i].domain.endswith('.invalid') for i in broker_ids):
            raise ValueError('Synthetic policies only')
        if stamp(now+LIFETIME)>d['expires']:raise ValueError('Readiness expires before rehearsal')
        data={'format':'PG-VERIFICATION-FIXTURE-STATE-1','issued':stamp(now),'updated':stamp(now),
              'expires':stamp(now+LIFETIME),'sequence':0,'snapshot':snap,
              'readiness_digest':hashlib.sha256(raw).hexdigest()}
        require_parent(root,data)
        publish(root,key,data,initial=True)
    return status(root,key,now=now)

def status(root,key,*,now=None):
    root=Path(root).resolve();now=now or datetime.now(timezone.utc)
    try:
        with locked(root):data=read(root,key,now)
        return {'status':'fixture_state_current','sequence':data['sequence'],'external_authorized':False}
    except Exception:return {'status':'unavailable','sequence':None,'external_authorized':False}

def require_selected(root,key,broker_id,*,now):
    root=Path(root).resolve()
    with locked(root):
        data=read(root,key,now)
        if broker_id not in data['snapshot']['policies']:raise ValueError('Broker not selected')

def transition(root,key,broker_id,listing_key,broker_key,*,now,action,reservation=None,outcome=None):
    """Trusted synthetic callers only; no network or identity disclosure."""
    root=Path(root).resolve()
    with locked(root):
        data=read(root,key,now)
        if broker_id not in data['snapshot']['policies']:raise ValueError('Broker not selected')
        a=Attempts(root)
        if action=='reserve':
            result=a.reserve(listing_key,broker_key,now=now,interval_days=verification_policy.POLICIES[broker_id].interval_days)
        elif action=='finish':
            a.require_active(reservation,listing_key,broker_key,now=now)
            result=a.finish(reservation,outcome,now=now)
        else:raise ValueError('Invalid transition')
        current=readiness.snapshot(root,key,sorted(data['snapshot']['policies']),now)
        if any(current[k]!=v for k,v in data['snapshot'].items() if k!='attempt_digest'):
            raise ValueError('Execution prerequisites changed')
        require_parent(root,data)
        data.update(snapshot=current,updated=stamp(now),sequence=data['sequence']+1)
        publish(root,key,data)
        return result

def withdraw(root,*,confirmed=False):
    if confirmed is not True:raise ValueError('Explicit withdrawal required')
    root=Path(root).resolve()
    with locked(root):(root/NAME).unlink(missing_ok=True)
    return {'status':'unavailable','external_authorized':False}
