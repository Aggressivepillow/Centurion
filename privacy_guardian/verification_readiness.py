"""Authenticated pilot readiness snapshot, never a live execution grant."""
import hashlib
import hmac
import json
import os
from contextlib import closing
from dataclasses import asdict
from datetime import datetime,timedelta,timezone
from pathlib import Path
from .backup_set import digest,regular,read_db,check_db
from .controls import require_running,present
from .local_keys import unlock
from .registry import Broker
from .rotation import derive
from .removal import stamp
from .verification_attempts import validate_snapshot
from . import verification_policy

NAME='verification-readiness.json'
LEDGER='verification-attempts.db'
LIFETIME=timedelta(days=7)
MAX_BYTES=32768

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()

def mac(key,data):
    return hmac.new(derive(key,b'pg-verification-readiness-v1'),canonical(data),hashlib.sha256).hexdigest()

def root_binding(root):
    return hashlib.sha256(os.path.normcase(str(root.resolve())).encode()).hexdigest()

def snapshot(root,key,broker_ids,now):
    require_running(root)
    if not isinstance(broker_ids,list) or not 1<=len(broker_ids)<=100 or any(not isinstance(i,str) for i in broker_ids) or broker_ids!=sorted(set(broker_ids)):
        raise ValueError('Explicit sorted unique broker selection required')
    if any(present(root,LEDGER+s) for s in ('-wal','-shm','-journal')):
        raise ValueError('Resolve attempt database sidecars')
    check_db(root/'identity.vault',key)
    before=digest(root/LEDGER)
    validate_snapshot(root/LEDGER)
    with closing(read_db(root/'registry.db')) as db:
        brokers={i:Broker(**json.loads(raw)) for i,raw in db.execute('SELECT id,payload FROM broker_registry')}
    policies={}
    for i in broker_ids:
        broker=brokers.get(i);policy=verification_policy.POLICIES.get(i)
        if broker is None or not verification_policy.policy_current(policy,broker,today=now.astimezone(timezone.utc).date()):
            raise ValueError('Current reviewed policy required for every selected broker')
        p=asdict(policy)
        p['reviewed_on']=policy.reviewed_on.isoformat();p['expires_on']=policy.expires_on.isoformat()
        policies[i]=hashlib.sha256(canonical(p)).hexdigest()
    if digest(root/LEDGER)!=before:raise ValueError('Attempt history changed')
    require_running(root)
    return {'directory':root_binding(root),'wrapped_key':digest(root/'identity.key'),
            'attempt_digest':before,'policies':policies}

def prepare(root,passphrase,broker_ids,*,confirmed=False,now=None):
    if confirmed is not True:raise ValueError('Explicit pilot readiness approval required')
    root=Path(root).resolve();now=now or datetime.now(timezone.utc)
    t=stamp(now);key=unlock(regular(root/'identity.key'),passphrase)
    data={'format':'PG-VERIFICATION-READINESS-1','issued':t,'expires':stamp(now+LIFETIME),
          'snapshot':snapshot(root,key,broker_ids,now)}
    raw=canonical({'data':data,'mac':mac(key,data)})
    if len(raw)>MAX_BYTES:raise ValueError('Readiness record too large')
    fd=os.open(root/NAME,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return check(root,key,now=now)

def check(root,key,*,now=None):
    root=Path(root).resolve();now=now or datetime.now(timezone.utc)
    try:
        t=stamp(now);path=regular(root/NAME)
        with path.open('rb') as f:raw=f.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES:raise ValueError('Oversized readiness record')
        envelope=json.loads(raw);data=envelope['data']
        if data['format']!='PG-VERIFICATION-READINESS-1' or not hmac.compare_digest(mac(key,data),envelope['mac']):
            raise ValueError('Invalid readiness record')
        issued=datetime.fromisoformat(data['issued']);expires=datetime.fromisoformat(data['expires'])
        if expires-issued!=LIFETIME or not data['issued']<=t<data['expires']:
            raise ValueError('Readiness record expired or clock changed')
        selected=sorted(data['snapshot']['policies'])
        if snapshot(root,key,selected,now)!=data['snapshot'] or path.read_bytes()!=raw:
            raise ValueError('Readiness inputs changed')
        return {'status':'snapshot_current','selected_brokers':len(selected),'expires':data['expires'],'external_authorized':False}
    except Exception:
        return {'status':'unavailable','selected_brokers':0,'expires':None,'external_authorized':False}

def withdraw(root,*,confirmed=False):
    if confirmed is not True:raise ValueError('Explicit withdrawal required')
    (Path(root)/NAME).unlink(missing_ok=True)
    return {'status':'unavailable','external_authorized':False}
