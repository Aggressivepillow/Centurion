"""Explicit one-shot HTTPS HEAD status hint. No redirect, body, retry or removal inference."""
import ssl
from http.client import HTTPException
from datetime import date
from urllib.parse import urlsplit
from urllib.request import Request,build_opener,ProxyHandler,HTTPSHandler,HTTPRedirectHandler
from urllib.error import HTTPError,URLError
from .listing_verification import context
from .planning import ROUTES
from .operations import PROCEDURES as FORMS
from .outbound import PROCEDURES as EMAILS
from .exposure import ExposureLedger,active_self

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def head(url):
    return _status(url,'HEAD')

def _status(url,method):
    req=Request(url,method=method,headers={'User-Agent':'PrivacyGuardian/0.57 (user-initiated listing status check)','Accept':'text/html'})
    opener=build_opener(ProxyHandler({}),NoRedirect(),HTTPSHandler(context=ssl.create_default_context()))
    try:
        with opener.open(req,timeout=10) as response:return response.status
    except HTTPError as exc:
        try:return exc.code
        finally:exc.close()
    except (URLError,OSError,ValueError,HTTPException):return None

def classify(status):
    if status is None:hint='network_unavailable'
    elif type(status) is not int or not 100<=status<=599:raise ValueError('Invalid status response')
    elif status in (404,410):hint='not_found_status_hint'
    elif 300<=status<=399:hint='redirect_not_followed'
    elif status in (401,403,429):hint='access_blocked_or_limited'
    elif status in (405,501):hint='head_not_supported'
    elif 200<=status<=299:hint='reachable_status_only'
    else:hint='inconclusive_status'
    return {'http_status':status,'classification':hint,'method':'HEAD','body_read':False,
            'absence_established':False,'backend_deletion_verified':False,'state_changed':False,
            'manual_inspection_required':True}

def checked_target(root,vault,registry,delivery,i,*,today=None,verification=False):
    vault.require_external_actions()
    _,data,broker=context(root,vault,registry,delivery,i)
    profile=active_self(vault,data['profile_id'])
    from .recheck import refusing
    if broker.id in refusing(vault,ExposureLedger(vault.path.parent/'exposures.vault',vault.key),delivery):
        raise ValueError('This site refuses automatic checks; inspect manually')
    route=ROUTES.get(broker.domain)
    if verification:
        from .planning import PLANNING_ROUTES
        from .recheck import enabled
        if not data.get('verify_since') or data['confidence']!='high_confidence' or not enabled(root,vault):
            raise ValueError('Page verification not authorized')
        route=PLANNING_ROUTES.get(broker.domain)
    if route is None:raise ValueError('No current mapped route; inspect manually')
    kind,pid=route;proc=(EMAILS if kind=='email' else FORMS).get(pid)
    if not proc or not 0<=((today or date.today())-date.fromisoformat(proc['reviewed'])).days<=90:
        raise ValueError('Mapped route requires revalidation')
    url=data['url'];parts=urlsplit(url)
    # Restrict to the mapped domain or conventional www hostname, not arbitrary
    # delegated subdomains. Mapping is not evidence of permission for crawling.
    if parts.hostname not in (broker.domain,'www.'+broker.domain):
        raise ValueError('Unrecognized listing hostname; inspect manually')
    def guard():
        vault.require_external_actions()
        if verification and not enabled(root,vault):raise ValueError('Checks disabled')
        _,latest,current_broker=context(root,vault,registry,delivery,i)
        if latest!=data or current_broker!=broker or active_self(vault,data['profile_id'])!=profile:
            raise ValueError('Listing or authorization changed')
    guard()
    return url,profile,guard

def verify_status(root,vault,registry,delivery,i,*,transport=None,today=None):
    """Explicitly enrolled pages only. No cookies, redirect, response body or retry."""
    url,_,guard=checked_target(root,vault,registry,delivery,i,today=today,verification=True)
    status=transport(url) if transport else _status(url,'GET')
    result=classify(status)
    guard()
    return dict(result,method='GET')

def probe(root,vault,registry,delivery,i,*,confirmed=False,transport=None,today=None):
    if confirmed is not True:raise ValueError('Explicit single status check approval required')
    url,_,guard=checked_target(root,vault,registry,delivery,i,today=today)
    result=classify((transport or head)(url))
    guard()
    return result
