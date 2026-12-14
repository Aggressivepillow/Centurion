"""Optional access gate for demo dashboard. No user identity or vault access."""
import hmac
import base64

def authorized(header,token):
    if not isinstance(token,str) or len(token)<32 or len(token)>256 or not token.isascii(): return False
    if not isinstance(header,str) or len(header)>1024 or not header.startswith('Basic '): return False
    try:
        decoded=base64.b64decode(header[6:],validate=True)
        return hmac.compare_digest(decoded,b'guardian:'+token.encode('ascii'))
    except (ValueError,UnicodeError): return False

def validate_token(token):
    if token and (len(token)<32 or len(token)>256 or not token.isascii() or any(ord(c)<33 or ord(c)>126 for c in token)):
        raise ValueError('PG_DASHBOARD_TOKEN must be 32–256 printable non-space ASCII characters')
