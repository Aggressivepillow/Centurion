"""Explicit, bounded local monitoring while the app/CLI is running.
No unattended submission, browser access or result persistence.
"""
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path
from threading import Event
from time import monotonic
from .review_queue import queue
from .oauth_store import OAuthStore,PROVIDERS
from .oauth_sessions import review_saved
from .outbound import DeliveryLedger
from .controls import require_running
from .review_lock import exclusive,ReviewBusy

def run(root,vault,*,confirmed=False,provider=None,polls=16,interval=900,
        stop=None,emit=print,reviewer=review_saved,clock=monotonic):
    root=Path(root)
    if confirmed is not True or root.resolve()!=vault.path.parent.resolve():
        raise ValueError('Explicit session approval and active vault directory required')
    if provider is not None and provider not in PROVIDERS:raise ValueError('Unknown provider')
    if type(polls) is not int or not 1<=polls<=32 or type(interval) is not int or not 900<=interval<=3600 or (polls-1)*interval>=8*3600:
        raise ValueError('Session must be bounded to at most eight hours; interval 15–60 minutes')
    try:
        with exclusive(root,'interactive'):
            return _run(root,vault,provider,polls,interval,stop,emit,reviewer,clock)
    except ReviewBusy:
        emit({'mode':'bounded_monitor_session','status':'review_stopped','reason':'another_session_running',
              'completed_polls':0,'checked_at':datetime.now(timezone.utc).isoformat(),
              'state_changed':False,'sender_authenticated':False,'removal_verified':False})
        return 0

def _run(root,vault,provider,polls,interval,stop,emit,reviewer,clock):
    stop=stop if stop is not None else Event()
    deadline=clock()+8*3600
    completed=0
    previous_due=None;previous_candidates=None
    def publish(status,**fields):
        emit({'mode':'bounded_monitor_session','status':status,'completed_polls':completed,
              'checked_at':datetime.now(timezone.utc).isoformat(),'state_changed':False,
              'sender_authenticated':False,'removal_verified':False,**fields})
    try:
        require_running(root)
        vault.list_profiles()
        store=OAuthStore(root,vault) if provider else None
        ledger=DeliveryLedger(root/'delivery.db')
        account=None
        if store:
            saved=store.read(provider)
            if not saved:raise ValueError('Enroll mailbox first')
            account=saved[1].get('mailbox')
        for index in range(polls):
            if stop.is_set() or clock()>=deadline:break
            require_running(root)
            candidate_ids=None
            if store:
                saved=store.read(provider)
                if not saved or saved[1].get('mailbox')!=account:
                    raise ValueError('Mailbox authorization changed')
                if stop.is_set() or clock()>=deadline:break
                # The read-only transport returns correlation hints, never verified senders.
                replies=reviewer(store,ledger,provider,confirmed=True,limit=20)
                active_profiles=vault.active_self_ids()
                active={row['id'] for row in ledger.list() if row['profile_id'] in active_profiles}
                candidate_ids={r['request_id'] for r in replies if r.get('request_id') in active and r.get('classification')=='possible_reply'}
                # Do not publish results after pause or mailbox disconnection.
                saved=store.read(provider)
                if not saved or saved[1].get('mailbox')!=account:
                    raise ValueError('Mailbox authorization changed')
            if stop.is_set() or clock()>=deadline:break
            require_running(root)
            items=queue(root,vault)
            counts=dict(Counter(r['kind'] for r in items))
            current_due={(r['kind'],r['id']):(r['state'],r['due']) for r in items}
            new_due=None if previous_due is None else len(current_due.keys()-previous_due.keys())
            resolved_due=None if previous_due is None else len(previous_due.keys()-current_due.keys())
            changed_due=None if previous_due is None else sum(current_due[k]!=previous_due[k] for k in current_due.keys()&previous_due.keys())
            new_candidates=None if candidate_ids is None or previous_candidates is None else len(candidate_ids-previous_candidates)
            if stop.is_set() or clock()>=deadline:break
            require_running(root)
            if store:
                saved=store.read(provider)
                if not saved or saved[1].get('mailbox')!=account:raise ValueError('Mailbox authorization changed')
            completed+=1
            publish('reviewed',due_counts=counts,possible_reply_requests=None if candidate_ids is None else len(candidate_ids),
                    newly_due_reviews=new_due,no_longer_due_reviews=resolved_due,changed_due_reviews=changed_due,
                    newly_correlated_requests=new_candidates)
            previous_due=current_due;previous_candidates=candidate_ids
            if index+1<polls:
                if stop.wait(max(0,min(interval,deadline-clock()))):break
    except Exception:
        publish('review_stopped',reason='authorization_or_local_review_unavailable')
        return completed
    publish('stopped' if stop.is_set() else 'finished')
    return completed
