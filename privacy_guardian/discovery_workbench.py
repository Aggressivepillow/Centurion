"""Free, supervised discovery across the current explicitly mapped broker domains.

Search handoff and candidate triage only. No crawling, automatic requests, or
persisted search results. The search engine may omit relevant listings.
"""
from pathlib import Path
from datetime import date,datetime,timezone
from urllib.parse import urlencode
from .exposure import active_self,listing_url
from .planning import ROUTES
from .operations import PROCEDURES as FORMS
from .outbound import PROCEDURES as EMAILS
from .discovery_watch import DiscoveryWatch

MAX_GROUP=5
# Existing curated seed domains for search only. No removal routes verified.
SEARCH_ONLY={'whitepages.com','peoplefinders.com','familytreenow.com','fastpeoplesearch.com'}
MAX_CANDIDATES=30
ENGINES={'google':'https://www.google.com/search','bing':'https://www.bing.com/search'}

def routes(registry,*,today=None,include_research=False,include_reviewed_email=False):
    from .planning import PLANNING_ROUTES
    today=today or date.today()
    from .research_handoff import LEADS,RESEARCH_DATE,lead
    research_domains=set()
    if include_research is True:
        if 0<=(today-RESEARCH_DATE).days<=90:research_domains.update(SEARCH_ONLY)
        research_domains.update(d for d in LEADS if 0<=(today-date.fromisoformat(lead(d)['research_date'])).days<=90)
    chosen={}
    for broker in registry.list():
        route=ROUTES.get(broker.domain)
        if not route and include_reviewed_email is True:
            # One canonical reviewed target per email procedure. Never infer consent for regional aliases.
            kind,pid=PLANNING_ROUTES.get(broker.domain,(None,None))
            if kind=='email' and EMAILS.get(pid,{}).get('target')==broker.domain:
                route=(kind,pid)
        if route:
            kind,pid=route
            proc=(EMAILS if kind=='email' else FORMS).get(pid)
            if not proc or not 0<=(today-date.fromisoformat(proc['reviewed'])).days<=90:continue
        elif broker.domain not in research_domains:continue
        broker.validate()
        # Prefer curated seed IDs, then deterministic ordering for aliases.
        prior=chosen.get(broker.domain)
        if prior is None or (broker.id.startswith('research-'),broker.id)<(prior.id.startswith('research-'),prior.id):
            chosen[broker.domain]=broker
    return sorted(chosen.values(),key=lambda b:(b.priority!='high',b.name.casefold(),b.id))

def enrollment_state(broker,records):
    """Mirror batch identity checks: a broker ID and domain must identify one record."""
    matches=[r for r in records if r['broker_id']==broker.id]
    domains=[r for r in records if r['domain']==broker.domain]
    if not matches and not domains:return 'not_enrolled'
    if len(matches)==1 and len(domains)==1 and matches[0]==domains[0]:
        return 'already_enrolled'
    return 'alias_conflict'

def enrollment_preview(vault,registry,watch,profile_id,*,now=None):
    """Read current scoped local reminders; no network action or writes."""
    if registry.path.parent.resolve()!=vault.path.parent.resolve() or watch.vault is not vault:
        raise ValueError('Data directory mismatch')
    profile=active_self(vault,profile_id)
    now=now or datetime.now(timezone.utc)
    if now.tzinfo is None:raise ValueError('Timezone required')
    records=[]
    for row in watch.list(now,profile_id=profile_id):
        data=watch.get(row['id'])
        if data['profile_id']!=profile_id:raise ValueError('Watch changed')
        records.append(data)
    result=[(b,enrollment_state(b,records)) for b in routes(registry,today=now.date(),include_research=True)]
    if active_self(vault,profile_id)!=profile:raise ValueError('Profile changed')
    return result

def validate(root,vault,registry,profile_id,broker_ids,*,today=None,include_research=False):
    root=Path(root).resolve()
    if root!=vault.path.parent.resolve() or root!=registry.path.parent.resolve():raise ValueError('Data directory mismatch')
    vault.require_external_actions()
    profile=active_self(vault,profile_id)
    if not isinstance(broker_ids,(list,tuple)) or not 1<=len(broker_ids)<=MAX_GROUP or len(set(broker_ids))!=len(broker_ids):
        raise ValueError('Select one to five distinct brokers')
    allowed={b.id:b for b in routes(registry,today=today,include_research=include_research)}
    if any(i not in allowed for i in broker_ids):raise ValueError('Select currently mapped or explicitly permitted research domains')
    return profile,[allowed[i] for i in broker_ids]

def group_search(root,vault,registry,profile_id,broker_ids,engine='google',*,confirmed=False,opener=None,today=None,include_research=False,approved_names=None,approved_addresses=None,address_confirmed=False):
    if confirmed is not True or engine not in ENGINES:raise ValueError('Explicit grouped search approval required')
    profile,brokers=validate(root,vault,registry,profile_id,broker_ids,today=today,include_research=include_research)
    name=profile['attributes'].get('legal_name')
    if isinstance(name,list):name=name[0] if name else ''
    if not isinstance(name,str) or not name.strip() or len(name)>200 or any(not c.isprintable() or c in '"\\' for c in name):
        raise ValueError('Valid self-profile name required')
    if approved_names is not None:
        from .name_variants import clause
        names=clause(profile,approved_names)
    else:names='"'+name+'"'
    if approved_addresses is not None:
        if address_confirmed is not True:raise ValueError('Separate address disclosure approval required')
        from .address_variants import clause as address_clause
        names+=' '+address_clause(profile,approved_addresses)
    q=names+' ('+' OR '.join('site:'+b.domain for b in brokers)+')'
    import webbrowser
    return bool((opener or webbrowser.open)(ENGINES[engine]+'?'+urlencode({'q':q})))

def candidates(root,vault,registry,profile_id,broker_ids,text,*,today=None,include_research=False):
    """Accept one manually copied HTTPS URL per line, no snippets or HTML."""
    _,brokers=validate(root,vault,registry,profile_id,broker_ids,today=today,include_research=include_research)
    if not isinstance(text,str) or len(text.encode('utf-8'))>65536:raise ValueError('Candidate input too large')
    lines=[x.strip() for x in text.splitlines() if x.strip()]
    if len(lines)>MAX_CANDIDATES:raise ValueError('At most 30 URLs per session')
    result=[];seen=set();rejected=0
    for line in lines:
        matches=[]
        for b in brokers:
            try:matches.append((b.id,listing_url(line,b)))
            except (ValueError,TypeError):pass
        # Reject ambiguous domain overlap as well as external and malformed URLs.
        if len(matches)!=1:rejected+=1;continue
        bid,url=matches[0]
        if (bid,url) in seen:continue
        seen.add((bid,url));result.append({'broker_id':bid,'url':url,'classification':'unverified_candidate'})
    return {'candidates':result,'rejected_count':rejected,'exposure_verified':False,'removal_verified':False}

def open_candidate(root,vault,registry,profile_id,broker_id,url,*,confirmed=False,opener=None,today=None,include_research=False):
    if confirmed is not True:raise ValueError('Explicit website visit approval required')
    result=candidates(root,vault,registry,profile_id,[broker_id],url,today=today,include_research=include_research)
    if len(result['candidates'])!=1 or result['rejected_count']:raise ValueError('Invalid candidate')
    import webbrowser
    return bool((opener or webbrowser.open)(result['candidates'][0]['url']))

def enroll_watches(root,vault,registry,profile_id,broker_ids,*,confirmed=False,today=None,include_research=False):
    if confirmed is not True:raise ValueError('Explicit local watch enrollment required')
    _,brokers=validate(root,vault,registry,profile_id,broker_ids,today=today,include_research=include_research)
    watch=DiscoveryWatch(root,vault)
    ids=[]
    for broker in brokers:
        vault.require_external_actions()
        ids.append(watch.add(profile_id,broker,confirmed=True))
    return {'watch_ids':ids,'external_requests':0}

def record_candidate(root,vault,registry,profile_id,broker_id,url,text,*,confirmed=False,today=None,now=None,include_research=False):
    """Link an actually inspected candidate to an encrypted exposure. No page fetch."""
    if confirmed is not True:raise ValueError('Explicit single-listing attestation required')
    profile,brokers=validate(root,vault,registry,profile_id,[broker_id],today=today,include_research=include_research)
    from .evidence import assess
    from .exposure import ExposureLedger
    broker=brokers[0];url=listing_url(url,broker)
    result=assess(profile,text)
    if result['classification']!='corroborated_presence':
        return dict(result,id=None,state='not_recorded',removal_verified=False)
    if active_self(vault,profile_id)!=profile:raise ValueError('Profile changed')
    return ExposureLedger(Path(root)/'exposures.vault',vault.key).add_excerpt(vault,profile_id,broker,url,text,attested=True,now=now)

def due_group(root,vault,registry,profile_id,*,now=None,include_research=False):
    """Choose at most five overdue distinct curated domains. No network or state change."""
    root=Path(root).resolve()
    if any(p.resolve()!=root for p in (vault.path.parent,registry.path.parent)):raise ValueError('Data directory mismatch')
    vault.require_external_actions()
    active_self(vault,profile_id)
    now=now or datetime.now(timezone.utc)
    if not (root/'exposures.vault').is_file():return []
    from .discovery_priority import listing_hints,priority
    allowed={b.id:b for b in routes(registry,today=now.date(),include_research=include_research)}
    watch=DiscoveryWatch(root,vault)
    records=[(row,watch.get(row['id'])) for row in watch.list(now,profile_id=profile_id)]
    if any(data['profile_id']!=profile_id for _,data in records):raise ValueError('Watch scope changed')
    hints=listing_hints(root,vault,profile_id,allowed.values(),now=now)
    eligible=[]
    for row,data in records:
        if not row['due']:continue
        b=allowed.get(data['broker_id'])
        if b and b.domain==data['domain'] and enrollment_state(b,[d for _,d in records])=='already_enrolled':
            rank,_=priority(data,hints.get(b.id))
            eligible.append((rank,data['next_review'],b.priority!='high',b.id))
    active_self(vault,profile_id)
    return [bid for _,_,_,bid in sorted(set(eligible))[:MAX_GROUP]]
