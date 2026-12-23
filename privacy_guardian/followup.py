"""One explicitly approved status follow-up per original linked request."""
from datetime import datetime,timezone
from pathlib import Path
from email import policy
from email.parser import BytesParser
from .outbound import build_request,procedure,HOSTS,NotSent,smtp_send,address
from .mail_transport import xoauth2
from .execution import selection
from .exposure import active_self
from .removal import stamp

def _unlinked(root,vault,registry,row,today):
    """A request sent to the company without choosing one page. Refused once every page saved there was seen gone."""
    from .exposure import ExposureLedger
    from .planning import PLANNING_ROUTES
    procedure(row['procedure_id'],today)
    path=Path(root)/'exposures.vault'
    if not path.is_file():return ()
    here={b.id for b in registry.list() if PLANNING_ROUTES.get(b.domain)==('email',row['procedure_id'])}
    pages=[(i,d['state'],d['updated']) for i,d in ExposureLedger(path,vault.key).active_snapshot(vault) if d['profile_id']==row['profile_id'] and d['broker_id'] in here]
    if pages and all(state=='operator_observed_absent' for _,state,_ in pages):raise ValueError('Every page saved there was gone when last seen')
    return tuple(pages)

def eligible(root,vault,registry,delivery,operations,request_id,*,now=None,today=None):
    root=Path(root)
    if root.resolve()!=vault.path.parent.resolve() or root.resolve()!=delivery.path.parent.resolve():
        raise ValueError('Data directory mismatch')
    vault.require_external_actions()
    now=now or datetime.now(timezone.utc)
    row=next((r for r in delivery.list() if r['id']==request_id),None)
    if not row or row.get('renewal_digest') or row['state'] not in ('smtp_accepted','acknowledged') or not row['next_review'] or row['next_review']>stamp(now) or delivery.followup_used(request_id):
        raise ValueError('Only a due request with unused follow-up allowance is eligible')
    if not row.get('exposure_id'):
        active_self(vault,row['profile_id'])
        return row,_unlinked(root,vault,registry,row,today)
    route,data=selection(root,vault,registry,delivery,operations,row['exposure_id'],today=today)
    if route['recommended_action']!='review_existing_email' or route['procedure_id']!=row['procedure_id'] or data['profile_id']!=row['profile_id'] or data['state'] not in ('observed_present','observed_recurrence'):
        raise ValueError('Current exposure or route not eligible')
    active_self(vault,row['profile_id'])
    return row,data

def build(vault,row,sender,*,email_index=0,today=None):
    msg=build_request(vault,row['profile_id'],row['procedure_id'],sender,email_index=email_index,today=today)
    # Original Message-ID is intentionally stored only as a digest, not a threading header.
    original=msg.get_content()
    identifiers=original.split('Name: ',1)[1].split('\n\nPlease confirm',1)[0]
    msg.replace_header('Subject','Follow-up on personal information privacy request')
    msg.set_content('Hello,\n\nI am following up on my personal information privacy request dated '+row['created'][:10]+'. Please confirm its current status and let me know if any further steps are needed.\n\nName: '+identifiers+'\n\nThank you.\n')
    return msg

def send(root,vault,registry,delivery,operations,request_id,provider,sender,token,*,approve,dedicated_confirmed=False,email_index=0,transport=None,now=None,today=None,credential_guard=None):
    if dedicated_confirmed is not True or provider not in HOSTS:raise ValueError('Dedicated authorized mailbox required')
    xoauth2(address(sender),token)
    args=(root,vault,registry,delivery,operations,request_id)
    row,data=eligible(*args,now=now,today=today)
    msg=build(vault,row,sender,email_index=email_index,today=today)
    frozen=msg.as_bytes(policy=policy.SMTP)
    if approve(msg) is not True:return {'state':'cancelled'}
    if msg.as_bytes(policy=policy.SMTP)!=frozen:raise ValueError('Request changed during approval')
    msg=BytesParser(policy=policy.default).parsebytes(frozen)
    def recheck(at):
        latest,exposure=eligible(*args,now=at,today=today)
        if latest!=row or exposure!=data:raise ValueError('Request or exposure changed')
        check=build(vault,latest,sender,email_index=email_index,today=today)
        if check.get_content().replace('\r\n','\n')!=msg.get_content().replace('\r\n','\n') or any(str(check[h])!=str(msg[h]) for h in ('To','From','Subject')):
            raise ValueError('Profile changed')
        vault.require_external_actions()
    recheck(now)
    if credential_guard is not None:credential_guard()
    reserved_at=now or datetime.now(timezone.utc)
    recheck(reserved_at)
    delivery.reserve_followup(request_id,row,str(msg['Message-ID']),reserved_at)
    try:
        (transport or smtp_send)(provider,sender,token,msg)
    except NotSent:
        delivery.release_followup(request_id,row)
        return {'state':'not_sent'}
    except Exception:
        delivery.finish_followup(request_id,False,now)
        return {'state':'followup_delivery_uncertain','id':request_id}
    delivery.finish_followup(request_id,True,now)
    return {'state':'followup_smtp_accepted','id':request_id}
