"""Grouped searches in the owner's own browser, read back from pages the owner copies. No requests, no page control.

Search engines and broker sites do not allow programs to query them automatically, so Centurion only builds the search
address. The owner looks at the page and copies it. The clipboard is read only while a search is running, and only a
copied page of the search that is open is used. Copied pages are untrusted: only links and nearby text are read.
"""
import base64
import re
import sys
from html.parser import HTMLParser
from urllib.parse import parse_qs,urlencode,urlsplit
from .search_import import ENGINES,terms

GROUP=16           # sites per search; ones pushed off a full results page are asked for again
MAX_QUERY=400      # DuckDuckGo refused a search of about 570 characters on December 23, 2026 and accepted 400
# Checked December 22, 2026 with public and made-up names: Google and Bing ignored a list of sites and showed pages from
# anywhere, and Google also hid the page addresses. DuckDuckGo kept to the list.
GROUP_ENGINE='DuckDuckGo'
HEADINGS=('h1','h2','h3')
MAX_HTML=8*1024*1024
HOSTS={'google':'Google','bing':'Bing','duckduckgo':'DuckDuckGo'}
NOTHING=re.compile(r'did not match any documents|no results (?:found|for)|there are no results|no more results',re.I)

def groups(profile,term,brokers):
    """Sites split into as few searches as the engine accepts, each a list of brokers."""
    result=[]
    for b in brokers:
        if result and len(result[-1])<GROUP and len(query(profile,term,result[-1]+[b]))<=MAX_QUERY:result[-1].append(b)
        else:result.append([b])
    return result

def query(profile,term,brokers):
    text=terms(profile)[term];where=' OR '.join('site:'+b.domain for b in brokers)
    return ('('+text+')' if ' OR ' in text else text)+' '+('('+where+')' if len(brokers)>1 else where)

def link(text,engine):
    return ENGINES[engine]+'?'+urlencode({'q':text})

def _engine(url):
    try:p=urlsplit(url)
    except ValueError:return None,''
    host=(p.hostname or '').split('.')
    name=HOSTS.get(host[-2]) if p.scheme=='https' and len(host)>1 and host[-1]=='com' else None
    if name is None or p.path not in ('/','/search','/html/'):return None,''
    return name,(parse_qs(p.query).get('q') or [''])[0]

def _target(href):
    """The page behind a result link, taking off the search engine's own redirect. None for its other links."""
    try:p=urlsplit(href)
    except ValueError:return None
    host=(p.hostname or '').split('.')
    if p.scheme!='https' or len(host)<2:return None
    if host[-2] in HOSTS:
        q=parse_qs(p.query);first=lambda k:(q.get(k) or [''])[0];href=''
        if p.path=='/url':href=first('q') or first('url')
        elif p.path=='/l/':href=first('uddg')
        elif p.path.startswith('/ck/') and first('u').startswith('a1'):
            raw=first('u')[2:]
            try:href=base64.urlsafe_b64decode(raw+'='*(-len(raw)%4)).decode()
            except ValueError:return None
        try:p=urlsplit(href)
        except ValueError:return None
        if p.scheme!='https' or '.' not in (p.hostname or '') or p.hostname.split('.')[-2] in HOSTS:return None
    return href

def _host(href):
    try:return urlsplit(href).hostname or ''
    except ValueError:return ''

class _Links(HTMLParser):
    """Results are links with a heading, as all three search engines mark them. Menus, footers and related searches are not."""
    def __init__(self):
        super().__init__(convert_charrefs=True);self.items={};self.text=[];self.hosts=set();self.item=None;self.link=self.open=False;self.hidden=self.heading=0
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style'):self.hidden+=1
        # A new block ends the last result, so its preview cannot pick up the next result's text.
        if tag in ('li','article') or tag in HEADINGS and not self.link:self.item=None
        if tag in HEADINGS:self.heading+=1
        if tag!='a':return
        self.hosts.add(_host(dict(attrs).get('href') or ''))
        url=_target(dict(attrs).get('href') or '');self.link=True;self.open=bool(url)
        if url:self.item=self.items.setdefault(url,{'url':url,'title':'','description':''})
    def handle_endtag(self,tag):
        if tag in ('script','style') and self.hidden:self.hidden-=1
        if tag in HEADINGS and self.heading:self.heading-=1
        if tag in ('li','article'):self.item=None
        if tag=='a':self.link=self.open=False
    def handle_data(self,data):
        if self.hidden or not data.strip():return
        self.text.append(data)
        if self.item is None or self.link and not (self.open and self.heading):return
        field='title' if self.link else 'description'
        if len(self.item[field])<2000:self.item[field]+=' '+' '.join(data.split())

def page(raw,expected=None,brokers=()):
    """Read one copied page: {'engine','query','items','nothing'}, or None when it is not a search results page.

    Browsers may leave the page address out of a copy or cut it to the site, for example in private windows. Then the
    page counts as the expected search only if it links to the search engine and either shows results from the sites
    that were asked for, or says nothing was found and names those sites.
    """
    if not isinstance(raw,bytes) or len(raw)>MAX_HTML:return None
    start=max(raw.find(b'<'),0);m=re.search(rb'^SourceURL:(\S+)',raw[:min(start,8192)],re.M)
    source=m[1].decode('utf-8','replace') if m else '';engine,q=_engine(source)
    if not q and (not expected or source not in ('','about:blank','about:internet') and not re.fullmatch(r'https://(?:[a-z]+\.)?duckduckgo\.com/?',source)):return None
    parser=_Links();parser.feed(raw[start:].decode('utf-8','replace'));parser.close()
    items=[dict(x,title=x['title'].strip(),description=x['description'].strip()) for x in parser.items.values() if x['title'].strip()]
    text=' '.join(' '.join(parser.text).split());nothing=bool(NOTHING.search(text))
    result={'engine':engine,'query':q,'items':items,'nothing':nothing}
    if q:return result
    ours=bool(items) and not elsewhere(brokers,result) or not items and nothing and bool(brokers) and all('site:'+b.domain in text for b in brokers)
    if not ours or not any(h=='duckduckgo.com' or h.endswith('.duckduckgo.com') for h in parser.hosts):return None
    return dict(result,engine=GROUP_ENGINE,query=expected)

def same(a,b):return ' '.join(a.split()).casefold()==' '.join(b.split()).casefold()

def shown(profile,item):
    """What the preview itself shows that is already in the profile. Nothing is guessed."""
    from .discovery import normalize,values
    from .evidence import assess
    from .self_search import _name_shown
    text='. '.join(x[:2000] for x in (item.get('title'),item.get('description')) if isinstance(x,str) and x)
    if not text.strip() or not _name_shown(profile,normalize(text)):return {}
    names=values(profile['attributes'],'legal_name');result={'legal_name':names[0]};facts=assess(profile,text)
    if facts['conflicting_contacts']:return result
    for field,key in (('phones','phone_match'),('emails','email_match')):
        found=values(profile['attributes'],field)
        if facts[key] and len(found)==1:result[field]=[found[0]]
    return result

def previewed(profile,broker,items):
    """Leads that also say which of the owner's details the preview showed, so they can be ticked after a look at the page."""
    from .self_search import read
    leads=read(profile,broker,items)
    for lead in leads:lead['shown']=shown(profile,next(x for x in items if isinstance(x,dict) and x.get('url')==lead['url']))
    return leads

def elsewhere(brokers,found):
    """True when results are only from sites that were not asked for: the engine ignored the list of sites."""
    hosts=[urlsplit(x['url']).hostname or '' for x in found['items']]
    return bool(hosts) and not any(h==b.domain or h.endswith('.'+b.domain) for h in hosts for b in brokers)

def collect(profile,brokers,found):
    """Leads from one copied page for the sites it searched: {broker_id: row}. Sites it cannot settle are left out.

    A site missing from a page with results may be on a later page, so only a page that says nothing was found settles it.
    """
    rows={}
    for b in brokers:
        leads=previewed(profile,b,found['items'])
        if leads:rows[b.id]={'broker_id':b.id,'result':leads[0]['result'],'leads':leads}
        elif found['nothing'] and not found['items']:rows[b.id]={'broker_id':b.id,'result':'none','leads':[]}
    return rows

def clipboard_number():
    """Changes whenever something is copied. Reads no content. None where unavailable."""
    if sys.platform!='win32':return None
    import ctypes
    return ctypes.WinDLL('user32').GetClipboardSequenceNumber()

def clipboard_html():
    """The copied page as browsers store it, or None. Raises OSError while another program holds the clipboard. Text, files and pictures on the clipboard are never read."""
    raw=clipboard_data('HTML Format',MAX_HTML)
    return raw.rstrip(b'\0') if raw else None

def clipboard_data(kind,limit):
    """One clipboard format, by Windows number or registered name, or None when absent or larger than limit."""
    if sys.platform!='win32':return None
    import ctypes
    from ctypes import wintypes as w
    user=ctypes.WinDLL('user32');kernel=ctypes.WinDLL('kernel32')
    user.OpenClipboard.argtypes=[w.HWND];user.GetClipboardData.argtypes=[w.UINT];user.GetClipboardData.restype=w.HANDLE
    user.RegisterClipboardFormatW.argtypes=[w.LPCWSTR];user.RegisterClipboardFormatW.restype=w.UINT
    kernel.GlobalLock.argtypes=[w.HGLOBAL];kernel.GlobalLock.restype=ctypes.c_void_p
    kernel.GlobalUnlock.argtypes=[w.HGLOBAL];kernel.GlobalSize.argtypes=[w.HGLOBAL];kernel.GlobalSize.restype=ctypes.c_size_t
    if not user.OpenClipboard(None):raise OSError('Clipboard busy')
    try:
        handle=user.GetClipboardData(user.RegisterClipboardFormatW(kind) if isinstance(kind,str) else kind)
        if not handle:return None
        size=kernel.GlobalSize(handle)
        if not 0<size<=limit:return None
        data=kernel.GlobalLock(handle)
        if not data:return None
        try:return ctypes.string_at(data,size)
        finally:kernel.GlobalUnlock(handle)
    finally:user.CloseClipboard()
