"""Encrypted local-only authorization and provider-reported history.

Never enables representative disclosure, searches, or requests. No external
report retrieval or raw reports retained. Metadata lives in the profile payload.
"""
import csv
import io
import re
import uuid
from datetime import date,timedelta

PROVIDERS=('incogni','pentester','other')
STATUSES=('reported_removed','reported_pending','reported_failed','reported_unknown')
HEADER=('provider','broker_domain','reported_date','status')
MAX_ROWS=500
MAX_HISTORY=3000

def today_value(today):
    if today is None:return date.today()
    if type(today) is not date:raise ValueError('Date required')
    return today

def record_consent(vault,profile_id,*,adult_confirmed=False,subject_confirmed=False,local_only_confirmed=False,today=None,expected=None):
    if adult_confirmed is not True or subject_confirmed is not True or local_only_confirmed is not True:
        raise ValueError('Adult subject explicit local-only consent required')
    today=today_value(today)
    def update(data):
        if expected is not None and data!=expected:raise ValueError('Profile changed; refresh consent')
        if data['authorization']!='explicit_subject_consent':raise ValueError('Active adult representative profile required')
        prior=data.get('local_consent')
        if prior and today<date.fromisoformat(prior['recorded']):raise ValueError('Consent date predates previous record')
        # Every new parent grant requires a fresh separate child grant.
        data.pop('case_consent',None)
        consent={'recorded':today.isoformat(),'expires':(today+timedelta(days=90)).isoformat(),'scope':'local_history_only','attestation':'operator_records_adult_subject_permission','generation':uuid.uuid4().hex}
        data['local_consent']=consent
        return dict(consent)
    return vault._update_local_profile(profile_id,update)

def consent_state(profile,*,today=None):
    today=today_value(today)
    if profile.get('authorization')=='self':return 'self'
    if profile.get('authorization')!='explicit_subject_consent':return 'unavailable'
    c=profile.get('local_consent')
    if not c:return 'consent_required'
    if c.get('scope')!='local_history_only':return 'unavailable'
    if not date.fromisoformat(c['recorded'])<=today<date.fromisoformat(c['expires']):return 'consent_expired'
    return 'local_only'

def require_local(profile,*,today=None):
    if consent_state(profile,today=today) not in ('self','local_only'):
        raise ValueError('Active self or current local-only adult consent required')

def parse_csv(text,*,today=None):
    today=today_value(today)
    if not isinstance(text,str) or len(text.encode('utf-8'))>160000:raise ValueError('CSV exceeds size limit')
    reader=csv.reader(io.StringIO(text,newline=''),strict=True)
    try:
        if tuple(next(reader,()))!=HEADER:raise ValueError('Use the exact normalized header')
        result=[]
        for row in reader:
            if len(result)>=MAX_ROWS or len(row)!=4:raise ValueError('Invalid row count or fields')
            provider,domain,day,status=row
            if provider not in PROVIDERS or status not in STATUSES:raise ValueError('Unknown provider or reported status')
            if len(domain)>253 or not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}',domain):raise ValueError('Bare lowercase broker domain required')
            when=date.fromisoformat(day)
            if when.isoformat()!=day or when>today or when.year<1990:raise ValueError('Invalid historical report date')
            result.append(dict(zip(HEADER,row)))
        if not result:raise ValueError('No historical rows')
        return result
    except csv.Error as e:raise ValueError('Invalid CSV') from e

def import_history(vault,profile_id,text,*,confirmed=False,today=None,expected=None):
    if confirmed is not True:raise ValueError('Explicit subject-specific history import approval required')
    today=today_value(today)
    rows=parse_csv(text,today=today)
    def update(data):
        require_local(data,today=today)
        if expected is not None and data!=expected:raise ValueError('Profile changed; refresh history')
        prior=data.get('provider_history',[])
        existing={tuple(x[k] for k in HEADER) for x in prior}
        additions=[]
        for row in rows:
            key=tuple(row[k] for k in HEADER)
            if key not in existing:
                additions.append(row);existing.add(key)
        if len(prior)+len(additions)>MAX_HISTORY:raise ValueError('History limit exceeded')
        data['provider_history']=prior+additions
        return {'added':len(additions),'duplicates':len(rows)-len(additions),'total':len(prior)+len(additions),'verified_removals':0}
    return vault._update_local_profile(profile_id,update)

def history(vault,profile_id,*,today=None):
    data=vault.get(profile_id);require_local(data,today=today)
    return sorted(data.get('provider_history',[]),key=lambda x:(x['reported_date'],x['broker_domain'],x['provider']),reverse=True)

def clear_history(vault,profile_id,*,confirmed=False):
    if confirmed is not True:raise ValueError('Explicit local history deletion required')
    # Permit deletion even after revocation or expiration; never read or disclose rows.
    def update(data):
        count=len(data.pop('provider_history',[]));return count
    return vault._update_local_profile(profile_id,update)
