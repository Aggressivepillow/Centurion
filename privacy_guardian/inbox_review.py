"""Read-only inbox correlation against local delivery records. Never authenticates a sender."""
from .mail_transport import mailbox_review
from .replies import correlate

def review_inbox(ledger,provider,address,token,*,dedicated_confirmed=False,limit=20,factory=None):
    return mailbox_review(provider,address,token,dedicated_confirmed=dedicated_confirmed,limit=limit,factory=factory,correlator=lambda raw:correlate(raw,ledger))
