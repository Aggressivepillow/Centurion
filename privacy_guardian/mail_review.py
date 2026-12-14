"""Bounded live mailbox header review. No automatic trust or case state changes."""
import re
from .mail_transport import connect
from .replies import correlate,MAX_HEADERS

def review_connection(connection,ledger,limit=20):
    if type(limit) is not int or not 1<=limit<=50:raise ValueError('Limit must be 1–50')
    status,count=connection.status('INBOX','(MESSAGES)')
    if status!='OK' or not count or not isinstance(count[0],bytes):
        raise ValueError('Mailbox status unavailable')
    m=re.search(rb'MESSAGES\s+(\d+)',count[0])
    if not m:raise ValueError('Invalid mailbox count')
    total=int(m.group(1))
    if not total:return []
    first=max(1,total-limit+1)
    status,rows=connection.fetch(f'{first}:{total}','(UID BODY.PEEK[HEADER.FIELDS (FROM IN-REPLY-TO REFERENCES)]<0.32768>)')
    if status!='OK':raise ValueError('Header retrieval failed')
    results=[]
    for row in rows:
        if not isinstance(row,tuple) or len(row)!=2:continue
        metadata,raw=row
        if not isinstance(metadata,bytes) or not isinstance(raw,bytes) or len(raw)>=MAX_HEADERS or not (raw.endswith(b'\r\n\r\n') or raw.endswith(b'\n\n')):continue
        uid=re.search(rb'\bUID (\d+)\b',metadata)
        if not uid:continue
        try:match=correlate(raw,ledger)
        except (ValueError,TypeError):continue
        if match['classification']!='unmatched':
            results.append({'uid':uid[1].decode(),**match})
        if len(results)>=limit:break
    return results

def review_mailbox(provider,address,token,ledger,*,dedicated_confirmed=False,limit=20,factory=None):
    if dedicated_confirmed is not True:raise ValueError('Dedicated mailbox authorization required')
    from .controls import require_running
    require_running(ledger.path.parent)
    with connect(provider,address,token,factory) as connection:
        return review_connection(connection,ledger,limit)
