"""Batch approval queue: prepare every ready removal item for one review sitting.

Read-only. It lists plan rows whose recommended action is an approvable email request or
official form, with a non-sensitive preview of the exact route and which profile fields
each would disclose. It never sends, opens a browser or records anything. Each approval
still goes through the existing per-item review (execution.send_exposure /
execution.open_exposure_form) with its own consent, pause and duplicate checks; the
fingerprint lets the interface refuse an item whose plan or evidence changed since it was
prepared.
"""
import hashlib
import json
from datetime import date
from pathlib import Path
from .controls import paused
from .planning import plan
from .operations import PROCEDURES as FORMS
from .outbound import PROCEDURES as EMAILS,BY_EMAIL
from .expanded_routes import check_note

READY=('review_email_request','review_official_form')
EMAIL_FIELDS=('legal_name','one selected profile email')
KNOWN_EMAIL='email companies may know, if saved'

PRIORITIES = ('Returned', 'Sensitive', 'Public listing', 'High priority', 'Standard', 'Verify identity')

def priority(data, broker):
    if data.get('confidence') != 'high_confidence':
        return 'Verify identity'
    if data.get('state') == 'observed_recurrence':
        return 'Returned'
    if broker and broker.category == 'risk_data':
        return 'Sensitive'
    if broker and broker.category == 'people_search':
        return 'Public listing'
    return 'High priority' if broker and broker.priority == 'high' else 'Standard'


def _fingerprint(row,data):
    raw=json.dumps({'row':row,'evidence':data},sort_keys=True,separators=(',',':'),default=str).encode()
    return hashlib.sha256(raw).hexdigest()

def prepare(root,vault,registry,delivery,operations,*,today=None):
    """Return {'status','items','held'} for the current plan; no external effects."""
    root=Path(root);today=today or date.today()
    if paused(root):
        return {'status':'external_actions_paused','items':[],'held':[]}
    if (root/'RECOVERY_REVIEW_REQUIRED').exists():
        return {'status':'inspection_recovery','items':[],'held':[]}
    rows=plan(root,vault,registry,delivery,operations,today=today)
    if not rows:return {'status':'nothing_planned','items':[],'held':[]}
    from .exposure import ExposureLedger
    ledger=ExposureLedger(root/'exposures.vault',vault.key)
    brokers={b.id:b for b in registry.list()}
    items=[];held=[]
    for row in rows:
        if row['recommended_action'] not in READY:
            held.append({'exposure_id':row['exposure_id'],'broker_id':row['broker_id'],'reason':row['recommended_action']})
            continue
        data=ledger.get(row['exposure_id'])
        broker=brokers.get(row['broker_id'])
        if row['method']=='email':
            p=EMAILS[row['procedure_id']]
            preview={'route':'email','recipient':p['recipient'],'source':p['source'],'scope':p['scope'],
                     'discloses':list(EMAIL_FIELDS)+([KNOWN_EMAIL] if row['procedure_id'] in BY_EMAIL else []),'note':check_note(row['procedure_id']),'reviewed':p['reviewed']}
        else:
            p=FORMS[row['procedure_id']]
            preview={'route':'official_form','form':p.get('form'),'guide':p.get('guide'),'scope':p.get('scope'),
                     'discloses':'Enter only the fields the official form requires; see note','note':p.get('note',''),'reviewed':p['reviewed']}
        items.append({'exposure_id':row['exposure_id'],'broker_id':row['broker_id'],
                      'broker':broker.name if broker else row['broker_id'],'procedure_id':row['procedure_id'],
                      'method':row['method'],'action':row['recommended_action'],'preview':preview,
                      'priority':priority(data,broker),'fingerprint':_fingerprint(row,data)})
    items.sort(key=lambda i:(PRIORITIES.index(i['priority']),i['method']!='email',i['broker'].casefold(),i['exposure_id']))
    return {'status':'ready' if items else 'nothing_ready','items':items,'held':held}

def still_current(root,vault,registry,delivery,operations,item,*,today=None):
    """True only if the item is still ready with an identical plan row and evidence."""
    current=prepare(root,vault,registry,delivery,operations,today=today)
    return any(i['exposure_id']==item['exposure_id'] and i['fingerprint']==item['fingerprint'] for i in current['items'])
