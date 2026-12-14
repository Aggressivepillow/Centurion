"""Supervised selected text from one saved listing. No submission or whole-page scraping."""
from datetime import date
from urllib.parse import urlsplit
from .listing_verification import context
from .exposure import active_self
from .planning import ROUTES
from .operations import PROCEDURES as FORMS
from .outbound import PROCEDURES as EMAILS
from .evidence import assess,MAX_BYTES

SELECTION="""expected => {
    if (location.href !== expected) return null;
    const selection = window.getSelection();
    if (!selection || selection.rangeCount !== 1 || selection.isCollapsed) return null;
    const text = selection.toString();
    if (text.length > 65536 || new TextEncoder().encode(text).length > 65536) return null;
    return text;
}"""

def capture(page,url):
    if page.url!=url:raise ValueError('Exact original listing required')
    text=page.evaluate(SELECTION,url)
    if page.url!=url or not isinstance(text,str) or not text.strip() or len(text.encode('utf-8'))>MAX_BYTES:
        raise ValueError('Select a bounded single-record excerpt at the saved URL')
    return text

def session(root,vault,registry,delivery,i,*,confirmed=False,select=None,approve=None,channel=None,today=None,playwright_factory=None):
    if confirmed is not True or not callable(select) or not callable(approve):
        raise ValueError('Explicit visit, selection and save approval required')
    if channel not in (None,'msedge'):raise ValueError('Unsupported browser channel')
    args=(root,vault,registry,delivery,i)
    vault.require_external_actions()
    ledger,data,broker=context(*args)
    profile=active_self(vault,data['profile_id'])
    url=data['url'];host=urlsplit(url).hostname
    route=ROUTES.get(broker.domain)
    if route is None or host not in (broker.domain,'www.'+broker.domain):
        raise ValueError('Use normal manual inspection for this broker or hostname')
    kind,pid=route;proc=(EMAILS if kind=='email' else FORMS).get(pid)
    if not proc or not 0<=((today or date.today())-date.fromisoformat(proc['reviewed'])).days<=90:
        raise ValueError('Mapped procedure requires revalidation')
    def guard():
        vault.require_external_actions()
        _,latest,current=context(*args)
        if latest!=data or current!=broker or active_self(vault,data['profile_id'])!=profile:
            raise ValueError('Listing or authorization changed')
    if playwright_factory is None:
        from playwright.sync_api import sync_playwright
        playwright_factory=sync_playwright
    options={'headless':False,'chromium_sandbox':True}
    if channel:options['channel']=channel
    with playwright_factory() as p:
        browser=p.chromium.launch(**options)
        try:
            ctx=browser.new_context(accept_downloads=False,service_workers='block',java_script_enabled=False)
            try:
                # Best-effort restriction of ordinary resource traffic. Redirects
                # can bypass routing in Playwright, so never promise network isolation.
                def route_request(r):
                    req=r.request
                    if req.method=='GET' and req.url==url and req.resource_type=='document':r.continue_()
                    else:r.abort()
                ctx.route('**/*',route_request)
                page=ctx.new_page()
                guard()
                response=page.goto(url,wait_until='domcontentloaded',timeout=30000)
                if response is None or response.status!=200 or response.request.redirected_from is not None or page.url!=url:
                    raise ValueError('Unexpected response or redirect; inspect manually')
                if select() is not True:return {'state':'cancelled','state_changed':False}
                guard()
                text=capture(page,url)
                result=assess(profile,text)
                if result['classification']!='corroborated_presence':
                    return dict(result,state='not_recorded',state_changed=False)
                if approve(dict(result)) is not True:return {'state':'cancelled','state_changed':False}
                guard()
                if capture(page,url)!=text:raise ValueError('Selection changed; review again')
                guard()
                result=ledger.record_excerpt(vault,i,broker,url,text,attested=True,expected=data,expected_profile=profile,selected_browser=True)
                return dict(result,state_changed=True)
            finally:ctx.close()
        finally:browser.close()
