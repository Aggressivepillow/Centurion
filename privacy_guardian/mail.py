"""Offline, bounded broker email analysis. No network, link execution or message sending."""
from dataclasses import dataclass
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses
from html.parser import HTMLParser
from urllib.parse import urlsplit
import re

MAX_MESSAGE=512*1024
MAX_TEXT=40000

class Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.urls=[]
    def handle_starttag(self,tag,attrs):
        if tag=='a':
            self.urls.extend(v for k,v in attrs if k=='href' and v)

@dataclass(frozen=True)
class MailPolicy:
    sender: str
    confirmation_host: str
    confirmation_path: str
    # Explicit, independently reviewed exact host and path prefix; no generic URL following.
    def permits(self,url):
        try:
            p=urlsplit(url)
            return (len(url)<=2048 and not any(ord(c)<33 or ord(c)==127 for c in url)
                    and '\\' not in url and p.scheme=='https'
                    and p.hostname==self.confirmation_host and p.port in (None,443)
                    and not p.username and not p.password and not p.fragment
                    and self.confirmation_path.startswith('/')
                    and self.confirmation_path!='/' and '%' not in p.path
                    and not any(x in ('.','..') for x in p.path.split('/'))
                    and (p.path==self.confirmation_path or p.path.startswith(self.confirmation_path.rstrip('/')+'/')))
        except ValueError:
            return False

@dataclass(frozen=True)
class Assessment:
    classification: str
    review_required: bool=True
    eligible_links: tuple=()
    # A broker claim is never independent proof of public listing absence.

def assess(raw,rule,*,transport_authenticated=False,case_correlated=False):
    """Authentication and case correlation must be supplied by a trusted future transport.
    Message headers cannot set these flags. No output authorizes automated navigation."""
    if not isinstance(raw,bytes) or len(raw)>MAX_MESSAGE:
        return Assessment('invalid_message')
    try:
        message=BytesParser(policy=policy.default).parsebytes(raw)
        senders=getaddresses(message.get_all('from',[]))
        if len(senders)!=1 or senders[0][1].casefold()!=rule.sender.casefold():
            return Assessment('untrusted_sender')
        if not transport_authenticated or not case_correlated:
            return Assessment('unverified_message')
        text=[]
        links=[]
        size=0
        for part in message.walk():
            if part.is_multipart() or part.get_content_disposition()=='attachment': continue
            kind=part.get_content_type()
            if kind not in ('text/plain','text/html'): continue
            body=part.get_content()
            size+=len(body)
            if size>MAX_TEXT: return Assessment('invalid_message')
            if kind=='text/plain':
                text.append(body)
                links.extend(re.findall(r'https://[^\s<>"]+',body))
            else:
                # HTML-only content is not trusted for classifying a response.
                parser=Links()
                parser.feed(body)
                links.extend(parser.urls)
        content=' '.join([' '.join(str(message.get('subject','')).casefold().split()),*text]).casefold()
        flags=[]
        if any(x in content for x in ('verify your email','confirm your request','confirmation required')):
            flags.append('confirmation_required')
        if any(x in content for x in ('unable to process','request denied','request rejected','cannot complete')):
            flags.append('rejected')
        if any(x in content for x in ('additional information required','provide additional information','identity verification required')):
            flags.append('information_required')
        if any(x in content for x in ('request completed','your information has been removed','deletion completed')):
            flags.append('broker_claimed_completion')
        if any(x in content for x in ('request received','request is being processed')):
            flags.append('acknowledged')
        classification=flags[0] if len(flags)==1 else 'ambiguous' if flags else 'unclassified'
        eligible=tuple(dict.fromkeys(x for x in links if rule.permits(x)))[:5] if classification=='confirmation_required' else ()
        return Assessment(classification,True,eligible)
    except (ValueError,TypeError,LookupError,UnicodeError):
        return Assessment('invalid_message')
