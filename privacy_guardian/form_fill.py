"""Fill in the ordinary boxes of a reviewed opt-out form in a visible browser. The owner checks it, does any human check and
sends it: nothing here clicks, ticks, uploads or submits.

A box is recognised by its own label on the page at that moment, never by position or a stored selector. If the page no longer
has every box recorded for the form in READY, nothing at all is entered.
"""
import re
from .browser_assist import reviewed_url
from .playwright_assist import same_page,validate_email,safe_field_form

# Forms whose boxes find() matched on the live site. Pages were read only: nothing was typed or sent. Add one only after the same check.
# The boxes can be fewer than by_hand.ASKS when the site shows the rest later or asks for one of them twice.
CHECKED='2027-01-01'  # the newest check; docs/form-fill.md says which forms were checked when
_FULL=('name','email','street','city','state','zip')
_ARRESTS=('alabama alaska arkansas california colorado fl georgia hawaii illinois iowa kansas kentucky louisiana maine michigan minnesota missouri '
          'montana ms nebraska nevada nh nj nm ny pennsylvania ri sc tennessee texas utah washington wisconsin wv wyoming').split()
_REMOVE_MINE=('backgroundcheckers checksecrets mugshotlook peoplesearch123 peoplesearcher peoplesearchusa personsearchers privaterecords '
              'privatereports publicsearcher sealedrecords secretinfo truthrecord weinform').split()
READY={
    'data-axle-privacy':(*_FULL,'phone'),'tracerfy-privacy':('name','street','city','state'),
    **dict.fromkeys(('quickpublicrecords-assisted','searchpublicrecords-privacy','publicinfoservices-deletion','publicdatacheck-assisted',
                     'kidslivesafe-privacy'),('name','city','state','zip')),
    **dict.fromkeys(('dataline-optout','idatabasesolutions-optout','leadpost-privacy','idm-optout','webbula-optout','simiocloud-optout',
                     'nfocus-optout','usrecords-request','uswarrants-request','onpointdatastrategy-assisted','deepsync-optout'),_FULL),
    **dict.fromkeys(('agedsolarleads-assisted','statara-deletion','xcelerated-optout','telephonelists-optout','bigdbm-assisted'),(*_FULL,'phone')),
    **dict.fromkeys((s+'arrests-request' for s in _ARRESTS),_FULL),
    **dict.fromkeys(('virginiaarrests-request','l2data-optout'),('name','street','city','state','zip')),
    **dict.fromkeys((s+'-privacy' for s in _REMOVE_MINE),('name','email','city','state','zip')),
    **dict.fromkeys(('heartbeat-optout','homeownersmarketingservices-removal','swordfish-removal','wiza-directory','findem-privacy','aeroleads-removal'),('name','email')),
    **dict.fromkeys(('atdata-optout','contactout-removal','statsocial-optout'),('email',)),'m1data-optout':('name',),
    'rooftopdigital-optout':('name','email','state'),
}
# Forms that stay hidden until the owner picks something on the page. Centurion never clicks it: session() waits for the owner.
CHOICE=dict.fromkeys((s+'-privacy' for s in _REMOVE_MINE),'pick Remove My Information')

NAMES={
    'first':'first|first name|consumer first name|your first name|legal first name|given name',
    'last':'last|last name|consumer last name|your last name|legal last name|surname|family name',
    'name':'name|full name|your name|your full name|full legal name|legal name|first and last name',
    'email':'email|e mail|email address|e mail address|your email|your email address|enter email|enter your email|consumer email email',
    'again':'confirm email|confirm email address|confirm your email',  # filled with the same address when the form has it
    'street':'address|street|street address|address line 1|street address line 1|mailing address|home address|address 1|your address|your street address',
    'city':'city|city town|town city|your city',
    'state':'state|state province|state region|state or region|state of residence|state province region|your state|us state',
    'zip':'zip|zip code|zipcode|postal code|zip postal code|zip code postal code|postal zip code|5 digit zip code|zip postal|your zip code',
    'phone':'phone|phone number|telephone|telephone number|your phone number|mobile phone|mobile number|cell phone|your phone',
}
KINDS={text:code for code,texts in NAMES.items() for text in texts.split('|')}
AUTO={'given-name':'first','family-name':'last','name':'name','email':'email','street-address':'street','address-line1':'street',
      'address-level2':'city','address-level1':'state','postal-code':'zip','tel':'phone','tel-national':'phone'}
TYPES={'text','email','tel','number','search',''}
STATES=dict(p.split(':') for p in ('AL:Alabama|AK:Alaska|AZ:Arizona|AR:Arkansas|CA:California|CO:Colorado|CT:Connecticut|DE:Delaware|'
    'DC:District of Columbia|FL:Florida|GA:Georgia|HI:Hawaii|ID:Idaho|IL:Illinois|IN:Indiana|IA:Iowa|KS:Kansas|KY:Kentucky|LA:Louisiana|'
    'ME:Maine|MD:Maryland|MA:Massachusetts|MI:Michigan|MN:Minnesota|MS:Mississippi|MO:Missouri|MT:Montana|NE:Nebraska|NV:Nevada|'
    'NH:New Hampshire|NJ:New Jersey|NM:New Mexico|NY:New York|NC:North Carolina|ND:North Dakota|OH:Ohio|OK:Oklahoma|OR:Oregon|'
    'PA:Pennsylvania|RI:Rhode Island|SC:South Carolina|SD:South Dakota|TN:Tennessee|TX:Texas|UT:Utah|VT:Vermont|VA:Virginia|'
    'WA:Washington|WV:West Virginia|WI:Wisconsin|WY:Wyoming').split('|'))
# Read-only. Off-screen, transparent and tiny boxes are traps for robots, so they count as not visible.
DESCRIBE="""el => {
    const box = el.getBoundingClientRect(), css = getComputedStyle(el);
    const ids = (el.getAttribute('aria-labelledby') || '').split(/\\s+/).filter(Boolean);
    const text = n => n ? (n.innerText || '') : '';
    // A label wrapped round a list also contains the list's choices, which are not part of its wording.
    const own = n => { const c = n.cloneNode(true); c.querySelectorAll('select,script,style').forEach(x => x.remove()); return c.textContent; };
    const label = Array.from(el.labels || []).map(own).join(' ').trim() || (el.getAttribute('aria-label') || '').trim() ||
        ids.map(i => text(document.getElementById(i))).join(' ').trim() || (el.getAttribute('placeholder') || '').trim();
    const forms = Array.from(document.forms);
    return {form: forms.indexOf(el.form), tag: el.tagName, type: (el.getAttribute('type') || '').toLowerCase(), label,
            auto: (el.getAttribute('autocomplete') || '').toLowerCase(), value: el.value || '', usable: !el.disabled && !el.readOnly,
            visible: box.width > 3 && box.height > 3 && box.right + scrollX > 0 && box.bottom + scrollY > 0 &&
                css.visibility === 'visible' && Number(css.opacity) > 0,
            options: el.tagName === 'SELECT' ? Array.from(el.options).slice(0, 400).map(o => [o.value, o.text]) : []};
}"""
BLOCKED='input[type="password"], input[autocomplete="one-time-code"]'
CHANGED='The form is not the one Centurion knows. Nothing was entered. Fill it in yourself.'

def kind(info):
    """The detail a box asks for, or None. An unfamiliar label, or one that disagrees with the page's own hint, is None."""
    if not info['visible'] or not info['usable'] or info['form']<0:return None
    if info['tag'] not in ('INPUT','SELECT') or info['tag']=='INPUT' and info['type'] not in TYPES:return None
    label=re.sub(r'\((?:required|necessary)\)|\brequired\b|[*:]',' ',info['label'].casefold())
    code=KINDS.get(' '.join(re.sub(r'[^a-z0-9]+',' ',label).split()))
    hint=next((AUTO[w] for w in info['auto'].split() if w in AUTO),None)
    if code is None or hint and hint!=('email' if code=='again' else code) or info['tag']=='SELECT' and code!='state':return None
    if info['type']=='email' and code not in ('email','again') or info['type']=='tel' and code not in ('phone','zip'):return None
    return code

def wanted(codes):
    """by_hand codes to the two shapes a name can take."""
    rest=set(codes)-{'name'}
    return [rest|{'first','last'},rest|{'name'}] if 'name' in codes else [rest]

def find(page,url,codes):
    """{code: element} for the one form that has every box, else ValueError. Reads only."""
    if not codes or not set(codes)<=set(NAMES)-{'first','last','again'}:raise ValueError(CHANGED)
    if not same_page(page.url,url):raise ValueError(CHANGED)
    if page.locator(BLOCKED).count():raise ValueError('The site asks for a password or code. Nothing was entered.')
    forms={}
    for el in page.query_selector_all('form input, form select'):
        info=el.evaluate(DESCRIBE);code=kind(info)
        if code:forms.setdefault(info['form'],{}).setdefault(code,[]).append((el,info))
    matches=[]
    for boxes in forms.values():
        single={c:v[0] for c,v in boxes.items() if len(v)==1}
        shape=next((s for s in wanted(codes) if s<=set(single)),None)
        if shape and not any(len(v)>1 for c,v in boxes.items() if c in shape):matches.append({c:single[c] for c in shape|({'again'}&set(single) if 'email' in shape else set())})
    if len(matches)!=1:raise ValueError(CHANGED)
    result=matches[0]
    if any(info['value'] and info['tag']!='SELECT' for _,info in result.values()):raise ValueError('The form already has something in it. Nothing was entered.')
    if not all(safe_field_form(_Box(el),url) for el,_ in result.values()):raise ValueError('The form does not send to the same site safely. Nothing was entered.')
    return {c:result[c][0] for c in NAMES if c in result}  # always the same order

class _Box:
    """Let the shared form check read an element handle, whose evaluate takes no timeout. A #part of the address is never sent, so it is ignored."""
    def __init__(self,el):self.el=el
    def evaluate(self,script,timeout=None):
        info=self.el.evaluate(script)
        if isinstance(info,dict) and isinstance(info.get('action'),str):info['action']=info['action'].partition('#')[0]
        # Gravity Forms answers into a hidden frame of its own page. The address it sends to is still checked.
        if isinstance(info,dict) and re.fullmatch(r'gform_ajax_frame_\d+',info.get('target') or ''):info['target']=''
        return info

def option(info,state):
    """The one choice in a State list for a two-letter code, or None."""
    names={state.casefold(),STATES.get(state.upper(),state).casefold()}
    found={v for v,t in info['options'] if v and (v.strip().casefold() in names or t.strip().casefold() in names)}
    return found.pop() if len(found)==1 else None

def clean(values):
    """Checked copy of the approved details."""
    result={}
    for code,value in values.items():
        if code not in NAMES or code=='again' or not isinstance(value,str) or not value.strip() or len(value)>254 or any(not c.isprintable() for c in value):
            raise ValueError('A detail this form needs is missing from your profile.')
        result[code]=value.strip()
    if 'email' in result:validate_email(result['email'])
    if 'state' in result and result['state'].upper() not in STATES:raise ValueError('Your state is not recognised. Check your address.')
    return result

def fill(page,url,codes,values,*,guard):
    """Enter the approved details. Everything is found and checked before the first box is touched."""
    values=clean(values);boxes=find(page,url,codes)
    if 'again' in boxes:values['again']=values['email']
    if not set(boxes)<=set(values):raise ValueError('A detail this form needs is missing from your profile.')
    choice=None
    if 'state' in boxes:
        info=boxes['state'].evaluate(DESCRIBE)
        if info['tag']=='SELECT':
            choice=option(info,values['state'])
            if choice is None:raise ValueError(CHANGED)
    for code,el in boxes.items():
        guard()
        info=el.evaluate(DESCRIBE)
        # Scripts can swap boxes as others are filled, so each is read again just before use.
        if not same_page(page.url,url) or kind(info)!=code or not safe_field_form(_Box(el),url):raise ValueError('The page changed while it was being filled in. Check every box yourself.')
        if info['tag']=='SELECT':el.select_option(value=choice,timeout=5000)
        elif info['value']:raise ValueError('The page changed while it was being filled in. Check every box yourself.')
        else:el.fill(values[code],timeout=5000)
    return sorted(set(boxes)-{'again'})

def available(pid):
    from .playwright_assist import available as browser
    return pid in READY and browser()

def session(vault,profile_id,pid,values,*,approved=False,finish,choose=None,today=None,channel=None,playwright_factory=None):
    """Open the reviewed form, fill it and wait in finish(message) while the owner completes it. Records nothing.
    For a form in CHOICE, choose(instruction) first waits while the owner picks it on the page."""
    from .exposure import active_self
    if approved is not True or not callable(finish):raise ValueError('Explicit approval required')
    if pid not in READY:raise ValueError('No checked form for this site')
    if pid in CHOICE and not callable(choose):raise ValueError('This form needs a choice from you first')
    if channel not in (None,'msedge'):raise ValueError('Unsupported browser channel')
    vault.require_external_actions();url=reviewed_url(pid,today);profile=active_self(vault,profile_id);values=clean(values)
    def guard():
        vault.require_external_actions()
        if active_self(vault,profile_id)!=profile or reviewed_url(pid,today)!=url:raise ValueError('Profile or procedure changed')
    if playwright_factory is None:
        from playwright.sync_api import sync_playwright
        playwright_factory=sync_playwright
    options={'headless':False,'chromium_sandbox':True}
    if channel:options['channel']=channel
    with playwright_factory() as p:
        browser=p.chromium.launch(**options)
        try:
            context=browser.new_context(accept_downloads=False,service_workers='block')
            try:
                page=context.new_page();guard();page.goto(url,wait_until='domcontentloaded',timeout=30000)
                page.wait_for_timeout(1500)  # many forms are drawn just after the page loads
                if pid in CHOICE:choose(CHOICE[pid]);guard()
                try:done=fill(page,url,READY[pid],values,guard=guard);problem=None
                except ValueError as e:done=[];problem=str(e)
                except Exception:done=[];problem='The page changed while it was being filled in. Check every box yourself.'
                finish(problem)  # the visible browser stays open until the owner is done
                return done
            finally:context.close()
        finally:browser.close()
