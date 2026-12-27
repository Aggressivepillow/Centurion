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
