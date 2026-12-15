"""Supervised self-discovery handoffs; never fetch or submit broker forms."""
from urllib.parse import urlencode
from datetime import date
from .discovery_workbench import validate,ENGINES
from .discovery import phone,values
import re

# Known registry-associated homepages, NOT verified search forms.
HOMES={
 'fastbackgroundcheck.com':'https://www.fastbackgroundcheck.com/',
 'sync.me':'https://sync.me/',
 'whitepages.com':'https://www.whitepages.com/',
 'fastpeoplesearch.com':'https://www.fastpeoplesearch.com/',
 'familytreenow.com':'https://www.familytreenow.com/',
 'peoplefinders.com':'https://www.peoplefinders.com/',
 'spokeo.com':'https://www.spokeo.com/',
 'nuwber.com':'https://nuwber.com/',
 'beenverified.com':'https://www.beenverified.com/',
 'intelius.com':'https://www.intelius.com/'
}
OUTCOMES=('no_results','blocked','paywalled','potential_match','deferred')
def open_home(root,vault,registry,profile_id,broker_id,*,confirmed=False,opener=None,today=None):
    if confirmed is not True:raise ValueError('Explicit visit approval required')
    _,brokers=validate(root,vault,registry,profile_id,[broker_id],today=today,include_research=True)
    url=HOMES.get(brokers[0].domain)
    if not url:raise ValueError('No curated homepage handoff')
    import webbrowser
    return bool((opener or webbrowser.open)(url))

def identifiers(profile,kind):
    if profile.get('authorization')!='self' or kind not in ('emails','phones','usernames'):raise ValueError('Active self profile and valid contact type required')
    result=[]
    for v in values(profile['attributes'],kind):
        if kind=='emails':
            if not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_\x60{|}~-]{1,64}@[A-Za-z0-9.-]{1,189}",v) or len(v)>254:continue
            item=v
        elif kind=='usernames':
            if not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]{1,63}',v):continue
            item=v
        else:
            item=phone(v)
            if not item or not re.fullmatch(r'[0-9+(). -]+',v):continue
        if item not in result:result.append(item)
    return tuple(result[:8])

def contact_search(root,vault,registry,profile_id,broker_ids,kind,identifier,engine,*,confirmed=False,contact_confirmed=False,opener=None,today=None):
    if confirmed is not True or contact_confirmed is not True or engine not in ENGINES:
        raise ValueError('Explicit contact disclosure approval required')
    profile,brokers=validate(root,vault,registry,profile_id,broker_ids,today=today,include_research=True)
    if identifier not in identifiers(profile,kind):raise ValueError('Contact is not in current self profile')
    if kind=='phones':
        a,b,c=identifier[:3],identifier[3:6],identifier[6:]
        forms=[identifier,f'{a}-{b}-{c}',f'({a}) {b}-{c}',f'+1 {a} {b} {c}',f'{a}.{b}.{c}']
    else:forms=[identifier]
    clause='('+' OR '.join('"'+x+'"' for x in forms)+')'
    q=clause+' ('+' OR '.join('site:'+b.domain for b in brokers)+')'
    latest,current_brokers=validate(root,vault,registry,profile_id,broker_ids,today=today,include_research=True)
    if latest!=profile or current_brokers!=brokers:raise ValueError('Profile or broker changed; review again')
    import webbrowser
    return bool((opener or webbrowser.open)(ENGINES[engine]+'?'+urlencode({'q':q})))

def record_outcome(root,vault,registry,profile_id,broker_id,outcome,*,attested=False,today=None,now=None):
    if attested is not True or outcome not in OUTCOMES:raise ValueError('Actual review outcome must be attested')
    from .discovery_watch import DiscoveryWatch
    _,brokers=validate(root,vault,registry,profile_id,[broker_id],today=today,include_research=True)
    watch=DiscoveryWatch(root,vault)
    wid=watch.add(profile_id,brokers[0],confirmed=True,now=now)
    next_review=watch.record(wid,outcome,attested=True,now=now)
    return {'watch_id':wid,'outcome':outcome,'next_review':next_review,'exposure_verified':False,'removal_verified':False}
