"""Bounded, read-only Gmail evidence. No subjects, addresses or message IDs persisted."""
import re
from email import policy
from email.parser import BytesHeaderParser
from email.utils import getaddresses
from .outbound import PROCEDURES,message_digest
from .replies import correlate,MAX_HEADERS

WINDOW=250

def receipts(ledger):
    with ledger.connect() as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sent_receipts'").fetchone():return set()
        return {r[0] for r in db.execute('SELECT request_id FROM sent_receipts')}

def _headers(conn,box,fields,guard,progress=None):
    guard()
    status,count=conn.select(box,readonly=True)
    if status!='OK' or not count or not count[0].isdigit():raise ValueError('Mailbox unavailable')
    total=int(count[0])
    if progress is not None and hasattr(conn,'response'):
        progress.begin(conn,box,WINDOW,guard)
        for offset in range(0,len(progress.ids),50):
            guard()
            ids=progress.ids[offset:offset+50]
            request=','.join(map(str,ids))
            status,rows=conn.uid('FETCH',request,f'(X-GM-MSGID X-GM-LABELS UID BODY.PEEK[HEADER.FIELDS ({fields})]<0.32768>)')
            if status!='OK':raise ValueError('Header scan unavailable')
            pending=set(ids)
            for row in rows:
                if not isinstance(row,tuple) or len(row)!=2:continue
                meta,raw=row
                uid=re.search(rb'\bUID ([1-9]\d{0,9})\b',meta)
                if not uid or int(uid[1]) not in pending:raise ValueError('Unexpected UID')
                pending.remove(int(uid[1]))
                if re.search(rb'\\Sent\b',meta):continue
                if not isinstance(raw,bytes) or len(raw)>=MAX_HEADERS or not raw.endswith((b'\r\n\r\n',b'\n\n')):
                    progress.skipped+=1
                    continue
                gid=re.search(rb'\bX-GM-MSGID ([1-9]\d{0,19})\b',meta)
                yield uid[1].decode(),gid[1] if gid else None,raw
            if pending:raise ValueError('Incomplete header batch')
        return
    for first in range(max(1,total-WINDOW+1),total+1,50):
        guard()
        status,rows=conn.fetch(f'{first}:{min(first+49,total)}',f'(X-GM-MSGID UID BODY.PEEK[HEADER.FIELDS ({fields})]<0.32768>)')
        if status!='OK':raise ValueError('Header scan unavailable')
        for row in rows:
            if not isinstance(row,tuple) or len(row)!=2:continue
            meta,raw=row
            if not isinstance(raw,bytes) or len(raw)>=MAX_HEADERS or not raw.endswith((b'\r\n\r\n',b'\n\n')):continue
            if not isinstance(meta,bytes):continue
            uid=re.search(rb'\bUID ([1-9]\d{0,9})\b',meta)
            gid=re.search(rb'\bX-GM-MSGID ([1-9]\d{0,19})\b',meta)
            if uid:yield uid[1].decode(),gid[1] if gid else None,raw

def scan(conn,ledger,vault,mailbox,now,guard,progress=None):
    from .mail_review import review_connection
    # Non-Gmail transports and servers without special-use folders keep the inbox-only path.
    if not {b'X-GM-EXT-1','X-GM-EXT-1'}.intersection(getattr(conn,'capabilities',())):
        return review_connection(conn,ledger,50)
    guard()
    status,boxes=conn.list()
    if status!='OK':raise ValueError('Folder list unavailable')
    folders={}
    for line in boxes if status=='OK' else ():
        if not isinstance(line,bytes):continue
        m=re.fullmatch(rb'\(([^)]*)\) "[^"]" ("[^"\r\n]+"|[a-zA-Z0-9./_-]+)',line)
        if not m:continue
        for role in (b'\\Sent',b'\\All'):
            if role in m[1].split():folders[role]=m[2]
    active=set(vault.active_self_ids())
    sent={r['message_digest']:r for r in ledger.list() if r['profile_id'] in active}
    from .mail_routes import Routes
    domains={}
    for row in sent.values():
        domain=PROCEDURES.get(row['procedure_id'],{}).get('sender_domain')
        if domain:domains.setdefault(domain.casefold(),[]).append(row)
    routes=Routes(domains)
    active_requests={x['id'] for x in sent.values()}
    # Gmail IDs identify the same copy across folders. UIDs are folder-local,
    # and an RFC Message-ID can be reused by a different message.
    outgoing=set()
    if b'\\Sent' in folders and sent:
        if progress is not None:progress.sent=True
        verified=set()
        for _,gid,raw in _headers(conn,folders[b'\\Sent'],'FROM TO MESSAGE-ID DATE',guard):
            if gid:outgoing.add(gid)
            msg=BytesHeaderParser(policy=policy.default).parsebytes(raw)
            try:
                if len(msg.get_all('Message-ID',[]))!=1:continue
                key=message_digest(str(msg['Message-ID']))
                row=sent.get(key)
                addr=lambda k:[a.casefold() for _,a in getaddresses(msg.get_all(k,[]))]
                to=addr('To')
                if addr('From')!=[mailbox.casefold()] or len(to)!=1:continue
                if row and to[0]!=PROCEDURES[row['procedure_id']]['recipient'].casefold():continue
                routes.sent(msg,key,to[0],row)
                if row:verified.add(row['id'])
            except (ValueError,KeyError,TypeError):continue
        guard()
        with ledger.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS sent_receipts(request_id TEXT PRIMARY KEY REFERENCES delivery(id),checked TEXT NOT NULL)')
            db.executemany('INSERT OR IGNORE INTO sent_receipts VALUES(?,?)',[(i,now.isoformat()) for i in verified])
    found=[]
    fields='FROM IN-REPLY-TO REFERENCES SUBJECT DATE CONTENT-TYPE X-ZENDESK-FROM-ACCOUNT-ID'
    for uid,gid,raw in _headers(conn,folders.get(b'\\All','INBOX'),fields,guard,progress):
        if gid in outgoing:continue
        try:
            msg=BytesHeaderParser(policy=policy.default).parsebytes(raw)
            senders=getaddresses(msg.get_all('From',[]))
            if len(senders)!=1:continue
            sender=senders[0][1].casefold()
            if sender==mailbox.casefold():continue
            match=correlate(raw,ledger)
        except (TypeError,ValueError):continue
        if match['classification']=='possible_reply':
            if match['request_id'] not in active_requests:continue
            routes.receipt(msg,uid,sender,match)
            found.append(dict(match,uid=uid))
        elif match['classification']=='unmatched':
            # A support vendor or delivery report can reference a real request.
            # A reference alone can only queue a human review, never authorize a transition.
            refs=re.findall(r'<[^<>\s]+>',str(msg.get('References',''))+' '+str(msg.get('In-Reply-To','')))[:40]
            try:keys={message_digest(ref) for ref in refs}
            except ValueError:continue
            matches=keys.intersection(sent)
            if len(matches)>1:continue
            extra=routes.extra(msg,sender,keys)
            if extra:
                if matches and extra['request_id']!=sent[next(iter(matches))]['id']:continue
                found.append(dict(uid=uid,classification='possible_reply',review_only=True,**extra))
                continue
            if not matches:routes.receipt(msg,uid,sender)
            if len(matches)==1:row=sent[matches.pop()]
            elif not refs:
                possible=domains.get(senders[0][1].casefold().split('@')[-1],[])
                if len(possible)!=1:continue
                row=possible[0]
            else:continue
            found.append(dict(uid=uid,classification='possible_reply',request_id=row['id'],review_only=True))
    found.extend(routes.probable())
    return found
