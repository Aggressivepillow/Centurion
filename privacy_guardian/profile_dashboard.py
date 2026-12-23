"""Read-only-in-intent local dashboard projection; no network or external actions."""
from datetime import datetime,timezone
from pathlib import Path
from .local_storage import reading
from .profile_report import report
from .risk_triage import prioritize
from .provider_history import consent_state

@reading()
def snapshot(root,vault,registry,delivery,profile_id,*,now=None):
    root=Path(root).resolve()
    if any(p.resolve()!=root for p in (vault.path.parent,registry.path.parent,delivery.path.parent)):
        raise ValueError('Directory mismatch')
    now=now or datetime.now(timezone.utc)
    if now.tzinfo is None:raise ValueError('Timezone required')
    initial=vault.get(profile_id)
    authorization=consent_state(initial,today=now.date())
    details=report(root,vault,profile_id,delivery,now=now)
    if authorization=='self':
        from .discovery_coverage import report as coverage
        due_email=sum(r['profile_id']==profile_id for r in delivery.due(now))
        details['email_review']={'due':due_email,'tracked':sum(details['email_request_states'].values())}
        c=coverage(root,vault,registry,profile_id,now=now)
        details['discovery_coverage']=c['counts']
        details['discovery_outcomes']=c['outcomes']
        details['directory_route_maturity']=c['maturity']
        details['eligible_review_freshness']=c['freshness']
        from .custom_removal import snapshot as custom_snapshot
        custom=custom_snapshot(root,vault,registry,profile_id,now=now)
        details['custom_removal']={'tracked':len(custom['rows']),'due_rows':custom['due_rows'],
            'overlap_rows':sum(r['overlap'] for r in custom['rows'])}
        from .prevention_checklist import snapshot as prevention_snapshot
        prevention=prevention_snapshot(root,vault,profile_id,now=now)
        details['prevention']={**prevention['counts'],'total_items':prevention['total_items'],'due_items':prevention['due_items']}
        metrics=[
            {'label':'Observed present / recurring','value':sum(details['exposures'].get(k,0) for k in ('observed_present','observed_recurrence'))},
            {'label':'Tracked email requests','value':details['email_review']['tracked']},
            {'label':'Due discovery watches','value':details['discovery']['due']},
            {'label':'Due email reviews','value':due_email},
        ]
    elif authorization=='local_only':
        metrics=[
            {'label':'Historical provider records','value':sum(details['provider_reported_history'].values())},
            {'label':'Due adult case reviews','value':details.get('adult_subject_cases',{}).get('due','Unavailable')},
            {'label':'Current exposure','value':'Unknown'},
            {'label':'Discovery coverage','value':'Unknown'},
        ]
    else:raise ValueError('Current local authorization required')
    from .dashboard_overview import overview
    progress=overview(details,local_only=authorization=='local_only')
    triage=prioritize(details)
    if vault.get(profile_id)!=initial:raise ValueError('Profile changed; refresh dashboard')
    return {'as_of':now.isoformat(),'headline':triage['headline'],'metrics':metrics,
            'priorities':triage['items'],'overview':progress,'details':details,'verified_deletion_inferred':False,
            'coverage':'unknown','external_requests':0}
