"""Local, untrusted reply correlation; no automatic case transitions or link opening."""
from email import policy
from email.parser import BytesHeaderParser
from email.utils import getaddresses
import re
from .outbound import PROCEDURES

MAX_HEADERS=32768
def correlate(raw,ledger):
    if not isinstance(raw,bytes) or len(raw)>MAX_HEADERS:
        raise ValueError('Bounded RFC822 headers required')
    msg=BytesHeaderParser(policy=policy.default).parsebytes(raw)
    froms=getaddresses(msg.get_all('From',[]))
    if len(froms)!=1:return {'classification':'unmatched','review_required':True}
    sender=froms[0][1]
    if sender.count('@')!=1:return {'classification':'unmatched','review_required':True}
    domain=sender.split('@')[1].casefold()
    refs=[]
    for field in ('In-Reply-To','References'):
        for item in msg.get_all(field,[]):
            refs.extend(re.findall(r'<[^<>\s]+>',str(item))[:20])
    matches={}
    for ref in refs[:40]:
        try:row=ledger.by_message(ref)
        except ValueError:continue
        if row and PROCEDURES.get(row['procedure_id'],{}).get('sender_domain')==domain:
            matches[row['id']]=row
    if len(matches)!=1:
        return {'classification':'ambiguous' if matches else 'unmatched','review_required':True}
    row=next(iter(matches.values()))
    return {'classification':'possible_reply','request_id':row['id'],'procedure_id':row['procedure_id'],'review_required':True,'sender_authenticated':False,'state_changed':False}
