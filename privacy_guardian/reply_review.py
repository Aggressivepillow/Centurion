"""Human-attested reply outcome review, never trust a message heuristic."""
from pathlib import Path
from .exposure import active_self

ACTIONS={'smtp_accepted':('acknowledged','completion_claimed','manual_review'),
         'acknowledged':('completion_claimed','manual_review'),
         'manual_review':('acknowledged','completion_claimed')}

def prepare(vault,ledger,preview):
    if Path(vault.path).parent.resolve()!=ledger.path.parent.resolve():raise ValueError('Data directory mismatch')
    if not isinstance(preview,dict) or preview.get('sender_authenticated') is not False or preview.get('state_changed') is not False or preview.get('review_required') is not True:
        raise ValueError('Untrusted correlated preview required')
    row=next((r for r in ledger.list() if r['id']==preview.get('request_id') and r['procedure_id']==preview.get('procedure_id')),None)
    if not row:raise ValueError('Request unavailable')
    active_self(vault,row['profile_id'])
    # A renewal or followup can correlate older messages to the same request.
    # Keep these and all uncertain/in-flight deliveries in specialized review.
    actions=() if row.get('renewal_digest') or ledger.followup_used(row['id']) else ACTIONS.get(row['state'],())
    return {'request':row,'actions':actions,'removal_verified':False}

def record(vault,ledger,prepared,event,*,attested=False,independently_reviewed=False,now=None):
    if attested is not True or independently_reviewed is not True:raise ValueError('Independent operator review and actual-event attestation required')
    row=prepared['request']
    preview={'request_id':row['id'],'procedure_id':row['procedure_id'],'sender_authenticated':False,'state_changed':False,'review_required':True}
    latest=prepare(vault,ledger,preview)
    if latest!=prepared or event not in latest['actions']:raise ValueError('Request changed or event unavailable')
    ledger.review(row['id'],event,attested=True,now=now,expected=row,vault=vault)
    return {'state':event,'removal_verified':False,'sender_authenticated':False}
