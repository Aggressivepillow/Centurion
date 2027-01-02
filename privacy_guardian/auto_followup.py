"""Opt-in automatic status follow-ups (January 1, 2027, docs/hands-off.md). Off by default.

The owner approves the fixed wording once for the companies in auto_send.DESTINATIONS. The daily email run then writes the
approval it would otherwise wait for, sends within the usual daily cap, and clears what it did not use. Everything in
auto_send and followup still applies: one follow-up per request, pause, mode, duplicate guard and exact-message checks.
Instead of the owner checking the mailbox first, inbox handling must be on and must have read all new mail recently.
"""
import hmac
import hashlib
import json
from datetime import datetime,timedelta,timezone
from pathlib import Path

SETTINGS='auto-followup.json'
FORMAT='PG-AUTO-FOLLOWUP-1'
FRESH=timedelta(hours=48)
GRACE=timedelta(days=7)  # after this Check back hands a late request to the owner again
WORDING=('I am following up on my personal information privacy request dated (the day you asked). Please confirm its current '
         'status and let me know if any further steps are needed.')

def _mac(key,data):
    from .inbox_auto import _key
    return hmac.new(_key(key,FORMAT.encode()),json.dumps(data,sort_keys=True).encode(),hashlib.sha256).hexdigest()

def enable(root,vault,*,confirmed=False,now=None):
    from .inbox_auto import _atomic
    if confirmed is not True:raise ValueError('Explicit owner consent required')
    data={'enabled':True,'granted':(now or datetime.now(timezone.utc)).isoformat()}
    _atomic(root,SETTINGS,{'format':FORMAT,'settings':data,'mac':_mac(vault.key,data)})

def disable(root):(Path(root)/SETTINGS).unlink(missing_ok=True)

def enabled(root,vault):
    from .automation_dashboard import _status
    data=_status(root,SETTINGS) or {};s=data.get('settings')
    return (isinstance(s,dict) and data.get('format')==FORMAT and s.get('enabled') is True
            and hmac.compare_digest(str(data.get('mac','')),_mac(vault.key,s)))

def mailbox_read(root,vault,now):
    """True when the daily inbox run recently read everything new, so a missing answer really is missing."""
    from . import inbox_auto
    from .automation_dashboard import _status,_when
    if not inbox_auto.enabled(root,vault):return False
    last=_status(root,inbox_auto.STATUS) or {};at=_when(last.get('checked_at'))
    return bool(at and timedelta(0)<=now-at<=FRESH and last.get('status')=='ok' and last.get('more') is False
                and not last.get('unreadable') and not last.get('skipped_headers'))

def active(root,vault,now):
    from .autopilot import permitted
    return enabled(root,vault) and permitted(vault.pilot(),'AutoSend') and mailbox_read(root,vault,now)

def due(core,vault,profile,now):
    """Late email requests nobody has answered. One the owner saw gone, or whose page is missing, is left alone."""
    from .auto_send import DESTINATIONS
    from .check_back import rows,LATE,GONE,BACK
    from . import options
    from .removal import stamp
    chosen=options.load(vault);waited=stamp(now-options.wait(chosen));groups={}
    for r in rows(core,vault,profile,now=now).values():
        if r['request']['kind']=='email':groups.setdefault(r['request']['key'],[]).append(r)
    found=[]
    for key,pages in groups.items():
        r=pages[0];q=r['request']
        if q['status']!=LATE or q['pid'] not in DESTINATIONS or r['followed_up'] or r['approved'] or q.get('unreviewed_reply') or q.get('failure'):continue
        if q['due']>waited or options.skips(chosen,'email',q['pid']):continue
        if any(p['listing'] in (GONE,BACK) or p.get('url_evidence') for p in pages):continue
        found.append((q['due'],key))
    return [key for _,key in sorted(found)]

def clear(root,vault):
    """Remove approvals this module wrote and did not use. The owner's own approvals stay."""
    from . import auto_send
    rows=auto_send._read(root,vault.key);keep=[a for a in rows if not a.get('auto')]
    if keep!=rows:auto_send._write(root,vault.key,keep)

def prepare(root,vault,*,now=None,today=None):
    """Write today's follow-up approvals just before the daily run. Returns how many."""
    from . import auto_send,options
    from .desktop_core import DesktopCore
    from .oauth_store import OAuthStore
    now=(now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if not active(root,vault,now):return 0
    vault.require_external_actions()
    core=DesktopCore(root);args=(root,vault,core.registry,core.delivery,core.operations,OAuthStore(root,vault));done=0;cap=options.load(vault)['emails']
    for profile in sorted(vault.active_self_ids()):
        for request in due(core,vault,profile,now):
            if done>=cap:return done
            try:
                _,digest=auto_send.preview_followup(*args,request,today=today)
                auto_send.grant_followup(*args,request,digest,confirmed=True,mailbox_reviewed=True,today=today,now=now,auto=True)
            except (LookupError,ValueError):continue  # answered, gone or overdue for review: the owner sees it in Check back
            done+=1
    return done
