"""Local, operator-attested remediation checklist for reported breach cases."""
from datetime import datetime,timezone
from pathlib import Path
from .local_storage import reading
from urllib.parse import urlsplit
from .account_cleanup import host_target
from .exposure import active_self
from .service_cases import ServiceCases
from .removal import stamp

STEPS={
    'notice_review':'Review the notice via an independently trusted provider route',
    'password_reset':'Replace affected and reused passwords with unique passwords',
    'mfa_review':'Review or enable MFA and recovery methods',
    'session_review':'Review sessions, revoke unfamiliar sessions and tokens',
    'activity_review':'Review account activity and recovery changes',
    'identity_review':'Assess financial or identity exposure and appropriate protection',
}
STATUSES=('pending','completed','not_applicable')

def _context(root,vault,profile_id):
    root=Path(root).resolve()
    if root!=vault.path.parent.resolve():raise ValueError('Directory mismatch')
    return root,active_self(vault,profile_id)

def _progress(data):
    if not isinstance(data,dict):raise ValueError('Invalid service payload')
    if 'remediation' in data and data.get('service_id')!='breach':
        raise ValueError('Remediation belongs to a breach case only')
    raw=data.get('remediation',{})
    if not isinstance(raw,dict) or not set(raw)<=STEPS.keys():raise ValueError('Invalid remediation record')
    result={}
    for step in STEPS:
        if step not in raw:
            result[step]={'status':'pending','at':None}
            continue
        value=raw[step]
        if not isinstance(value,dict) or set(value)!={'status','at'} or value['status'] not in STATUSES or not isinstance(value['at'],str):
            raise ValueError('Invalid remediation record')
        try:
            at=datetime.fromisoformat(value['at'])
            if stamp(at)!=value['at']:raise ValueError('Noncanonical timestamp')
        except (ValueError,OverflowError,TypeError):
            raise ValueError('Invalid remediation timestamp') from None
        result[step]=dict(value)
    return result

def validate_payload(data):
    """Validate optional remediation extension, without requiring a live profile."""
    _progress(data)

def _cases(root,vault,profile_id,now):
    path=root/'exposures.vault'
    if not path.exists() and not path.is_symlink():return []
    store=ServiceCases(root,vault)
    result=[]
    for row in store.list(now,profile_id=profile_id):
        if row['service_id']!='breach':continue
        d=store.get(row['id'])
        if (d['profile_id'],d['service_id'],d['state'],d['next_review'])!=(profile_id,'breach',row['state'],row['next_review']):raise ValueError('Case changed')
        result.append((row,d))
    return result

@reading()
def snapshot(root,vault,profile_id,*,now=None):
    root,profile=_context(root,vault,profile_id)
    now=now or datetime.now(timezone.utc);current=stamp(now)
    rows=[]
    for row,d in _cases(root,vault,profile_id,now):
        steps=_progress(d)
        if any(x['at'] and x['at']>current for x in steps.values()):raise ValueError('Future remediation timestamp')
        rows.append({'id':row['id'],'host':urlsplit(d['target']).hostname,'state':row['state'],
                     'next_review':row['next_review'],'due':row['due'],'updated':d['updated'],'steps':steps,
                     'pending':sum(x['status']=='pending' for x in steps.values())})
    if active_self(vault,profile_id)!=profile:raise ValueError('Profile changed')
    rows.sort(key=lambda r:(not bool(r['pending']),not r['due'],r['next_review'] or '',r['host'] or '',r['id']))
    return {'rows':rows,'tracked':len(rows),'pending_cases':sum(bool(r['pending']) for r in rows),
            'due_cases':sum(r['due'] for r in rows),'external_actions':0,'breach_verified':False}

def add(root,vault,profile_id,host,*,confirmed=False,now=None):
    if confirmed is not True:raise ValueError('Explicit self-case confirmation required')
    root,profile=_context(root,vault,profile_id)
    now=now or datetime.now(timezone.utc);stamp(now)
    url=host_target(host)
    matches=[row['id'] for row,d in _cases(root,vault,profile_id,now) if urlsplit(d['target']).hostname==urlsplit(url).hostname]
    if active_self(vault,profile_id)!=profile:raise ValueError('Profile changed')
    if matches:return {'status':'existing' if len(matches)==1 else 'multiple_cases_review_required','id':matches[0] if len(matches)==1 else None,'external_actions':0}
    i=ServiceCases(root,vault).add(profile_id,'breach',url,confirmed=True,now=now)
    return {'status':'planned','id':i,'external_actions':0}

def record(root,vault,profile_id,selected,step,status,*,attested=False,now=None):
    if attested is not True or step not in STEPS or status not in STATUSES:
        raise ValueError('Explicit actual step attestation required')
    root,profile=_context(root,vault,profile_id)
    now=now or datetime.now(timezone.utc);current=stamp(now)
    if selected not in snapshot(root,vault,profile_id,now=now)['rows']:raise ValueError('Case changed')
    store=ServiceCases(root,vault);i=selected['id']
    with store.ledger.db() as db:
        db.execute('BEGIN IMMEDIATE')
        row=db.execute('SELECT payload FROM service_cases WHERE id=?',(i,)).fetchone()
        if not row:raise ValueError('Case unavailable')
        data=store.ledger.decode(i,row['payload'])
        if (data['profile_id'],data['service_id'],data['state'],data['updated'],data['next_review'])!=(profile_id,'breach',selected['state'],selected['updated'],selected['next_review']):
            raise ValueError('Case changed')
        steps=_progress(data)
        if steps!=selected['steps'] or active_self(vault,profile_id)!=profile:raise ValueError('Case or profile changed')
        if current<data['updated'] or any(x['at'] and current<x['at'] for x in steps.values()):raise ValueError('Stale review timestamp')
        # Do not mark a breach verified, mutate the case state, or replace its reminder.
        raw=dict(data.get('remediation',{}))
        raw[step]={'status':status,'at':current}
        data['remediation']=raw
        db.execute('UPDATE service_cases SET payload=? WHERE id=?',(store.ledger.seal(i,data),i))
    return {'status':status,'external_actions':0,'breach_verified':False}
