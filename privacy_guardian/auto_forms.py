"""Opt-in daily sending of checked opt-out forms (owner-approved January 1, 2027, docs/hands-off.md). Off by default.

For a page the owner saved as theirs, the daily run opens the company's checked form in a visible browser, enters only the
details that form asks for and sends it once. Reviewed answers (form_fill.ANSWERS) say that the request is the owner's
and asks to delete or stop selling. Before anything is entered it stops at a human check, a sign-in or any other question. Each form is tried once: the attempt is saved before the send button is pressed,
so a crash or an unclear answer is never followed by a second request.
"""
import sys
import time
from datetime import datetime,timedelta,timezone
from pathlib import Path
from types import SimpleNamespace
from .autopilot import guard as pilot_guard,Held

STATUS='auto-forms-status.json'
MAX_PER_DAY=5
MAX_TRIES=3  # days a form that does not open is tried before the owner gets it
SENT=('sending','unconfirmed','sent')  # a request may have left: never sent again by Centurion
WINDOW=timedelta(hours=20)
BUDGET=8*60  # seconds after which a run opens no new form: Windows ends the whole job after 14 minutes
NOTES={'sending':'Centurion started sending this form but was interrupted, so it may have arrived. Look for an email from them before sending it again.',
       'unconfirmed':'Centurion sent this form, but the site did not clearly say it was accepted. Look for an email from them before sending it again.',
       'sent':'Centurion sent this form and the site accepted it, but could not record it here. Click I sent it. Do not send it again.',
       'failed':'Centurion could not open this form on three days. Try it yourself.',
       'owner':'This form has something only you can answer, such as a robot check or a question Centurion does not know, so Centurion did not send it.'}

def _table(db):db.execute('CREATE TABLE IF NOT EXISTS form_attempts(procedure_id TEXT NOT NULL, profile_id TEXT NOT NULL, tried TEXT NOT NULL, outcome TEXT NOT NULL, PRIMARY KEY(procedure_id,profile_id))')

def attempts(ledger,profile=None):
    """{procedure: {'tried','outcome'}} for one profile, or every row as a list."""
    with ledger.connect() as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='form_attempts'").fetchone():rows=[]
        else:rows=[dict(r) for r in db.execute('SELECT procedure_id,profile_id,tried,outcome FROM form_attempts')]
    return rows if profile is None else {r['procedure_id']:r for r in rows if r['profile_id']==profile}

def mark(ledger,pid,profile,outcome,now=None):
    from .removal import stamp
    with ledger.connect() as db:
        _table(db)
        db.execute('INSERT INTO form_attempts VALUES (?,?,?,?) ON CONFLICT(procedure_id,profile_id) DO UPDATE SET tried=excluded.tried,outcome=excluded.outcome',
                   (pid,profile,stamp(now or datetime.now(timezone.utc)),outcome))

def waiting(core,vault,profile,*,today=None):
    """[(row key, row, details)] for forms the run may try: a saved page, nothing sent or tried yet, every detail in the profile."""
    from . import by_hand,form_fill,search_flow
    from .exposure import active_self
    from . import options
    chosen=options.load(vault);person=active_self(vault,profile);rows=attempts(core.delivery);found=[]
    tried={r['procedure_id'] for r in rows if not r['outcome'].startswith('failed-')};failed={r['procedure_id']:r['tried'] for r in rows}
    for key,row in search_flow.steps(SimpleNamespace(core=core),vault,profile,today=today)[1].items():
        if row['kind']!='form' or row['status']!=search_flow.TODO or not row['ready'] or not row['pages'] or key in tried or key in form_fill.CHOICE:continue
        values=by_hand.entries(person,row,key)
        if values and not set(values)&set(chosen['hold']):found.append((key,row,values))
    return sorted(found,key=lambda x:failed.get(x[0],''))  # one that did not open waits behind the others, longest ago first

def run_with_vault(root,vault,*,now=None,today=None,session=None,guard=lambda:None,clock=time.monotonic):
    from . import form_fill,options,search_flow,standing
    from .desktop_core import DesktopCore
    from .playwright_assist import SUBMITTED
    from .removal import stamp
    now=(now or datetime.now(timezone.utc)).astimezone(timezone.utc);core=DesktopCore(root);app=SimpleNamespace(core=core)
    result={'sent':0,'check_email':0,'needs_owner':0,'uncertain':0,'failed':0}
    chosen=options.load(vault)
    if not options.sends_today(chosen,now):return dict(result,resting=True)
    started=clock();left=chosen['forms']-sum(r['tried']>stamp(now-WINDOW) for r in attempts(core.delivery))
    for profile in sorted(vault.active_self_ids()):
        for key,row,values in waiting(core,vault,profile,today=today):
            if left<1 or clock()-started>BUDGET:return result
            guard()
            if not standing.allowed(root,vault,'forms'):return result
            left-=1;state={'outcome':'owner'}
            def sending(outcome,pid=key,person=profile):
                if outcome=='sending':guard()
                state['outcome']={'sending':'sending','handed_over_unconfirmed':'unconfirmed','handed_over_challenge_after_click':'unconfirmed'}.get(outcome,'sent' if outcome in SUBMITTED else 'owner')
                state['raw']=outcome
                mark(core.delivery,pid,person,state['outcome'],now)
            try:(session or form_fill.session)(vault,profile,key,values,approved=True,finish=lambda *_:None,sending=sending,unattended=True,today=today,
                                               channel='msedge' if sys.platform=='win32' else None)
            except Exception:
                vault.require_external_actions()  # paused meanwhile: stop the whole run
                if state['outcome'] not in ('sending','unconfirmed','sent'):
                    # Nothing was sent. The site or the connection may be down today, so the form is tried again another day.
                    # After MAX_TRIES days the owner gets it, so a dead form cannot use up the daily limit for ever.
                    last=attempts(core.delivery,profile).get(key,{}).get('outcome','');n=int(last[7:])+1 if last.startswith('failed-') else 1
                    mark(core.delivery,key,profile,'failed' if n>=MAX_TRIES else f'failed-{n}',now)
                    result['failed']+=1;continue
            if state['outcome']=='sent':
                result['sent']+=1
                try:search_flow.mark_sent(app,vault,profile,key,row)
                except Exception:result['unrecorded']=result.get('unrecorded',0)+1  # its note in Next steps says so
                result['check_email']+=state.get('raw')=='submitted_check_email'
            elif state['outcome']=='owner':mark(core.delivery,key,profile,'owner',now);result['needs_owner']+=1
            else:result['uncertain']+=1
    return result

def run_once(root,*,backend=None,session=None,clock=lambda:datetime.now(timezone.utc),show=None):
    from . import standing
    from .inbox_auto import _atomic
    root=Path(root).resolve();now=clock();text=''
    status={'format':'PG-AUTO-FORMS-STATUS-1','checked_at':now.isoformat(),'status':'unavailable'}
    try:
        if not (root/standing.name('forms')).is_file():status['status']='not_enabled'
        else:
            from .playwright_assist import available
            from .service_credentials import load
            from .vault import Vault
            vault=Vault(root/'identity.vault',load(root,now=now,backend=backend));pilot_guard(vault,'Forms')
            if not standing.allowed(root,vault,'forms'):status['status']='not_enabled'
            elif session is None and not available():raise ValueError('Browser edition required')
            else:
                def guard():
                    vault.require_external_actions();pilot_guard(vault,'Forms')
                status.update(run_with_vault(root,vault,now=now,session=session,guard=guard),status='ok')
                def n(count):return str(count)+(' opt-out form' if count==1 else ' opt-out forms')
                parts=[]
                if status['sent']:parts.append(n(status['sent'])+' sent and accepted by the site.')
                if status['check_email']:parts.append(str(status['check_email'])+' of them emailed you a link to confirm.')
                if status['uncertain']:parts.append(n(status['uncertain'])+' sent without a clear answer. Do not resend: look for an email first.')
                if status['needs_owner']:parts.append(n(status['needs_owner'])+(' needs' if status['needs_owner']==1 else ' need')+' you. Open Next steps.')
                if status.get('unrecorded'):parts.append(n(status['unrecorded'])+' could not be recorded. Open Next steps.')
                if status['failed']:parts.append(n(status['failed'])+' did not open. Centurion tries again on up to three days.')
                text=' '.join(parts)
    except Held:status['status']='held'
    except Exception:status['status']='unavailable'
    from .popups import trouble
    trouble(root,STATUS,status,now,show)
    try:_atomic(root,STATUS,status)
    except OSError:pass
    if text:
        if show is None:
            from functools import partial;from .popups import show as popup;show=partial(popup,root)
        try:show(text)
        except Exception:pass
    return status
