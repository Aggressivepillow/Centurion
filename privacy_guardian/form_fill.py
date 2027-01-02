"""Fill in the ordinary boxes of a reviewed opt-out form in a visible browser. The owner checks it, does any human check and
sends it, unless they turned on sending in Automate everything: then send() presses the one send button, once, when nothing else is asked.
It gives only the reviewed answers in ANSWERS. It never uploads anything or touches a human check.

A box is recognised by its own label on the page at that moment, never by position or a stored selector. If the page no longer
has every box recorded for the form in READY, nothing at all is entered.
"""
import re
import time
from .browser_assist import reviewed_url
from .playwright_assist import same_page,validate_email,safe_field_form,challenge_present,SUBMIT_INFO,SUBMITTED,EMAIL_STEP,FAILURE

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

# Reviewed answers to a form's other questions, by exact wording: True is ticked, False is left empty, text is picked from a list.
# They only say that the request is for the owner and asks to delete or stop selling. A legal certification is never ticked.
_MINE={'i am submitting this request for myself.':True,'i am an authorized agent submitting this request on behalf of someone else.':False,
       'access my personal information.':False,'delete my personal information.':True,'correct my personal information.':False,
       'opt-out of the sale of my personal information.':True}
ANSWERS={
    **dict.fromkeys(('usrecords-request','uswarrants-request',*(s+'arrests-request' for s in _ARRESTS),'virginiaarrests-request'),_MINE),
    'telephonelists-optout':{'i request to view the information that you have about me.':False,
        'i request that any information about me will not be sold to anyone.':True,'i request that you delete any information about me.':True},
    'idatabasesolutions-optout':{'i request to view the information that you have about me.':False,
        'i request that any information about me will not be sold to anyone and that you permanently delete any information about me.':True},
    'dataline-optout':{'view personal information dataline has about me subject to the california consumer protection act':False,
        'delete my personal information':True,'“opt out” and do not sell my personal information':True,
        'remove my personal information from your cross-contextual behavioral advertising activities':False,
        'correct my personal information (we will delete your information if you request this)':False},
    'agedsolarleads-assisted':{'country':'United States'},
    'rooftopdigital-optout':{'relationship to the individual':'Customer','action requested':'Right to delete my personal information'},
}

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

def find(page,url,codes,*,filled=False):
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
    if not filled and any(info['value'] and info['tag']!='SELECT' for _,info in result.values()):raise ValueError('The form already has something in it. Nothing was entered.')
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

# Everything else a person could be asked in the same form. Any of it means the owner answers.
OTHERS="""(el, mine) => {
    const seen = e => { const b = e.getBoundingClientRect(), c = getComputedStyle(e); return b.width > 3 && b.height > 3 && b.right + scrollX > 0 && b.bottom + scrollY > 0 && c.visibility === 'visible' && Number(c.opacity) > 0; };
    const text = e => Array.from(e.labels || []).map(l => l.textContent).join(' ') + ' ' + (e.getAttribute('aria-label') || '') + ' ' + (e.placeholder || '');
    const must = e => e.required || e.getAttribute('aria-required') === 'true' || /\\*|\\brequired\\b/i.test(text(e));
    // When the form marks its required boxes, an unmarked text box is optional.
    const marks = mine.some(must);
    const shown = e => seen(e) || Array.from(e.labels || []).some(seen);
    return Array.from(el.form.elements).filter(e => !mine.includes(e) && !['BUTTON', 'FIELDSET', 'OUTPUT'].includes(e.tagName) &&
        !['hidden', 'submit', 'button', 'image', 'reset'].includes((e.type || '').toLowerCase()) && (shown(e) || e.required)).filter(e => {
            if (e.tagName === 'SELECT' || ['radio', 'checkbox', 'file', 'password'].includes((e.type || '').toLowerCase())) return true;
            // A robot question is never optional, however it is labelled.
            if (/captcha|robot|human|spam|\\d\\s*[-+x×*]\\s*\\d/i.test(text(e))) return true;
            return must(e) || !marks && !/\\boptional\\b/i.test(text(e));
        }).length;
}"""
BUTTON="""el => Array.from(el.form.elements).find(e => (e.tagName === 'BUTTON' && (e.getAttribute('type') || 'submit').toLowerCase() === 'submit') ||
    (e.tagName === 'INPUT' && ['submit', 'image'].includes((e.type || '').toLowerCase())))"""
ACCEPTED=re.compile(r"\b(?:request|form|submission|information|opt[- ]out)(?: request)? (?:was|has been|is) (?:successfully )?(?:received|submitted|sent)\b|"
                    r"\bwe (?:have )?(?:successfully )?received your (?:[a-z-]+ ){0,3}(?:request|submission|information|form)\b|"
                    r"\bthank(?:s| you) for (?:submitting|contacting us|your (?:request|submission))\b")
# "Once your request has been received" on the next page is an explanation, not an answer.
NOT_YET=re.compile(r"\b(?:if|once|when|whenever|after|until|unless|before|whether)\b[^.!?]*$")
WAIT_MS=15000

def says_accepted(text):return any(not NOT_YET.search(text[:m.start()]) for m in ACCEPTED.finditer(text))

# An invisible human check shows nothing until its script has run, or nothing at all when it is slow or blocked.
HUMAN_SCRIPT=('script[src*="recaptcha/api"], script[src*="recaptcha/enterprise"], script[src*="hcaptcha.com"], '
              'script[src*="challenges.cloudflare.com/turnstile"], input[name*="recaptcha"], .ginput_recaptchav3')

def human_check(page):return challenge_present(page) or page.locator(HUMAN_SCRIPT).count()>0

def obstacle(page,url,codes,pid=None):
    """Why Centurion cannot send this form by itself, or None. Reads only, so it is asked before anything is entered."""
    if human_check(page):return 'handed_over_challenge'
    boxes=find(page,url,codes);one=next(iter(boxes.values()))
    if one.evaluate(OTHERS,[*boxes.values(),*(el for el,_ in answers(one,pid))]):return 'handed_over_incomplete'
    info=one.evaluate(SUBMIT_INFO)
    return None if info and info['submits']==1 and info['shown']==1 else 'handed_over_no_single_submit'

def _lines(page,timeout=5000):return {' '.join(x.casefold().split()) for x in page.locator('body').inner_text(timeout=timeout)[:200000].splitlines() if x.strip()}

def send(page,url,boxes,*,guard,sending,pid=None):
    """Press the one send button once. sending('sending') is called just before, and the outcome is returned."""
    from urllib.parse import urlsplit
    one=next(iter(boxes.values()));info=one.evaluate(SUBMIT_INFO)
    if not same_page(page.url,url) or human_check(page):return 'handed_over_changed_page'
    given=answers(one,pid)
    if one.evaluate(OTHERS,[*boxes.values(),*(el for el,_ in given)]) or not all(_given(*g) for g in given) or not info or info['valid'] is not True:return 'handed_over_incomplete'
    if info['submits']!=1 or info['shown']!=1:return 'handed_over_no_single_submit'
    if not all(safe_field_form(_Box(el),url) for el in boxes.values()):return 'handed_over_changed_page'
    button=one.evaluate_handle(BUTTON).as_element();before=_lines(page)
    guard();sending('sending')
    try:
        button.click(timeout=10000)
        text='';waited=0
        while waited<WAIT_MS:
            page.wait_for_timeout(1000);waited+=1000
            try:
                if challenge_present(page):return 'handed_over_challenge_after_click'
                # Only what the page says now and did not say before counts as its answer.
                text=' . '.join(sorted(_lines(page)-before))
            except Exception:continue  # the next page is still loading
            if says_accepted(text) or EMAIL_STEP.search(text) or FAILURE.search(text):break
        if urlsplit(page.url).hostname!=urlsplit(url).hostname or FAILURE.search(text):return 'handed_over_unconfirmed'
        try:still=one.is_visible() and bool(one.input_value())
        except Exception:still=False  # the form is gone
        if still:return 'handed_over_unconfirmed'
    except Exception:return 'handed_over_unconfirmed'  # the request may already have left
    if EMAIL_STEP.search(text):return 'submitted_check_email'
    return 'submitted' if says_accepted(text) else 'handed_over_unconfirmed'

def watcher(page,url,box):
    """A function that waits a moment and says whether the site now accepts the form the owner sent. Reads only, and says no when in doubt."""
    from urllib.parse import urlsplit
    try:before=_lines(page) if box is not None else None
    except Exception:before=None
    def accepted():
        try:page.wait_for_timeout(500)
        except Exception:time.sleep(.2);return False  # the owner closed the page: only their own answer counts
        if before is None:return False
        try:
            text=' . '.join(sorted(_lines(page,1000)-before))
            if urlsplit(page.url).hostname!=urlsplit(url).hostname or FAILURE.search(text) or not (says_accepted(text) or EMAIL_STEP.search(text)):return False
        except Exception:return False  # the next page is still loading
        try:return not (box.is_visible() and box.input_value())
        except Exception:return True  # the form is gone
    return accepted

def opener(page,url,codes):
    """A function that waits a moment and says whether the boxes behind the owner's choice show now. Reads only."""
    def ready():
        try:page.wait_for_timeout(300)
        except Exception:time.sleep(.2);return False
        try:return bool(find(page,url,codes))
        except Exception:return False
    return ready

UNCLEAR='Centurion pressed the send button, but the site did not clearly accept the form. Look at the page in the browser. Do not send it again if it seems to have worked.'

def answers(one,pid):
    """[(element, answer)] for the reviewed questions of this form, or [] unless every one is there exactly once. Reads only."""
    known=ANSWERS.get(pid)
    if not known:return []
    found={}
    for el in one.evaluate_handle('el => el.form').as_element().query_selector_all('input[type=checkbox], select'):
        info=el.evaluate(DESCRIBE);text=' '.join(info['label'].replace('*',' ').casefold().split())
        if text in known and info['visible'] and info['usable']:found.setdefault(text,[]).append((el,info))
    if set(found)!=set(known) or any(len(v)!=1 for v in found.values()):return []
    result=[]
    for text,[(el,info)] in found.items():
        answer=known[text]
        if isinstance(answer,str)!=(info['tag']=='SELECT'):return []
        if isinstance(answer,str):
            picks=[v for v,t in info['options'] if v and ' '.join(t.split())==answer]
            if len(picks)!=1:return []
            answer=picks[0]
        result.append((el,answer))
    return result

def answer(page,url,pid,boxes,*,guard):
    """Give the reviewed answers after the details are in. Anything unexpected is left for the owner."""
    one=next(iter(boxes.values()))
    for el,value in answers(one,pid):
        guard()
        if not same_page(page.url,url):return
        try:
            if isinstance(value,str):el.select_option(value=value,timeout=5000)
            elif value!=el.is_checked():el.set_checked(value,timeout=5000)
        except Exception:return  # the check before sending sees that it is not answered

def _given(el,value):return el.input_value()==value if isinstance(value,str) else el.is_checked()==value

def available(pid):
    from .playwright_assist import available as browser
    return pid in READY and browser()

def session(vault,profile_id,pid,values,*,approved=False,finish,choose=None,sending=None,unattended=False,today=None,channel=None,playwright_factory=None):
    """Open the reviewed form, fill it and wait in finish(message, accepted) while the owner completes it. Records nothing.
    accepted() is true once the site says it took the form. For a form in CHOICE, choose(instruction, ready) first waits while the
    owner picks it on the page; ready() is true once the boxes show.
    With sending, a form that asks nothing else is also sent: sending(outcome) hears 'sending' just before the click, then the result,
    and finish is skipped when the site accepted it. unattended enters nothing in a form that cannot be sent."""
    from .exposure import active_self
    if approved is not True or not callable(finish):raise ValueError('Explicit approval required')
    if pid not in READY:raise ValueError('No checked form for this site')
    if unattended and (pid in CHOICE or not callable(sending)):raise ValueError('This form needs the owner')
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
                if pid in CHOICE:choose(CHOICE[pid],opener(page,url,READY[pid]));guard()
                if unattended:
                    try:stop=obstacle(page,url,READY[pid],pid)
                    except ValueError:stop='handed_over_changed_page'
                    if stop:sending(stop);return []
                try:done=fill(page,url,READY[pid],values,guard=guard);problem=None
                except ValueError as e:done=[];problem=str(e)
                except Exception:done=[];problem='The page changed while it was being filled in. Check every box yourself.'
                if done and pid in ANSWERS:
                    try:answer(page,url,pid,find(page,url,READY[pid],filled=True),guard=guard)
                    except ValueError:guard()  # the boxes changed: the owner, or the check before sending, sees it
                if sending is not None and done:
                    guard();outcome=send(page,url,find(page,url,READY[pid],filled=True),guard=guard,sending=sending,pid=pid);sending(outcome)
                    if outcome in SUBMITTED:return done
                    if outcome in ('handed_over_unconfirmed','handed_over_challenge_after_click'):problem=UNCLEAR
                try:box=next(iter(find(page,url,READY[pid],filled=True).values())) if done else None
                except Exception:box=None
                finish(problem,watcher(page,url,box))  # the visible browser stays open until the owner is done
                return done
            finally:context.close()
        finally:browser.close()
