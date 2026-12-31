"""Recover original-page candidates from reviewed browser and mailbox evidence."""
import re
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from .discovery_workbench import routes
from .exposure import active_self, listing_url
from .planning import PLANNING_ROUTES
from .search_browser import MAX_HTML

# Public search entrances. The browser owner enters the minimum needed fields.
LOOKUPS = {
    'beenverified.com': ('https://www.beenverified.com/', 'Name lookup'),
    'infotracer.com': ('https://infotracer.com/', 'Name lookup'),
    'courtcasefinder.com': ('https://courtcasefinder.com/', 'Name lookup'),
    'recordsfinder.com': ('https://recordsfinder.com/', 'Name lookup'),
    'staterecords.org': ('https://staterecords.org/', 'Name lookup'),
    'courtrecords.us': ('https://courtrecords.us/', 'Name lookup'),
    'propertychecker.com': ('https://www.propertychecker.com/', 'Owner or property lookup'),
    'ownerly.com': ('https://www.ownerly.com/', 'Property address lookup'),
}
MAX_LINKS = 25
MAX_FETCH = 50

def targets(core, vault, profile):
    """One current reviewed route per domain with a request and no matched page."""
    active_self(vault, profile)
    from .check_back import rows
    cases = rows(core, vault, profile)
    matched = {r['request']['pid'] for r in cases.values()
               if r['data'] and r['data']['confidence'] == 'high_confidence'}
    wanted = {(r['request']['kind'], r['request']['pid']) for r in cases.values()
              if r['request']['pid'] not in matched}
    return {b.domain: b for b in routes(core.registry, include_reviewed_email=True)
            if PLANNING_ROUTES.get(b.domain) in wanted}

def candidate(url, broker):
    """Reject search, account, action and token URLs. A survivor is only a lead."""
    try:
        parsed = urlsplit(url)
        if parsed.hostname not in (broker.domain, 'www.' + broker.domain):
            return None
        if parsed.query or parsed.fragment or '%' in parsed.path:
            return None
        segments = parsed.path.casefold().strip('/').split('/')
        if len(segments) < 2 or not all(re.fullmatch(r'[a-z0-9._~-]+', s) for s in segments):
            return None
        if any(re.search(r'privacy|opt.?out|confirm|verify|unsubscribe|account|signin|login|support|billing|reset|redirect|checkout|search', s) for s in segments):
            return None
        return listing_url(url, broker)
    except (TypeError, ValueError):
        return None

class Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items = []
        self.href = None
        self.label = ''
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style', 'template'):
            self.hidden += 1
        if tag == 'a' and not self.hidden:
            self.href = dict(attrs).get('href')
            self.label = ''

    def handle_data(self, data):
        if self.href and not self.hidden and len(self.label) < 1024:
            self.label += data[:1024]

    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'template') and self.hidden:
            self.hidden -= 1
        if tag == 'a' and self.href:
            if len(self.items) < 2000:
                self.items.append((self.href, self.label))
            self.href = None

def browser_candidates(raw, broker, person):
    """Inspect one owner-copied broker page, without making a web request."""
    from .discovery import normalize
    from .self_search import _name_shown
    if not isinstance(raw, bytes) or len(raw) > MAX_HTML:
        raise ValueError('Copy a results page in your browser first.')
    source = re.search(rb'^SourceURL:(\S+)', raw[:8192], re.M)
    base = source[1].decode('utf8') if source else ''
    parsed = urlsplit(base)
    if (parsed.hostname not in (broker.domain, 'www.' + broker.domain)
            or parsed.scheme != 'https' or parsed.username or parsed.password or parsed.port not in (None, 443)):
        raise ValueError('The copied page is outside the selected site.')
    links = Links()
    links.feed(raw.decode('utf8', errors='replace'))
    found = {}
    for href, label in links.items:
        url = candidate(urljoin(base, href), broker)
        if url and _name_shown(person, normalize(label+' '+urlsplit(url).path.replace('-', ' '))):
            found[url] = 'Copied broker page'
    return list(found.items())[:MAX_LINKS]

def mailbox_candidates(core, vault, profile, *, mail_factory=None, refresh_google=None):
    """Read recent correlated broker replies. Never follow an email link."""
    from datetime import datetime, timezone
    from .inbox_auto import _fetch, _links, sender_authenticated
    from .mail_evidence import scan
    from .mail_transport import connect
    from .oauth_sessions import token_for_review
    from .oauth_store import OAuthStore
    from .replies import correlate
    from .outbound import PROCEDURES

    brokers = targets(core, vault, profile)
    person = active_self(vault, profile)
    def guard():
        vault.require_external_actions()
        if active_self(vault, profile) != person:
            raise ValueError('Profile changed. Reopen discovery.')
    guard()
    records = {r['id']: r for r in core.delivery.list() if r['profile_id'] == profile}
    addr, token = token_for_review(OAuthStore(core.root, vault), 'gmail', confirmed=True,
                                   refresh_google=refresh_google)
    found = {}
    with connect('gmail', addr, token, mail_factory) as connection:
        replies = scan(connection, core.delivery, vault, addr, datetime.now(timezone.utc), guard)
        unreadable = 0
        for reply in reversed(replies[-MAX_FETCH:]):
            guard()
            record = records.get(reply.get('request_id'))
            if not record or reply.get('review_only'):
                continue
            proc = PROCEDURES[record['procedure_id']]
            broker = brokers.get(proc['target'])
            if not broker:
                continue
            try:
                raw = _fetch(connection, reply['uid'])
            except ValueError:
                unreadable += 1
                continue
            message = BytesParser(policy=policy.default).parsebytes(raw)
            headers = re.split(rb'\r?\n\r?\n', raw, maxsplit=1)[0]
            if len(headers) > 32768 or correlate(headers, core.delivery).get('request_id') != record['id']:
                continue
            if not sender_authenticated(message, proc['sender_domain']):
                continue
            for link in _links(message):
                url = candidate(link, broker)
                if url and len(found) < MAX_LINKS:
                    found[url] = broker.domain
    guard()
    return {'sites': len(brokers), 'candidates': list(found.items()), 'unreadable': unreadable}
