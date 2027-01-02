"""Opt-in automatic inbox handling (Phase 2 of the owner's December 19, 2026 automation plan). Off by default.

What a scheduled run does, read-only on the enrolled Gmail mailbox:
- Checks sent receipts and recent All Mail headers where available, then, keeps only replies that correlate to one of our sent requests by Message-ID
  reference AND come from that procedure's reviewed sender domain (replies.correlate).
- Accepts a reply as authentic only if Gmail's own topmost Authentication-Results header (authserv-id
  mx.google.com) reports dmarc=pass for that same domain. Anything else goes to the owner.
- Reads the plain-text body (bounded, quoted text ignored) and, for an unambiguous category, records it in the
  tracker: acknowledged, broker-claimed completion, or manual review (information requested / possible denial).
  Ambiguous, unclassified, renewal and follow-up replies go to the owner. A broker claim is never proof of removal.
- Opens a confirmation link when the procedure has a reviewed confirmation host and path and the message contains exactly
  one link matching it (mail.MailPolicy), with one GET and no redirects. No reviewed procedure has such a route today. For
  the others, and for forms sent this week, confirm_links applies its own stricter checks unless the owner switched it off.
- Caps: MAX_MESSAGES handled and MAX_LINKS opened per run. Pause external actions stops it before each step.
- Stores only a keyed hash per handled message, the category and the action taken. No bodies, addresses,
  subjects or links are stored or logged. Status files and notifications carry counts only.
"""
import hashlib
import hmac
import json
import os
import re
import ssl
import tempfile
import urllib.error
import urllib.request
from datetime import datetime,timezone
from email import policy
from email.parser import BytesParser
from pathlib import Path
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

SETTINGS='inbox-auto.json'
STATUS='inbox-auto-status.json'
MAX_MESSAGES=10
MAX_LINKS=3
EVENTS={'possible_acknowledgment':'acknowledged','possible_completion_claim':'completion_claimed',
        'information_requested':'manual_review','possible_denial':'manual_review'}
LABELS={'recorded_acknowledged':'Broker acknowledged (recorded)','recorded_completion_claimed':'Broker says done (recorded, not proof)',
        'owner_bounce':'Delivery failure for a sent message. Check the failed address.',
        'owner_delay':'Delivery delayed. Check for a final report.',
        'owner_probable':'Likely receipt from the same support batch. Broker unconfirmed.',
        'owner_portal':'Privacy portal reply. Verify the request number.',
        'owner_provider':'Provider reports erasure. Check the original request.',
        'recorded_manual_review':'Broker needs something from you','link_opened':'Confirmation link opened',
        'owner_unauthenticated':'Could not confirm sender: check it yourself','owner_confirmation':'Confirmation needed. Verify the original message independently',
        'owner_unclear':'Unclear reply: read it yourself','owner_state':'Reply needs your review','owner_link':'Link did not clearly work: check it yourself'}

def _key(vault_key,info):
    return HKDF(algorithm=hashes.SHA256(),length=32,salt=None,info=info).derive(vault_key)

def _mac(vault_key,data):
    return hmac.new(_key(vault_key,b'PG-INBOX-AUTO-1'),json.dumps(data,sort_keys=True).encode(),hashlib.sha256).hexdigest()

def _atomic(root,name,data):
    fd,tmp=tempfile.mkstemp(prefix='ia-',suffix='.tmp',dir=root)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(data,f)
        os.replace(tmp,Path(root)/name)
    finally:Path(tmp).unlink(missing_ok=True)

def enable(root,vault,*,confirmed=False,now=None):
    if confirmed is not True:raise ValueError('Explicit owner consent required')
    data={'enabled':True,'granted':(now or datetime.now(timezone.utc)).isoformat()}
    _atomic(root,SETTINGS,{'format':'PG-INBOX-AUTO-1','settings':data,'mac':_mac(vault.key,data)})

def disable(root):
    (Path(root)/SETTINGS).unlink(missing_ok=True)

def enabled(root,vault):
    p=Path(root)/SETTINGS
    if p.is_symlink() or not p.is_file() or p.stat().st_size>4096:return False
    try:data=json.loads(p.read_text(encoding='utf-8'))
    except (ValueError,UnicodeError):return False
    s=data.get('settings') if isinstance(data,dict) else None
    return (isinstance(s,dict) and data.get('format')=='PG-INBOX-AUTO-1' and s.get('enabled') is True
            and hmac.compare_digest(str(data.get('mac','')),_mac(vault.key,s)))

def sender_authenticated(message,domain):
    """True only if the topmost Authentication-Results (prepended by Gmail on receipt) says dmarc=pass for domain.
    Lower headers can be forged by the sender and are ignored."""
    results=message.get_all('Authentication-Results',[])
    if not results or not domain:return False
    top=' '.join(str(results[0]).split()).casefold()
    if not re.match(r'mx\.google\.com\s*;',top):return False
    dmarc=re.findall(r'\bdmarc=([a-z]+)',top)
    origin=re.findall(r'\bheader\.from=([a-z0-9.-]+)',top)
    return dmarc==['pass'] and origin==[domain.casefold()]

def _links(message):
    from .mail import Links
    found=[]
    for part in message.walk():
        if part.is_multipart() or part.get_content_disposition()=='attachment' or part.get_filename():continue
        kind=part.get_content_type()
        if kind not in ('text/plain','text/html'):continue
        try:body=part.get_content()
        except (LookupError,ValueError):continue
        if not isinstance(body,str):continue
        if kind=='text/plain':found.extend(re.findall(r'https://[^\s<>"\']+',body))
        else:
            p=Links();p.feed(body);found.extend(p.urls)
    return list(dict.fromkeys(found))[:50]

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def open_link(url,*,timeout=20):
    """One GET to an already-reviewed URL. Redirects are refused, nothing is submitted, the body is discarded."""
    opener=urllib.request.build_opener(_NoRedirect,urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    opener.addheaders=[('User-Agent','Centurion')]
    try:
        with opener.open(urllib.request.Request(url,method='GET'),timeout=timeout) as r:
            r.read(65536);return r.status
    except urllib.error.HTTPError as e:return e.code

def _table(ledger):
    with ledger.connect() as db:
        db.execute('CREATE TABLE IF NOT EXISTS inbox_findings(key TEXT PRIMARY KEY, request_id TEXT NOT NULL REFERENCES delivery(id), category TEXT NOT NULL, authenticated INTEGER NOT NULL, action TEXT NOT NULL, seen TEXT NOT NULL)')

def findings(ledger,limit=50,*,vault=None):
    with ledger.connect() as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='inbox_findings'").fetchone():return []
        active=set(vault.active_self_ids()) if vault is not None else None
        rows=db.execute('SELECT d.profile_id,f.request_id,d.procedure_id,f.category,f.authenticated,f.action,f.seen FROM inbox_findings f JOIN delivery d ON d.id=f.request_id ORDER BY f.seen DESC,f.rowid DESC LIMIT ?',(limit,))
        return [{k:r[k] for k in r.keys() if k!='profile_id'} for r in rows if active is None or r['profile_id'] in active]

def pending_reviews(ledger,vault):
    # Keep every unreviewed item visible even after it ages out of the recent activity list.
    active=set(vault.active_self_ids())
    with ledger.connect() as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='inbox_findings'").fetchone():return []
        return [dict(r) for r in db.execute(
            "SELECT f.key,f.seen,f.action,d.profile_id,d.procedure_id,f.request_id FROM inbox_findings f JOIN delivery d ON d.id=f.request_id "
            "WHERE f.action GLOB 'owner_*' ORDER BY f.seen,f.rowid") if r['profile_id'] in active]

def mark_reviewed(ledger,vault,item,*,confirmed=False):
    if confirmed is not True or item not in pending_reviews(ledger,vault):raise ValueError('Refresh the inbox queue')
    with ledger.connect() as db:
        changed=db.execute("UPDATE inbox_findings SET action='reviewed_'||action WHERE key=? AND action=? AND seen=?",
                           (item['key'],item['action'],item['seen']))
        if changed.rowcount!=1:raise ValueError('Reply changed during review')

class Oversized(ValueError):
    """This message can never be read whole, so waiting for another run does not help."""

# What the sentence reading in reply_sort must agree with before a phrase counts. "Once your information has been removed" has the phrase, not the meaning.
MEANS={'possible_acknowledgment':'received','possible_completion_claim':'done','information_requested':'more_info','possible_denial':'denied'}

def agrees(category,text):
    from .reply_sort import guess,suggest
    want=MEANS.get(category)
    if want is None:return True
    return guess(text)==want or want!='done' and not set(suggest(text))-{want,'received'}

def _fetch(connection,uid):
    from .reply_detail import MAX_MESSAGE
    if not isinstance(uid,str) or not re.fullmatch('[1-9][0-9]{0,9}',uid):raise ValueError('Invalid UID')
    status,rows=connection.uid('FETCH',uid,'(UID RFC822.SIZE BODY.PEEK[]<0.131073>)')
    payloads=[r for r in rows if isinstance(r,tuple)] if status=='OK' and isinstance(rows,list) else []
    if len(payloads)!=1 or len(payloads[0])!=2:raise ValueError('Message unavailable')
    metadata,raw=payloads[0]
    sizes=re.findall(rb'\bRFC822\.SIZE (\d+)\b',metadata) if isinstance(metadata,bytes) else []
    if len(sizes)==1 and int(sizes[0])>MAX_MESSAGE:raise Oversized('Oversized message')
    if isinstance(raw,bytes) and len(sizes)==1 and int(sizes[0])!=len(raw):raise Oversized('Message size differs')
    if not isinstance(raw,bytes) or len(sizes)!=1 or len(raw)>MAX_MESSAGE:raise ValueError('Incomplete or oversized message')
    return raw

def _handle(root,vault,ledger,raw,request_id,links_left,opener,now,guard,claim=lambda:None):
    from .controls import require_running
    from .outbound import PROCEDURES
    from .mail import MailPolicy
    from .reply_detail import preview
    from .exposure import active_self
    view=preview(raw,ledger,request_id)  # re-checks correlation and reviewed sender domain
    row=next(r for r in ledger.list() if r['id']==request_id)
    active_self(vault,row['profile_id'])
    procedure=PROCEDURES[row['procedure_id']]
    message=BytesParser(policy=policy.default).parsebytes(raw)
    category=view['category_hint']
    if not sender_authenticated(message,procedure['sender_domain']):return category,False,'owner_unauthenticated',0
    # A request to use a form or a survey quoting an older reply is not a completion.
    from .reply_sort import guess
    meaning=guess(view['plain_text'])
    from .reply_detail import hint_text
    text=hint_text(view['plain_text'])
    if 'rate the support' in text or 'rate our service' in text:return category,True,'owner_unclear',0
    if not agrees(category,view['plain_text']):return category,True,'owner_unclear',0
    if category=='unclassified' and not re.search(r"\b(?:unless|if|pending|dispute|unable|cannot|except|verify|must|additional|please provide)\b",text):
        if meaning=='received' and not re.search(r'\b(?:not|never)\b',text) and re.search(r"\bhas been received and is being reviewed\b",text):
            category='possible_acknowledgment'
        elif (meaning in ('','done') and re.search(
                r'(?:^|[.] |based on the information you provided, )we (?:located|found) your (?:personal )?'
                r'(?:information|data) (?:in our (?:database|system) )?and (?:have )?deleted it[.]',text)
              and not re.search(r'\b(?:never|not|denied|refused|example|quoted|incorrect)\b',text.replace('will not be sold or shared',''))):
            category='possible_completion_claim'
    if category!='confirmation_requested' and meaning in ('use_form','no_record'):
        return category,True,'owner_unclear',0
    if category=='confirmation_requested':
        host,path=procedure.get('confirmation_host'),procedure.get('confirmation_path')
        if not host or not path:
            from . import confirm_links
            url=confirm_links.choose(message,procedure['sender_domain']) if confirm_links.allowed(root) else None
            if not url or links_left<1 or vault.pilot() in ('Assisted','Manual'):return category,True,'owner_confirmation',0
            require_running(root);guard();active_self(vault,row['profile_id']);claim()
            return category,True,('link_opened' if confirm_links.follow(url,procedure['sender_domain']) else 'owner_link'),1
        from .outbound import procedure as reviewed_procedure
        try:reviewed_procedure(row['procedure_id'],now.date())
        except ValueError:return category,True,'owner_link',0
        rule=MailPolicy(procedure['recipient'],host,path)
        allowed=[u for u in _links(message) if rule.permits(u)]
        if len(allowed)!=1 or links_left<1:return category,True,'owner_link',0
        require_running(root)
        guard()
        active_self(vault,row['profile_id'])
        if vault.pilot() in ("Assisted","Manual"):return category,True,"owner_link",0
        claim()
        try:code=opener(allowed[0])
        except Exception:code=0
        return category,True,('link_opened' if 200<=code<300 else 'owner_link'),1
    event=EVENTS.get(category)
    if not event:return category,True,'owner_unclear',0
    guard()
    try:ledger.inbox_update(request_id,event,now=now,expected=row,vault=vault)
    except ValueError:return category,True,'owner_state',0
    meaning={'information_requested':'more_info','possible_denial':'denied'}.get(category)
    if meaning:
        from .reply_sort import note
        note(ledger,request_id,meaning)  # Next steps then shows what to do; still nothing is sent
    return category,True,'recorded_'+event,0

def run_with_vault(root,vault,*,refresh_google=None,mail_factory=None,opener=open_link,now=None,scheduled=False,manual=False):
    from .controls import require_running
    from .mail_evidence import scan
    from .mail_transport import connect
    from .oauth_sessions import token_for_review
    from .oauth_store import OAuthStore
    from .outbound import DeliveryLedger,PROCEDURES
    root=Path(root);now=(now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    require_running(root)
    def guard():
        require_running(root)
        if scheduled:pilot_guard(vault,"Inbox")
        if scheduled and not enabled(root,vault):
            raise ValueError('Inbox permission withdrawn')
    guard()
    ledger=DeliveryLedger(root/'delivery.db');_table(ledger)
    store=OAuthStore(root,vault)
    mailbox,token=token_for_review(store,'gmail',confirmed=True,refresh_google=refresh_google)
    hkey=_key(vault.key,b'PG-INBOX-SEEN-1')
    result={'checked':0,'recorded':0,'needs_owner':0,'links_opened':0,'already_seen':0,'unreadable':0}
    guard()
    with connect('gmail',mailbox,token,mail_factory) as connection:
        guard()
        from .mail_progress import Progress
        # No answer is older than the first request, so a mailbox with years of mail is not read from its start.
        progress=Progress(root,vault,mailbox,since=min((r['created'] for r in ledger.list()),default=now.isoformat()))
        stop=None
        candidates=[c for c in scan(connection,ledger,vault,mailbox,now,guard,progress) if c['classification']=='possible_reply']
        attempts=0  # link attempts count against the cap whatever their outcome
        # Scan oldest first so a backlog drains in order. Seen messages do not use the handling budget.
        for c in sorted(candidates,key=lambda item:int(item['uid'])):
            if result['checked']>=MAX_MESSAGES:
                stop=int(c['uid'])
                break
            guard()
            try:raw=_fetch(connection,c['uid'])
            except ValueError as error:
                guard()
                result['unreadable']+=1
                if progress.scope is None:continue
                if not isinstance(error,Oversized):raise
                # A permanent size limit should not strand every following reply.
                key=_mac(vault.key,['unreadable',progress.scope,c['uid']])
                with ledger.connect() as db:
                    row=db.execute('INSERT OR IGNORE INTO inbox_findings VALUES (?,?,?,?,?,?)',
                                   (key,c['request_id'],'unreadable',0,'owner_unclear',now.isoformat()))
                result['checked']+=1
                result['needs_owner']+=row.rowcount
                continue
            guard()
            key=hmac.new(hkey,raw,hashlib.sha256).hexdigest()
            with ledger.connect() as db:
                if db.execute('SELECT 1 FROM inbox_findings WHERE key=?',(key,)).fetchone():result['already_seen']+=1;continue
            result['checked']+=1
            def claim(key=key,request=c['request_id']):
                # Saved before the click, so a crash or a pause right after it never opens the link again.
                with ledger.connect() as db:db.execute('INSERT INTO inbox_findings VALUES (?,?,?,?,?,?)',(key,request,'confirmation_requested',1,'owner_link',now.isoformat()))
            try:
                if c.get('review_only'):
                    from .mail_routes import review
                    category,auth,action,tried=review(BytesParser(policy=policy.default).parsebytes(raw),c)
                else:category,auth,action,tried=_handle(root,vault,ledger,raw,c['request_id'],0 if manual else MAX_LINKS-attempts,opener,now,guard,claim)
            except (ValueError,KeyError,LookupError,StopIteration):category,auth,action,tried='unreadable',False,'owner_unclear',0
            guard()
            attempts+=tried
            if action=='link_opened':result['links_opened']+=1
            elif action.startswith('recorded_'):result['recorded']+=1
            elif action!='link_opened':result['needs_owner']+=1
            with ledger.connect() as db:
                db.execute('INSERT INTO inbox_findings VALUES (?,?,?,?,?,?) ON CONFLICT(key) DO UPDATE SET category=excluded.category,authenticated=excluded.authenticated,action=excluded.action',(key,c['request_id'],category,int(auth),action,now.isoformat()))
        guard()
        progress.finish(result,stop)
        from . import confirm_links
        if not manual and confirm_links.allowed(root) and vault.pilot() not in ('Assisted','Manual'):
            from .desktop_core import DesktopCore
            found=confirm_links.run(root,vault,DesktopCore(root),connection,now=now,left=MAX_LINKS-attempts,guard=guard)
            result['links_opened']+=found['opened'];result['needs_owner']+=found['owner']
    return result

from .autopilot import guard as pilot_guard,Held

def run_once(root,*,backend=None,refresh_google=None,mail_factory=None,opener=open_link,clock=lambda:datetime.now(timezone.utc),show=None):
    root=Path(root).resolve();now=clock()
    status={'format':'PG-INBOX-AUTO-STATUS-1','checked_at':now.isoformat(),'status':'unavailable'}
    try:
        if not (root/SETTINGS).is_file():status['status']='not_enabled'
        else:
            from .service_credentials import load
            from .vault import Vault
            vault=Vault(root/'identity.vault',load(root,now=now,backend=backend))
            pilot_guard(vault,"Inbox")
            if not enabled(root,vault):status['status']='not_enabled'
            else:
                status.update(run_with_vault(root,vault,refresh_google=refresh_google,mail_factory=mail_factory,opener=opener,now=now,scheduled=True),status='ok')
                if status['recorded'] or status['needs_owner'] or status['links_opened'] or status.get('more') or status.get('skipped_headers'):
                    text=('Inbox handling: '+str(status['recorded'])+' broker repl'+('y' if status['recorded']==1 else 'ies')+' recorded, '+
                          str(status['links_opened'])+' confirmation link(s) opened, '+str(status['needs_owner'])+' need you. '
                          'A broker saying "done" is not proof of removal. See Removal plan > Automatic inbox handling.')
                    from .mail_progress import summary
                    text+=' '+summary(status)
                    if show is None:
                        from functools import partial;from .popups import show as popup;show=partial(popup,root)
                    try:show(text)
                    except Exception:pass
    except Held:
        status['status']='held'
    except Exception:
        status['status']='unavailable'
    from .popups import trouble
    trouble(root,STATUS,status,now,show)
    try:_atomic(root,STATUS,status)
    except OSError:pass
    return status
