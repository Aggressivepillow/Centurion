"""Profile-scoped local follow-up projection; no sending, visits or state transitions."""
from datetime import datetime,timezone
from pathlib import Path
from .local_storage import reading
from .exposure import active_self
from .removal import stamp
from .listing_verification import followup_rows
from .service_cases import ServiceCases

UNCERTAIN={'reserved','followup_reserved','delivery_uncertain','manual_review','recurrence'}

@reading()
def snapshot(root,vault,registry,delivery,profile_id,*,now=None):
    root=Path(root).resolve()
    if any(p.resolve()!=root for p in (vault.path.parent,registry.path.parent,delivery.path.parent)):
        raise ValueError('Directory mismatch')
    now=now or datetime.now(timezone.utc)
    t=stamp(now)
    profile=active_self(vault,profile_id)
    from .request_reconciliation import orphaned_requests,linked_exposures
    requests=[r for r in delivery.list() if r['profile_id']==profile_id]
    owned=linked_exposures(root,vault,requests,now=now,profile_id=profile_id)
    orphaned={r['id'] for r in orphaned_requests(requests,owned,{profile_id},now=now)}
    rows=[]
    for r in requests:
        if r['profile_id']!=profile_id:continue
        state=r['state'];when=r['next_review']
        due=state in UNCERTAIN or bool(when and when<=t)
        if r['id'] in orphaned:
            due=True;when=r['updated'];rank=0
            action='Linked exposure unavailable; reconcile original request locally; do not resend'
        elif state in UNCERTAIN:
            action='Reconcile original request; do not resend';rank=0
        elif state=='completion_claimed':
            action='Review linked listing and actual response';rank=2
        else:
            action='Review original mailbox and request status';rank=3
        rows.append({'kind':'email_request','id':r['id'],'label':r['procedure_id'],
                     'state':state,'review_at':when,'due':due,'rank':rank,'next_action':action})
    if (root/'exposures.vault').exists():
        cases=ServiceCases(root,vault)
        for item in cases.list(now,profile_id=profile_id):
            if item['service_id']!='broker-form':continue
            d=cases.get(item['id'])
            if (d['profile_id'],d['service_id'],d['state'],d['next_review'])!=(profile_id,item['service_id'],item['state'],item['next_review']):
                raise ValueError('Case changed during review; refresh workbench')
            from urllib.parse import urlsplit
            state=item['state']
            rows.append({'kind':'broker_form','id':item['id'],'label':urlsplit(d['target']).hostname or 'Unknown',
                         'state':state,'review_at':item['next_review'],'due':item['due'],
                         'rank':1 if state in ('recurrence','review_required') else 3,
                         'next_action':'Review actual form response; reconcile before repeating'})
        for r in followup_rows(root,vault,registry,delivery,profile_id,now=now):
            rows.append({'kind':'exact_listing','id':r['id'],'label':r['broker'],
                         'state':r['status'],'review_at':r['due'],'due':r['is_due'],
                         'rank':0 if r['status'] in ('presence_observed_after_claim','correlation_unavailable') else 2,
                         'next_action':r['reason'].replace('_',' ')})
    if active_self(vault,profile_id)!=profile:raise ValueError('Profile changed')
    rows.sort(key=lambda r:(not r['due'],r['rank'],r['review_at'] or '',r['kind'],r['id']))
    return {'rows':rows,'due_rows':sum(r['due'] for r in rows),'as_of':t,
            'counts_may_overlap':True,'backend_deletion_verified':False,'external_requests':0}
