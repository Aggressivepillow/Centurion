"""Adult subject-reported privacy cases; no external representative authorization."""
from datetime import date,timedelta
from .provider_history import consent_state,today_value
from .planning import ROUTES
from .operations import PROCEDURES as FORMS
from .outbound import PROCEDURES as EMAILS

SCOPE='subject_reported_cases_only'
STATES=('planned','subject_reported_submitted','subject_reported_acknowledged','subject_reported_completed','subject_reported_denied','needs_review')
MAX_CASES=100
def current(p,today):
    if consent_state(p,today=today)!='local_only':return False
    c=p.get('case_consent',{})
    return c.get('scope')==SCOPE and date.fromisoformat(c['recorded'])<=today<date.fromisoformat(c['expires'])

def grant(vault,i,*,adult_confirmed=False,subject_confirmed=False,scope_confirmed=False,today=None):
    if adult_confirmed is not True or subject_confirmed is not True or scope_confirmed is not True:
        raise ValueError('Explicit adult subject permission for local case records required')
    today=today_value(today)
    def update(p):
        if consent_state(p,today=today)!='local_only':raise ValueError('Current local history consent required first')
        old=p.get('case_consent')
        if old and today<date.fromisoformat(old['recorded']):raise ValueError('Stale consent')
        c={'scope':SCOPE,'recorded':today.isoformat(),'expires':min(today+timedelta(days=90),date.fromisoformat(p['local_consent']['expires'])).isoformat()}
        p['case_consent']=c
        return dict(c)
    return vault._update_local_profile(i,update)

def withdraw(vault,i,*,confirmed=False):
    if confirmed is not True:raise ValueError('Explicit withdrawal required')
    def update(p):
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

def record(vault,i,domain,state,*,attested=False,today=None):
    if attested is not True or state not in STATES:raise ValueError('Explicit subject-reported status required')
    today=today_value(today)
    def update(p):
        if not current(p,today):raise ValueError('Current adult case consent required')
        store=p.setdefault('subject_cases',{})
        prior=store.get(domain)
        if prior is None and (domain not in eligible(today=today) or len(store)>=MAX_CASES or state!='planned'):
            raise ValueError('Plan a currently documented domain first')
        if prior and today<date.fromisoformat(prior['updated']):raise ValueError('Stale observation')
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
