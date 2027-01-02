"""Bounded Gmail catch-up. Commit a mailbox-specific UID only after processing."""
import hmac
import json
import re
from datetime import datetime,timedelta
from pathlib import Path

FILE='inbox-progress.json'

def imap_day(at):
    """An IMAP date. English month names whatever the PC's language is."""
    return f"{at.day:02d}-{'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[at.month-1]}-{at.year}"

def number(conn,name):
    _,values=conn.response(name)
    if not values or not isinstance(values[0],bytes) or not re.fullmatch(rb'[1-9]\d{0,9}',values[0]):
        raise ValueError('Mailbox sequence unavailable')
    return int(values[0])

class Progress:
    def __init__(self,root,vault,mailbox,since=None):
        self.since=imap_day(datetime.fromisoformat(since)-timedelta(days=2)) if since else None
        self.root=Path(root)
        self.key=vault.key
        self.mailbox=mailbox.casefold()
        self.scope=None
        self.more=False
        self.sent=False
        self.folder='Inbox'
        self.ids=[]
        self.skipped=0

    def begin(self,conn,box,limit,guard):
        from .inbox_auto import _mac
        self.folder='All Mail' if box!='INBOX' else 'Inbox'
        self.scope=_mac(self.key,['mailbox',self.mailbox,str(box),number(conn,'UIDVALIDITY')])
        end=number(conn,'UIDNEXT')-1
        self.last=0
        file=self.root/FILE
        if file.is_file() and file.stat().st_size<=1024:
            try:
                data=json.loads(file.read_text(encoding='utf8'))
                n=data['last']
                if type(n) is int and 0<=n<=end and hmac.compare_digest(data['mac'],_mac(self.key,['uid',self.scope,n])):
                    self.last=n
            except (ValueError,KeyError,TypeError):pass
        self.end=end if self.since else min(end,self.last+50000)
        if self.end<=self.last:return
        guard()
        status,rows=conn.uid('SEARCH',None,*(('SINCE',self.since) if self.since else ()),'UID',f'{self.last+1}:{self.end}')
        if status!='OK' or not rows or not isinstance(rows[0],bytes):raise ValueError('Mailbox search failed')
        ids=sorted({int(x) for x in rows[0].split()})
        if ids and (ids[0]<=self.last or ids[-1]>self.end):raise ValueError('Mailbox changed')
        self.ids=ids[:limit]
        self.more=len(ids)>limit or self.end<end
        if len(ids)>limit:self.end=self.ids[-1]

    def finish(self,result,stop=None):
        from .inbox_auto import _mac,_atomic
        if self.scope is None:return
        last=self.end if stop is None else stop-1
        if last<self.last or last>self.end:raise ValueError('Unexpected mailbox range')
        _atomic(self.root,FILE,dict(last=last,mac=_mac(self.key,['uid',self.scope,last])))
        result.update(folder=self.folder,sent_checked=self.sent,headers=len(self.ids),
                      more=self.more or stop is not None,skipped_headers=self.skipped)

def summary(status):
    if status.get('status')!='ok':return 'Last check incomplete. Check Gmail access and try again.'
    if 'headers' not in status:return 'Recent inbox only. No recovery checkpoint available.'
    folders=('Sent and ' if status.get('sent_checked') else '')+status['folder']
    return (f"{folders} checked. {status['headers']} headers scanned. "+
            ('More mail remains. Continue now or at the next enabled inbox run.' if status['more'] else 'Caught up through this check.')+
            (' Some mail could not be read. Check Gmail directly.' if status.get('unreadable') or status.get('skipped_headers') else ''))
