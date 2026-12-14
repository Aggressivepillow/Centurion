"""Bounded, explicitly selected broker reply inspection.
Untrusted content; no links executed, message persistence or state transitions.
"""
import re
from email import policy
from email.parser import BytesParser
from .mail_review import review_connection
from .mail_transport import connect
from .replies import correlate,MAX_HEADERS
from .controls import require_running

MAX_MESSAGE=128*1024
MAX_TEXT=12000
PHRASES={
    'confirmation_requested':('verify your email','confirm your request','confirmation required'),
    'information_requested':('additional information required','provide additional information','identity verification required'),
    'possible_denial':('unable to process','request denied','request rejected','cannot complete'),
    'possible_completion_claim':('request completed','your information has been removed','deletion completed'),
    'possible_acknowledgment':('request received','request is being processed'),
}

def clean(text,limit):
    # Preserve ordinary line breaks, but remove bidi controls, terminal escapes and other controls.
    return ''.join(c if c.isprintable() or c=='\n' else ' ' for c in text)[:limit]

def preview(raw,ledger,expected):
    if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_MESSAGE:
        raise ValueError('Bounded complete message required')
    parts=re.split(rb'\r?\n\r?\n',raw,maxsplit=1)
    if len(parts)!=2 or len(parts[0])+4>MAX_HEADERS:raise ValueError('Invalid message headers')
    found=correlate(parts[0]+b'\r\n\r\n',ledger)
    if found.get('classification')!='possible_reply' or found.get('request_id')!=expected:
        raise ValueError('Message no longer correlates to the selected request')
    message=BytesParser(policy=policy.default).parsebytes(raw)
    if message.defects:raise ValueError('Malformed message')
    # Select only a plain text body. Never traverse attached messages or render HTML.
    body=message.get_body(preferencelist=('plain',))
    text=''
    if body is not None and body.get_content_type()=='text/plain' and body.get_content_disposition()!='attachment' and not body.get_filename():
        value=body.get_content()
        if not isinstance(value,str):raise ValueError('Invalid plain text')
        text=clean(value,MAX_TEXT)
    subject=clean(str(message.get('Subject','')),500)
    content=' '.join((subject+' '+text).casefold().split())
    flags=[kind for kind,phrases in PHRASES.items() if any(p in content for p in phrases)]
    category=flags[0] if len(flags)==1 else 'ambiguous' if flags else 'unclassified'
    return {'request_id':expected,'procedure_id':found['procedure_id'],'subject':subject,
            'plain_text':text,'category_hint':category,'sender_authenticated':False,
            'review_required':True,'state_changed':False,'removal_verified':False,
            'preview_limited':True}

def fetch_selected(connection,ledger,candidate):
    uid=candidate.get('uid')
    if not isinstance(uid,str) or not re.fullmatch('[1-9][0-9]{0,9}',uid) or int(uid)>4294967295:
        raise ValueError('Invalid selected UID')
    if candidate.get('classification')!='possible_reply':raise ValueError('Select a correlated candidate')
    # UID fetch in the same selected read-only mailbox session; revalidate full headers.
    status,rows=connection.uid('FETCH',uid,'(UID RFC822.SIZE BODY.PEEK[]<0.131073>)')
    if status!='OK' or not isinstance(rows,list):raise ValueError('Message unavailable')
    payloads=[r for r in rows if isinstance(r,tuple)]
    if len(payloads)!=1 or len(payloads[0])!=2:raise ValueError('Unexpected message response')
    metadata,raw=payloads[0]
    if not isinstance(metadata,bytes) or not isinstance(raw,bytes):raise ValueError('Invalid message response')
    ids=re.findall(rb'\bUID (\d+)\b',metadata)
    sizes=re.findall(rb'\bRFC822\.SIZE (\d+)\b',metadata)
    if ids!=[uid.encode()] or len(sizes)!=1 or int(sizes[0])!=len(raw) or len(raw)>MAX_MESSAGE:
        raise ValueError('Incomplete, oversized or mismatched message')
    return preview(raw,ledger,candidate['request_id'])

def review_selected(provider,mailbox,token,ledger,*,confirmed=False,choose,limit=20,factory=None):
    if not confirmed:raise ValueError('Explicit dedicated mailbox review required')
    require_running(ledger.path.parent)
    with connect(provider,mailbox,token,factory) as connection:
        candidates=[r for r in review_connection(connection,ledger,limit) if r['classification']=='possible_reply']
        if not candidates:return None
        # Expose copies to the selection callback, not mutable internal candidate objects.
        selected=choose([dict(r) for r in candidates])
        if selected is None:return None
        if type(selected) is not int or not 0<=selected<len(candidates):raise ValueError('Invalid selection')
        require_running(ledger.path.parent)
        return fetch_selected(connection,ledger,candidates[selected])
