"""Explicitly approved Gmail sends using renewable delegated credentials.

The enrolled Gmail scope supports SMTP; the existing Microsoft IMAP scope does not.
Never use the scheduled service key to send, and never schedule this function, except
through auto_send: owner-granted, single-use, digest-pinned standing approvals that are
off by default (see docs/auto-send.md).
"""
from pathlib import Path
from .oauth_sessions import token_for_review
from .outbound import send_approved,smtp_send
from .execution import send_exposure
from .followup import send as followup
from .renewal import send as renewal,eligible as renewal_eligible

class SignInFailed(ValueError):
    """The saved Gmail sign-in could not be renewed; no request was reserved or sent."""

def send(root,vault,registry,delivery,operations,store,action,identifier,*,procedure_id=None,
         approve,confirmed=False,mailbox_reviewed=False,refresh_google=None,transport=None,today=None,approval_guard=None):
    if confirmed is not True:raise ValueError('Explicit saved Gmail send authorization required')
    root=Path(root).resolve()
    if store.vault is not vault or any(p.resolve()!=root for p in (vault.path.parent,registry.path.parent,delivery.path.parent,operations.path.parent,store.root)):
        raise ValueError('Data directory mismatch')
    if action not in ('initial','exposure','followup','renewal'):raise ValueError('Unsupported send action')
    if action in ('followup','renewal') and mailbox_reviewed is not True:raise ValueError('Review earlier request and mailbox first')
    # Do not refresh renewable credentials for an ineligible renewal.
    # The send function still rechecks after token retrieval and approval.
    if action=='renewal':
        renewal_eligible(root,vault,registry,delivery,operations,identifier,today=today)
    if approval_guard is not None:approval_guard()
    try:mailbox,token,revision=token_for_review(store,'gmail',confirmed=True,refresh_google=refresh_google,include_revision=True)
    except Exception:raise SignInFailed('Saved Gmail sign-in unavailable; nothing was sent') from None
    def guard():
        if approval_guard is not None:approval_guard()
        current=store.read('gmail')
        if current is None or current[0]!=revision or current[1]['mailbox']!=mailbox:
            raise ValueError('Saved mailbox changed or disconnected')
    def exact_approval(message):
        guard()
        return approve(message)
    def guarded_transport(provider,sender,access,message):
        # A failure after reserving is treated as uncertain, including a revoked cache.
        guard()
        return (transport or smtp_send)(provider,sender,access,message)
    kwargs=dict(approve=exact_approval,dedicated_confirmed=True,transport=guarded_transport,
                today=today,credential_guard=guard)
    if action=='initial':
        return send_approved(vault,delivery,identifier,procedure_id,'gmail',mailbox,token,**kwargs)
    args=(root,vault,registry,delivery,operations,identifier,'gmail',mailbox,token)
    if action=='exposure':return send_exposure(*args,**kwargs)
    if action=='followup':return followup(*args,**kwargs)
    return renewal(*args,mailbox_reviewed=True,**kwargs)
