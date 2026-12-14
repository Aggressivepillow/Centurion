"""Synthetic scheduler integration. No network calls or real-world actions."""
import hashlib
from datetime import datetime,timezone
from .removal import stamp

def schedule_due_cases(store,scheduler,now=None):
    now=now or datetime.now(timezone.utc)
    ids=[]
    for case_id in store.due(now):
        row=store.get(case_id)
        due=row['next_check']
        if not due or due>stamp(now): continue
        kind={'submitted':'followup','confirmed':'verification','verified_absent':'recurrence_check'}.get(row['state'])
        if kind is None: continue
        # Stable per case and due cycle, including after worker restart.
        key=hashlib.sha256((case_id+'|'+due+'|'+kind).encode()).hexdigest()
        ids.append(scheduler.enqueue(key,row['evidence']['broker_id'],case_id,kind,datetime.fromisoformat(due)))
    return ids

def run_fixture_once(store,scheduler,observations,now=None):
    """Observations are explicit synthetic inputs: present/absent/inaccessible.
    Missing observations route to manual review. Never infer absence from an error.
    Queue completion is not an atomic transaction with the case DB; a repeated stale
    task is routed to review rather than re-executing an external action."""
    now=now or datetime.now(timezone.utc)
    lease=scheduler.claim(now)
    if lease is None: return None
    try:
        case=store.get(lease.case_id)
        if not case['evidence']['domain'].endswith('.invalid'):
            return scheduler.finish(lease,'manual_required',now)
        due=case['next_check']
        if not due or due>stamp(now):
            return scheduler.finish(lease,'manual_required',now)
        observed=observations.get(lease.case_id)
        state=case['state']
        action=None
        if lease.kind in ('verification','followup') and state in ('submitted','confirmed'):
            action={'absent':'absent','present':'followup','inaccessible':'inaccessible'}.get(observed)
        elif lease.kind=='recurrence_check' and state=='verified_absent':
            action={'present':'present','inaccessible':'inaccessible','absent':'still_absent'}.get(observed)
        if action is None:
            return scheduler.finish(lease,'manual_required',now)
        store.transition(lease.case_id,action,now)
        return scheduler.finish(lease,'completed',now)
    except (KeyError,ValueError):
        return scheduler.finish(lease,'manual_required',now)
