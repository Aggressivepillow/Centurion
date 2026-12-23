"""Local self-account cleanup using the existing encrypted service case tracker."""
import re
import hashlib
import hmac
import json
import uuid
from pathlib import Path
from .local_storage import reading
from datetime import datetime,timezone
from urllib.parse import urlsplit
from .custom_removal import canonical
from .exposure import active_self
from .service_cases import ServiceCases
from .removal import stamp

CHECKLIST=(
    'Confirm this is your own account and the provider is genuine.',
    'Review subscriptions, outstanding charges and refunds.',
    'Export needed files, receipts and messages; check retention rules.',
    'Move recovery email, linked sign-ins and MFA dependencies before closure.',
    'Review whether closure is reversible and whether deletion is a separate request.',
)
ACTIONS={
    'planned':('submitted','review_required','account_closure_claimed'),
    'submitted':('provider_claimed','review_required','account_closure_claimed'),
    'provider_claimed':('review_required','account_closure_claimed'),
    'review_required':('submitted','provider_claimed','account_closure_claimed'),
    'recurrence':('submitted','review_required','account_closure_claimed'),
    'account_closure_claimed':('review_required','recurrence','account_closure_claimed'),
}

def host_target(host):
    if not isinstance(host,str) or not host.isascii() or not host or len(host)>253:
        raise ValueError('Enter a provider hostname only')
    host=host.lower()
    if not re.fullmatch(r'[a-z0-9.-]+',host):raise ValueError('Enter a provider hostname only')
    validated=canonical('https://'+host+'/account')
    if validated!='https://'+host+'/account':
        raise ValueError('Enter a provider hostname only')
    return 'https://'+host+'/'

def _context(root,vault,profile_id):
    root=Path(root).resolve()
    if root!=vault.path.parent.resolve():raise ValueError('Directory mismatch')
    return root,active_self(vault,profile_id)

def _cases(root,vault,profile_id,now):
    path=root/'exposures.vault'
    if not path.exists() and not path.is_symlink():return []
    store=ServiceCases(root,vault)
    results=[]
    for row in store.list(now,profile_id=profile_id):
        if row['service_id']!='account':continue
        data=store.get(row['id'])
        if (data['profile_id'],data['service_id'],data['state'],data['next_review'])!=(profile_id,'account',row['state'],row['next_review']):
            raise ValueError('Account case changed; refresh')
        results.append((row,data))
    return results

@reading()
def snapshot(root,vault,profile_id,*,now=None):
    root,profile=_context(root,vault,profile_id)
    now=now or datetime.now(timezone.utc)
    stamp(now)
    cases=_cases(root,vault,profile_id,now)
    counts={}
    for _,data in cases:
        host=urlsplit(data['target']).hostname
        counts[host]=counts.get(host,0)+1
    rows=[]
    for row,data in cases:
        host=urlsplit(data['target']).hostname
        rows.append({'id':row['id'],'host':host,'state':row['state'],'due':row['due'],
                     'next_review':row['next_review'],'updated':data['updated'],
                     'same_host_cases':counts[host],'actions':ACTIONS.get(row['state'],())})
    if active_self(vault,profile_id)!=profile:raise ValueError('Profile changed')
    rows.sort(key=lambda r:(not r['due'],r['next_review'] or '',r['host'] or '',r['id']))
    return {'rows':rows,'due_rows':sum(r['due'] for r in rows),
            'external_actions':0,'backend_deletion_verified':False}

def add(root,vault,profile_id,host,*,confirmed=False,consequences_reviewed=False,now=None):
    if confirmed is not True or consequences_reviewed is not True:
        raise ValueError('Explicit ownership and consequence review required')
    root,profile=_context(root,vault,profile_id)
    now=now or datetime.now(timezone.utc)
    stamp(now)
    url=host_target(host)
    matches=[row['id'] for row,data in _cases(root,vault,profile_id,now)
             if urlsplit(data['target']).hostname==urlsplit(url).hostname]
    if active_self(vault,profile_id)!=profile:raise ValueError('Profile changed')
    if matches:
        return {'status':'existing' if len(matches)==1 else 'multiple_cases_review_required',
                'id':matches[0] if len(matches)==1 else None,'external_actions':0}
    i=ServiceCases(root,vault).add(profile_id,'account',url,confirmed=True,consequences_reviewed=True,now=now)
    return {'status':'planned','id':i,'external_actions':0}

def record(root,vault,profile_id,selected,state,*,attested=False,consequences_reviewed=False,now=None):
    if attested is not True or consequences_reviewed is not True:
        raise ValueError('Actual outcome and consequence review required')
    root,profile=_context(root,vault,profile_id)
    now=now or datetime.now(timezone.utc)
    if selected not in snapshot(root,vault,profile_id,now=now)['rows'] or state not in selected['actions']:
        raise ValueError('Account case changed or outcome unavailable')
    store=ServiceCases(root,vault)
    data=store.get(selected['id'])
    if (data['profile_id'],data['service_id'],data['state'],data['updated'],data['next_review'])!=(profile_id,'account',selected['state'],selected['updated'],selected['next_review']):
        raise ValueError('Account case changed')
    if active_self(vault,profile_id)!=profile:raise ValueError('Profile changed')
    return store.record(selected['id'],state,attested=True,now=now,expected=data)

MAX_BATCH=50

def _hosts(hosts):
    if not isinstance(hosts,(list,tuple)) or not 1<=len(hosts)<=MAX_BATCH:
        raise ValueError('Enter 1–50 provider hostnames')
    return sorted({urlsplit(host_target(host)).hostname for host in hosts})

def _batch_view(vault,profile_id,profile,hosts,cases):
    matches={h:[] for h in hosts}
    for ident,data in cases:
        if data['profile_id']!=profile_id or data['service_id']!='account':continue
        host=urlsplit(data['target']).hostname
        if host in matches:matches[host].append(ident)
    rows=[]
    for host,ids in matches.items():
        rows.append({'host':host,'status':'new' if not ids else 'existing' if len(ids)==1 else 'multiple_cases_review_required','existing_cases':len(ids)})
    # Bind the preview to current profile content and exact existing case identities,
    # without exposing these identities or personal attributes in the preview.
    token=hmac.new(vault.key,json.dumps(['account-batch-v1',profile_id,profile,[(h,sorted(ids)) for h,ids in matches.items()]],sort_keys=True,separators=(',',':')).encode(),hashlib.sha256).hexdigest()
    return {'rows':rows,'preview_token':token,'new_count':sum(r['status']=='new' for r in rows),'external_actions':0}

def preview_batch(root,vault,profile_id,hosts,*,now=None):
    root,profile=_context(root,vault,profile_id)
    hosts=_hosts(hosts)
    now=now or datetime.now(timezone.utc);stamp(now)
    cases=[(row['id'],data) for row,data in _cases(root,vault,profile_id,now)]
    if active_self(vault,profile_id)!=profile:raise ValueError('Profile changed')
    return _batch_view(vault,profile_id,profile,hosts,cases)

def add_batch(root,vault,profile_id,hosts,preview,*,confirmed=False,consequences_reviewed=False,now=None):
    if confirmed is not True or consequences_reviewed is not True:
        raise ValueError('Explicit ownership and consequence review required')
    root,profile=_context(root,vault,profile_id)
    hosts=_hosts(hosts)
    now=now or datetime.now(timezone.utc);t=stamp(now)
    store=ServiceCases(root,vault)
    created=[]
    with store.ledger.db() as db:
        db.execute('BEGIN IMMEDIATE')
        cases=[(i,store.ledger.decode(i,blob)) for i,blob in db.execute('SELECT id,payload FROM service_cases')]
        current=_batch_view(vault,profile_id,profile,hosts,cases)
        if current!=preview or active_self(vault,profile_id)!=profile:
            raise ValueError('Batch preview changed; refresh')
        for row in current['rows']:
            if row['status']!='new':continue
            url=host_target(row['host'])
            i=str(uuid.uuid4())
            fp=hmac.new(store.ledger.index,json.dumps(['service-case',profile_id,'account',url],separators=(',',':')).encode(),hashlib.sha256).hexdigest()
            data={'profile_id':profile_id,'service_id':'account','target':url,'state':'planned','updated':t,'next_review':t,'history':[{'state':'planned','at':t}]}
            db.execute('INSERT INTO service_cases VALUES (?,?,?)',(i,fp,store.ledger.seal(i,data)))
            created.append(i)
        if active_self(vault,profile_id)!=profile:raise ValueError('Profile changed during batch enrollment')
    return {'created':len(created),'existing':len(hosts)-len(created),'external_actions':0,'backend_deletion_verified':False}
