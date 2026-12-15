"""Scheduled local aggregate checks using read-only SQLite connections."""
import json
import os
import tempfile
from collections import Counter
from contextlib import closing
from pathlib import Path
from datetime import datetime,timezone
from .backup_set import read_db,digest
from .vault import _open,_aad,CHECK_AAD
from .exposure import aad,observation_data
from .rotation import derive
from .removal import stamp
from .controls import require_running
from .service_credentials import load,available,NAME,MAX_BYTES
from . import dpapi

DUE_KINDS=('manual_request','email_review','authorization_review','listing_review','discovery_review','privacy_service_review','phone_privacy_review','adult_consent_review','adult_case_review','post_claim_followup','enrolled_listing_review','orphaned_request_review')
REVIEW_KINDS=('legacy_request_review','authorization_review','uncertain_delivery_review','confirmation_or_followup_review','post_claim_review','listing_verification','recurrence_review','identity_review','discovery_review','privacy_service_review','phone_privacy_review','adult_consent_review','adult_case_review','post_claim_followup','enrolled_listing_review','orphaned_request_review')

def credential_stamp(root):
    root=Path(root);require_running(root)
    from .backup_set import regular
    if regular(root/NAME).stat().st_size>MAX_BYTES:raise ValueError('Invalid credential')
    return (digest(root/NAME),digest(root/'identity.key'))

def review(root,key,now,*,detailed=False):
    root=Path(root);t=stamp(now);active=set();phone_due=0;adult_due=Counter();enrolled={}
    from .phone_privacy import profile_rows
    from .representative_cases import reminder_rows
    with closing(read_db(root/'identity.vault')) as db:
        row=db.execute("SELECT value FROM metadata WHERE name='key_check'").fetchone()
        if not row or _open(key,row[0],CHECK_AAD)!=b'vault-ready':raise ValueError('Invalid key')
        for i,blob in db.execute('SELECT id,ciphertext FROM profiles'):
            p=json.loads(_open(key,blob,_aad(i)))
            adult_due.update(row['kind'] for row in reminder_rows(p,today=now.date()))
            if p['authorization']=='self':
                active.add(i)
                if p.get('verification_enrollments'):enrolled[i]=p
                phone_due+=sum(row['due'] for row in profile_rows(p,now=now))
    counts=Counter(adult_due);actions=Counter(adult_due)
    counts['phone_privacy_review']=phone_due;actions['phone_privacy_review']=phone_due
    with closing(read_db(root/'operations.db')) as db:
        counts['manual_request']=db.execute('SELECT count(*) FROM tracked WHERE due<=?',(t,)).fetchone()[0]
        actions['legacy_request_review']=counts['manual_request']
    with closing(read_db(root/'delivery.db')) as db:
        columns={row[1] for row in db.execute('PRAGMA table_info(delivery)')}
        linked=[dict(zip(('profile_id','exposure_id','updated'),row)) for row in db.execute("SELECT profile_id,exposure_id,updated FROM delivery WHERE exposure_id IS NOT NULL")] if 'exposure_id' in columns else []
        claims=[dict(zip(('profile_id','procedure_id','state','updated','exposure_id'),row)) for row in db.execute("SELECT profile_id,procedure_id,state,updated,exposure_id FROM delivery WHERE state='completion_claimed'")] if 'exposure_id' in columns else []
        for profile,state,due in db.execute('SELECT profile_id,state,next_review FROM delivery'):
            if state in ('reserved','followup_reserved','delivery_uncertain','manual_review','recurrence') or (due and due<=t):
                counts['email_review' if profile in active else 'authorization_review']+=1
                if profile not in active:actions['authorization_review']+=1
                elif state in ('reserved','followup_reserved','delivery_uncertain','manual_review'):actions['uncertain_delivery_review']+=1
                elif state=='completion_claimed':actions['post_claim_review']+=1
                elif state=='recurrence':actions['recurrence_review']+=1
                else:actions['confirmation_or_followup_review']+=1
    owned=set()
    targets={(r['profile_id'],r['exposure_id']) for r in linked if r['profile_id'] in active}
    p=root/'exposures.vault'
    if p.exists() or p.is_symlink():
        k=derive(key,b'pg-exposure-data-v1')
        with closing(read_db(p)) as db:
            row=db.execute("SELECT value FROM exposure_meta WHERE name='keycheck'").fetchone()
            if not row or _open(k,row[0],b'pg-exposure-keycheck-v1')!=b'ready':raise ValueError('Invalid exposure key')
            tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            # Separate derived post-claim reminders, not new ledger writes.
            from .verification_enrollment import due_entry
            from .registry import Broker
            from .listing_verification import classify_snapshot,ClaimIndex,unavailable_followup
            with closing(read_db(root/'registry.db')) as reg:
                brokers={i:Broker(**json.loads(payload)) for i,payload in reg.execute('SELECT id,payload FROM broker_registry')}
            cases=[]
            if 'service_cases' in tables:
                for i,blob in db.execute('SELECT id,payload FROM service_cases'):
                    data=json.loads(_open(k,blob,aad(i)))
                    if data['service_id']=='broker-form':cases.append((i,data))
            claim_index=ClaimIndex(claims,cases,now=now)
            if claim_index:
                for i,blob in db.execute('SELECT id,payload FROM exposures'):
                    data=json.loads(_open(k,blob,aad(i)))
                    if data['profile_id'] not in active:continue
                    requests,matched_cases=claim_index.candidates(i,data)
                    if not requests and not matched_cases:continue
                    try:
                        broker=brokers[data['broker_id']]
                        observations=[observation_data(k,eid,i,payload) for eid,payload in db.execute('SELECT id,payload FROM observations WHERE exposure_id=? ORDER BY rowid',(i,))]
                        r=classify_snapshot(i,data,broker,requests,matched_cases,observations,now=now)
                    except (ValueError,KeyError):
                        r=unavailable_followup(requests,matched_cases)
                    if r and r['followup_is_due']:
                        counts['post_claim_followup']+=1;actions['post_claim_followup']+=1
            for table,kind in (('exposures','listing_review'),('discovery_watch','discovery_review'),('service_cases','privacy_service_review')):
                if table not in tables:continue
                for i,blob in db.execute('SELECT id,payload FROM '+table):
                    data=json.loads(_open(k,blob,aad(i)))
                    if table=='exposures' and (data['profile_id'],i) in targets:owned.add((data['profile_id'],i))
                    if data['profile_id'] in active and data['next_review'] and data['next_review']<=t:
                        counts[kind]+=1
                        if kind=='listing_review':
                            broker=brokers.get(data['broker_id'])
                            profile=enrolled.get(data['profile_id'])
                            if broker is not None and profile is not None and due_entry(data['profile_id'],profile,i,data,broker,now=now):
                                counts['enrolled_listing_review']+=1;actions['enrolled_listing_review']+=1
                            if data['confidence']!='high_confidence':actions['identity_review']+=1
                            elif data['state'] in ('operator_observed_absent','observed_recurrence'):actions['recurrence_review']+=1
                            else:actions['listing_verification']+=1
                        else:actions[kind]+=1
    from .request_reconciliation import orphaned_requests
    counts['orphaned_request_review']=len(orphaned_requests(linked,owned,active,now=now))
    actions['orphaned_request_review']=counts['orphaned_request_review']
    due={n:counts[n] for n in DUE_KINDS}
    return (due,{n:actions[n] for n in REVIEW_KINDS}) if detailed else due

def verification_health(root,key,now):
    """Read-only checkpoint health; no creation of state, attempts or locks."""
    from . import verification_readiness as readiness,verification_execution_state as execution
    from .controls import present
    def health():
        return {'readiness':'not_configured','rehearsal':'not_configured','external_authorized':False}
    result=health()
    if present(root,readiness.NAME):
        result['readiness']='current' if readiness.check(root,key,now=now)['status']=='snapshot_current' else 'unavailable'
    if present(root,execution.NAME) or present(root,execution.LOCK):
        result['rehearsal']='unavailable'
        try:
            if present(root,execution.LOCK):return result
            execution.read(root,key,now)
            if not present(root,execution.LOCK):result['rehearsal']='current'
        except Exception:pass
    return result

def calculate(root,*,now=None,backend=None):
    root=Path(root)
    if not root.is_dir():raise ValueError('Local data directory required')
    now=now or datetime.now(timezone.utc)
    result={'format':'PG-SERVICE-REVIEW-1','checked_at':stamp(now),'status':'unavailable','due_counts':None,'review_counts':None,'verification_health':None}
    try:
        generation=credential_stamp(root)
        key=load(root,now=now,backend=backend)
        counts,actions=review(root,key,now,detailed=True)
        health=verification_health(root,key,now)
        if credential_stamp(root)!=generation:raise ValueError('Credential changed')
        result.update(status='ok',due_counts=counts,review_counts=actions,verification_health=health)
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
