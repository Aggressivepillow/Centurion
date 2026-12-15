"""Adult subject-reported privacy cases; no external representative authorization."""
from datetime import date,timedelta
import uuid
from .provider_history import consent_state,today_value
from .planning import ROUTES
from .operations import PROCEDURES as FORMS
from .outbound import PROCEDURES as EMAILS

SCOPE='subject_reported_cases_only'
STATES=('planned','subject_reported_submitted','subject_reported_acknowledged','subject_reported_completed','subject_reported_denied','needs_review')
MAX_CASES=100
CHECK_OUTCOMES=('subject_reported_not_found','subject_reported_possible_reappearance','subject_reported_inconclusive')
def current(p,today):
    if consent_state(p,today=today)!='local_only':return False
    c=p.get('case_consent',{})
    return (c.get('scope')==SCOPE and c.get('parent_generation')==p['local_consent'].get('generation')
            and date.fromisoformat(p['local_consent']['recorded'])<=date.fromisoformat(c['recorded'])<=today<date.fromisoformat(c['expires'])<=date.fromisoformat(p['local_consent']['expires']))

def grant(vault,i,*,adult_confirmed=False,subject_confirmed=False,scope_confirmed=False,today=None,expected=None):
    if adult_confirmed is not True or subject_confirmed is not True or scope_confirmed is not True:
        raise ValueError('Explicit adult subject permission for local case records required')
    today=today_value(today)
    def update(p):
        if expected is not None and p!=expected:raise ValueError('Profile changed; refresh consent')
        if consent_state(p,today=today)!='local_only':raise ValueError('Current local history consent required first')
        old=p.get('case_consent')
        if old and today<date.fromisoformat(old['recorded']):raise ValueError('Stale consent')
        c={'scope':SCOPE,'generation':uuid.uuid4().hex,'parent_generation':p['local_consent'].get('generation'),'recorded':today.isoformat(),'expires':min(today+timedelta(days=90),date.fromisoformat(p['local_consent']['expires'])).isoformat()}
        p['case_consent']=c
        return dict(c)
    return vault._update_local_profile(i,update)

def withdraw(vault,i,*,confirmed=False,expected=None):
    if confirmed is not True:raise ValueError('Explicit withdrawal required')
    def update(p):
        if expected is not None and p!=expected:raise ValueError('Profile changed; refresh consent')
        p.pop('case_consent',None)
    return vault._update_local_profile(i,update)

def clear(vault,i,*,confirmed=False):
    if confirmed is not True:raise ValueError('Explicit local deletion required')
    def update(p):return len(p.pop('subject_cases',{}))
    return vault._update_local_profile(i,update)

def status(vault,i,*,today=None):
    today=today_value(today);p=vault.get(i)
    return {'current':current(p,today),'history_consent':consent_state(p,today=today),
            'expires':p['case_consent']['expires'] if current(p,today) else None,'external_authorized':False}

def eligible(*,today=None):
    today=today_value(today)
    result=[]
    for domain,(kind,pid) in ROUTES.items():
        proc=(FORMS if kind=='form' else EMAILS).get(pid)
        if proc and 0<=(today-date.fromisoformat(proc['reviewed'])).days<=90:
            result.append(domain)
    return sorted(result)

def cases(vault,i,*,today=None):
    today=today_value(today);p=vault.get(i)
    if not current(p,today):raise ValueError('Current adult case consent required')
    return [dict(row,domain=d) for d,row in sorted(p.get('subject_cases',{}).items())]

def record(vault,i,domain,state,*,attested=False,today=None,expected=None):
    if attested is not True or state not in STATES:raise ValueError('Explicit subject-reported status required')
    today=today_value(today)
    def update(p):
        if expected is not None and p!=expected:raise ValueError('Profile changed; refresh cases')
        if not current(p,today):raise ValueError('Current adult case consent required')
        store=p.setdefault('subject_cases',{})
        prior=store.get(domain)
        if prior is None and (domain not in eligible(today=today) or len(store)>=MAX_CASES or state!='planned'):
            raise ValueError('Plan a currently documented domain first')
        if prior:
            latest=date.fromisoformat(prior['updated'])
            if prior.get('listing_check'):
                latest=max(latest,date.fromisoformat(prior['listing_check']['at']))
            if today<latest:raise ValueError('Stale observation')
        allowed={'planned':{'subject_reported_submitted','needs_review'},
                 'subject_reported_submitted':{'subject_reported_acknowledged','subject_reported_completed','subject_reported_denied','needs_review'},
                 'subject_reported_acknowledged':{'subject_reported_completed','subject_reported_denied','needs_review'},
                 'subject_reported_completed':{'needs_review'},
                 'subject_reported_denied':{'needs_review'},
                 'needs_review':{'planned','subject_reported_submitted','subject_reported_acknowledged','subject_reported_completed','subject_reported_denied'}}
        if prior and state not in allowed[prior['state']]:raise ValueError('Invalid subject-report transition')
        store[domain]={'state':state,'updated':today.isoformat()}
        return dict(store[domain],external_authorized=False,verified_removal=False)
    return vault._update_local_profile(i,update)


def record_check(vault,i,domain,outcome,*,attested=False,subject_confirmed=False,today=None,expected=None):
    """Record the adult's own reported inspection, not independent evidence."""
    if attested is not True or subject_confirmed is not True or outcome not in CHECK_OUTCOMES:
        raise ValueError('Explicit subject-reported inspection and permission required')
    today=today_value(today)
    def update(p):
        if expected is not None and p!=expected:raise ValueError('Profile changed; refresh cases')
        if not current(p,today):raise ValueError('Current adult case consent required')
        row=p.get('subject_cases',{}).get(domain)
        if not row or row['state']!='subject_reported_completed':
            raise ValueError('Completed subject-reported case required')
        prior=row.get('listing_check')
        if today<date.fromisoformat(row['updated']) or (prior and today<date.fromisoformat(prior['at'])):
            raise ValueError('Stale inspection')
        row['listing_check']={'outcome':outcome,'at':today.isoformat()}
        return dict(row['listing_check'],external_authorized=False,verified_removal=False,verified_recurrence=False)
    return vault._update_local_profile(i,update)

def case_due(row):
    """Local reminder dates; status changes reset the current check."""
    check=row.get('listing_check') if row['state']=='subject_reported_completed' else None
    if check:
        days={'subject_reported_not_found':30,'subject_reported_possible_reappearance':0,
              'subject_reported_inconclusive':7}[check['outcome']]
        return date.fromisoformat(check['at'])+timedelta(days=days)
    days=30 if row['state']=='subject_reported_completed' else 7 if row['state'] in ('needs_review','subject_reported_denied','planned') else 14
    return date.fromisoformat(row['updated'])+timedelta(days=days)

def reminder_rows(p,*,today=None):
    """Local consent metadata and currently authorized case reviews only."""
    today=today_value(today)
    if p.get('authorization')!='explicit_subject_consent':return []
    result=[]
    for key,scope in (('local_consent','local_history_only'),('case_consent',SCOPE)):
        c=p.get(key,{})
        if c.get('scope')!=scope:continue
        expires=date.fromisoformat(c['expires'])
        starts=date.fromisoformat(c['recorded'])
        if starts<=today and today>=expires-timedelta(days=14):
            result.append({'kind':'adult_consent_review','token':key,'state':'expired' if today>=expires else 'expiring','due':(expires-timedelta(days=14)).isoformat()})
    if current(p,today):
        for domain,row in p.get('subject_cases',{}).items():
            due=case_due(row)
            if today>=due:result.append({'kind':'adult_case_review','token':domain,'state':row['state'],'due':due.isoformat()})
    return result

def due_items(vault,*,today=None):
    import hashlib,hmac,json
    today=today_value(today)
    for i in vault.list_profiles():
        try:p=vault.get(i)
        except KeyError:continue
        for row in reminder_rows(p,today=today):
            token=json.dumps(['adult-local-review-v1',i,row['kind'],row['token']],separators=(',',':')).encode()
            yield {k:row[k] for k in ('kind','state','due')} | {'id':hmac.new(vault.key,token,hashlib.sha256).hexdigest()}

def summary(p,*,today=None):
    from collections import Counter
    today=today_value(today)
    if consent_state(p,today=today)!='local_only':raise ValueError('Current adult history consent required')
    if not current(p,today):return None
    states=Counter(row['state'] for row in p.get('subject_cases',{}).values())
    return {**{s:states[s] for s in STATES},'total':sum(states.values()),'due':sum(r['kind']=='adult_case_review' for r in reminder_rows(p,today=today))}
