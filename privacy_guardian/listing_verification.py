"""Operator-guided post-claim listing checks. Never fetches pages or proves deletion."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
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

def classify(ledger,vault,i,data,broker,requests,cases,*,now):
    """Read-only correlation of current claims and attested exact-listing observations."""
    t=stamp(now)
    active_self(vault,data['profile_id'])
    broker.validate()
    if broker.id!=data['broker_id'] or listing_url(data['url'],broker)!=data['url']:
        raise ValueError('Listing or registry changed')
    if ledger.get(i)!=data:raise ValueError('Listing changed during correlation')
    from .planning import ROUTES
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
    observations=ledger.history(vault,i)
    # Only exact-target guided absence checks after the latest current, directly
    # associated provider claim count. Any subsequent contrary or ambiguous
    # observation resets the sequence. Search results never count.
    first=last=None
    n=0
    for event in observations:
        at=event['at']
        if claim is None or at<=claim or at>t:continue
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
        elif data['state']=='observed_recurrence' or (data['state']=='observed_present' and claim<data['updated']<=t):status='presence_observed_after_claim'
        elif data['state']=='operator_observed_absent' and last==data['updated'] and first:
            if last<stamp(now-timedelta(days=30)):status='absence_recheck_due'
            elif datetime.fromisoformat(last)-datetime.fromisoformat(first)>=timedelta(days=1):status='repeated_operator_observed_absence'
            else:status='single_operator_observed_absence'
        else:status='post_claim_listing_review_required'
    active_self(vault,data['profile_id'])
    if ledger.get(i)!=data:raise ValueError('Listing changed during correlation')
    return {'status':status,'latest_direct_claim':claim,'guided_absence_checks':n,
            'first_guided_absence':first,'last_guided_absence':last,
            'listing_state':data['state'],'next_review':data['next_review'],
            'source_authenticated':False,'backend_deletion_verified':False,'external_actions':0}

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
