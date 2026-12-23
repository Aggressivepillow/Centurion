"""Profile-scoped coverage inventory. Directory entries are not live coverage."""
from datetime import datetime,timezone
from pathlib import Path
from .local_storage import reading
from collections import Counter
from .exposure import active_self
from .discovery_watch import DiscoveryWatch
from .discovery_workbench import routes,enrollment_state
from .planning import ROUTES
from .operations import PROCEDURES as FORMS
from .outbound import PROCEDURES as EMAILS
from datetime import date

@reading()
def report(root,vault,registry,profile_id,*,now=None):
    root=Path(root).resolve()
    if any(p.resolve()!=root for p in (vault.path.parent,registry.path.parent)):raise ValueError('Directory mismatch')
    profile=active_self(vault,profile_id)
    now=now or datetime.now(timezone.utc)
    if now.tzinfo is None:raise ValueError('Timezone required')
    eligible={b.domain:b for b in routes(registry,today=now.date(),include_research=True)}
    directory={b.domain for b in registry.list()}
    if not set(eligible)<=directory:raise ValueError('Registry changed; refresh coverage')
    watches={}
    if (root/'exposures.vault').exists():
        watch=DiscoveryWatch(root,vault)
        for row in watch.list(now):
            if row['state']!='active':continue
            data=watch.get(row['id'])
            if data['profile_id']==profile_id:watches.setdefault(data['domain'],[]).append((row,data))
    records=[data for entries in watches.values() for _,data in entries]
    result=[]
    for domain in sorted(set(eligible)|set(watches)):
        broker=eligible.get(domain);entries=watches.get(domain,[])
        route='mapped' if broker and domain in ROUTES else 'research_only' if broker else 'not_currently_eligible'
        state='not_enrolled';outcome=None;due=None;reviewed=False;is_due=False;pattern=None;events=0;watch_id=None
        conflict=broker is not None and enrollment_state(broker,records)=='alias_conflict'
        if entries:
            reviewed=any(row['last_outcome'] is not None for row,_ in entries)
            is_due=any(row['due'] for row,_ in entries)
            if len(entries)!=1 or conflict:
                state='alias_conflict'
            else:
                row,data=entries[0];state='due' if row['due'] else 'scheduled'
                outcome=row['last_outcome'];due=row['next_review'];watch_id=row['id']
                pattern=DiscoveryWatch.pattern(data);events=len(DiscoveryWatch.history_data(data)[0])
        elif conflict:state='alias_conflict'
        result.append({'domain':domain,'route':route,'watch':state,'outcome':outcome,'next_review':due,'reviewed':reviewed,'due':is_due,'pattern':pattern,'retained_events':events,'watch_id':watch_id})
    active_self(vault,profile_id)
    current=[r for r in result if r['route']!='not_currently_eligible']
    counts={'directory_domains':len(directory),'eligible_domains':len(eligible),'reviewed_domains':sum(r['reviewed'] for r in current),'due_domains':sum(r['due'] for r in current),'not_enrolled_domains':sum(r['watch']=='not_enrolled' for r in current),'ineligible_watched_domains':sum(r['route']=='not_currently_eligible' for r in result),'alias_conflict_domains':sum(r['watch']=='alias_conflict' for r in result)}
    # Exclusive exact-domain classes, distinct from procedure IDs and live execution.
    maturity=Counter({k:0 for k in ('current_documented_route','stale_documented_route','missing_mapped_procedure','current_research_only','directory_only')})
    for domain in directory:
        route=ROUTES.get(domain)
        if route:
            kind,pid=route
            proc=(EMAILS if kind=='email' else FORMS if kind=='form' else {}).get(pid)
            if not proc:category='missing_mapped_procedure'
            elif 0<=(now.date()-date.fromisoformat(proc['reviewed'])).days<=90:
                category='current_documented_route'
            else:category='stale_documented_route'
        else:category='current_research_only' if domain in eligible else 'directory_only'
        maturity[category]+=1
    freshness=Counter({k:0 for k in ('not_enrolled','enrolled_no_outcome','current_recorded_review','due_recorded_review','inconclusive_or_deferred','alias_conflict','invalid_or_future_review')})
    for row in current:
        state=row['watch']
        if state=='alias_conflict':category='alias_conflict'
        elif state=='not_enrolled':category='not_enrolled'
        elif not row['reviewed']:category='enrolled_no_outcome'
        else:
            original=watches[row['domain']][0][0]
            try:
                reviewed_at=datetime.fromisoformat(original['last_review'])
                if reviewed_at.tzinfo is None or reviewed_at.utcoffset() is None or reviewed_at>now:raise ValueError('Invalid time')
            except (ValueError,TypeError):
                category='invalid_or_future_review'
            else:
                if row['outcome'] in ('reviewed','no_results','potential_match'):
                    category='due_recorded_review' if row['due'] else 'current_recorded_review'
                else:category='inconclusive_or_deferred'
        freshness[category]+=1
    if active_self(vault,profile_id)!=profile or {b.domain for b in registry.list()}!=directory:
        raise ValueError('Profile or directory changed; refresh coverage')
    return {'maturity':dict(maturity),'freshness':dict(freshness),'counts':counts,'rows':result,'outcomes':dict(Counter(r['outcome'] for r in current if r['outcome'])),'absence_verified':False,'removal_verified':False}
