"""Supervised email-only opt-out form prefill. No automated submission or CAPTCHA interaction."""
from urllib.parse import urlsplit
from .browser_assist import reviewed_url
from importlib.util import find_spec

def available():
    return find_spec('playwright') is not None

PROCEDURE='epsilon-dms'
SUPPORTED={'epsilon-dms':'Epsilon DMS','pdl-sale-optout':'People Data Labs sale/sharing opt-out','peopleconnect-suppression':'PeopleConnect suppression','atdata-optout':'AtData privacy opt-out'}

def target(procedure_id,today=None):
    if procedure_id not in SUPPORTED:raise ValueError('No supported prefill adapter; complete manually')
    return reviewed_url(procedure_id,today)
def same_page(actual,expected):
    try:
        a,b=urlsplit(actual),urlsplit(expected)
        return (a.scheme=='https' and a.hostname==b.hostname and a.port in (None,443)
                and not a.username and not a.password and a.path.rstrip('/')==b.path.rstrip('/')
                and not a.query and not a.fragment)
    except ValueError: return False

def select_email(profile,index=0):
    if profile.get('authorization')!='self':
        raise ValueError('Initial assisted browser pilot is self-profile only')
    emails=profile['attributes'].get('emails',[])
    if isinstance(emails,str): emails=[emails]
    if type(index) is not int or not 0<=index<len(emails): raise ValueError('Select valid email index')
    email=emails[index]
    if not isinstance(email,str) or len(email)>254 or email.count('@')!=1 or any(c.isspace() or not c.isprintable() for c in email):
        raise ValueError('Invalid profile email')
    return email

def prefill(page,expected,email,*,confirmed=False):
    if not confirmed or not same_page(page.url,expected):
        raise ValueError('Explicit approval and exact reviewed form required')
    # Fail closed if site changes or has more than one visible email input.
    inputs=page.locator('input[type="email"]:visible')
    if inputs.count()!=1: raise ValueError('Email field not uniquely identified; complete manually')
    field=inputs.first
    if not field.is_editable() or field.input_value():
        raise ValueError('Email field not empty/editable; complete manually')
    if not same_page(page.url,expected): raise ValueError('Page changed')
    field.fill(email,timeout=5000)
    return 'prefilled_not_submitted'

def session(vault,profile_id,email_index=0,*,approved=False,confirm=None,today=None,procedure_id=PROCEDURE,finish=None,channel=None,playwright_factory=None):
    if not approved: raise ValueError('Explicit browser session approval required')
    vault.require_external_actions()
    url=target(procedure_id,today)
    select_email(vault.get(profile_id),email_index)  # validate before opening browser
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
                page.goto(url,wait_until='domcontentloaded',timeout=30000)
                if not same_page(page.url,url): raise ValueError('Unexpected redirect; use normal browser manually')
                email=select_email(vault.get(profile_id),email_index)
                # Prompt immediately before entering email; script never presses submit.
                if not confirm or not confirm(email): return 'cancelled'
                # Recheck consent after operator confirmation.
                current=select_email(vault.get(profile_id),email_index)
                if current!=email: raise ValueError('Profile changed; restart session')
                vault.require_external_actions()
                if target(procedure_id,today)!=url:raise ValueError('Procedure changed')
                result=prefill(page,url,email,confirmed=True)
                if finish is not None:finish()
                else:
                    print('Email entered into the reviewed form. Review, submit and verify yourself. No submission has been recorded.')
                    input('Press Enter here after finishing the browser session: ')
                return result
            finally: context.close()
        finally: browser.close()
