"""Opt-in automatic sending of pre-approved removal emails (off by default).

This deliberately relaxes the per-send human approval rule, at the owner's explicit request
(December 16, 2026). Guardrails:
- Only initial emails for the existing reviewed email procedures, and the one status follow-up per request
  that the owner read and approved in Check back. No renewals, forms, verification links or mailbox actions.
- A standing approval is created in the app for ONE exposure after the owner reads the exact
  rendered message. It pins a digest of From/To/Subject/body (Message-ID excluded), expires
  after 30 days and is consumed by the first attempt to hand it to the mail server. Any profile,
  procedure or mailbox change makes the message differ, so it is not sent. If sign-in fails
  before anything is handed over, the run stops and the unused approvals wait for the next run.
- Approvals are authenticated with a key derived from the vault key; edited or copied
  approval files are ignored.
- Every existing control still applies at send time: external-action pause, recovery and
  migration blocks, active-self authorization, 90-day procedure review, duplicate guard,
  saved-mailbox revision checks and delivery-uncertain handling (no retries).
- A cap per run and per day for the scheduled run, 3 unless the owner chose another number in Options (options.py). Send all now (send_next) is started by a person,
  sends one approved message per call and has its own daily cap. Unattended runs need the optional OS-protected local review
  key and an enrolled saved Gmail mailbox. Status files contain counts only.

Phase 1 of the owner's December 19, 2026 automation plan adds proactive initial requests: the
owner reviews every rendered message for the reviewed email procedures not yet used for a self
profile and grants them together. Each one is still a separate single-use, digest-pinned
approval for (profile, procedure) and goes through the same send path and duplicate guard.

A follow-up approval (kind 'followup') pins the exact message and the request as it stood. If anything about the request
changes first, such as a recorded reply, the approval is dropped. Follow-ups share the same daily limits.
With automatic follow-ups (auto_followup) or automatic first emails (standing) on, the scheduled run writes such an approval itself,
marked 'auto'. Only that run may use it, and what it did not use is removed.
"""
import hashlib
import hmac
import json
import os
import tempfile
from datetime import datetime,timezone,timedelta
from pathlib import Path
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

APPROVALS='auto-send-approvals.json'
STATUS='auto-send-status.json'
LIFETIME=timedelta(days=30)
MAX_PER_RUN=3
# Shorter than a day so a daily task that starts a little early is not held back.
CAP_WINDOW=timedelta(hours=20)
# Send all now: one at a time with a pause. Personal Gmail allows 500 emails a day (Google help, read December 22, 2026).
MANUAL_PER_DAY=30
MANUAL_PAUSE=20
# Changing the general contact catalog cannot silently expand scheduled destinations.
# Listed in sending order. The owner approved the people-search sites and marketing companies on December 21, 2026.
# Every company here is on California's 2026 data broker registry, read December 22, 2026 and January 1, 2027. ZoomInfo, Allant,
# SearchQuarry, Traackr and SimioCloud were removed that day, see docs/auto-send.md.
DESTINATIONS={'privacy-beenverified-com':'privacy@beenverified.com',
              'privacy-peoplelooker-com':'privacy@peoplelooker.com',
              'privacy-ownerly-com':'privacy@ownerly.com',
              'privacy-infotracer-com':'privacy@infotracer.com',
              'privacy-recordsfinder-com':'privacy@recordsfinder.com',
              'privacy-staterecords-org':'privacy@staterecords.org',
              'privacy-courtcasefinder-com':'privacy@courtcasefinder.com',
              'privacy-pipl-com':'privacy@pipl.com',
              'privacy-courtrecords-us':'privacy@courtrecords.us',
              'privacy-propertychecker-com':'privacy@propertychecker.com',
              'apollo-privacy':'privacy@apollo.io',
              'privacy-aidentified-com':'privacy@aidentified.com',
              'privacy-aviato-co':'privacy@aviato.co',
              'privacy-circana-com':'privacy@circana.com',
              'privacy-clay-com':'privacy@clay.com',
              'privacy-cognism-com':'privacy@cognism.com',
              'privacy-convergemarketing-com':'privacy@convergemarketing.com',
              'privacy-persistent-id':'privacy@persistent.id',
              'privacy-realsourcedata-com':'privacy@realsourcedata.com',
              'privacy-siteimpact-com':'dataprivacy@siteimpact.com',
              'privacy-snov-io':'help@snov.io',
              'privacy-usmarketinggrp-com':'privacy@usmarketinggrp.com',
              # Added January 1, 2027 at the owner's request, after the same checks.
              'privacy-trestleiq-com':'privacy@trestleiq.com',
              'privacy-affinity-co':'support@affinity.co',
              'privacy-enigma-com':'privacy@enigma.com',
              'privacy-outwardmedia-com':'privacy@outwardmedia.com',
              'privacy-ventiveiq-com':'privacy@ventiveiq.com',
              'privacy-semcasting-com':'privacychoice@semcasting.com',
              'privacy-grayhairsoftware-com':'privacy@grayhairsoftware.com',
              'privacy-anteriad-com':'privacy@anteriad.com',
              'privacy-evorra-com':'privacy@evorra.com',
              'privacy-steppingblocks-com':'privacy@steppingblocks.com'}

def _checked(pid,msg):
    if pid not in DESTINATIONS or msg.get_all('To',[])!=[DESTINATIONS[pid]] or 'Cc' in msg or 'Bcc' in msg:
        raise ValueError('Scheduled destination requires review')
    return msg

def _mac_key(key):
    return HKDF(algorithm=hashes.SHA256(),length=32,salt=None,info=b'PG-AUTO-SEND-1').derive(key)

def message_digest(msg):
    body=msg.get_content().replace('\r\n','\n')
    canonical=json.dumps({h:str(msg[h]) for h in ('From','To','Subject')}|{'body':body},sort_keys=True).encode()
    return hashlib.sha256(canonical).hexdigest()

def _read(root,key):
    p=Path(root)/APPROVALS
    if p.is_symlink() or not p.is_file():return []
    if p.stat().st_size>65536:raise ValueError('Approval file too large')
    data=json.loads(p.read_text(encoding='utf-8'))
    if not isinstance(data,dict) or data.get('format')!='PG-AUTO-SEND-1' or not isinstance(data.get('approvals'),list):raise ValueError('Invalid approvals')
    body=json.dumps(data['approvals'],sort_keys=True).encode()
    if not hmac.compare_digest(str(data.get('mac','')),hmac.new(_mac_key(key),body,hashlib.sha256).hexdigest()):raise ValueError('Approval authentication failed')
    return data['approvals']

def waiting(root,now=None):
    """Unexpired approvals recorded for display, or None if unreadable. Not authenticated and never permission to send."""
    p=Path(root)/APPROVALS
    if not p.exists() and not p.is_symlink():return 0
    try:
        if p.is_symlink() or p.stat().st_size>65536:return None
        now=now or datetime.now(timezone.utc)
        return sum(datetime.fromisoformat(a['expires'])>now and a.get('procedure_id') in DESTINATIONS for a in json.loads(p.read_text(encoding='utf-8'))['approvals'])
    except (OSError,ValueError,KeyError,TypeError):return None

def summary(root,is_paused,now=None):
    """One plain line for the main window about what sends by itself."""
    n=waiting(root,now)
    if n is None:text='Automatic emails: status unreadable. Check Automatic email requests on Removal plan.'
    elif not n:text='Automatic emails: off. You approve every email yourself.'
    elif is_paused:text=f'Automatic emails: paused, {n} approved.'
    else:text=f'Automatic emails: {n} approved. The daily scheduled run sends them if you turned it on.'
    return text+' You submit web forms yourself.'

def _write(root,key,approvals):
    root=Path(root);body=json.dumps(approvals,sort_keys=True).encode()
    data={'format':'PG-AUTO-SEND-1','approvals':approvals,'mac':hmac.new(_mac_key(key),body,hashlib.sha256).hexdigest()}
    fd,name=tempfile.mkstemp(prefix='as-',suffix='.tmp',dir=root)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(data,f,indent=2)
        os.replace(name,root/APPROVALS)
    finally:Path(name).unlink(missing_ok=True)

def _context(root,vault,registry,delivery,operations,store,exposure_id,today):
    from .planning import plan
    from .exposure import ExposureLedger
    from .outbound import build_request
    row=next((r for r in plan(root,vault,registry,delivery,operations,today=today) if r['exposure_id']==exposure_id),None)
    if row is None or row['recommended_action']!='review_email_request':raise ValueError('Exposure is not ready for an initial email request')
    saved=store.read('gmail')
    if saved is None:raise ValueError('Enroll a saved Gmail mailbox first')
    data=ExposureLedger(Path(root)/'exposures.vault',vault.key).get(exposure_id)
    msg=build_request(vault,data['profile_id'],row['procedure_id'],saved[1]['mailbox'],today=today)
    return row,data,_checked(row['procedure_id'],msg)

def _initial_message(vault,store,profile_id,procedure_id,today):
    from .outbound import build_request
    if procedure_id not in DESTINATIONS:raise ValueError('Supervised request only')
    saved=store.read('gmail')
    if saved is None:raise ValueError('Enroll a saved Gmail mailbox first')
    return _checked(procedure_id,build_request(vault,profile_id,procedure_id,saved[1]['mailbox'],today=today))

def initial_candidates(root,vault,delivery,store,profile_id,*,today=None):
    """Reviewed email procedures with no request yet for this self profile, with exact messages."""
    from .outbound import procedure
    from . import options
    used={r['procedure_id'] for r in delivery.list() if r['profile_id']==profile_id};chosen=options.load(vault)
    rows=[]
    for pid in DESTINATIONS:
        if pid in used or options.skips(chosen,'email',pid):continue
        try:procedure(pid,today)
        except ValueError:continue  # needs revalidation: never pre-approve a stale route
        msg=_initial_message(vault,store,profile_id,pid,today)
        rows.append({'procedure_id':pid,'message':msg,'digest':message_digest(msg)})
    return rows

def request_status(root,vault,delivery,profile_id,candidates):
    """For the review list: {procedure: approval time} still valid for the exact message shown, and
    {procedure: (recipient, status)} for requests already recorded. Display only."""
    try:approvals=pending(root,vault)
    except (ValueError,TypeError,KeyError,OSError):approvals=[]
    digests={r['procedure_id']:r['digest'] for r in candidates}
    approved={a['procedure_id']:a['granted'] for a in approvals if a['profile_id']==profile_id and a.get('kind')!='followup'
              and digests.get(a['procedure_id'])==a['digest']}
    recorded={}
    for r in delivery.list():
        pid=r['procedure_id']
        if r['profile_id']!=profile_id or pid not in DESTINATIONS:continue
        sent=[e['occurred'] for e in delivery.history(r['id']) if e['state']=='smtp_accepted']
        recorded[pid]=(DESTINATIONS[pid],'Sent '+min(sent)[:10] if sent else 'Recorded, check Email requests')
    return approved,recorded

def grant_initial(root,vault,delivery,store,profile_id,digests,*,confirmed=False,today=None,now=None,auto=False):
    """Grant single-use approvals for previewed initial requests; digests maps procedure id to digest."""
    if confirmed is not True:raise ValueError('Explicit standing approval required')
    if not isinstance(digests,dict) or not digests:raise ValueError('Select at least one previewed request')
    current={r['procedure_id']:r for r in initial_candidates(root,vault,delivery,store,profile_id,today=today)}
    for pid,d in digests.items():
        if pid not in current or not hmac.compare_digest(current[pid]['digest'],str(d)):raise ValueError('Message changed since preview; review again')
    now=(now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    approvals=[a for a in _read(root,vault.key) if not (a['profile_id']==profile_id and a['procedure_id'] in digests)]
    for pid,d in sorted(digests.items(),key=lambda x:list(DESTINATIONS).index(x[0])):
        approvals.append({'kind':'initial','exposure_id':None,'profile_id':profile_id,'procedure_id':pid,'digest':str(d),
                          'granted':now.isoformat(),'expires':(now+LIFETIME).isoformat(),**({'auto':True} if auto else {})})
    _write(root,vault.key,approvals)
    return {'approved':len(digests),'expires':(now+LIFETIME).isoformat()}

def _reply_waiting(delivery,vault,row):
    from .inbox_auto import pending_reviews
    return any((r['profile_id'],r['procedure_id'])==(row['profile_id'],row['procedure_id']) for r in pending_reviews(delivery,vault))

def _followup_message(root,vault,registry,delivery,operations,store,request_id,today):
    from .followup import build,eligible
    vault.require_external_actions()
    saved=store.read('gmail')
    if saved is None:raise ValueError('Enroll a saved Gmail mailbox first')
    try:
        row,_=eligible(root,vault,registry,delivery,operations,request_id,today=today)
        if row['procedure_id'] not in DESTINATIONS or _reply_waiting(delivery,vault,row):raise ValueError('Follow-up not available')
    except (KeyError,ValueError):raise LookupError('Follow-up not available') from None
    return row,_checked(row['procedure_id'],build(vault,row,saved[1]['mailbox'],today=today))

def preview_followup(root,vault,registry,delivery,operations,store,request_id,*,today=None):
    """The exact status follow-up for one unanswered request, for display before approving. Sends nothing."""
    _,msg=_followup_message(root,vault,registry,delivery,operations,store,request_id,today)
    return msg,message_digest(msg)

def grant_followup(root,vault,registry,delivery,operations,store,request_id,expected_digest,*,confirmed=False,mailbox_reviewed=False,today=None,now=None,auto=False):
    if confirmed is not True or mailbox_reviewed is not True:raise ValueError('Check the mailbox and approve the exact message first')
    row,msg=_followup_message(root,vault,registry,delivery,operations,store,request_id,today)
    digest=message_digest(msg)
    if not hmac.compare_digest(digest,str(expected_digest)):raise ValueError('Message changed since preview; review again')
    now=(now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    approvals=[a for a in _read(root,vault.key) if a.get('request_id')!=request_id]
    approvals.append({'kind':'followup','exposure_id':None,'request_id':request_id,'request_updated':row['updated'],'profile_id':row['profile_id'],
                      'procedure_id':row['procedure_id'],'digest':digest,'granted':now.isoformat(),'expires':(now+LIFETIME).isoformat(),**({'auto':True} if auto else {})})
    _write(root,vault.key,approvals)
    return {'approved':True,'expires':(now+LIFETIME).isoformat()}

def revoke_followup(root,vault,request_id):
    approvals=_read(root,vault.key)
    keep=[a for a in approvals if a.get('request_id')!=request_id]
    if keep!=approvals:_write(root,vault.key,keep)
    return {'removed':len(approvals)-len(keep)}

def preview(root,vault,registry,delivery,operations,store,exposure_id,*,today=None):
    """Exact message that a standing approval would pin, for display before granting."""
    _,_,msg=_context(root,vault,registry,delivery,operations,store,exposure_id,today)
    return msg,message_digest(msg)

def grant(root,vault,registry,delivery,operations,store,exposure_id,expected_digest,*,confirmed=False,today=None,now=None):
    if confirmed is not True:raise ValueError('Explicit standing approval required')
    row,data,msg=_context(root,vault,registry,delivery,operations,store,exposure_id,today)
    digest=message_digest(msg)
    if not hmac.compare_digest(digest,str(expected_digest)):raise ValueError('Message changed since preview; review again')
    now=(now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    approvals=[a for a in _read(root,vault.key) if a['exposure_id']!=exposure_id and
               (a['profile_id'],a['procedure_id'])!=(data['profile_id'],row['procedure_id'])]
    approvals.append({'exposure_id':exposure_id,'profile_id':data['profile_id'],'procedure_id':row['procedure_id'],
                      'digest':digest,'granted':now.isoformat(),'expires':(now+LIFETIME).isoformat()})
    _write(root,vault.key,approvals)
    return {'approved':True,'expires':(now+LIFETIME).isoformat()}

def revoke(root,vault,exposure_id=None,*,confirmed=False):
    if confirmed is not True:raise ValueError('Explicit revocation required')
    try:approvals=_read(root,vault.key)
    except ValueError:approvals=[]
    keep=[] if exposure_id is None else [a for a in approvals if a.get('exposure_id')!=exposure_id]
    _write(root,vault.key,keep)
    return {'remaining':len(keep)}

def pending(root,vault,*,now=None):
    now=now or datetime.now(timezone.utc)
    return [a for a in _read(root,vault.key) if datetime.fromisoformat(a['expires'])>now and a['procedure_id'] in DESTINATIONS and not a.get('auto')]

def proven(delivery):
    """True once the mail server has accepted one real request to a company on this list."""
    # The history counts too: sorting a reply moves a request on, but the email was still accepted.
    accepted={'smtp_accepted','acknowledged','completion_claimed'}
    return any(r['procedure_id'] in DESTINATIONS and accepted&{r['state'],*(e['state'] for e in delivery.history(r['id']))} for r in delivery.list())

def send_next(root,vault,*,confirmed=False,**kwargs):
    """Send the next approved message for Send all now; same checks as a scheduled run. The caller pauses between calls."""
    from .desktop_core import DesktopCore
    if confirmed is not True:raise ValueError('Explicit send approval required')
    if not proven(DesktopCore(root).delivery):raise ValueError('Send one email with the daily run first')
    return run_with_vault(root,vault,limit=1,per_day=MANUAL_PER_DAY,window=timedelta(hours=24),**kwargs)

def run_with_vault(root,vault,*,refresh_google=None,transport=None,today=None,now=None,limit=None,per_day=None,window=CAP_WINDOW,scheduled=False):
    from . import options
    from .desktop_core import DesktopCore
    from .oauth_store import OAuthStore
    from .removal import stamp
    from .saved_send import send,SignInFailed
    now=(now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    core=DesktopCore(root);store=OAuthStore(root,vault)
    approvals=[a for a in _read(root,vault.key) if scheduled or not a.get('auto')]
    remaining=[];result={'sent':0,'uncertain':0,'skipped':0,'expired':0,'failed':0}
    chosen=options.load(vault);cap=chosen['emails'];limit=cap if limit is None else limit;per_day=cap if per_day is None else per_day
    if type(limit) is not int or not 0<=limit<=cap:raise ValueError('Invalid send limit')
    rows=core.delivery.list();used={(r['profile_id'],r['procedure_id']) for r in rows}
    # A second run on the same day shares the first run's allowance. Requests and follow-ups sent by hand count too.
    since=stamp(now-window)
    recent=[r['procedure_id'] for r in rows if r['created']>since]+core.delivery.followups_since(since)
    limit=max(0,min(limit,per_day-sum(pid in DESTINATIONS for pid in recent)))
    attempts=0;stop=False
    seen=set()
    for a in approvals:
        if datetime.fromisoformat(a['expires'])<=now:result['expired']+=1;continue
        pair=(a['profile_id'],a['procedure_id'])
        follow=a.get('kind')=='followup';key=('followup',a.get('request_id')) if follow else pair
        if key in seen or pair[1] not in DESTINATIONS or datetime.fromisoformat(a['granted'])>now:
            result['skipped']+=1;continue
        seen.add(key)
        if options.skips(chosen,'email',pair[1]):continue  # the owner leaves this company alone: the approval is dropped
        if not follow and pair in used:result['skipped']+=1;continue  # already requested another way: never a second email
        if stop or attempts>=limit:remaining.append(a);continue
        initial=a.get('kind')=='initial'
        try:
            if initial:msg=_initial_message(vault,store,a['profile_id'],a['procedure_id'],today)
            elif follow:
                row=next((r for r in rows if r['id']==a['request_id']),None)
                if row is None or (row['profile_id'],row['procedure_id'])!=pair or row['updated']!=a['request_updated']:raise LookupError
                _,msg=_followup_message(root,vault,core.registry,core.delivery,core.operations,store,a['request_id'],today)
            else:
                row,data,msg=_context(root,vault,core.registry,core.delivery,core.operations,store,a['exposure_id'],today)
                if data['profile_id']!=a['profile_id'] or row['procedure_id']!=pair[1]:raise LookupError
            if not hmac.compare_digest(message_digest(msg),a['digest']):raise LookupError
        except LookupError:
            result['skipped']+=1;continue  # changed message or answered request: drop the approval, never send a different text
        except Exception:
            result['skipped']+=1;result['failed']+=1;remaining.append(a);continue
        attempts+=1
        try:
            def current_approval(item=a):
                from .controls import require_running
                require_running(root)
                if scheduled:pilot_guard(vault,"AutoSend")
                if item not in _read(root,vault.key):
                    raise ValueError('Approval withdrawn')
            approve=lambda m,d=a['digest']:hmac.compare_digest(message_digest(_checked(pair[1],m)),d)
            if initial:
                r=send(root,vault,core.registry,core.delivery,core.operations,store,'initial',a['profile_id'],procedure_id=a['procedure_id'],
                       approve=approve,confirmed=True,approval_guard=current_approval,refresh_google=refresh_google,transport=transport,today=today)
            elif follow:
                r=send(root,vault,core.registry,core.delivery,core.operations,store,'followup',a['request_id'],mailbox_reviewed=True,
                       approve=approve,confirmed=True,approval_guard=current_approval,refresh_google=refresh_google,transport=transport,today=today)
                r=dict(r,state=r['state'].removeprefix('followup_'))
            else:
                r=send(root,vault,core.registry,core.delivery,core.operations,store,'exposure',a['exposure_id'],
                       approve=approve,confirmed=True,approval_guard=current_approval,refresh_google=refresh_google,transport=transport,today=today)
        except SignInFailed:
            result['problem']='sign_in';stop=True;remaining.append(a);continue
        except Exception:
            result['skipped']+=1;result['failed']+=1;continue  # consumed: a refused attempt is not retried automatically
        if r['state']=='smtp_accepted':result['sent']+=1
        elif r['state']=='not_sent':result['problem']='mail_server';stop=True;remaining.append(a)
        elif r['state']=='delivery_uncertain':result['uncertain']+=1;stop=True  # do not repeat a failing send today
        else:result['skipped']+=1
    # Reconcile only consumed approvals. Do not restore revoked entries or lose new grants.
    latest=_read(root,vault.key)
    kept=[item for item in latest if item not in approvals or item in remaining]
    if kept!=latest:_write(root,vault.key,kept)
    return result

from .autopilot import guard as pilot_guard,Held

def run_once(root,*,backend=None,refresh_google=None,transport=None,clock=lambda:datetime.now(timezone.utc),show=None):
    root=Path(root).resolve();now=clock()
    status={'format':'PG-AUTO-SEND-STATUS-1','checked_at':now.isoformat(),'status':'unavailable'};text='';short='';more=''
    try:
        from . import auto_followup,options,standing
        if not any((root/f).is_file() for f in (APPROVALS,auto_followup.SETTINGS,standing.name('emails'),standing.name('key'))):
            status['status']='not_enabled'
        else:
            from .service_credentials import load
            from .vault import Vault
            vault=Vault(root/'identity.vault',load(root,now=now,backend=backend))
            pilot_guard(vault,"AutoSend")
            try:status['key_renewed']=standing.renew_key(root,vault,now=now,backend=backend)
            except Exception:status['key_renewed']=False  # Home warns in the last 7 days
            auto_followup.clear(root,vault)
            try:
                # On a day the owner did not choose, the run only keeps the key and reminders going.
                if not options.sends_today(options.load(vault),now):status.update(sent=0,uncertain=0,skipped=0,expired=0,failed=0,status='ok',resting=True)
                else:
                    issues=[];standing.prepare_emails(root,vault,now=now,issues=issues);auto_followup.prepare(root,vault,now=now)
                    status.update(run_with_vault(root,vault,refresh_google=refresh_google,transport=transport,now=now,scheduled=True),status='ok')
                    if issues:status.setdefault('problem','prepare')
            finally:auto_followup.clear(root,vault)
            if status['sent'] or status['uncertain']:
                text=('Automatic sending: '+str(status['sent'])+' removal email(s) accepted by the mail server'+
                      (', '+str(status['uncertain'])+' uncertain (do not resend; check the tracker)' if status['uncertain'] else '')+
                      '. Acceptance is not removal. Review Email requests.')
                short=(str(status['sent'])+' removal email'+('' if status['sent']==1 else 's')+' sent today.'+
                       (' '+str(status['uncertain'])+' uncertain: do not resend, check Centurion.' if status['uncertain'] else ''))
            if status.get('problem')=='prepare' or status['failed']:
                text+=(' ' if text else '')+'Some emails could not be prepared, so they were not sent. Open Setup checklist in Centurion.'
                short+=(' ' if short else '')+'Some emails could not be prepared. Open Centurion.'
            if status.get('problem') in ('sign_in','mail_server'):
                text+=(' ' if text else '')+('Gmail sign-in' if status['problem']=='sign_in' else 'The mail server connection or sign-in')+' failed, so the remaining approved emails were not sent. They stay approved. Open Setup checklist in Centurion.'
                short+=(' ' if short else '')+'Some emails could not be sent. Open Centurion.'
            from . import popups
            more=popups.extras(root,vault)
    except Held:
        status['status']='held'
    except Exception:
        status['status']='unavailable'
    from .popups import trouble
    trouble(root,STATUS,status,now,show)
    try:
        p=root/STATUS;fd,name=tempfile.mkstemp(prefix='as-',suffix='.tmp',dir=root)
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(status,f)
        os.replace(name,p)
    except OSError:pass
    if more:text=(text+' '+more).strip();short=(short+' '+more).strip()
    if text:
        # Shown after the status is saved, so closing or losing this window never hides the result.
        if show is None:
            from .popups import show as popup
            show=lambda message:popup(root,message,short)
        try:show(text)
        except Exception:pass
    return status
