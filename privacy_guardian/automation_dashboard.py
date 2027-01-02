"""One-screen automation dashboard (Phase 5 of the owner's December 19, 2026 plan). Read-only.

Three lists: what the automatic jobs did last, what waits on the owner, and what is due next. Built only from local
status files and trackers. No privacy score, no deletion percentage: an unknown stays "unknown", and broker claims
are labelled as claims. Works whether or not a given phase is installed or turned on.
"""
import json
from datetime import datetime,timezone,timedelta
from pathlib import Path
from .local_storage import reading

# (job, settings file that means "turned on", status file, short description)
JOBS=(('Automatic email requests','auto-send-approvals.json','auto-send-status.json','sends approved removal emails'),
      ('Inbox handling','inbox-auto.json','inbox-auto-status.json','reads broker replies'),
      ('Monthly re-checks','recheck.json','recheck-status.json','checks whether listings came back'),
      ('Scheduled discovery','scheduled-discovery.vault','scheduled-discovery-status.json','looks for new listings'),
      ('Scheduled backup','scheduled-backup.json','scheduled-backup-status.json','backs up your encrypted data'),
      ('Opt-out forms','standing-forms.json','auto-forms-status.json','sends checked forms'))
COUNTS=(('sent','sent'),('uncertain','uncertain'),('recorded','replies recorded'),('needs_owner','need you'),
        ('links_opened','links opened'),('checked','checked'),('may_be_back','may be back'),('still_gone','missing pages'),('possible_returns','possible returns'),
        ('searches','searches'),('new_candidates','new possible listings'),('failed','failed'))
STALE=timedelta(days=3)
KEY_WARNING=timedelta(days=7)

def _status(root,name):
    p=Path(root)/name
    if p.is_symlink() or not p.is_file() or p.stat().st_size>65536:return None
    try:data=json.loads(p.read_text(encoding='utf-8'))
    except (ValueError,UnicodeError,OSError):return None
    return data if isinstance(data,dict) else None

def _when(value):
    try:return datetime.fromisoformat(str(value)).astimezone(timezone.utc)
    except (ValueError,TypeError):return None

def emails_standing(root):
    """True when the daily email run has work without any approval on file: first emails or follow-ups by itself."""
    from . import auto_followup,standing
    return any((Path(root)/f).is_file() for f in (standing.name('emails'),auto_followup.SETTINGS))

def ran(root,*,now=None,vault=None):
    """What each automatic job did on its last run."""
    now=(now or datetime.now(timezone.utc)).astimezone(timezone.utc);out=[]
    from . import auto_send
    for job,setting,status_file,what in JOBS:
        if setting==auto_send.APPROVALS:
            # A signed empty list remains on disk after revocation or consumption.
            try:on=vault is not None and bool(auto_send.pending(root,vault,now=now))
            except (ValueError,TypeError,KeyError,OSError):on=False
            on=on or emails_standing(root)
        else:on=(Path(root)/setting).is_file()
        st=_status(root,status_file)
        when=_when(st.get('checked_at') or st.get('completed_at') or st.get('finished_at')) if st else None
        if st is None:result='Never ran' if on else 'Off'
        else:
            state=st.get('status')
            if state in ('not_enabled','not_enrolled'):result='Off'
            elif state=='held':result='Held by Autopilot'
            elif state=='ok' and st.get('problem'):result='Emails could not be prepared. Check Setup checklist' if st['problem']=='prepare' else 'Stopped: '+('Gmail sign-in' if st['problem']=='sign_in' else 'mail server connection')+' failed ('+str(st.get('sent',0))+' sent)'
            elif state=='ok':
                parts=[str(st[k])+' '+label for k,label in COUNTS if type(st.get(k)) is int and st.get(k)]
                if st.get('more') is True:parts.append('mail remains. Use Catch up now')
                if st.get('unreadable') or st.get('skipped_headers'):parts.append('check unreadable mail in Gmail')
                result='OK'+(': '+', '.join(parts) if parts else ': nothing to do')
            else:result='Did not run (paused, signed out or key expired)'
        late=bool(on and (when is None or now-when>STALE))
        out.append({'job':job,'what':what,'on':on,'last_run':when.isoformat() if when else None,'result':result,'late':late})
    return out

def key_alert(root,*,now=None,backend=None):
    """A short warning when daily runs have stopped, or soon will, because the local review key ended. Else None."""
    from .auto_send import APPROVALS,waiting as approved
    from .controls import paused,present,migration_blocked,RECOVERY
    from .service_credentials import status as key_status
    now=(now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if paused(root) or present(root,RECOVERY) or migration_blocked(root):return None
    on=False
    for _,setting,_,_ in JOBS:
        # An empty approval list stays on disk after every email was sent or cleared.
        if setting==APPROVALS and emails_standing(root):on=True
        if not (Path(root)/setting).is_file() or setting==APPROVALS and approved(root,now)==0:continue
        on=True
    if not on:return None
    k=key_status(root,now=now,backend=backend)
    if not k['enrolled']:return None
    if not k['valid']:return 'Daily runs have stopped. Renew the local review key.'
    left=_when(k['expires'])-now
    if left>=KEY_WARNING:return None
    return 'Daily runs stop '+('today' if left.days<1 else 'in '+str(left.days)+(' day' if left.days==1 else ' days'))+'. Renew the local review key.'

def waiting(root,vault,core,*,now=None,backend=None,jobs=None):
    """What needs the owner, most important first. Each row: (what, why, where)."""
    from .controls import paused
    from .oauth_store import OAuthStore
    from .service_credentials import status as key_status
    now=(now or datetime.now(timezone.utc)).astimezone(timezone.utc);rows=[]
    if paused(root):rows.append(('External actions are paused','No automatic job sends, reads or checks anything','Maintenance > Resume'))
    if jobs is None:jobs=ran(root,now=now,vault=vault)
    if any(j['on'] for j in jobs):
        try:k=key_status(root,now=now,backend=backend)
        except Exception:k={'enrolled':False,'valid':False,'expires':None}
        exp=_when(k['expires'])
        if not k['enrolled']:rows.append(('Local review key not set up','Scheduled jobs cannot unlock your vault','Maintenance > Local review key'))
        elif not k['valid']:rows.append(('Local review key expired or not working','Scheduled jobs cannot run','Maintenance > Local review key'))
        elif exp and exp-now<KEY_WARNING:rows.append(('Local review key expires '+exp.date().isoformat(),'Renew it so scheduled jobs keep running','Maintenance > Local review key'))
    try:gmail=OAuthStore(root,vault).read('gmail')
    except Exception:gmail=None
    if any(j['on'] for j in jobs[:2]) and gmail is None:
        rows.append(('Gmail not connected','Automatic emails and inbox handling need it','Mailbox authorization'))
    for j in jobs:
        if j['late']:rows.append((j['job']+' has not run recently','The scheduled task may be off or failing','Removal plan > '+j['job']))
    with core.delivery.connect() as db:
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if 'inbox_findings' in tables:
            from .inbox_auto import pending_reviews
            n=len(pending_reviews(core.delivery,vault))
            if n:rows.append((str(n)+' broker repl'+('y needs' if n==1 else 'ies need')+' you','Unclear, unverified or confirmation replies','Removal plan > Automatic inbox handling'))
    if 'listing_rechecks' in tables:
        from .recheck import listings
        current=listings(root,vault,core.registry,core.delivery,core.operations,now=now)
        n=sum(row['last_result']=='may_be_back' for row in current)
        if n:rows.append((str(n)+' listing'+(' may be' if n==1 else 's may be')+' back','Look at the page and confirm only if you see yourself','Removal plan > Monthly re-checks'))
    email=[r for r in core.delivery.list() if r['state'] in ('manual_review','delivery_uncertain','recurrence')]
    if email:rows.append((str(len(email))+(' email request needs review' if len(email)==1 else ' email requests need review'),'Needs info, refused, uncertain delivery or listing came back','Email requests'))
    forms=[c for c in core.operations.status(now=now)['cases'] if c['state'] in ('manual_review','recurrence')]
    if forms:rows.append((str(len(forms))+(' form request needs you' if len(forms)==1 else ' form requests need you'),'Refused, uncertain or listing came back','Removal tracker'))
    return [{'what':a,'why':b,'where':c} for a,b,c in rows]

def due(root,vault,core,*,now=None,days=14):
    """Follow-ups and reviews due now or within `days`, soonest first."""
    from .operations import PROCEDURES as FORMS
    from .outbound import PROCEDURES as EMAILS
    from .desktop_layout import words
    from .removal import stamp
    now=(now or datetime.now(timezone.utc)).astimezone(timezone.utc);horizon=stamp(now+timedelta(days=days));rows=[]
    from .reply_sort import domain_of
    names={b.domain:b.name for b in core.registry.list()}
    def company(pid):
        try:domain=domain_of(pid)
        except KeyError:return pid
        return names.get(domain) or EMAILS[pid]['target']
    for c in core.operations.status(now=now)['cases']:
        if c['due'] and c['due']<=horizon:
            rows.append((c['due'],FORMS.get(c['procedure_id'],{}).get('broker',c['procedure_id']),'Form request: '+words(c['state']),'Removal tracker'))
    for r in core.delivery.list():
        if r['next_review'] and r['next_review']<=horizon:
            rows.append((r['next_review'],company(r['procedure_id']),'Email request: '+words(r['state']),'Email requests'))
    if (Path(root)/'exposures.vault').is_file():
        brokers={b.id:b.name for b in core.registry.list()}
        for e in core.exposure_ledger(vault).list(vault,now):
            if e['next_review'] and e['next_review']<=horizon:
                rows.append((e['next_review'],brokers.get(e['broker_id'],e['broker_id']),'Listing review: '+words(e['state']),'Exposure review'))
    rows.sort()
    t=stamp(now)
    return [{'when':w,'overdue':w<=t,'who':b,'what':a,'where':c} for w,b,a,c in rows]

@reading()
def summary(root,vault,core,*,now=None,backend=None):
    jobs=ran(root,now=now,vault=vault)
    return {'ran':jobs,'waiting':waiting(root,vault,core,now=now,backend=backend,jobs=jobs),'due':due(root,vault,core,now=now),
            'note':'Local records only. A submission or a broker saying "done" is not proof of removal. Unknown stays unknown.'}
