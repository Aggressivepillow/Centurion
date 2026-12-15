"""Public research inventory and deterministic local review priorities.

Neither readiness nor due dates constitute authorization or proof of removal.
"""
import json
from collections import Counter
from contextlib import closing
from datetime import date,timedelta
from .local_storage import connect_local
from .procedure_research import Research
from .research_handoff import lead
from .planning import ROUTES
from .operations import PROCEDURES as FORMS
from .outbound import PROCEDURES as EMAILS

def catalog(root,registry,*,today=None):
    today=today or date.today()
    research=Research(root,registry)
    chosen={}
    directory=registry.list()
    for broker in directory:
        broker.validate()
        prior=chosen.get(broker.domain)
        if prior is None or (broker.id.startswith('research-'),broker.priority!='high',broker.id)<(prior.id.startswith('research-'),prior.priority!='high',prior.id):
            chosen[broker.domain]=broker
    latest={}
    if research.path.exists() or research.path.is_symlink():
        with closing(connect_local(research.path,readonly=True)) as db:
            # One query for latest revision per domain, not one connection per row.
            for domain,payload in db.execute("""SELECT r.domain,r.payload FROM research r
                    JOIN (SELECT domain,max(revision) AS revision FROM research GROUP BY domain) s
                    ON s.domain=r.domain AND s.revision=r.revision"""):
                if domain in chosen:latest[domain]=Research.validate(domain,json.loads(payload))
    rows=[]
    for domain,b in chosen.items():
        route=ROUTES.get(domain)
        mapped='unmapped';mapped_due=None
        if route:
            kind,pid=route
            proc=(EMAILS if kind=='email' else FORMS).get(pid)
            if proc:
                day=date.fromisoformat(proc['reviewed'])
                mapped='mapped_current' if 0<=(today-day).days<=90 else 'mapped_revalidation_required'
                mapped_due=day+timedelta(days=91) if day<=today else today
            else:mapped='mapped_revalidation_required';mapped_due=today
        candidate=lead(domain)
        current_lead=bool(candidate and 0<=(today-date.fromisoformat(candidate['research_date'])).days<=90)
        data=latest.get(domain)
        reviewed=None;due=None;state='not_reviewed'
        if data:
            day=date.fromisoformat(data['reviewed']);reviewed=day.isoformat()
            if day>today:state='review_date_invalid';due=today
            else:
                complete=data['outcome']=='policy_and_form_observed'
                due=day+timedelta(days=91 if complete else 7)
                state=('observation_current' if today<due else 'observation_revalidation_due') if complete else ('retry_due' if today>=due else 'retry_scheduled')
        # Mapped status is independent; a local observation never refreshes it.
        if mapped=='mapped_revalidation_required':
            action='revalidate_mapped_procedure';rank=0;next_due=mapped_due
        elif state in ('review_date_invalid','observation_revalidation_due','retry_due'):
            action='review_local_observation';rank=1;next_due=due
        elif state=='observation_current' and mapped=='unmapped':
            action='review_for_possible_integration';rank=2;next_due=due
        elif state=='not_reviewed' and mapped=='unmapped':
            action='research_candidate';rank=3 if current_lead else 4 if b.priority=='high' else 5;next_due=None
        elif state=='retry_scheduled':
            action='await_local_retry';rank=6;next_due=due
        else:
            action='monitor_review_date';rank=7;next_due=min(d for d in (due,mapped_due) if d is not None) if due or mapped_due else None
        rows.append({'broker_id':b.id,'name':b.name,'domain':domain,'priority':b.priority,
                     'mapped_status':mapped,'research_status':state,'current_curated_lead':current_lead,
                     'reviewed':reviewed,'next_review':next_due.isoformat() if next_due else None,
                     'action':action,'rank':rank,'needs_attention':rank<=5,
                     'scheduled_review_due':bool(next_due and next_due<=today),
                     'locally_observed_outcome':data['outcome'] if data else None})
    rows.sort(key=lambda x:(x['rank'],x['next_review'] or '',x['priority']!='high',x['domain']))
    mapped_counts=Counter(x['mapped_status'] for x in rows)
    research_counts=Counter(x['research_status'] for x in rows)
    counts={'directory_entries':len(directory),'unique_domains':len(rows),
            'mapped_domains':sum(x['mapped_status']!='unmapped' for x in rows),
            'current_curated_leads':sum(x['current_curated_lead'] for x in rows),
            'operator_reviewed_domains':sum(x['reviewed'] is not None for x in rows),
            'needs_attention':sum(x['needs_attention'] for x in rows),
            'scheduled_review_due':sum(x['scheduled_review_due'] for x in rows)}
    return {'counts':counts,'mapped_status_counts':dict(mapped_counts),'research_status_counts':dict(research_counts),
            'rows':rows,'external_actions':0,'independently_verified_removals':0,'automatic_promotion':False}
