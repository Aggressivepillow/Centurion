"""Restricted IPv4 HTTPS HEAD transport for a future scheduled worker.

Not wired to any scheduler. The caller must independently authorize each request.
"""
import ipaddress
import re
import socket
import ssl
from http.client import HTTPSConnection, HTTPException
from urllib.parse import urlsplit
from .exposure import listing_url

def public_ipv4(value):
    try:
        addr=ipaddress.IPv4Address(value)
    except (ValueError,TypeError):raise ValueError('Invalid IPv4 destination') from None
    if (not addr.is_global or addr.is_multicast or addr.is_reserved
        or addr.is_loopback or addr.is_link_local or addr.is_unspecified
        or addr in ipaddress.IPv4Network('192.0.0.0/24')):
        raise ValueError('Non-public IPv4 destination')
    return str(addr)

def resolve_target(url,broker,hosts,*,resolver=None):
    """Validate all returned IPv4 records and select one numeric endpoint."""
    broker.validate()
    if listing_url(url,broker)!=url:raise ValueError('Exact canonical listing required')
    parts=urlsplit(url)
    if (type(hosts) is not tuple or not hosts
        or not set(hosts)<={broker.domain,'www.'+broker.domain}
        or parts.hostname not in hosts
        or not re.fullmatch(r'[a-z0-9-]+(?:\.[a-z0-9-]+)+',parts.hostname)
        or not any(c.isalpha() for c in parts.hostname)
        or parts.query  # only the path is requested, so a query-based listing would be read as the wrong page
        or not parts.path.isascii()):
        raise ValueError('Unsupported listing destination')
    records=(resolver or socket.getaddrinfo)(parts.hostname,443,socket.AF_INET,socket.SOCK_STREAM,socket.IPPROTO_TCP)
    if not records or len(records)>64:raise ValueError('Unsupported DNS response')
    addresses=[]
    for family,kind,protocol,_,endpoint in records:
        if (family!=socket.AF_INET or kind!=socket.SOCK_STREAM or protocol!=socket.IPPROTO_TCP
            or not isinstance(endpoint,tuple) or len(endpoint)!=2 or endpoint[1]!=443):
            raise ValueError('Unexpected DNS endpoint')
        addresses.append(public_ipv4(endpoint[0]))
    return parts.hostname,parts.path,addresses[0]

class PinnedHTTPS(HTTPSConnection):
    """Connect directly to a validated numeric IPv4 address; retain TLS SNI."""
    def __init__(self,host,address):
        self.address=public_ipv4(address)
        super().__init__(host,port=443,timeout=10,context=ssl.create_default_context())

    def connect(self):
        raw=socket.socket(socket.AF_INET,socket.SOCK_STREAM,socket.IPPROTO_TCP)
        try:
            raw.settimeout(self.timeout)
            raw.connect((self.address,443))
            self.sock=self._context.wrap_socket(raw,server_hostname=self.host)
        except BaseException:
            raw.close()
            raise

def head_once(url,broker,hosts,*,guard,resolver=None):
    """One HEAD status hint, no redirects, proxies, credentials, body or retry.

    The guard must recheck current authorization and reservation validity.
    Authorization failures propagate rather than becoming network hints.
    """
    if not callable(guard):raise ValueError('Fresh authorization guard required')
    guard()
    try:
        host,path,address=resolve_target(url,broker,hosts,resolver=resolver)
    except OSError:return None
    guard()
    conn=PinnedHTTPS(host,address)
    try:
        try:conn.connect()
        except (OSError,HTTPException):return None
        guard()
        try:
            conn.request('HEAD',path,headers={'Host':host,'User-Agent':'PrivacyGuardian (scheduled status hint)','Accept':'text/html','Connection':'close'})
            response=conn.getresponse()
            try:return response.status
            finally:response.close()
        except (OSError,HTTPException):return None
    finally:conn.close()
