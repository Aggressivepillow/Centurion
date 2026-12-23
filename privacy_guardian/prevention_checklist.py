"""Consolidated selected-self prevention checklist using existing service cases."""
from collections import Counter
from contextlib import closing
from datetime import date,datetime,timezone
import json
from pathlib import Path
from .local_storage import reading
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from .vault import _open
from .exposure import active_self,aad
from .local_storage import checked_directory,checked_file,connect_local
from .removal import stamp
from .services import service
from .service_cases import FIXED_TARGETS,REVIEWED,OUTCOMES,ServiceCases

GROUPS=(
    ('Credit and identity',('freeze-equifax','freeze-experian','freeze-transunion','freeze-chexsystems','freeze-nctue','credit-report','prescreen')),
    ('Account and device privacy',('google-security-check','ios-tracking','android-tracking','google-ad-privacy','microsoft-ad-privacy')),
    ('Browser and tracking',('online-tracking-review','daa-webchoices','gpc')),
)
ITEMS={sid:group for group,ids in GROUPS for sid in ids}

def _context(root,vault,profile_id):
    root=Path(root);checked_directory(root);root=root.resolve()
    if vault.path.parent.resolve()!=root:raise ValueError('Directory mismatch')
    return root,active_self(vault,profile_id)

def _read(root,vault,profile_id):
    path=root/'exposures.vault'
    if checked_file(path,missing_ok=True) is None:return {}
    key=HKDF(algorithm=hashes.SHA256(),length=32,salt=None,info=b'pg-exposure-data-v1').derive(vault.key)
    found={}
    with closing(connect_local(path,readonly=True)) as db:
        db.execute('BEGIN')
        check=db.execute("SELECT value FROM exposure_meta WHERE name='keycheck'").fetchone()
        if check is None or _open(key,check[0],b'pg-exposure-keycheck-v1')!=b'ready':raise ValueError('Invalid exposure key')
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='service_cases'").fetchone():return {}
        for i,raw in db.execute('SELECT id,payload FROM service_cases ORDER BY id'):
            data=json.loads(_open(key,raw,aad(i)))
            if data['profile_id']==profile_id and data['service_id'] in ITEMS:
                found.setdefault(data['service_id'],[]).append((i,data))
    return found

@reading()
def snapshot(root,vault,profile_id,*,now=None):
    root,profile=_context(root,vault,profile_id)
    now=now or datetime.now(timezone.utc);t=stamp(now)
    found=_read(root,vault,profile_id)
    rows=[]
    for sid,group in ITEMS.items():
        item=service(sid);outcome=OUTCOMES[item.scope]
        cases=found.get(sid,[])
        ident=None;next_review=None;updated=None;state=None;due=False
        if not cases:status='not_tracked'
        elif len(cases)!=1 or cases[0][1]['target']!=FIXED_TARGETS[sid]:status='reconciliation_required'
        else:
            ident,data=cases[0];state=data['state'];next_review=data['next_review'];updated=data['updated']
            for value in (updated,next_review):
                if not isinstance(value,str) or stamp(datetime.fromisoformat(value))!=value:raise ValueError('Invalid review timestamp')
            if state not in ('planned','submitted','provider_claimed','review_required','recurrence',outcome):raise ValueError('Invalid prevention state')
            if updated>t:status='reconciliation_required';ident=None
            else:
                due=next_review<=t
                status=('review_due' if due else 'review_recorded') if state==outcome else 'action_needed'
        current=0<=(now.astimezone(timezone.utc).date()-date.fromisoformat(REVIEWED[sid])).days<=90
        rows.append({'service_id':sid,'group':group,'name':item.name,'status':status,'case_id':ident,
                     'state':state,'updated':updated,'next_review':next_review,'due':due,'guide_current':current})
    if active_self(vault,profile_id)!=profile:raise ValueError('Profile changed; refresh')
    counts=Counter(r['status'] for r in rows)
    return {'rows':rows,'counts':{k:counts[k] for k in ('not_tracked','reconciliation_required','review_due','review_recorded','action_needed')},
            'total_items':len(rows),'due_items':sum(r['due'] for r in rows),'external_actions':0,'protection_verified':False}

def _selected(root,vault,profile_id,selected,now):
    if not isinstance(selected,dict):raise ValueError('Select an item')
    if selected not in snapshot(root,vault,profile_id,now=now)['rows']:raise ValueError('Checklist changed; refresh')
    return selected['service_id']

def enroll(root,vault,profile_id,selected,*,confirmed=False,consequences_reviewed=False,now=None):
    if confirmed is not True or consequences_reviewed is not True:raise ValueError('Explicit self and consequence review required')
    now=now or datetime.now(timezone.utc)
    sid=_selected(root,vault,profile_id,selected,now)
    if selected['status']!='not_tracked':raise ValueError('Existing or ambiguous case; refresh')
    return ServiceCases(root,vault).add(profile_id,sid,FIXED_TARGETS[sid],confirmed=True,consequences_reviewed=True,now=now)

def record(root,vault,profile_id,selected,*,observed=False,attested=False,now=None):
    if type(observed) is not bool or attested is not True:raise ValueError('Actual review attestation required')
    now=now or datetime.now(timezone.utc)
    sid=_selected(root,vault,profile_id,selected,now)
    if not selected['case_id'] or selected['status']=='reconciliation_required':raise ValueError('Select one enrolled case')
    store=ServiceCases(root,vault);data=store.get(selected['case_id'])
    if (data['profile_id'],data['service_id'],data['target'],data['state'],data['updated'],data['next_review'])!=(profile_id,sid,FIXED_TARGETS[sid],selected['state'],selected['updated'],selected['next_review']):
        raise ValueError('Case changed')
    state=OUTCOMES[service(sid).scope] if observed else 'review_required'
    if not observed and data['state']=='review_required':raise ValueError('Already requires review')
    return store.record(selected['case_id'],state,attested=True,now=now,expected=data)

def guide(root,vault,profile_id,selected,*,confirmed=False,opener=None,now=None):
    if confirmed is not True:raise ValueError('Explicit guide visit required')
    now=now or datetime.now(timezone.utc)
    _selected(root,vault,profile_id,selected,now)
    if not selected['case_id'] or not selected['guide_current']:raise ValueError('Track item or revalidate guide first')
    store=ServiceCases(root,vault)
    data=store.get(selected['case_id'])
    if data['profile_id']!=profile_id or data['service_id']!=selected['service_id']:raise ValueError('Case scope changed')
    return store.guide(selected['case_id'],confirmed=True,opener=opener,today=now.astimezone(timezone.utc).date())
