"""Opt-in monthly re-checks of listings after a removal request (Phase 4 of the owner's December 19, 2026 plan).

Separately enrolled matched pages use GET status instead of HEAD, with a second check after at least
one day if missing. Only repeated URL unavailability is measured. The default path below is unchanged.

Off by default. When on, a daily scheduled run looks at recorded listings (exposures) of active self profiles whose
broker has a mapped reviewed route and where a request was made (email request accepted, acknowledged or claimed
complete; or the mapped form tracked as submitted, acknowledged or claimed complete). Each listing is checked at most
once every 30 days (or as often as the owner chose in Options), at most MAX_PER_RUN per run, with the existing one-shot HTTPS HEAD probe (listing_probe: exact
recorded URL on the broker's own domain, no redirects, no body, no retries).

The result is only a hint and is stored as such: 404/410 -> "page missing", 2xx -> "may be back", anything else ->
"unknown". Nothing is recorded in the exposure ledger or tracker automatically, because a status code is not proof of
presence or absence. When a listing may be back the owner is notified (counts only), opens the listing, and if it is
really back clicks "It's back": that records the owner's observation and reopens the request (tracker `recurrence`),
so the Phase 3 one-click form or the supervised email renewal can be used again. Pause external actions stops it.
A site that answers 401, 403 or 429 is refusing automatic checks, so none of its pages is asked again.
Stored per check: exposure id, time, hint and HTTP status. No URLs, names or page content.
"""
import hashlib
import hmac
import json
import os
import tempfile
import time
from datetime import datetime,timezone,timedelta
from pathlib import Path
from .local_storage import reading
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

SETTINGS='recheck.json'
STATUS='recheck-status.json'
MAX_PER_RUN=10
RETRY=timedelta(days=1)   # when the site or the connection was down, not a result
MAX_RETRIES=3
GAP_SECONDS=5
EMAIL_STATES=('smtp_accepted','acknowledged','completion_claimed')
FORM_STATES=('submitted','acknowledged','completion_claimed')
HINTS={'not_found_status_hint':'still_gone','reachable_status_only':'may_be_back'}
BLOCKED=(401,403,429)
DOWN=(500,502,503,504)
LABELS={'manual':'Review in Check back','blocked':'Site blocks checks: look yourself','reviewed':'Reviewed since last check','still_gone':'Page missing (404 or 410)','may_be_back':'May be back: check it','unknown':'Could not tell'}

LABELS.update(url_missing='URL missing once. Check again after 24 hours.',url_confirmed='URL missing on repeated checks')

def url_evidence(data,prior):
    if (prior and data.get('verify_since') and data['confidence']=='high_confidence'
            and prior['checked']>=max(data['verify_since'],data['updated'])
            and prior['result'] in ('url_missing','url_confirmed') and prior['http_status'] in (404,410)):
        return prior['result']

def _mac(key,data):
    k=HKDF(algorithm=hashes.SHA256(),length=32,salt=None,info=b'PG-RECHECK-1').derive(key)
    return hmac.new(k,json.dumps(data,sort_keys=True).encode(),hashlib.sha256).hexdigest()

def _atomic(root,name,data):
    fd,tmp=tempfile.mkstemp(prefix='rc-',suffix='.tmp',dir=root)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(data,f)
        os.replace(tmp,Path(root)/name)
    finally:Path(tmp).unlink(missing_ok=True)

def enable(root,vault,*,confirmed=False,now=None):
    if confirmed is not True:raise ValueError('Explicit owner consent required')
    data={'enabled':True,'granted':(now or datetime.now(timezone.utc)).isoformat()}
    _atomic(root,SETTINGS,{'format':'PG-RECHECK-1','settings':data,'mac':_mac(vault.key,data)})

def disable(root):(Path(root)/SETTINGS).unlink(missing_ok=True)

def enabled(root,vault):
    p=Path(root)/SETTINGS
    if p.is_symlink() or not p.is_file() or p.stat().st_size>4096:return False
    try:data=json.loads(p.read_text(encoding='utf-8'))
    except (ValueError,UnicodeError):return False
    s=data.get('settings') if isinstance(data,dict) else None
    return (isinstance(s,dict) and data.get('format')=='PG-RECHECK-1' and s.get('enabled') is True
            and hmac.compare_digest(str(data.get('mac','')),_mac(vault.key,s)))

def _table(delivery):
    with delivery.connect() as db:
        db.execute('CREATE TABLE IF NOT EXISTS listing_rechecks(id INTEGER PRIMARY KEY, exposure_id TEXT NOT NULL, checked TEXT NOT NULL, result TEXT NOT NULL, http_status INTEGER)')

def _last(delivery):
    with delivery.connect() as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='listing_rechecks'").fetchone():return {}
        rows=db.execute('SELECT exposure_id,checked,result,http_status FROM listing_rechecks WHERE id IN (SELECT max(id) FROM listing_rechecks GROUP BY exposure_id)')
        latest = {r['exposure_id']:dict(r) for r in rows}
        signals = db.execute("""SELECT exposure_id, checked, result FROM listing_rechecks
            WHERE id IN (SELECT max(id) FROM listing_rechecks
            WHERE result IN ('still_gone','may_be_back','url_missing','url_confirmed') GROUP BY exposure_id)""")
        for row in signals:
            entry = latest.get(row['exposure_id'])
            if entry:
                entry['signal'] = row['result']
                entry['signal_at'] = row['checked']
        # Checks in a row that got no answer, newest first.
        for entry in latest.values():
            entry['down']=0
            for row in db.execute('SELECT http_status FROM listing_rechecks WHERE exposure_id=? ORDER BY id DESC LIMIT ?',(entry['exposure_id'],MAX_RETRIES+1)):
                if row['http_status'] is not None and row['http_status'] not in DOWN:break
                entry['down']+=1
        return latest

def blocked(delivery):
    """Listings whose site refused an automatic check. They are never asked automatically again; the owner looks instead."""
    with delivery.connect() as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='listing_rechecks'").fetchone():return set()
        return {r[0] for r in db.execute('SELECT DISTINCT exposure_id FROM listing_rechecks WHERE http_status IN (?,?,?)',BLOCKED)}

def refusing(vault,ledger,delivery):
    """Sites that refused an automatic check. One refusal covers every page saved there."""
    refused=blocked(delivery)
    return {d['broker_id'] for i,d in ledger.active_snapshot(vault) if i in refused} if refused else set()

def _request(i,broker,profile_id,emails,forms,verification=False):
    """The request made for this listing, as (kind, procedure_id, request_id or None, state, updated), or None."""
    from .planning import ROUTES,PLANNING_ROUTES
    route=(PLANNING_ROUTES if verification else ROUTES).get(broker.domain)
    if not route:return None
    kind,pid=route
    if kind=='email':
        row=emails.get((i,profile_id,pid)) or emails.get((None,profile_id,pid))
        return (kind,pid,row['id'],row['state'],row['updated']) if row else None
    case=forms.get(pid)
    return (kind,pid,None,case['state'],case['updated']) if case else None

@reading()
def listings(root,vault,registry,delivery,operations,*,now=None):
    """Every listing that qualifies for re-checks, with its last hint and whether it is due."""
    from .exposure import ExposureLedger
    from .removal import stamp
    root=Path(root)
    if not (root/'exposures.vault').is_file():return []
    now=(now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    ledger=ExposureLedger(root/'exposures.vault',vault.key);brokers={b.id:b for b in registry.list()};last=_last(delivery)
    closed=refusing(vault,ledger,delivery)
    from . import options
    chosen=options.load(vault);usual=timedelta(days=chosen['recheck_days'])
    out=[]
    emails={(r['exposure_id'],r['profile_id'],r['procedure_id']):r for r in delivery.list()
            if r['state'] in EMAIL_STATES}
    # Legacy forms lack profile keys. Never apply one to a multi-profile vault.
    forms={c['procedure_id']:c for c in operations.status()['cases'] if c['state'] in FORM_STATES} if len(vault.list_profiles())==1 else {}
    from .planning import PLANNING_ROUTES
    manual_email={h['procedure_id'] for h in operations.history() if h['action']=='manual_email_sent'}
    for i,data in ledger.active_snapshot(vault):
        row={'id':i,'state':data['state']}
        broker=brokers.get(data['broker_id'])
        if broker is None:continue
        verify=bool(data.get('verify_since') and data['confidence']=='high_confidence')
        req=_request(i,broker,data['profile_id'],emails,forms,verify)
        # Manual email records can use a form procedure for tracking. Never grant a probe from that association.
        kind,pid=PLANNING_ROUTES.get(broker.domain,(None,None))
        manual=kind=='form' and pid in forms and pid in manual_email
        if manual:req=('form',pid,None,forms[pid]['state'],forms[pid]['updated'])
        if not req:continue
        # An unlinked bulk request can cover multiple pages. Only corroborated pages qualify for new probes.
        if req[0]=='email' and (i,data['profile_id'],req[1]) not in emails and data['confidence']!='high_confidence':
            manual=True
        prior=last.get(row['id'])
        base=prior['checked'] if prior else req[4]
        hint=prior['result'] if prior else None
        evidence=url_evidence(data,prior)
        if not evidence and hint in ('url_missing','url_confirmed'):hint='reviewed'
        # A new completion claim should bring forward the next consented URL
        # check. The first check after that claim resets the ordinary cadence.
        if verify and evidence!='url_missing' and (not prior or req[3]=='completion_claimed' and req[4]>prior['checked']):
            base=None
        interval=timedelta(days=1) if evidence=='url_missing' else RETRY if prior and 0<prior['down']<=MAX_RETRIES else usual
        if hint=='may_be_back' and row['state'] in ('observed_present','observed_recurrence','operator_observed_absent'):
            # A later conclusive observation supersedes this hint without changing its audit trail or due date.
            if data['updated']>prior['checked']:hint='reviewed'
        out.append({'exposure_id':row['id'],'broker':broker.name,'kind':req[0],'procedure_id':req[1],'request_id':req[2],'request_state':req[3],
                    'verify_url':verify,'url_evidence':evidence,
                    'previously_missing':bool(prior and prior.get('signal') in ('still_gone','url_missing','url_confirmed')
                                              and data['updated']<=prior['signal_at']),
                    'was_absent':row['state']=='operator_observed_absent',
                    'last_checked':prior['checked'] if prior else None,'last_result':hint,
                    'broker_id':broker.id,'blocked':broker.id in closed,
                    'manual_only':manual,'due':not manual and not options.skips_site(chosen,broker.domain) and broker.id not in closed and (not base or base<=stamp(now-interval))})
        if manual and hint is None:out[-1]['last_result']='manual'
        if broker.id in closed and hint in (None,'unknown'):out[-1]['last_result']='blocked'
    from .listing_verification import all_followup_rows
    reviews={r['id']:r for r in all_followup_rows(root,vault,registry,delivery,now=now)}
    for item in out:
        review=reviews.get(item['exposure_id'])
        item['verification']=review['status'].replace('_',' ') if review else 'No linked claim'
        if item['url_evidence']:item['verification']=LABELS[item['url_evidence']]
        if item['manual_only']:item['verification']='Manual only. Use Check back.'
        item['verify_due']=bool(review and review['is_due'])
    return sorted(out,key=lambda r:(not r['verify_due'],r['last_result']!='may_be_back',r['broker']))

def run_with_vault(root,vault,*,transport=None,now=None,sleep=time.sleep,today=None,scheduled=False):
    from .controls import require_running
    from .desktop_core import DesktopCore
    from .listing_probe import probe,verify_status
    from .removal import stamp
    root=Path(root);now=(now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    require_running(root)
    core=DesktopCore(root);_table(core.delivery)
    due=[x for x in listings(root,vault,core.registry,core.delivery,core.operations,now=now) if x['due']]
    result={'possible_returns':0,'checked':0,'still_gone':0,'may_be_back':0,'unknown':0,'waiting':max(0,len(due)-MAX_PER_RUN)}
    closed=set()
    for n,item in enumerate(due[:MAX_PER_RUN]):
        if item['broker_id'] in closed:continue
        if n:sleep(GAP_SECONDS)
        require_running(root)
        if scheduled:pilot_guard(vault,"Recheck")
        if scheduled and not enabled(root,vault):
            raise ValueError('Recheck consent changed')
        if item['kind']=='form' and len(vault.list_profiles())!=1:continue
        try:
            args=(root,vault,core.registry,core.delivery,item['exposure_id'])
            if item['verify_url']:r=verify_status(*args,transport=transport,today=today)
            else:r=probe(*args,confirmed=True,transport=transport,today=today)
        except ValueError:r={'classification':'error','http_status':None}
        hint=HINTS.get(r['classification'],'unknown')
        result[hint]+=1
        if item['verify_url'] and hint=='still_gone':
            hint='url_confirmed' if item['url_evidence'] else 'url_missing'
            result[hint]=result.get(hint,0)+1
        with core.delivery.connect() as db:
            db.execute('INSERT INTO listing_rechecks(exposure_id,checked,result,http_status) VALUES (?,?,?,?)',(item['exposure_id'],stamp(now),hint,r.get('http_status')))
        if r.get('http_status') in BLOCKED:closed.add(item['broker_id'])
        if hint=='may_be_back' and (item['previously_missing'] or (item['was_absent'] and item['last_result']!='may_be_back')):
            result['possible_returns']+=1
        result['checked']+=1
    return result

def confirm_back(root,vault,core,exposure_id,*,confirmed=False,now=None):
    """The owner saw the listing again: record that observation and reopen the request in the tracker."""
    from .exposure import ExposureLedger
    if confirmed is not True:raise ValueError('Owner observation required')
    item=next((x for x in listings(root,vault,core.registry,core.delivery,core.operations,now=now) if x['exposure_id']==exposure_id),None)
    if item is None:raise ValueError('Listing is not tracked for re-checks')
    state=ExposureLedger(Path(root)/'exposures.vault',vault.key).record(vault,exposure_id,'present',attested=True,now=now)
    reopened=False
    if item['request_state']=='completion_claimed':
        if item['kind']=='form':core.operations.record(item['procedure_id'],'record_recurrence',attested=True,now=now)
        else:core.delivery.review(item['request_id'],'recurrence',attested=True,now=now,vault=vault)
        reopened=True
    return {'exposure_state':state,'request_reopened':reopened}

from .autopilot import guard as pilot_guard,Held

def run_once(root,*,backend=None,transport=None,clock=lambda:datetime.now(timezone.utc),sleep=time.sleep,show=None):
    root=Path(root).resolve();now=clock()
    status={'format':'PG-RECHECK-STATUS-1','checked_at':now.isoformat(),'status':'unavailable'}
    try:
        if not (root/SETTINGS).is_file():status['status']='not_enabled'
        else:
            from .service_credentials import load
            from .vault import Vault
            vault=Vault(root/'identity.vault',load(root,now=now,backend=backend))
            pilot_guard(vault,"Recheck")
            if not enabled(root,vault):status['status']='not_enabled'
            else:
                status.update(run_with_vault(root,vault,transport=transport,now=now,sleep=sleep,scheduled=True),status='ok')
                from .monitoring import settings
                if (status['may_be_back'] or status.get('url_confirmed')) and settings(root)['recheck']:
                    if show is None:
                        from functools import partial;from .popups import show as popup;show=partial(popup,root)
                    verified=status.get('url_confirmed',0)
                    prefix=(str(verified)+' URL(s) missing on repeated checks. ' if verified else '')
                    try:show(prefix+'Monthly re-check: '+str(status['may_be_back'])+' listing(s) may be back. '+str(status['possible_returns'])+' followed a missing page or observed absence. Open Removal plan > Monthly re-checks, '
                             'look at each one and click "It\'s back" only if you really see yourself there.')
                    except Exception:pass
    except Held:
        status['status']='held'
    except Exception:
        status['status']='unavailable'
    from .popups import trouble
    trouble(root,STATUS,status,now,show)
    try:_atomic(root,STATUS,status)
    except OSError:pass
    return status
