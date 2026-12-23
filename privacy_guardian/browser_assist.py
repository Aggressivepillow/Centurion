"""Explicit user-initiated browser handoff; no form submission, data injection or CAPTCHA bypass."""
from datetime import date
from urllib.parse import urlsplit
import webbrowser
from .operations import PROCEDURES

# Separate exact-host allowlist for outbound browser handoffs. Third-party
# portals are deliberately permitted only for their reviewed procedure.
FORM_HOSTS={
    'syncme-remove-info':'sync.me',
    'adstra-privacy':'privacy.adstradata.com',
    "datonics-privacy":"www.datonics.com",
    "lotame-privacy":"legal.epsilon.com",
    "stirista-privacy":"unsubscribe.stirista.com",
    "versium-optout":"versium.com",
    "leadpost-privacy":"app.leadpost.com",

    'fastbackgroundcheck-optout':'www.fastbackgroundcheck.com',
    'inmar-consumer-privacy':'inmar.bigidprivacy.cloud',
    'equifax-consumer-privacy':'www.equifax.com',
    'comscore-data-rights':'www.comscore.com',
    'experian-consumer-privacy':'consumerprivacy.experian.com',
    'lusha-contact-optout':'www.lusha.com',
    'seamless-privacy':'preferences.seamless.ai',
    'lexisnexis-marketing':'consumer.risk.lexisnexis.com',
    'lexisnexis-state':'consumer.risk.lexisnexis.com',
    'data-axle-privacy':'www.data-axle.com',
    'epsilon-privacy':'legal.epsilon.com',
    'epsilon-dms':'www.epsilon.com',
    'peopleconnect-suppression':'suppression.peopleconnect.us',
    'pdl-sale-optout':'www.peopledatalabs.com',
    'pdl-privacy':'privacy.peopledatalabs.com',
    'acxiom-us-privacy':'enterpriseot-privacy.my.onetrust.com',
    'liveramp-us-optout':'liveramp.com',
    'atdata-optout':'instantdata.atdata.com',
    'transunion-privacy':'www.transunion.com',
}

from .expanded_routes import ASSISTED, MANUAL_FORMS
REVIEWED_FORMS = {**ASSISTED, **MANUAL_FORMS}
FORM_HOSTS.update({pid:urlsplit(url).hostname for pid,(_,url,_) in REVIEWED_FORMS.items()})

# A reviewed public routing selector, never a dynamic or profile-derived query or fragment.
FIXED_QUERY_URLS={'absolutepeoplesearch-optout':'https://absolutepeoplesearch.com/public.php?funct=optout',
    'adstra-privacy':'https://privacy.adstradata.com/?multibrand-group=adstra-llc',
    'inmar-consumer-privacy':'https://inmar.bigidprivacy.cloud/consumer/#/N13fbJBDTu/1'}

def reviewed_url(procedure_id,today=None):
    p=PROCEDURES.get(procedure_id)
    if not p: raise ValueError('Unknown reviewed procedure')
    today=today or date.today()
    age=(today-date.fromisoformat(p['reviewed'])).days
    if not 0<=age<=90: raise ValueError('Procedure requires revalidation before browser handoff')
    url=p['form']
    if not isinstance(url,str) or len(url)>2048 or not url.isascii() or any(ord(c)<33 or ord(c)==127 for c in url) or '\\' in url:
        raise ValueError('Invalid reviewed destination')
    if procedure_id in REVIEWED_FORMS and url!=REVIEWED_FORMS[procedure_id][1]:raise ValueError('Changed supervised destination')
    parsed=urlsplit(url)
    host=FORM_HOSTS.get(procedure_id)
    fixed=FIXED_QUERY_URLS.get(procedure_id)
    if fixed is not None and url!=fixed:raise ValueError('Invalid fixed portal destination')
    if (not host or parsed.scheme!='https' or parsed.hostname!=host
        or parsed.netloc not in (host,host+':443') or ((parsed.query or parsed.fragment) and fixed is None)):
        raise ValueError('Invalid reviewed destination')

    return url

def open_procedure(procedure_id,*,confirmed=False,opener=None,today=None):
    if confirmed is not True: raise ValueError('Explicit user approval to open official form required')
    url=reviewed_url(procedure_id,today)
    return bool((opener or webbrowser.open)(url))
