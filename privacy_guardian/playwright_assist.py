"""Supervised opt-out form prefill and, since roadmap Phase 3 (owner-approved December 19, 2026), opt-in one-click
submission for the same reviewed forms. Never touches a CAPTCHA, login, identity or code check: those hand the visible
browser to the owner."""
import re
from urllib.parse import urlsplit
from .browser_assist import reviewed_url
from importlib.util import find_spec

def available():
    return find_spec('playwright') is not None

PROCEDURE='epsilon-dms'
SUPPORTED={'epsilon-dms':'Epsilon DMS','pdl-sale-optout':'People Data Labs sale/sharing opt-out','peopleconnect-suppression':'PeopleConnect suppression','atdata-optout':'AtData privacy opt-out'}

from .expanded_routes import ASSISTED
PREFILL={**SUPPORTED,**{pid:row[0] for pid,row in ASSISTED.items()}}

def target(procedure_id,today=None):
    if procedure_id not in PREFILL:raise ValueError('No supported prefill adapter; complete manually')
    return reviewed_url(procedure_id,today)
def same_page(actual,expected):
    try:
        a,b=urlsplit(actual),urlsplit(expected)
        return (a.scheme=='https' and a.hostname==b.hostname and a.port in (None,443)
                and a.netloc in (b.hostname,b.hostname+':443') and a.path.rstrip('/')==b.path.rstrip('/')
                and not a.query and not a.fragment)
    except ValueError: return False

# Inspect the selected DOM element, not an arbitrary text label. A conventional
# HTTPS same-origin POST form is required; GET can expose identifiers in URLs.
# This is a conservative hint, not a guarantee about site JavaScript.
FIELD_FORM="""el => {
    const form = el.form;
    if (!form || el.ownerDocument !== document || !el.isConnected) return null;
    return {action: form.action, method: form.method, target: form.target,
            overrides: Array.from(form.elements).some(e =>
                e.hasAttribute('formaction') || e.hasAttribute('formmethod') ||
                e.hasAttribute('formtarget'))};
}"""

def _checked_action(field,expected):
    try:
        info=field.evaluate(FIELD_FORM,timeout=5000)
        if not isinstance(info,dict) or info.get('method','').lower()!='post' or info.get('target') not in ('','_self') or info.get('overrides') is not False:return False
        action=info.get('action')
        if not isinstance(action,str) or not action.isascii() or any(ord(c)<33 or ord(c)==127 for c in action) or '\\' in action:return False
        a,b=urlsplit(action),urlsplit(expected)
        if (a.scheme=='https' and a.hostname==b.hostname and a.netloc in (b.hostname,b.hostname+':443')
                and not a.query and not a.fragment and a.path):return action
    except (ValueError,TypeError,AttributeError):return False

def safe_field_form(field,expected):
    return bool(_checked_action(field,expected))

def validate_email(email):
    if not isinstance(email,str) or not 1<=len(email)<=254 or email.count('@')!=1 or any(c.isspace() or not c.isprintable() for c in email):
        raise ValueError('Invalid profile email')
    local,domain=email.split('@')
    if not local or not domain:raise ValueError('Invalid profile email')
    return email

def select_email(profile,index=0):
    if profile.get('authorization')!='self':
        raise ValueError('Initial assisted browser pilot is self-profile only')
    emails=profile['attributes'].get('emails',[])
    if isinstance(emails,str): emails=[emails]
    if not isinstance(emails,list) or type(index) is not int or not 0<=index<len(emails): raise ValueError('Select valid email index')
    return validate_email(emails[index])

def prefill(page,expected,email,*,confirmed=False,guard=None):
    if confirmed is not True or not same_page(page.url,expected):
        raise ValueError('Explicit approval and exact reviewed form required')
    validate_email(email)
    # Fail closed if site changes or has more than one visible email input.
    inputs=page.locator('input[type="email"]:visible')
    if inputs.count()!=1: raise ValueError('Email field not uniquely identified; complete manually')
    # Keep the strict locator rather than selecting .first: a newly inserted
    # second matching input must make the fill fail, not select by position.
    field=inputs
    if not field.is_editable() or field.input_value() or not safe_field_form(field,expected):
        raise ValueError('Email field not empty/editable; complete manually')
    if guard is not None:guard()
    if not same_page(page.url,expected) or inputs.count()!=1 or not field.is_editable() or field.input_value() or not safe_field_form(field,expected): raise ValueError('Page or email field changed')
    if guard is not None:guard()
    if not same_page(page.url,expected) or not safe_field_form(field,expected):raise ValueError('Page or form changed')
    if guard is not None:guard()
    field.fill(email,timeout=5000)
    return 'prefilled_not_submitted'

def select_name(profile):
    if profile.get('authorization')!='self':raise ValueError('Active self profile required')
    name=profile['attributes'].get('legal_name')
    if isinstance(name,list) and len(name)==1:name=name[0]
    if not isinstance(name,str) or not name.strip() or len(name)>200 or any(not c.isprintable() for c in name):
        raise ValueError('A single valid legal name is required')
    return name

def prefill_name(page,expected,name,*,confirm,guard=None):
    """Optional full-name field; never guess labels or split a legal name."""
    if not callable(confirm) or not isinstance(name,str) or not name.strip() or len(name)>200 or any(not c.isprintable() for c in name):
        raise ValueError('Valid name and explicit disclosure callback required')
    if guard is not None:guard()
    if not same_page(page.url,expected):raise ValueError('Page changed')
    field=page.locator('input[type="text"][autocomplete="name"]:visible')
    if field.count()!=1 or not field.is_editable() or field.input_value() or not safe_field_form(field,expected):
        return False
    if confirm(name) is not True:return False
    if guard is not None:guard()
    if not same_page(page.url,expected) or field.count()!=1 or not field.is_editable() or field.input_value() or not safe_field_form(field,expected):
        return False
    if guard is not None:guard()
    if not same_page(page.url,expected) or not safe_field_form(field,expected):raise ValueError('Page or form changed')
    if guard is not None:guard()
    field.fill(name,timeout=5000)
    return True

# Phase 3: one-click submission. Detection is conservative: any sign of a challenge stops before the click.
CHALLENGE=('iframe[src*="recaptcha"], iframe[src*="hcaptcha"], iframe[src*="challenges.cloudflare.com"], iframe[src*="arkoselabs"], '
           '.g-recaptcha, .h-captcha, .cf-turnstile, [data-sitekey], input[type="password"], input[autocomplete="one-time-code"]')
# Inspect the email field's own form: native validity (required fields, checkboxes, selects the owner must choose)
# and the submit controls that belong to it (including buttons outside it that name it with form=).
SUBMIT_INFO="""el => {
    const form = el.form;
    if (!form) return null;
    const visible = e => !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length) && getComputedStyle(e).visibility !== 'hidden';
    const submits = Array.from(form.elements).filter(e =>
        (e.tagName === 'BUTTON' && (e.getAttribute('type') || 'submit').toLowerCase() === 'submit') ||
        (e.tagName === 'INPUT' && ['submit', 'image'].includes((e.type || '').toLowerCase())));
    const shown = submits.filter(e => visible(e) && !e.disabled);
    return {valid: form.checkValidity(), submits: submits.length, shown: shown.length};
}"""
SUBMIT_CONTROL='xpath=ancestor::form[1]//*[(self::button and (not(@type) or translate(@type,"SUBMIT","submit")="submit")) or (self::input and (translate(@type,"SUBMIT","submit")="submit" or translate(@type,"IMAGE","image")="image"))]'
# A click alone is not an acknowledgement. Prefer handing off unfamiliar wording.
RECEIPT=re.compile(r"(?:^|[.!?]\s+)(?:your (?:opt[- ]out )?request (?:was|has been) (?:successfully )?(?:received|submitted)|we (?:received|have received) your (?:opt[- ]out )?request)[.!]?(?:\s|$)")
EMAIL_STEP=re.compile(r"(?:^|[.!?]\s+)(?:please )?(?:check your (?:email|inbox) (?:to confirm|to verify|for a confirmation)|(?:verify|confirm) your email to (?:finish|complete|continue))\b")
FAILURE=re.compile(r"\b(?:error|errors|fail\w*|invalid|unable|not|cannot|couldn.t|wasn.t|denied|rejected|try again|something went wrong)\b")
SUBMITTED=('submitted','submitted_check_email')

def challenge_present(page):
    try:return page.locator(CHALLENGE).count()>0
    except Exception:return True  # cannot tell: treat as a challenge

def submit_form(page,expected,*,guard=None):
    """Click once. Ambiguous results after a click require owner review, just like challenges."""
    field=page.locator('input[type="email"]:visible')
    if field.count()!=1 or not field.input_value() or not same_page(page.url,expected) or not safe_field_form(field,expected):
        return 'handed_over_changed_page'
    if challenge_present(page):return 'handed_over_challenge'
    try:info=field.evaluate(SUBMIT_INFO,timeout=5000)
    except Exception:info=None
    if not isinstance(info,dict):return 'handed_over_changed_page'
    if info.get('valid') is not True:return 'handed_over_incomplete'
    if info.get('submits')!=1 or info.get('shown')!=1:return 'handed_over_no_single_submit'
    button=field.locator(SUBMIT_CONTROL)
    if button.count()!=1:return 'handed_over_no_single_submit'
    if guard is not None:guard()
    if not same_page(page.url,expected) or challenge_present(page):return 'handed_over_changed_page'
    action=_checked_action(field,expected)
    if not action:return 'handed_over_changed_page'
    navigations=[]
    def capture(response):
        request=response.request
        if request.is_navigation_request() and request.frame==page.main_frame:
            navigations.append((request.method,response.url,response.status))
    uncertain='handed_over_unconfirmed'
    page.on('response',capture)
    try:
        button.click(timeout=10000)
        page.wait_for_load_state('domcontentloaded',timeout=30000)
        page.wait_for_timeout(2000)
        if challenge_present(page):return 'handed_over_challenge_after_click'
        if len(navigations)!=1:return uncertain
        method,url,status=navigations[0]
        if method!='POST' or not 200<=status<300 or url!=action or page.url!=action:return uncertain
        if page.locator('input[type="email"]:visible').count():return uncertain
        body=page.locator('body').inner_text(timeout=5000)
        if len(body)>20000:return uncertain
        text=' '.join(body.casefold().split())
    except Exception:
        # A timeout can happen after the request left the browser. Never retry here.
        return uncertain
    finally:
        page.remove_listener('response',capture)
    if FAILURE.search(text):return uncertain
    if EMAIL_STEP.search(text):return 'submitted_check_email'
    return 'submitted' if RECEIPT.search(text) else uncertain

def session(vault,profile_id,email_index=0,*,approved=False,confirm=None,confirm_name=None,today=None,procedure_id=PROCEDURE,finish=None,channel=None,playwright_factory=None,submit=False,handover=None):
    if approved is not True or not callable(confirm): raise ValueError('Explicit browser session and disclosure approval required')
    if submit and not callable(handover):raise ValueError('A hand-over callback is required for one-click submission')
    if submit and procedure_id not in SUPPORTED:raise ValueError('Supervised prefill only')
    vault.require_external_actions()
    url=target(procedure_id,today)
    profile=vault.get(profile_id)
    email=select_email(profile,email_index)  # validate before opening browser
    if confirm_name is not None and (procedure_id!='pdl-sale-optout' or not callable(confirm_name)):
        raise ValueError('Optional full-name assistance is limited to the documented PDL procedure')
    name=None
    if confirm_name is not None:
        try:name=select_name(profile)
        except ValueError:pass # leave name for manual completion
    def guard():
        vault.require_external_actions()
        if vault.get(profile_id)!=profile or target(procedure_id,today)!=url:raise ValueError('Profile or procedure changed')
    if channel not in (None,'msedge'):raise ValueError('Unsupported browser channel')
    if playwright_factory is None:
        from playwright.sync_api import sync_playwright
        playwright_factory=sync_playwright
    options={'headless':False,'chromium_sandbox':True}
    if channel is not None:options['channel']=channel
    with playwright_factory() as p:
        browser=p.chromium.launch(**options)
        try:
            context=browser.new_context(accept_downloads=False,service_workers='block')
            try:
                page=context.new_page()
                guard()
                page.goto(url,wait_until='domcontentloaded',timeout=30000)
                if not same_page(page.url,url): raise ValueError('Unexpected redirect; use normal browser manually')
                guard()
                if procedure_id in ASSISTED and challenge_present(page):raise ValueError('Verification required. Complete manually.')
                if confirm(email) is not True: return 'cancelled'
                guard()
                if procedure_id in ASSISTED and challenge_present(page):raise ValueError('Verification required. Complete manually.')
                result=prefill(page,url,email,confirmed=True,guard=guard)
                if name is not None and prefill_name(page,url,name,confirm=confirm_name,guard=guard):
                    result='prefilled_email_and_name_not_submitted'
                if submit:
                    outcome=submit_form(page,url,guard=guard)
                    if outcome not in SUBMITTED:handover(outcome)  # visible browser stays open until the owner is done
                    return outcome
                if finish is not None:finish()
                else:
                    print('Approved fields entered into the reviewed form. Complete any remaining fields, review, submit and verify yourself. No submission has been recorded.')
                    input('Press Enter here after finishing the browser session: ')
                return result
            finally: context.close()
        finally: browser.close()
