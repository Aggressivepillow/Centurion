"""Local phone privacy checklist. Fixed public handoffs; no automated enrollment."""
from datetime import datetime,timezone,timedelta
import hashlib
import hmac
import json
from .exposure import active_self
from .discovery import normalized_set

LINKS={
 'federal':'https://www.donotcall.gov/',
 'pennsylvania':'https://www.attorneygeneral.gov/dnc/',
 'pa_verify':'https://www.attorneygeneral.gov/for-the-public/do-not-call-list/verification/',
 'pa_complaint':'https://www.attorneygeneral.gov/for-the-public/do-not-call-list/complaints/',
 'fcc':'https://consumercomplaints.fcc.gov/hc/en-us/articles/115002234203-Unwanted-Calls-Texts-Phone',
 'fraud':'https://reportfraud.ftc.gov/',
 'filter':'https://consumer.ftc.gov/articles/how-block-unwanted-calls',
 'texts':'https://consumer.ftc.gov/articles/how-recognize-and-report-spam-text-messages',
 'iphone':'https://support.apple.com/en-us/111106',
 'verizon':'https://www.verizon.com/solutions-and-services/add-ons/protection-and-security/call-filter/',
}
REGISTRIES=('federal','pennsylvania')
STATES=('pending_confirmation','registration_confirmed','not_registered','review_required')
def now_utc(now=None):
    now=now or datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset() is None:raise ValueError('Timezone required')
    return now.astimezone(timezone.utc)

def open_guide(root,kind,*,confirmed=False,opener=None):
    if confirmed is not True or kind not in LINKS:raise ValueError('Explicit fixed-site visit required')
    from .controls import require_running
    require_running(root)
    import webbrowser
    return bool((opener or webbrowser.open)(LINKS[kind]))

def numbers(vault,profile_id):
    return sorted(normalized_set(active_self(vault,profile_id)['attributes'],'phones'))

def rows(vault,profile_id,*,now=None):
    return profile_rows(active_self(vault,profile_id),now=now)

def profile_rows(p,*,now=None):
    if p.get('authorization')!='self':raise ValueError('Active self profile required')
    now=now_utc(now)
    data=p.get('phone_privacy',{})
    result=[]
    for n in sorted(normalized_set(p['attributes'],'phones')):
        for registry in REGISTRIES:
            prior=data.get(n,{}).get(registry,{})
            due=prior.get('next_check')
            result.append({'phone':n,'registry':registry,'state':prior.get('state','not_reviewed'),
                           'updated':prior.get('updated'),'next_check':due,
                           'due':bool(due and datetime.fromisoformat(due)<=now)})
    return result

def record(vault,profile_id,number,registry,state,*,attested=False,now=None,expected=None):
    if attested is not True or registry not in REGISTRIES or state not in STATES:
        raise ValueError('Explicit actual registration status required')
    now=now_utc(now)
    def update(p):
        if p['authorization']!='self' or number not in normalized_set(p['attributes'],'phones'):
            raise ValueError('Active self phone required')
        store=p.setdefault('phone_privacy',{}).setdefault(number,{})
        prior=store.get(registry,{})
        if expected is not None and prior!=expected:raise ValueError('Phone review changed; refresh')
        if prior and now<datetime.fromisoformat(prior['updated']):raise ValueError('Stale observation')
        # The 72-hour email-link expiration is not a reminder deadline: prompt next day.
        # Confirmed status is operator-attested; federal 31 days is a conservative check
        # measured from the local confirmation, not a claim of legal eligibility.
        delay=1 if state=='pending_confirmation' else 7 if state in ('review_required','not_registered') else 31 if registry=='federal' else 120
        store[registry]={'state':state,'updated':now.isoformat(),'next_check':(now+timedelta(days=delay)).isoformat()}
        return dict(store[registry])
    return vault._update_local_profile(profile_id,update)

def clear(vault,profile_id,*,confirmed=False):
    if confirmed is not True:raise ValueError('Explicit local deletion required')
    def update(p):
        p.pop('phone_privacy',None)
    return vault._update_local_profile(profile_id,update)

def due_details(vault,*,now=None):
    """Opaque keyed identifiers, never put phone numbers or profile IDs in queue rows."""
    now=now_utc(now)
    for i in vault.list_profiles():
        try:p=active_self(vault,i)
        except (KeyError,ValueError):continue
        for row in profile_rows(p,now=now):
            if not row['due']:continue
            n,reg=row['phone'],row['registry']
            payload=json.dumps(['phone-privacy-review-v1',i,n,reg],separators=(',',':')).encode()
            ident=hmac.new(vault.key,payload,hashlib.sha256).hexdigest()
            item={'kind':'phone_privacy_review','id':ident,'state':row['state'],'due':row['next_check']}
            yield item,{'profile_id':i,'number':n,'registry':reg,'prior':dict(p['phone_privacy'][n][reg])}
