"""Local consent overview and scoped withdrawal. Never grants external authority."""
from datetime import date
from .provider_history import consent_state,today_value
from .representative_cases import SCOPE,current

def _row(p,*,today):
    auth=p.get('authorization')
    if auth=='self':return {'authorization':'self','history':'not_applicable','cases':'not_applicable','history_expires':None,'cases_expires':None,'history_days':None,'case_days':None,'history_generation':None,'case_generation':None,'external_representative_authorized':False}
    hs=consent_state(p,today=today)
    local=p.get('local_consent',{}) if auth=='explicit_subject_consent' else {}
    child=p.get('case_consent',{}) if auth=='explicit_subject_consent' else {}
    def expires(c,scope):
        if c.get('scope')!=scope:return None,None
        day=date.fromisoformat(c['expires'])
        return day.isoformat(),(day-today).days
    he,hd=expires(local,'local_history_only');ce,cd=expires(child,SCOPE)
    cs='unavailable' if auth!='explicit_subject_consent' else 'parent_permission_required' if hs!='local_only' else 'current' if current(p,today) else 'expired_or_not_current' if ce else 'consent_required'
    return {'authorization':auth,'history':hs,'cases':cs,'history_expires':he,'cases_expires':ce,'history_days':hd,'case_days':cd,'history_generation':local.get('generation'),'case_generation':child.get('generation'),'external_representative_authorized':False}

def status(vault,profile_id,*,today=None):
    return _row(vault.get(profile_id),today=today_value(today))

def overview(vault,*,today=None):
    today=today_value(today)
    rows=[]
    for i in vault.list_profiles():
        try:r=status(vault,i,today=today)
        except KeyError:continue
        rows.append(dict(r,id=i))
    def rank(r):
        if r['authorization']=='explicit_subject_consent':
            if r['history']!='local_only' or r['cases']!='current':return 0
            if min(r['history_days'],r['case_days'])<=14:return 1
            return 2
        return 3 if r['authorization']=='self' else 4
    return sorted(rows,key=lambda r:(rank(r),r['id']))

def withdraw(vault,profile_id,scope,*,expected,confirmed=False,today=None):
    if confirmed is not True or scope not in ('history_and_cases','cases_only'):
        raise ValueError('Explicit scoped withdrawal required')
    today=today_value(today)
    def change(p):
        if p['authorization']!='explicit_subject_consent' or _row(p,today=today)!=expected:
            raise ValueError('Consent changed; refresh')
        if scope=='history_and_cases':p.pop('local_consent',None)
        p.pop('case_consent',None)
        return _row(p,today=today)
    return vault._update_local_profile(profile_id,change)
