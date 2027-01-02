"""Standing permissions the owner gives once in Automate everything (owner-approved January 1, 2027, docs/hands-off.md).

Each kind has its own small file, authenticated with a key derived from the vault key. An edited or copied file counts as off.
"""
import hashlib
import hmac
import json
from datetime import datetime,timezone
from pathlib import Path

KINDS=('emails','forms','key')  # first emails, sending filled-in forms, renewing the daily access key
FORMAT='PG-STANDING-1'

def name(kind):
    if kind not in KINDS:raise ValueError('Unknown permission')
    return f'standing-{kind}.json'

def _mac(key,data):
    from .inbox_auto import _key
    return hmac.new(_key(key,FORMAT.encode()),json.dumps(data,sort_keys=True).encode(),hashlib.sha256).hexdigest()

def allow(root,vault,kind,*,confirmed=False,now=None):
    from .inbox_auto import _atomic
    if confirmed is not True:raise ValueError('Explicit owner consent required')
    data={'kind':kind,'granted':(now or datetime.now(timezone.utc)).isoformat()}
    _atomic(root,name(kind),{'format':FORMAT,'settings':data,'mac':_mac(vault.key,data)})

def withdraw(root,*kinds):
    for kind in kinds or KINDS:(Path(root)/name(kind)).unlink(missing_ok=True)

def allowed(root,vault,kind):
    from .automation_dashboard import _status
    data=_status(root,name(kind)) or {};s=data.get('settings')
    return (isinstance(s,dict) and data.get('format')==FORMAT and s.get('kind')==kind
            and hmac.compare_digest(str(data.get('mac','')),_mac(vault.key,s)))

def sends_first_emails(root,vault):
    """True when the daily run may send first emails without showing them, in the current mode."""
    from .autopilot import permitted
    return allowed(root,vault,'emails') and permitted(vault.pilot(),'AutoSend')

def prepare_emails(root,vault,*,now=None,today=None,issues=None):
    """Write single-use approvals for first emails to companies where the owner saved a page as theirs. Returns how many.

    Companies without a saved page are never included: they might hold nothing, and an email tells them a name and address."""
    from types import SimpleNamespace
    from . import auto_send,options,search_flow
    from .desktop_core import DesktopCore
    from .oauth_store import OAuthStore
    if not sends_first_emails(root,vault):return 0
    vault.require_external_actions()
    core=DesktopCore(root);store=OAuthStore(root,vault);done=0;cap=options.load(vault)['emails']
    for profile in sorted(vault.active_self_ids()):
        emails,_=search_flow.steps(SimpleNamespace(core=core),vault,profile,today=today)
        todo=[pid for pid,r in emails.items() if r['status']==search_flow.TODO and r['pages']][:cap-done]
        if not todo:continue
        try:
            ready={r['procedure_id']:r['digest'] for r in auto_send.initial_candidates(root,vault,core.delivery,store,profile,today=today)}
            digests={pid:ready[pid] for pid in todo if pid in ready}
            if digests:auto_send.grant_initial(root,vault,core.delivery,store,profile,digests,confirmed=True,today=today,now=now,auto=True);done+=len(digests)
        except ValueError:
            if issues is not None:issues.append(profile)  # a profile or mailbox that needs fixing: Setup checklist says what to change
    return done

def renew_key(root,vault,*,now=None,backend=None):
    """Extend the daily access key when it is near its end. Never creates one that was revoked. Returns True when renewed."""
    from . import service_credentials as keys
    if not allowed(root,vault,'key') or not keys.available(root):return False
    return keys.renew(root,vault.key,confirmed=True,now=now,backend=backend)
