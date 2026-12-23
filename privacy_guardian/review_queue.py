"""Unified local review queue. No network, no automatic external actions."""
from datetime import datetime,timezone
from .local_storage import reading
from .operations import Operations
from .outbound import DeliveryLedger
from .exposure import ExposureLedger
from .discovery_watch import DiscoveryWatch

def priority(row):
    """Local review order only; never changes due dates or authorizes actions."""
    kind,state=row['kind'],row['state']
    if kind in ('authorization_review','adult_consent_review'):return 0
    if kind=='orphaned_request_review':return 1
    if kind=='email_review' and state in ('reserved','followup_reserved','delivery_uncertain'):return 1
    if state in ('observed_recurrence','recurrence'):return 2
    if kind=='post_claim_followup' and state=='presence_observed_after_claim':return 2
    if kind=='post_claim_followup' or (kind=='discovery_review' and state=='potential_match'):return 3
    return 4

def order_key(row):
    return (priority(row),row.get('review_priority',4),row['due'] is not None,row['due'] or '',row['kind'],row['id'])

@reading()
def queue(root,vault,now=None):
    from pathlib import Path
    root=Path(root)
    if root.resolve()!=vault.path.parent.resolve():raise ValueError('Vault directory mismatch')
    now=now or datetime.now(timezone.utc)
    vault.list_profiles()
    rows=[]
    for item in Operations(root/'operations.db').status(now)['due']:
        rows.append({'kind':'manual_request','id':item['procedure_id'],'state':item['state'],'due':item['due']})
    delivery=DeliveryLedger(root/'delivery.db')
    active_ids=vault.active_self_ids()
    for item in delivery.due(now):
        # Local display snapshot only. Every action independently rechecks consent.
        active=item['profile_id'] in active_ids
        rows.append({'kind':'email_review' if active else 'authorization_review',
                     'id':item['id'],'state':item['state'] if active else 'authorization_unavailable','due':item['next_review'] if active else None})
    from .request_reconciliation import orphaned_requests,linked_exposures
    requests=delivery.list()
    owned=linked_exposures(root,vault,requests,now=now)
    for item in orphaned_requests(requests,owned,vault.active_self_ids(),now=now):
        rows.append({'kind':'orphaned_request_review','id':item['id'],'state':'exposure_link_unavailable','due':item['updated']})
    if (root/'exposures.vault').exists():
        ledger=ExposureLedger(root/'exposures.vault',vault.key)
        from .verification_enrollment import due_entry
        from .registry import Registry
        brokers={b.id:b for b in Registry(root/'registry.db').list()} if (root/'registry.db').is_file() else {}
        from .removal import stamp
        profiles={};at=stamp(now)
        for i,data in ledger.active_snapshot(vault):
            if not data.get('next_review') or data['next_review']>at:continue
            rows.append({'kind':'listing_review','id':i,'state':data['state'],'due':data['next_review']})
            broker=brokers.get(data['broker_id']);pid=data['profile_id']
            if pid not in profiles:profiles[pid]=vault.get(pid)
            if broker is not None and due_entry(pid,profiles[pid],i,data,broker,now=now):
                rows.append({'kind':'enrolled_listing_review','id':i,'state':'local_enrollment_due','due':data['next_review']})
        if active_ids!=vault.active_self_ids():raise ValueError('Profile authorization changed during review')
        from .listing_verification import all_followup_rows
        from .registry import Registry
        if (root/'registry.db').is_file():
            for item in all_followup_rows(root,vault,Registry(root/'registry.db'),delivery,now=now):
                if item['is_due']:
                    rows.append({'kind':'post_claim_followup','id':item['id'],'state':item['status'],'due':item['due']})
        for item in DiscoveryWatch(root,vault).list(now):
            if item['due']:
                rows.append({'kind':'discovery_review','id':item['id'],'state':item['last_outcome'] or item['state'],'due':item['next_review'],'review_priority':item['review_priority']})
        from .service_cases import ServiceCases
        for item in ServiceCases(root,vault).list(now):
            if item['due']:rows.append({'kind':'privacy_service_review','id':item['id'],'state':item['state'],'due':item['next_review']})
    from .phone_privacy import due_details
    rows.extend(item for item,_ in due_details(vault,now=now))
    from .representative_cases import due_items
    rows.extend(due_items(vault,today=now.date()))
    return sorted(rows,key=order_key)
