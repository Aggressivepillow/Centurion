"""Open the one confirmation link a company emails after a request (owner-approved January 1, 2027, docs/inbox-automation.md).

On by default while automatic inbox handling is on, with its own off switch. A link is opened only when all of this holds:
Gmail vouches for the sender, the sender is the company the owner sent a request to, the message asks to confirm that request,
and exactly one link on that company's own site does so. Anything about identity, codes, passwords or accounts stays with the owner.
Each message is tried once. One GET, at most MAX_HOPS redirects inside the same site, no cookies, scripts or forms. Opening a link
does not prove that the company confirmed the request.
"""
import hmac
import hashlib
import ipaddress
import re
import socket
import ssl
import urllib.error
import urllib.request
from datetime import datetime,timedelta,timezone
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses,parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin,urlsplit

OFF='confirm-links-off'
WINDOW=timedelta(days=7)  # how long after a form its confirmation email is expected
MAX_LOOKS=350             # messages read for forms in one run: every form of a week at 5 a day
PER_FORM=10               # newest messages read from one company
LAST_DAYS=timedelta(days=5)  # a form this old is handed to the owner instead of waiting for tomorrow's limit
MAX_HOPS=3
ASKS=re.compile(r'\b(?:confirm|verify|validate|complete)\b.{0,40}\b(?:your|this|the) (?:[a-z-]+ ){0,3}(?:request|email|e-mail|opt[- ]?out|removal|deletion|submission)\b|\bconfirmation (?:link|required)\b|\bverification link\b')
OWNER=re.compile(r"\b(?:identity|passport|licen[cs]e|password|social security|date of birth|notari[sz]ed|(?:verification|security|one-time|access) code|upload|attach|payment|create an? account|subscription)\b")
WANT=re.compile(r'(?<![a-z])(?:confirm(?:ation|ed)?|verif(?:y|ication)|validate)(?![a-z])')
POLICY=re.compile(r'(?<![a-z])(?:privacy|policy|policies|terms|legal|contact|about|help|support|faq)(?![a-z])')
NEVER=re.compile(r"(?<![a-z])(?:cancel|deny|reject|decline|unsubscribe|subscribe|newsletter|log-?in|sign-?in|sign-?up|register|upload|not me|not you|did(?: not|n.t))(?![a-z])")

def allowed(root):return not (Path(root)/OFF).exists() and not (Path(root)/OFF).is_symlink()
def disable(root):(Path(root)/OFF).write_text('off',encoding='utf-8')
def enable(root):(Path(root)/OFF).unlink(missing_ok=True)

class _Page(HTMLParser):
    """Visible text and (address, wording) of each link."""
    def __init__(self):super().__init__(convert_charrefs=True);self.text=[];self.links=[];self.href=None;self.label=[];self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ('style','script','title'):self.skip+=1
        elif tag=='a':self.handle_endtag('a');self.href=dict(attrs).get('href')
    def handle_endtag(self,tag):
        if tag in ('style','script','title'):self.skip=max(0,self.skip-1)
        elif tag=='a' and self.href:self.links.append((self.href.strip(),' '.join(' '.join(self.label).split())));self.href=None
        if tag=='a':self.label=[]
    def handle_data(self,data):
        if self.skip:return
        self.text.append(data)
        if self.href:self.label.append(data)

def on_site(host,domain):return bool(host) and bool(domain) and (host==domain or host.endswith('.'+domain))

def safe(url,domain):
    try:
        p=urlsplit(url)
        return (len(url)<=2048 and not any(ord(c)<33 or ord(c)>126 for c in url) and '\\' not in url and p.scheme=='https'
                and on_site(p.hostname,domain) and p.port in (None,443) and not p.username and not p.password
                and '%' not in p.path and not any(x in ('.','..') for x in p.path.split('/')) and bool(p.path.strip('/') or p.query))
    except ValueError:return False

def choose(message,domain):
    """The one link that confirms a request, or None when the message is anything else. Reads only."""
    plain=[];pages=[]
    for part in message.walk():
        if part.is_multipart() or part.get_content_disposition()=='attachment' or part.get_filename():continue
        if part.get_content_type() not in ('text/plain','text/html'):continue
        try:body=part.get_content()
        except (LookupError,ValueError):return None
        if part.get_content_type()=='text/plain':plain.append(body)
        else:
            page=_Page();page.feed(body);page.close();pages.append(page)
    words=[*plain,*(' '.join(p.text) for p in pages)]
    text=' '.join(' '.join(words).casefold().split())
    if not ASKS.search(text) or OWNER.search(text):return None
    links=[x for p in pages for x in p.links] or [(u.rstrip('.,;)'),'') for body in plain for u in re.findall(r'https://[^\s<>"\']+',body)]
    links=list(dict.fromkeys((u,label) for u,label in links if safe(u,domain)))
    def says(rule,u,label):p=urlsplit(u);return rule.search(label.casefold()) or rule.search((p.hostname+p.path+'?'+p.query).casefold().replace('_','-'))
    wanted={u for u,label in links if says(WANT,u,label)}
    # A link that says something else anywhere, such as cancel, is never the one.
    wanted-={u for u,label in links if says(NEVER,u,label)}
    if not wanted and not pages and len(links)==1 and not says(NEVER,*links[0]) and not POLICY.search(urlsplit(links[0][0]).path.casefold()):wanted={links[0][0]}
    return wanted.pop() if len(wanted)==1 else None

STALE=re.compile(r"\b(?:link|request|token|page|session)\b.{0,40}\b(?:expired|invalid|not valid|no longer (?:valid|active|available)|not found)\b|\bsomething went wrong\b")
PRESS=re.compile(r'<button\b[^>]*>(?:(?!</button).){0,300}?\b(?:confirm|verify|submit)\b|<input\b(?=[^>]*\btype\s*=\s*["\']?submit)[^>]*\bvalue\s*=\s*["\']?[^"\'>]*\b(?:confirm|verify|submit)\b',re.I|re.S)

def finished(body):
    """False when the page says the link is dead, or still asks for a button to be pressed. Reads only."""
    page=_Page();page.feed(body);page.close()
    return not STALE.search(' '.join(' '.join(page.text).casefold().split())) and not PRESS.search(body)

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def _get(url,*,timeout=20):
    """(status, where it redirects to). Status 0 means the page opened but did not finish. The page itself is discarded."""
    if any(not ipaddress.ip_address(a[4][0]).is_global for a in socket.getaddrinfo(urlsplit(url).hostname,443,type=socket.SOCK_STREAM)):raise ValueError('Not a public address')
    opener=urllib.request.build_opener(_NoRedirect,urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    opener.addheaders=[('User-Agent','Centurion')]
    try:
        with opener.open(urllib.request.Request(url,method='GET'),timeout=timeout) as r:body=r.read(262144).decode('utf-8','replace');return r.status if finished(body) else 0,None
    except urllib.error.HTTPError as e:
        try:return e.code,e.headers.get('Location')
        finally:e.close()

def follow(url,domain):
    """True when the link ended on a working page of the same site."""
    try:
        for _ in range(MAX_HOPS+1):
            if not safe(url,domain) and not (_ and on_site(urlsplit(url).hostname,domain) and urlsplit(url).scheme=='https'):return False
            code,to=_get(url)
            if code not in (301,302,303,307,308) or not to:return 200<=code<300
            url=urljoin(url,to)
    except Exception:pass
    return False

def _table(db):db.execute('CREATE TABLE IF NOT EXISTS form_confirmations(key TEXT PRIMARY KEY, procedure_id TEXT NOT NULL, action TEXT NOT NULL, seen TEXT NOT NULL)')

def notes(ledger,since=''):
    """{form procedure: 'opened' or 'owner'} for its newest confirmation email."""
    with ledger.connect() as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='form_confirmations'").fetchone():return {}
        return {r['procedure_id']:'opened' if r['action']=='opened' else 'owner' for r in db.execute('SELECT procedure_id,action FROM form_confirmations WHERE seen>=? ORDER BY seen,rowid',(since,))}

def sent_forms(core,now):
    """{company domain: (form procedure, when it was sent)} for forms recorded as sent within WINDOW."""
    from .planning import PLANNING_ROUTES
    domains={route[1]:d for d,route in PLANNING_ROUTES.items() if route[0]=='form'};found={}
    states={c['procedure_id']:c['state'] for c in core.operations.status(now=now)['cases']}
    for h in core.operations.history():
        at=datetime.fromisoformat(h['at'])
        if h['action']=='record_submitted' and h['procedure_id'] in domains and states.get(h['procedure_id'])=='submitted' and now-WINDOW<=at<=now:
            found[domains[h['procedure_id']]]=(h['procedure_id'],at)
    return found

def run(root,vault,core,connection,*,now,left,guard):
    """Look for confirmation emails of forms sent this week. left is how many links may still be opened in this run."""
    from .inbox_auto import _fetch,_key,sender_authenticated
    from .mail_progress import imap_day
    from .reply_sort import guess
    result={'opened':0,'owner':0}
    if not vault.active_self_ids():return result
    forms=sent_forms(core,now)
    if not forms:return result
    guard()
    if connection.select('INBOX',readonly=True)[0]!='OK':raise ValueError('Mailbox unavailable')
    with core.delivery.connect() as db:_table(db);handled={r[0] for r in db.execute('SELECT key FROM form_confirmations')}
    hkey=_key(vault.key,b'PG-CONFIRM-SEEN-1');looks=0
    # Oldest form first: its link runs out first.
    for domain,(pid,at) in sorted(forms.items(),key=lambda x:(x[1][1],x[0])):
        guard()
        status,rows=connection.uid('SEARCH','SINCE',imap_day(at-timedelta(days=1)),'FROM','"'+domain+'"')
        if status!='OK':continue
        uids=[u.decode() for u in (rows[0] or b'').split() if re.fullmatch(rb'[1-9]\d{0,9}',u)] if rows else []
        for uid in uids[-PER_FORM:]:
            if looks>=MAX_LOOKS or not allowed(root):return result
            looks+=1;guard()
            try:
                raw=_fetch(connection,uid);key=hmac.new(hkey,raw,hashlib.sha256).hexdigest()
                if key in handled:continue
                handled.add(key);message=BytesParser(policy=policy.default).parsebytes(raw)
                senders=getaddresses(message.get_all('From',[]));sender=senders[0][1].casefold().rpartition('@')[2] if len(senders)==1 else ''
                sent=parsedate_to_datetime(str(message['Date']))
                if sent.tzinfo is None:sent=sent.replace(tzinfo=timezone.utc)
                if message.defects or not on_site(sender,domain) or sent<at-timedelta(hours=2):continue
                text=' '.join(str(p.get_content()) for p in message.walk() if p.get_content_type() in ('text/plain','text/html') and p.get_content_disposition()!='attachment')
            except (ValueError,TypeError,LookupError,IndexError):continue
            if not ASKS.search(' '.join(text.casefold().split())) and guess(text)!='confirm':continue
            url=choose(message,domain) if sender_authenticated(message,sender) else None
            with core.delivery.connect() as db:
                if url and left<1:
                    if now-at<LAST_DAYS:continue  # over today's limit: tried in the next run
                    url=None
                # Saved before the click, so a crash is never followed by a second one.
                db.execute('INSERT INTO form_confirmations VALUES (?,?,?,?)',(key,pid,'trying' if url else 'owner',now.isoformat()))
            if url:
                guard();left-=1
                if follow(url,domain):
                    with core.delivery.connect() as db:db.execute("UPDATE form_confirmations SET action='opened' WHERE key=?",(key,))
                    result['opened']+=1;continue
            result['owner']+=1
    return result
