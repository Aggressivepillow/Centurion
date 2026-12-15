"""Local self-account cleanup using the existing encrypted service case tracker."""
import re
from pathlib import Path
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
