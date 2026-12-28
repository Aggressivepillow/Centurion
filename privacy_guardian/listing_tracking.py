"""Save a specific original page for follow-up without inventing an observation."""
import hashlib
import hmac
import json
import uuid
from datetime import datetime,timezone
from urllib.parse import urlsplit
from .exposure import active_self,listing_url
from .planning import PLANNING_ROUTES
from .removal import stamp

def allow_checks(core,vault,i,expected,*,allow,confirmed=False,now=None):
    """Store per-page consent alongside the encrypted URL. No network access."""
    from .listing_verification import context
    from .recheck import refusing,enabled,EMAIL_STATES,FORM_STATES
    if confirmed is not True or type(allow) is not bool:raise ValueError('Confirm the page choice first')
    ledger,data,broker=context(core.root,vault,core.registry,core.delivery,i)
    if data!=expected:raise ValueError('Listing changed. Refresh first.')
    if allow:
        vault.require_external_actions()
        if not enabled(core.root,vault):raise ValueError('Turn on Monthly re-checks first.')
        if broker.id in refusing(vault,ledger,core.delivery):raise ValueError('This site blocked checks.')
        if data['confidence']!='high_confidence':raise ValueError('Match the original listing first.')
        if broker.domain not in PLANNING_ROUTES:raise ValueError('No reviewed route for this site.')
        kind,pid=PLANNING_ROUTES[broker.domain]
        if kind=='email':
            eligible=any(r['profile_id']==data['profile_id'] and r['procedure_id']==pid and
                         r['exposure_id'] in (None,i) and r['state'] in EMAIL_STATES for r in core.delivery.list())
        else:
            eligible=(len(vault.list_profiles())==1 and
                      any(r['procedure_id']==pid and r['state'] in FORM_STATES for r in core.operations.status()['cases'])
                      and not any(h['procedure_id']==pid and h['action']=='manual_email_sent' for h in core.operations.history()))
        if not eligible:raise ValueError('This request still requires manual review.')
        if urlsplit(data['url']).hostname not in (broker.domain,'www.'+broker.domain):
            raise ValueError('Use the main site or www hostname.')
    with ledger.db() as db:
        db.execute('BEGIN IMMEDIATE')
        active_self(vault,data['profile_id'])
        row=db.execute('SELECT payload FROM exposures WHERE id=?',(i,)).fetchone()
        if not row or ledger.decode(i,row['payload'])!=data:raise ValueError('Listing changed. Refresh first.')
        if allow:data['verify_since']=stamp(now or datetime.now(timezone.utc))
        else:data.pop('verify_since',None)
        db.execute('UPDATE exposures SET payload=? WHERE id=?',(ledger.seal(i,data),i))

def track(core,vault,profile,kind,pid,url,*,confirmed=False,now=None):
    if confirmed is not True:raise ValueError('Confirm the original listing first')
    active_self(vault,profile)
    if kind=='email':
        if not any(r['profile_id']==profile and r['procedure_id']==pid for r in core.delivery.list()):
            raise ValueError('No request for this profile')
    elif kind=='form':
        if len(vault.list_profiles())!=1 or not any(r['procedure_id']==pid and r['state']!='not_started'
                                                     for r in core.operations.status()['cases']):
            raise ValueError('A unique tracked request is required')
    else:raise ValueError('Select an email or tracked manual request')
    host=urlsplit(url).hostname
    broker=next((b for b in core.registry.list() if host in (b.domain,'www.'+b.domain)
                 and PLANNING_ROUTES.get(b.domain)==(kind,pid)),None)
    if broker is None:raise ValueError('Use the original HTTPS page on this request’s mapped site')
    broker.validate()
    url=listing_url(url,broker)
    ledger=core.exposure_ledger(vault)
    ledger.check_vault(vault)
    now=now or datetime.now(timezone.utc)
    t=stamp(now)
    fingerprint=hmac.new(ledger.index,json.dumps([profile,broker.id,url],separators=(',',':')).encode(),hashlib.sha256).hexdigest()
    with ledger.db() as db:
        db.execute('BEGIN IMMEDIATE')
        active_self(vault,profile)
        prior=db.execute('SELECT id FROM exposures WHERE fingerprint=?',(fingerprint,)).fetchone()
        if prior:return prior['id']
        i=str(uuid.uuid4())
        data=dict(profile_id=profile,broker_id=broker.id,url=url,confidence='manual_review',
                  state='identity_review_required',next_review=t,updated=t)
        db.execute('INSERT INTO exposures VALUES (?,?,?)',(i,fingerprint,ledger.seal(i,data)))
        ledger.event(db,i,'identity_review_required',now)
        return i
