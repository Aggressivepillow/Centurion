"""Optional self-search using the documented Brave Web Search API.
No stored search results, automatic page fetches, or automatic removal requests.
"""
import json
import sqlite3
import ssl
from contextlib import closing
from datetime import datetime,timezone,timedelta
from pathlib import Path
from .local_storage import connect_local
from urllib.request import Request,build_opener,HTTPSHandler,HTTPRedirectHandler,ProxyHandler
from urllib.error import HTTPError,URLError
from .exposure import active_self,listing_url

ENDPOINT='https://api.search.brave.com/res/v1/web/search'
TAVILY_ENDPOINT='https://api.tavily.com/search'
PROVIDERS={'brave':'Brave Search API','tavily':'Tavily Search API'}
MAX_RESPONSE=512*1024
MAX_MONTHLY=400  # owner-approved January 1, 2027: two full passes, well inside Brave's free monthly credit of about 1,000
MIN_GAP=60
RUN_GAP=2  # inside one owner-started Search for me run; the monthly cap still applies

class SearchRefused(ValueError):
    """The provider rejected the request itself, so repeating it for other sites is pointless."""

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return None

def _post(endpoint,payload,auth):
    req=Request(endpoint,data=json.dumps(payload).encode(),method='POST',headers={
        **auth,'Content-Type':'application/json','Accept':'application/json',
        'User-Agent':'Centurion (optional self-search)'})
    opener=build_opener(ProxyHandler({}),NoRedirect(),HTTPSHandler(context=ssl.create_default_context()))
    try:
        with opener.open(req,timeout=15) as response:
            if response.status!=200 or response.headers.get_content_type()!='application/json':
                raise ValueError('Unexpected provider response')
            raw=response.read(MAX_RESPONSE+1)
    except HTTPError as exc:
        if exc.code in (400,401,402,403,422,429,432,433):raise SearchRefused('Search provider refused the request or reached its limit') from None
        raise ValueError('Search provider unavailable; no automatic retry') from None
    except (URLError,OSError) as exc:
        # Never propagate a URL, API key, request, or response body to UI/logs.
        raise ValueError('Search provider unavailable; no automatic retry') from None
    return raw

def request_api(payload,key):
    return _post(ENDPOINT,payload,{'X-Subscription-Token':key})

def request_tavily(payload,key):
    return _post(TAVILY_ENDPOINT,payload,{'Authorization':'Bearer '+key})

class SearchBudget:
    def __init__(self,root,gap=MIN_GAP):
        if gap not in (MIN_GAP,RUN_GAP):raise ValueError('Unsupported search spacing')
        self.gap=gap;self.path=Path(root)/'search-budget.db'
    def remaining(self,now=None):
        if not self.path.exists():return MAX_MONTHLY
        month=(now or datetime.now(timezone.utc)).astimezone(timezone.utc).strftime('%Y-%m')
        with closing(connect_local(self.path,readonly=True)) as db:
            row=db.execute('SELECT month,attempts FROM budget WHERE id=1').fetchone()
        return MAX_MONTHLY if not row or row[0]<month else max(0,MAX_MONTHLY-row[1])
    def reserve(self,now=None):
        now=now or datetime.now(timezone.utc)
        if now.tzinfo is None:raise ValueError('UTC-aware time required')
        now=now.astimezone(timezone.utc)
        month=now.strftime('%Y-%m')
        with closing(connect_local(self.path)) as db:
            with db:
                db.execute('CREATE TABLE IF NOT EXISTS budget(id INTEGER PRIMARY KEY CHECK(id=1), month TEXT NOT NULL, attempts INTEGER NOT NULL, last_at TEXT NOT NULL)')
                db.execute('BEGIN IMMEDIATE')
                row=db.execute('SELECT month,attempts,last_at FROM budget WHERE id=1').fetchone()
                count=0
                if row:
                    last=datetime.fromisoformat(row[2])
                    if now-last<timedelta(seconds=self.gap):
                        raise ValueError('Search cooldown or clock rollback')
                    if month<row[0]:raise ValueError('Clock rollback')
                    if month==row[0]:count=row[1]
                if count>=MAX_MONTHLY:raise ValueError('Local monthly search budget exhausted')
                db.execute('INSERT INTO budget VALUES (1,?,?,?) ON CONFLICT(id) DO UPDATE SET month=excluded.month,attempts=excluded.attempts,last_at=excluded.last_at',(month,count+1,now.isoformat()))
        return count+1

def signal_score(profile,item):
    # Search results can combine several people. Only rank leads, never attest presence.
    from .evidence import assess
    values=[item.get(k) for k in ('title','description')]
    text=' '.join(x[:2000] for x in values if isinstance(x,str))
    if not text.strip():return None
    try:r=assess(profile,text)
    except (ValueError,UnicodeError):return None
    if not r['name_match'] or r['conflicting_contacts']:return 0
    return 1+int(r['phone_match'])+int(r['email_match'])

def search(root,vault,profile_id,broker,key,*,confirmed=False,billing_confirmed=False,transport=None,now=None,rank=False,gap=MIN_GAP,place='',inspect=None,provider='brave'):
    # place and inspect belong to self_search: an owner-approved "City ST", and an in-memory result reader.
    if confirmed is not True or billing_confirmed is not True:
        raise ValueError('Explicit self-search consent and provider billing limit confirmation required')
    if provider not in PROVIDERS:raise ValueError('Unsupported search provider')
    root=Path(root)
    if root.resolve()!=vault.path.parent.resolve():raise ValueError('Vault directory mismatch')
    vault.require_external_actions()
    profile=active_self(vault,profile_id)
    broker.validate()
    name=profile['attributes'].get('legal_name')
    if isinstance(name,list):name=name[0] if name else ''
    if not isinstance(name,str) or not name.strip() or len(name)>200 or any(not c.isprintable() or c in '"\\' for c in name):
        raise ValueError('Valid self-profile name required')
    if not isinstance(key,str) or not 1<=len(key)<=512 or any(not 33<=ord(c)<=126 for c in key):
        raise ValueError('Valid API key required')
    if place:
        from .self_search import places
        if place not in places(profile):raise ValueError('Place is not in the current self profile')
    payload={'q':f'site:{broker.domain} "{name}"'+(' '+place if place else ''),'count':10,'country':'US',
             'search_lang':'en','text_decorations':False,'safesearch':'strict','result_filter':['web'],
             'spellcheck':False,'operators':True,'operators_fallback':False}
    if provider=='tavily':
        payload={'query':f'"{name}"'+(' '+place if place else ''),'include_domains':[broker.domain],
                 'search_depth':'basic','max_results':10,'include_answer':False,'include_raw_content':False,
                 'auto_parameters':False,'safe_search':True}
    # Reserve even failed attempts; never retry automatically or persist the query or results.
    vault.require_external_actions()
    if active_self(vault,profile_id)!=profile:raise ValueError('Profile changed')
    used=SearchBudget(root,gap).reserve(now)
    vault.require_external_actions()
    if active_self(vault,profile_id)!=profile:raise ValueError('Profile changed before search')
    raw=(transport or (request_tavily if provider=='tavily' else request_api))(payload,key)
    if not isinstance(raw,bytes) or len(raw)>MAX_RESPONSE:raise ValueError('Invalid provider response')
    vault.require_external_actions()
    if active_self(vault,profile_id)!=profile:raise ValueError('Profile changed during search')
    data=json.loads(raw)
    if not isinstance(data,dict):raise ValueError('Invalid provider response')
    if provider=='tavily':
        items=data.get('results')
        if not isinstance(items,list):raise ValueError('Invalid Tavily search results')
        web={'results':[{'url':x.get('url'),'title':x.get('title'),'description':x.get('content')}
                        for x in items[:20] if isinstance(x,dict)]}
    else:
        web=data.get('web',{})
    if not isinstance(web,dict) or not isinstance(web.get('results',[]),list):
        raise ValueError('Invalid search results')
    urls=[];scores={}
    for item in web.get('results',[])[:20]:
        if not isinstance(item,dict):continue
        try:url=listing_url(item.get('url'),broker)
        except (ValueError,TypeError):continue
        if url not in urls:
            urls.append(url)
            if rank:scores[url]=signal_score(profile,item)
        if len(urls)==10:break
    leads=inspect(profile,broker,web.get('results',[])[:20]) if inspect else None
    # Keep only transient URLs and optional counts. Never retain result text.
    # No claim that the returned pages contain the profile's data.
    return {'mode':'unverified_search_candidates','provider':PROVIDERS[provider],
            **({'signals':scores} if rank else {}),**({'leads':leads} if inspect else {}),'urls':urls[:10],'monthly_attempts':used,'monthly_limit':MAX_MONTHLY,
            'exposure_verified':False,'removal_verified':False}
