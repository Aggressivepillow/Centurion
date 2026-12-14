"""Bounded, explicitly authorized, read-only polling in a running local session."""
import time
from datetime import datetime,timezone
from .oauth_sessions import review_saved
from .oauth_store import PROVIDERS

def watch(store,ledger,provider,*,confirmed=False,polls=4,interval=900,
          limit=20,emit=print,stop=lambda:False,sleep=time.sleep,reviewer=review_saved,**kwargs):
    if not confirmed:raise ValueError('Explicit session authorization required')
    if provider not in PROVIDERS:raise ValueError('Unknown provider')
    if type(polls) is not int or not 1<=polls<=24:raise ValueError('Poll count must be 1–24')
    if type(interval) is not int or not 900<=interval<=3600:raise ValueError('Interval must be 900–3600 seconds')
    if (polls-1)*interval>8*3600:raise ValueError('Session may not span more than eight hours between polls')
    if type(limit) is not int or not 1<=limit<=50:raise ValueError('Limit must be 1–50')
    completed=0
    for index in range(polls):
        if stop():break
        try:
            store.guard()
            rows=reviewer(store,ledger,provider,confirmed=True,limit=limit,**kwargs)
        except Exception:
            emit({'mode':'read_only_mail_watch','status':'review_stopped','completed_polls':completed,
                  'reason':'authorization_or_connection_unavailable'})
            return completed
        completed+=1
        # Counts only, no raw headers, mailbox address, UIDs or tokens.
        emit({'mode':'read_only_mail_watch','status':'reviewed','checked_at':datetime.now(timezone.utc).isoformat(),
              'completed_polls':completed,'candidate_count':len(rows),'sender_authenticated':False,
              'case_state_changed':False})
        if index+1<polls:
            # Short sleeps permit a responsive local stop signal. No retries after failure.
            for _ in range(interval//5):
                if stop():return completed
                sleep(5)
            if interval%5:
                if stop():return completed
                sleep(interval%5)
    return completed
