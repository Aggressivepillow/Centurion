"""One permitted public listing GET, transient conservative text hint; no evidence write."""
import ssl
from http.client import HTTPException
from html.parser import HTMLParser
from urllib.request import Request,build_opener,ProxyHandler,HTTPSHandler
from urllib.error import HTTPError,URLError
from .listing_probe import NoRedirect,checked_target,classify
from .evidence import assess,MAX_BYTES

MAX_HTML=256*1024
SKIP={'head','script','style','template','noscript','svg','iframe','object','form','nav','footer','header'}
VOID={'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}

class Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack=[];self.parts=[];self.total=0
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        hidden=(tag in SKIP or 'hidden' in attrs or str(attrs.get('aria-hidden','')).lower()=='true' or 'style' in attrs)
        if tag not in VOID:
            if len(self.stack)>=128:raise ValueError('HTML nesting too deep')
            self.stack.append((tag,hidden or bool(self.stack and self.stack[-1][1])))
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if tag not in VOID:self.handle_endtag(tag)
    def handle_endtag(self,tag):
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0]==tag:
                del self.stack[i:];break
    def handle_data(self,data):
        if not self.stack or self.stack[-1][1]:return
        data=data.strip()
        if not data:return
        self.total+=len(data.encode('utf-8'))+1
        if self.total>MAX_BYTES:raise ValueError('Text too large')
        self.parts.append(data)

def extract(raw):
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_HTML:raise ValueError('Bounded HTML required')
    parser=Text();parser.feed(raw.decode('utf-8',errors='strict'));parser.close()
    return ' '.join(parser.parts)

def get_html(url):
    req=Request(url,method='GET',headers={'User-Agent':'PrivacyGuardian/0.67 (user-initiated listing assessment)','Accept':'text/html','Accept-Encoding':'identity'})
    opener=build_opener(ProxyHandler({}),NoRedirect(),HTTPSHandler(context=ssl.create_default_context()))
    try:
        with opener.open(req,timeout=10) as response:
            status=response.status
            if status!=200 or response.geturl()!=url:return status,None
            h=response.headers
            # Reject ambiguous framing and representation metadata rather than
            # letting the header parser silently select the first value.
            for name in ('Content-Type','Content-Encoding','Content-Length','Transfer-Encoding'):
                if len(h.get_all(name,[]))>1:return status,None
            if h.get_content_type()!='text/html' or h.get_content_charset() not in (None,'utf-8') or h.get('Content-Encoding','identity').lower()!='identity':return status,None
            if not h.get('Content-Type'):return status,None
            size=h.get('Content-Length')
            transfer=h.get('Transfer-Encoding')
            if transfer is not None and (size is not None or transfer.strip().lower()!='chunked'):return status,None
            if size is not None and (not size.isascii() or not size.isdecimal() or len(size)>10 or int(size)>MAX_HTML):return status,None
            raw=response.read(MAX_HTML+1)
            if not isinstance(raw,bytes) or len(raw)>MAX_HTML or (size is not None and len(raw)!=int(size)):return status,None
            return status,raw
    except HTTPError as exc:
        try:return exc.code,None
        finally:exc.close()
    except (URLError,OSError,ValueError,HTTPException):return None,None

def inspect(root,vault,registry,delivery,i,*,confirmed=False,terms_permit=False,single_record=False,transport=None,today=None):
    if confirmed is not True or terms_permit is not True or single_record is not True:
        raise ValueError('Explicit permission and known own single-record listing required')
    url,profile,guard=checked_target(root,vault,registry,delivery,i,today=today)
    status,raw=(transport or get_html)(url)
    guard()
    classify(status)  # Reject invalid transport status values.
    result={'http_status':status,'classification':'inconclusive','absence_established':False,
            'source_authenticated':False,'state_changed':False,'backend_deletion_verified':False,
            'manual_inspection_required':True}
    if status==200 and raw:
        try:
            text=extract(raw)
            flags=assess(profile,text)
            # HTML text is not proof of rendered visibility or a single-record
            # association. Never upgrade confidence or record an observation.
            result.update(flags)
            result['classification']='matching_text_hint' if flags['classification']=='corroborated_presence' else 'inconclusive'
        except (ValueError,UnicodeError):pass
    guard()
    return result
