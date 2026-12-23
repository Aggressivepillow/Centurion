"""Operator-guided post-claim listing checks. Never fetches pages or proves deletion."""
from datetime import datetime,timezone,timedelta
from collections import defaultdict
from pathlib import Path
from .local_storage import reading
from .exposure import ExposureLedger,active_self,listing_url
from .request_reconciliation import listing_cases
from .removal import stamp

MARKERS={'explicit_listing_not_found':'explicit_absence','http_404_or_410':'explicit_absence',
         'access_blocked':'blocked','inconclusive':'uncertain'}

def context(root,vault,registry,delivery,i):
    root=Path(root).resolve()
    if any(p.resolve()!=root for p in (vault.path.parent,registry.path.parent,delivery.path.parent)):
        raise ValueError('Data directory mismatch')
    if not (root/'exposures.vault').is_file():raise ValueError('Recorded exposure required')
    ledger=ExposureLedger(root/'exposures.vault',vault.key);data=ledger.get(i)
    active_self(vault,data['profile_id'])
    broker=next((b for b in registry.list() if b.id==data['broker_id']),None)
    if not broker:raise ValueError('Unknown broker')
    broker.validate();listing_url(data['url'],broker)
    return ledger,data,broker

def review(root,vault,registry,delivery,i,*,now=None):
    now=now or datetime.now(timezone.utc);t=stamp(now)
    ledger,data,broker=context(root,vault,registry,delivery,i)
    return classify(ledger,vault,i,data,broker,delivery.list(),listing_cases(ledger),now=now)

class ClaimIndex:
    """Ephemeral exact-target lookup, never a persisted index or authorization."""
    def __init__(self,requests,cases,*,now):
        t=stamp(now)
        self.email=defaultdict(list);self.forms=defaultdict(list)
        for row in requests:
            if row.get('exposure_id') and row['state']=='completion_claimed' and row['updated']<=t:
                self.email[(row['exposure_id'],row['profile_id'])].append(row)
        for i,case in cases:
            if case['state']=='provider_claimed' and case['updated']<=t:
                self.forms[(case['profile_id'],case['target'])].append((i,case))
    def candidates(self,i,data):
        return (self.email.get((i,data['profile_id']),()),
                self.forms.get((data['profile_id'],data['url']),()))
    def __bool__(self):
        return bool(self.email or self.forms)

def classify(ledger,vault,i,data,broker,requests,cases,*,now):
    """Read-only correlation of current claims and attested exact-listing observations."""
    t=stamp(now)
    active_self(vault,data['profile_id'])
    broker.validate()
    if broker.id!=data['broker_id'] or listing_url(data['url'],broker)!=data['url']:
        raise ValueError('Listing or registry changed')
    if ledger.get(i)!=data or data['updated']>t:raise ValueError('Listing changed or observation is later than review time')
    requests,cases=ClaimIndex(requests,cases,now=now).candidates(i,data)
    observations=ledger.history(vault,i) if requests or cases else ()
    result=classify_snapshot(i,data,broker,requests,cases,observations,now=now)
    active_self(vault,data['profile_id'])
    if ledger.get(i)!=data:raise ValueError('Listing changed during correlation')
    return result

def classify_snapshot(i,data,broker,requests,cases,observations,*,now):
    """Pure correlation of already authorized and decrypted local records."""
    t=stamp(now)
    broker.validate()
    if broker.id!=data['broker_id'] or listing_url(data['url'],broker)!=data['url'] or data['updated']>t:
        raise ValueError('Listing or registry changed, or future observation')
    from .planning import PLANNING_ROUTES as ROUTES
    route=ROUTES.get(broker.domain)
    claims=[]
    for r in requests:
        if (r.get('exposure_id')==i and r['profile_id']==data['profile_id']
            and route==('email',r['procedure_id']) and r['state']=='completion_claimed'
            and r['updated']<=t):
            claims.append(r['updated'])
    for _,case in cases:
        if case['profile_id']==data['profile_id'] and case['target']==data['url'] and case['state']=='provider_claimed' and case['updated']<=t:
            claims.append(case['updated'])
    claim=max(claims,default=None)
    # Only exact-target guided absence checks after the latest current, directly
    # associated provider claim count. Any subsequent contrary or ambiguous
    # observation resets the sequence. Search results never count.
    first=last=None
    n=0
    for event in observations:
        at=event['at']
        if claim is None or at<=claim or at>t:continue
        if event.get('exposure_id')!=i:
            first=last=None;n=0;continue
        evidence=event.get('evidence') or {}
        guided=(event['outcome']=='explicit_absence'
                and evidence.get('method')=='operator_guided_exact_listing_review'
                and evidence.get('marker') in ('explicit_listing_not_found','http_404_or_410'))
        if guided:
            if first is None:first=at
            last=at;n+=1
        else:first=last=None;n=0
    status='no_current_direct_completion_claim'
    if claim:
        if data['confidence']!='high_confidence':status='identity_review_required'
        elif data['state'] in ('observed_recurrence','observed_present') and claim<data['updated']<=t:status='presence_observed_after_claim'
        elif data['state']=='operator_observed_absent' and last==data['updated'] and first:
            if last<=stamp(now-timedelta(days=30)):status='absence_recheck_due'
            elif datetime.fromisoformat(last)-datetime.fromisoformat(first)>=timedelta(days=1):status='repeated_operator_observed_absence'
            else:status='single_operator_observed_absence'
        else:status='post_claim_listing_review_required'
    result={'status':status,'latest_direct_claim':claim,'guided_absence_checks':n,
            'first_guided_absence':first,'last_guided_absence':last,
            'listing_state':data['state'],'next_review':data['next_review'],
            'source_authenticated':False,'backend_deletion_verified':False,'external_actions':0}
    result.update(followup_schedule(result,data,now=now))
    return result

def followup_schedule(result,data,*,now):
    """Derived local reminders, never provider deadlines or authorization to act."""
    claim=result['latest_direct_claim']
    due=None;reason='no_current_claim'
    if claim is not None:
        status=result['status']
        updated=data['updated']
        if status=='presence_observed_after_claim':
            due=updated;reason='reconcile_observed_presence'
        elif status=='identity_review_required':
            due=max(claim,updated);reason='corroborate_identity'
        elif status in ('single_operator_observed_absence','repeated_operator_observed_absence','absence_recheck_due'):
            first=datetime.fromisoformat(result['first_guided_absence'])
            last=datetime.fromisoformat(result['last_guided_absence'])
            repeated=last-first>=timedelta(days=1)
            due=stamp((last+timedelta(days=30)) if repeated else (first+timedelta(days=1)))
            reason='routine_absence_recheck' if repeated else 'second_guided_absence_check'
        elif data['state']=='review_required' and updated>claim:
            due=stamp(datetime.fromisoformat(updated)+timedelta(days=7));reason='retry_inconclusive_review'
        else:
            due=max(claim,updated);reason='first_guided_review'
    return {'followup_due':due,'followup_reason':reason,'followup_is_due':bool(due and due<=stamp(now))}

def unavailable_followup(requests,cases):
    """Stable local reconciliation reminder for a candidate claim; never proof of linkage."""
    times=[r['updated'] for r in requests]+[r['updated'] for _,r in cases]
    if not times:return None
    return {'status':'correlation_unavailable','followup_due':max(times),
            'followup_reason':'resolve_current_mapping_or_record','followup_is_due':True}

def followup_rows(root,vault,registry,delivery,profile_id,*,now=None):
    """Selected-self local schedule; no new records or external requests."""
    root=Path(root).resolve()
    if any(p.resolve()!=root for p in (vault.path.parent,registry.path.parent,delivery.path.parent)):
        raise ValueError('Data directory mismatch')
    active_self(vault,profile_id)
    return all_followup_rows(root,vault,registry,delivery,profile_id=profile_id,now=now)

@reading()
def all_followup_rows(root,vault,registry,delivery,*,profile_id=None,now=None):
    root=Path(root).resolve()
    if any(p.resolve()!=root for p in (vault.path.parent,registry.path.parent,delivery.path.parent)):
        raise ValueError('Data directory mismatch')
    now=now or datetime.now(timezone.utc);stamp(now)
    if not (root/'exposures.vault').is_file():return []
    ledger=ExposureLedger(root/'exposures.vault',vault.key)
    claims=ClaimIndex(delivery.list(),listing_cases(ledger),now=now)
    if not claims:
        if profile_id is not None:active_self(vault,profile_id)
        return []
    brokers={b.id:b for b in registry.list()}
    rows=[]
    for item in ledger.list(vault,now,profile_id=profile_id):
        if item['state']=='authorization_unavailable':continue
        data=ledger.get(item['id'])
        if profile_id is not None and data['profile_id']!=profile_id:continue
        requests,cases=claims.candidates(item['id'],data)
        if not requests and not cases:continue
        broker=brokers.get(data['broker_id'])
        try:
            if broker is None:raise ValueError('Unknown broker')
            r=classify(ledger,vault,item['id'],data,broker,requests,cases,now=now)
        except (KeyError,ValueError):
            # Never expose a task for a profile that lost authorization.
            if data['profile_id'] not in vault.active_self_ids():continue
            r=unavailable_followup(requests,cases)
        if r and r['followup_due'] is not None:
            rows.append({'id':item['id'],'broker':broker.name if broker is not None and r['status']!='correlation_unavailable' else 'Unresolved broker mapping','status':r['status'],
                         'due':r['followup_due'],'reason':r['followup_reason'],'is_due':r['followup_is_due']})
    if profile_id is not None:active_self(vault,profile_id)
    return sorted(rows,key=lambda row:(not row['is_due'],row['due'],row['broker'],row['id']))

def open_original(root,vault,registry,delivery,i,*,confirmed=False,opener=None):
    if confirmed is not True:raise ValueError('Explicit browser visit approval required')
    vault.require_external_actions()
    _,data,_=context(root,vault,registry,delivery,i)
    import webbrowser
    return bool((opener or webbrowser.open)(data['url']))

def record(root,vault,registry,delivery,i,observed_url,marker,*,expected,attested=False,now=None):
    if attested is not True or marker not in MARKERS:raise ValueError('Explicit actual observation required')
    ledger,data,broker=context(root,vault,registry,delivery,i)
    if data!=expected:raise ValueError('Listing changed during review')
    if listing_url(observed_url,broker)!=data['url']:raise ValueError('Exact saved listing URL required')
    # Attestation is not an HTTP measurement. Redirects, login walls,
    # CAPTCHAs and omitted search results are not explicit absence.
    return ledger.record(vault,i,MARKERS[marker],attested=True,now=now,expected=data,verification_marker=marker)
