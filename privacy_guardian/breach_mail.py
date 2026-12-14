"""Read-only review of possible breach notifications; untrusted headers only."""
from email import policy
from email.parser import BytesHeaderParser
import re
from .mail_transport import connect,recent_headers,HEADER_LIMIT
from .oauth_sessions import token_for_review

def classify(raw):
    result={'classification':'unmatched','sender_authenticated':False,'breach_verified':False,'state_changed':False}
    if not isinstance(raw,bytes) or len(raw)>=HEADER_LIMIT or not raw.endswith((b'\r\n\r\n',b'\n\n')):return result
    try:
        msg=BytesHeaderParser(policy=policy.default).parsebytes(raw)
        if msg.defects or len(msg.get_all('From',[]))!=1 or len(msg.get_all('Subject',[]))!=1:return result
        sender=msg['From'];subject=msg['Subject']
        if sender.defects or subject.defects or len(sender.addresses)!=1:return result
        domain=sender.addresses[0].domain.casefold()
        if domain=='haveibeenpwned.com' and re.search(r'\b(?:breach|breached|pwned|notification|notify)\b',str(subject),re.I):
            result['classification']='possible_breach_notice'
    except (ValueError,TypeError,AttributeError,IndexError):pass
    return result

def review_saved(store,provider,*,confirmed=False,limit=30,mail_factory=None,**kwargs):
    if confirmed is not True:raise ValueError('Explicit dedicated mailbox review required')
    mailbox,token,revision=token_for_review(store,provider,confirmed=True,include_revision=True,**kwargs)
    def guard():
        current=store.read(provider)
        if current is None or current[0]!=revision or current[1]['mailbox']!=mailbox:raise ValueError('Mailbox authorization changed')
    guard()
    with connect(provider,mailbox,token,mail_factory) as connection:
        rows=recent_headers(connection,limit,correlator=classify)
    guard()
    return [{'uid':r['uid'],'classification':'possible_breach_notice','sender_authenticated':False,
             'breach_verified':False,'state_changed':False} for r in rows
            if r.get('correlation',{}).get('classification')=='possible_breach_notice']
