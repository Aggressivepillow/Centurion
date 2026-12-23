"""Subject-scoped local report. No raw identity, URLs, or claim of deletion."""
from collections import Counter
from pathlib import Path
from .local_storage import reading
from datetime import datetime,timezone
from .provider_history import consent_state,history,STATUSES
from .exposure import ExposureLedger,active_self
from .discovery_watch import DiscoveryWatch
from .service_cases import ServiceCases
from .phone_privacy import rows

@reading()
def report(root,vault,profile_id,delivery,*,now=None):
    root=Path(root).resolve()
    if root!=vault.path.parent.resolve() or root!=delivery.path.parent.resolve():raise ValueError('Directory mismatch')
    now=now or datetime.now(timezone.utc)
    if now.tzinfo is None:raise ValueError('Timezone required')
    p=vault.get(profile_id)
    auth=consent_state(p,today=now.date())
    if auth not in ('self','local_only'):raise ValueError('Current local authorization required')
    prior=Counter(x['status'] for x in history(vault,profile_id,today=now.date()))
    result={'provider_reported_history':{k:prior[k] for k in STATUSES},'verification':{'independently_verified_backend_deletions':0}}
    if auth=='local_only':
        from .representative_cases import summary
        # Re-read consent before adding local-only case counts.
        p=vault.get(profile_id)
        data=summary(p,today=now.date())
        if data is not None:result['adult_subject_cases']=data
        return result
    active_self(vault,profile_id)
    exposures=[];watches=[];services=[];patterns=Counter();verification=Counter();followups=Counter()
    if (root/'exposures.vault').exists():
        l=ExposureLedger(root/'exposures.vault',vault.key)
        exposures=[x for x in l.list(vault,now,profile_id=profile_id) if x['state']!='authorization_unavailable']
        # Load shared inputs once; use exact current broker IDs and URLs only.
        if exposures:
            from .registry import Registry
            from .listing_verification import classify,ClaimIndex,unavailable_followup
            from .request_reconciliation import listing_cases
            registry_path=root/'registry.db'
            if registry_path.is_file():
                brokers={b.id:b for b in Registry(registry_path).list()}
                claim_index=ClaimIndex(delivery.list(),listing_cases(l),now=now)
                for item in exposures:
                    data=l.get(item['id'])
                    if data['profile_id']!=profile_id:raise ValueError('Profile changed')
                    requests,cases=claim_index.candidates(item['id'],data)
                    broker=brokers.get(data['broker_id'])
                    try:
                        if broker is None:raise ValueError('Unknown broker')
                        correlated=classify(l,vault,item['id'],data,broker,requests,cases,now=now)
                        status=correlated['status']
                        if correlated['followup_due'] is not None:
                            followups['scheduled']+=1
                            followups['due' if correlated['followup_is_due'] else 'upcoming']+=1
                    except (ValueError,KeyError):
                        status='correlation_unavailable'
                        if unavailable_followup(requests,cases):
                            followups['scheduled']+=1;followups['due']+=1
                    verification[status]+=1
            else:verification['correlation_unavailable']=len(exposures)
        w=DiscoveryWatch(root,vault)
        for x in w.list(now,profile_id=profile_id):
            if x['state']!='active':continue
            data=w.get(x['id'])
            if data['profile_id']!=profile_id:continue
            watches.append(x)
            patterns[w.pattern(data)]+=1
            if x['due'] and data['last_outcome']=='potential_match':patterns['due_potential_match']+=1
        s=ServiceCases(root,vault)
        services=[x for x in s.list(now,profile_id=profile_id) if x['state']!='authorization_unavailable']
    e=Counter(x['state'] for x in exposures)
    requests=[x for x in delivery.list() if x['profile_id']==profile_id]
    req=Counter(x['state'] for x in requests)
    from .request_reconciliation import orphaned_requests
    owned={(profile_id,x['id']) for x in exposures}
    orphaned=len(orphaned_requests(requests,owned,{profile_id},now=now))
    phone=rows(vault,profile_id,now=now)
    result.update(exposures=dict(e,total=len(exposures),due=sum(x['due'] for x in exposures)),
                  email_request_states=dict(req),request_link_health={'unavailable':orphaned},discovery={'tracked':len(watches),'due':sum(x['due'] for x in watches)},
                  discovery_patterns=dict(patterns),
                  listing_verification=dict(verification),
                  post_claim_followups={k:followups[k] for k in ('scheduled','due','upcoming')},
                  privacy_services={'tracked':len(services),'due':sum(x['due'] for x in services)},
                  phone_privacy={'registry_entries':len(phone),'registration_confirmed':sum(x['state']=='registration_confirmed' for x in phone),'due':sum(x['due'] for x in phone)})
    accounts=[x for x in services if x['service_id']=='account']
    result['account_cleanup']={'tracked':len(accounts),'due':sum(x['due'] for x in accounts),
        'closure_claimed':sum(x['state']=='account_closure_claimed' for x in accounts),
        'submitted_or_provider_claimed':sum(x['state'] in ('submitted','provider_claimed') for x in accounts)}
    from .breach_remediation import snapshot as breach_snapshot
    breach=breach_snapshot(root,vault,profile_id,now=now)
    result['breach_remediation']={'tracked':breach['tracked'],'pending_cases':breach['pending_cases'],'due_cases':breach['due_cases']}
    active_self(vault,profile_id)
    return result
