"""Optional self-check using HIBP's free Pwned Passwords range API.

No passwords, complete hashes, results, account identifiers or API keys persisted.
No incremental lookup while typing, automatic monitoring or leak downloads.
"""
import hashlib
import hmac
import re
import ssl
from pathlib import Path
from urllib.request import Request,build_opener,HTTPSHandler,HTTPRedirectHandler,ProxyHandler
from urllib.error import HTTPError,URLError
from .controls import require_running

ENDPOINT='https://api.pwnedpasswords.com/range/'
GUIDES={'email_check':'https://haveibeenpwned.com/','notifications':'https://haveibeenpwned.com/NotifyMe','password_check':'https://haveibeenpwned.com/Passwords'}
MAX_RESPONSE=256*1024
ROW=re.compile(rb'([0-9A-F]{35}):([0-9]{1,12})')

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def request_range(prefix):
    if not isinstance(prefix,str) or not re.fullmatch(r'[0-9A-F]{5}',prefix):raise ValueError('Invalid hash prefix')
    req=Request(ENDPOINT+prefix,headers={'Add-Padding':'true','Accept':'text/plain','User-Agent':'PrivacyGuardian/0.41'},method='GET')
    opener=build_opener(ProxyHandler({}),NoRedirect(),HTTPSHandler(context=ssl.create_default_context()))
    try:
        with opener.open(req,timeout=15) as response:
            if response.status!=200 or response.headers.get_content_type()!='text/plain':raise ValueError('Unexpected range response')
            return response.read(MAX_RESPONSE+1)
    except (HTTPError,URLError,OSError):raise ValueError('Password range service unavailable; no automatic retry') from None

def assess(root,password,*,confirmed=False,transport=None):
    if confirmed is not True:raise ValueError('Explicit single password check approval required')
    root=Path(root)
    if not root.is_dir():raise ValueError('Local data directory required')
    require_running(root)
    if not isinstance(password,str) or not password or len(password.encode('utf-8'))>4096:
        raise ValueError('Enter one nonempty bounded password')
    # SHA-1 is the provider's lookup format, NOT a password storage/KDF algorithm.
    digest=hashlib.sha1(password.encode('utf-8'),usedforsecurity=False).hexdigest().upper()
    del password
    prefix,suffix=digest[:5],digest[5:].encode('ascii')
    del digest
    require_running(root)
    raw=(transport or request_range)(prefix)
    require_running(root)
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_RESPONSE:raise ValueError('Invalid range response')
    lines=raw.splitlines()
    if not 1<=len(lines)<=5000:raise ValueError('Invalid range response length')
    seen=set();count=0
    for line in lines:
        m=ROW.fullmatch(line)
        if not m or m[1] in seen:raise ValueError('Invalid or duplicate range row')
        seen.add(m[1])
        n=int(m[2])
        if hmac.compare_digest(m[1],suffix):count=n
    return {'provider':'Have I Been Pwned Pwned Passwords','status':'known_exposed_password' if count else 'not_found_in_returned_range',
            'occurrences':count,'account_breach_verified':False,'password_safe_verified':False,'persisted':False}

def open_guide(root,kind,*,confirmed=False,opener=None):
    if confirmed is not True or kind not in GUIDES:raise ValueError('Explicit official-site handoff required')
    require_running(root)
    import webbrowser
    return bool((opener or webbrowser.open)(GUIDES[kind]))
