"""Explicit user-initiated browser handoff; no form submission, data injection or CAPTCHA bypass."""
from datetime import date
from urllib.parse import urlsplit
import webbrowser
from .operations import PROCEDURES

def reviewed_url(procedure_id,today=None):
    p=PROCEDURES.get(procedure_id)
    if not p: raise ValueError('Unknown reviewed procedure')
    today=today or date.today()
    age=(today-date.fromisoformat(p['reviewed'])).days
    if not 0<=age<=90: raise ValueError('Procedure requires revalidation before browser handoff')
    url=p['form']
    parsed=urlsplit(url)
    if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password or parsed.port not in (None,443):
        raise ValueError('Invalid reviewed destination')
    return url

def open_procedure(procedure_id,*,confirmed=False,opener=None,today=None):
    if not confirmed: raise ValueError('Explicit user approval to open official form required')
    url=reviewed_url(procedure_id,today)
    return bool((opener or webbrowser.open)(url))
