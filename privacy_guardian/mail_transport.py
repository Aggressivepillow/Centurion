"""Dedicated mailbox, read-only IMAP over TLS with externally obtained OAuth token."""
import imaplib
import ssl
import re
from contextlib import contextmanager
from email import policy
from email.parser import BytesHeaderParser

HOSTS={'gmail':'imap.gmail.com','outlook':'outlook.office365.com'}
HEADER_LIMIT=16384

def xoauth2(address,token):
    if not isinstance(address,str) or not re.fullmatch(r'[^\s@\x00-\x1f]+@[^\s@\x00-\x1f]+',address) or len(address)>254:
        raise ValueError('Invalid mailbox address')
    if not isinstance(token,str) or not 1<=len(token)<=16000 or any(ord(c)<33 or ord(c)>126 for c in token):
        raise ValueError('Invalid OAuth access token')
    return ('user='+address+'\x01auth=Bearer '+token+'\x01\x01').encode('utf-8')

@contextmanager
def connect(provider,address,token,factory=None):
    if provider not in HOSTS: raise ValueError('Unsupported mailbox provider')
    auth=xoauth2(address,token)
    ctx=ssl.create_default_context()
    connection=(factory or imaplib.IMAP4_SSL)(HOSTS[provider],993,ssl_context=ctx,timeout=20)
    try:
        sent=False
        def response(challenge):
            nonlocal sent
            if sent: return b''
            sent=True
            return auth
        if connection.authenticate('XOAUTH2',response)[0]!='OK':
            raise ValueError('Mailbox authentication failed')
        if connection.select('INBOX',readonly=True)[0]!='OK':
            raise ValueError('Cannot select dedicated inbox')
        yield connection
    finally:
        try: connection.logout()
        except (OSError,imaplib.IMAP4.error): pass

def recent_headers(connection,limit=20,*,correlator=None):
    if type(limit) is not int or not 1<=limit<=50: raise ValueError('Mailbox limit must be 1–50')
    # Use sequence range from read-only mailbox count, avoiding an unbounded SEARCH response.
    status,count=connection.status('INBOX','(MESSAGES)')
    if status!='OK' or not count or not isinstance(count[0],bytes): raise ValueError('Mailbox status failed')
    m=re.search(rb'MESSAGES\s+(\d+)',count[0])
    if not m: raise ValueError('Unexpected mailbox status')
    total=int(m.group(1))
    if not total: return []
    first=max(1,total-limit+1)
    result=[]
    status,rows=connection.fetch(f'{first}:{total}','(UID BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE IN-REPLY-TO REFERENCES MESSAGE-ID)]<0.16384>)')
    if status!='OK': raise ValueError('Header retrieval failed')
    for row in rows:
        if not isinstance(row,tuple) or len(row)!=2: continue
        metadata,raw=row
        if not isinstance(metadata,bytes) or not isinstance(raw,bytes) or len(raw)>HEADER_LIMIT: continue
        uid=re.search(rb'\bUID (\d+)\b',metadata)
        if not uid: continue
        message=BytesHeaderParser(policy=policy.default).parsebytes(raw)
        def safe(name):
            # Escape controls (including terminal ANSI sequences); bounded local review only.
            return ''.join(c if c.isprintable() else ' ' for c in str(message.get(name,'')))[:500]
        item={'uid':uid[1].decode(),'from':safe('From'),'subject':safe('Subject'),'date':safe('Date'),'sender_verified':False,'review_required':True}
        if correlator is not None:
            # An incomplete partial header must never be treated as a correlated reply.
            item['correlation']=correlator(raw) if len(raw)<HEADER_LIMIT and (raw.endswith(b'\r\n\r\n') or raw.endswith(b'\n\n')) else {'classification':'incomplete_header','review_required':True}
        result.append(item)
        if len(result)>=limit: break
    return result

def mailbox_review(provider,address,token,*,dedicated_confirmed=False,limit=20,factory=None,correlator=None):
    if dedicated_confirmed is not True: raise ValueError('Confirm this is a dedicated authorized mailbox')
    with connect(provider,address,token,factory) as connection:
        return recent_headers(connection,limit,correlator=correlator)
