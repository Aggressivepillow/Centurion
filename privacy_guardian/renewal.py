"""One supervised repeat request after independently operator-observed recurrence.

No retry after uncertain delivery, no automatic submission, no new subject identifiers.
"""
from datetime import datetime,timezone,timedelta
from pathlib import Path
from email import policy
from email.parser import BytesParser
from .outbound import build_request,HOSTS,smtp_send,address
from .mail_transport import xoauth2
from .execution import selection
from .exposure import ExposureLedger,active_self
from .removal import stamp

def eligible(root,vault,registry,delivery,operations,request_id,*,now=None,today=None):
    root=Path(root).resolve()
    if any(p.resolve()!=root for p in (vault.path.parent,registry.path.parent,delivery.path.parent,operations.path.parent)):
        raise ValueError('Data directory mismatch')
    vault.require_external_actions()
    now=now or datetime.now(timezone.utc);t=stamp(now)
    row=next((r for r in delivery.list() if r['id']==request_id),None)
    if not row or row['state']!='completion_claimed' or row.get('renewal_digest') or not row.get('exposure_id'):
        raise ValueError('Previously completed linked request with unused renewal allowance required')
    with delivery.connect() as db:
        if db.execute("SELECT 1 FROM followup WHERE request_id=? AND state!='smtp_accepted'",(request_id,)).fetchone():
            raise ValueError('Unresolved follow-up delivery')
    route,data=selection(root,vault,registry,delivery,operations,row['exposure_id'],today=today)
    if route['recommended_action']!='review_existing_email' or route['procedure_id']!=row['procedure_id'] or data['profile_id']!=row['profile_id'] or data['state']!='observed_recurrence' or data['confidence']!='high_confidence':
        raise ValueError('Fresh high-confidence recurrence on original listing required')
    active_self(vault,row['profile_id'])
    history=ExposureLedger(root/'exposures.vault',vault.key).history(vault,row['exposure_id'])
    # Require an absence observation AFTER the latest completion claim, followed by
    # a fresh positive observation, not merely a search failure or broker claim.
    absence=None;positive=None
    for event in history:
        when=event['at']
        if not row['updated']<when<=t:continue
        if event.get('exposure_id')!=row['exposure_id']:
            absence=positive=None;continue
        if event['outcome']=='explicit_absence':absence=when;positive=None
        elif absence and when>absence and event['outcome'] in ('present','excerpt_corroborated_presence','identity_corroborated'):
            positive=when
        else:positive=None
    if not positive or positive!=data['updated'] or positive<stamp(now-timedelta(days=7)):
        raise ValueError('Record fresh recurrence within seven days after a post-claim absence')
    if t<stamp(datetime.fromisoformat(row['created'])+timedelta(days=30)):
        raise ValueError('Minimum 30 days since original request')
    return row,data

def readiness(root,vault,registry,delivery,operations,request_id,*,now=None,today=None):
    """Local preflight only. No credentials, message generation or reservation."""
    now=now or datetime.now(timezone.utc)
    try:
        row,data=eligible(root,vault,registry,delivery,operations,request_id,now=now,today=today or now.date())
    except (KeyError,ValueError):
        # Reuse the exact submission gate, but do not expose arbitrary exception
        # messages from underlying data. Ineligible is not a diagnosis.
        return {'status':'not_ready','evidence_expires':None,'send_authorized':False}
    return {'status':'ready_for_review',
            'evidence_expires':stamp(datetime.fromisoformat(data['updated'])+timedelta(days=7)),
            'send_authorized':False}

def build(vault,row,sender,*,email_index=0,today=None):
    msg=build_request(vault,row['profile_id'],row['procedure_id'],sender,email_index=email_index,today=today)
    msg.replace_header('Subject','Renewed personal information privacy request')
    msg.set_content(msg.get_content()+'\nI previously submitted a request on '+row['created'][:10]+'. I have since observed the associated listing again. Please review this renewed request and the scope of the earlier outcome.\n')
    return msg

def send(root,vault,registry,delivery,operations,request_id,provider,sender,token,*,approve,dedicated_confirmed=False,mailbox_reviewed=False,email_index=0,transport=None,now=None,today=None,credential_guard=None):
    if dedicated_confirmed is not True or mailbox_reviewed is not True or provider not in HOSTS:raise ValueError('Dedicated authorized mailbox and prior-request review required')
    xoauth2(address(sender),token)
    args=(root,vault,registry,delivery,operations,request_id)
    row,data=eligible(*args,now=now,today=today)
    msg=build(vault,row,sender,email_index=email_index,today=today)
    frozen=msg.as_bytes(policy=policy.SMTP)
    if approve(msg) is not True:return {'state':'cancelled'}
    if msg.as_bytes(policy=policy.SMTP)!=frozen:raise ValueError('Message changed during approval')
    msg=BytesParser(policy=policy.default).parsebytes(frozen)
    def recheck(at):
        current,exposure=eligible(*args,now=at,today=today)
        if current!=row or exposure!=data:raise ValueError('Request or exposure changed')
        check=build(vault,current,sender,email_index=email_index,today=today)
        if check.get_content().replace('\r\n','\n')!=msg.get_content().replace('\r\n','\n') or any(str(check[h])!=str(msg[h]) for h in ('From','To','Subject')):
            raise ValueError('Profile changed')
    recheck(now)
    if credential_guard is not None:credential_guard()
    # Recheck after the credential callback, which can itself take time or
    # change authorization. Production uses a fresh UTC clock reading.
    reserved_at=now or datetime.now(timezone.utc)
    recheck(reserved_at)
    vault.require_external_actions()
    delivery.reserve_renewal(request_id,row,str(msg['Message-ID']),reserved_at)
    try:(transport or smtp_send)(provider,sender,token,msg)
    except Exception:
        delivery.finish(request_id,'delivery_uncertain',now)
        return {'state':'renewal_delivery_uncertain','id':request_id}
    delivery.finish(request_id,'smtp_accepted',now)
    return {'state':'renewal_smtp_accepted','id':request_id}
