"""Local custom URL intake using existing encrypted service and exposure records."""
import ipaddress
import re
from datetime import datetime,timezone
from pathlib import Path
from .local_storage import reading
from urllib.parse import urlsplit
from .exposure import ExposureLedger,active_self
from .service_cases import ServiceCases,target
from .planning import ROUTES
from .operations import PROCEDURES as FORMS
from .outbound import PROCEDURES as EMAILS
from datetime import date

KINDS={'website','professional','broker-form'}

def canonical(value):
    url=target(value)
    p=urlsplit(url)
    host=p.hostname
    if not host or not host.isascii() or len(host)>253 or not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+',host):
        raise ValueError('Expected a public DNS hostname')
    try:ipaddress.ip_address(host)
    except ValueError:pass
    else:raise ValueError('IP addresses are not supported')
    if host.rsplit('.',1)[-1] in ('local','localhost','internal','test','onion','home','lan') or host.rsplit('.',1)[-1].isdigit():
        raise ValueError('Nonpublic target syntax')
    if '?' in value or '#' in value or p.path=='/':
        raise ValueError('Specific HTTPS page without parameters or fragment required')
    return url

def _context(root,vault,registry,profile_id):
    root=Path(root).resolve()
    if any(p.resolve()!=root for p in (vault.path.parent,registry.path.parent)):
        raise ValueError('Data directory mismatch')
    return root,active_self(vault,profile_id)

def _records(root,vault,profile_id,now):
    path=root/'exposures.vault'
    if not path.exists() and not path.is_symlink():return []
    ledger=ExposureLedger(path,vault.key)
    rows=[]
    for row in ledger.list(vault,now,profile_id=profile_id):
        d=ledger.get(row['id'])
        if (d['profile_id'],d['broker_id'],d['state'],d['next_review'])!=(profile_id,row['broker_id'],row['state'],row['next_review']):raise ValueError('Exposure changed; refresh')
        rows.append((d['url'],'exposure',row['id'],row['state'],row['next_review'],row['due']))
    cases=ServiceCases(root,vault)
    for row in cases.list(now,profile_id=profile_id):
        if row['service_id'] not in KINDS:continue
        d=cases.get(row['id'])
        if (d['profile_id'],d['service_id'],d['state'],d['next_review'])!=(profile_id,row['service_id'],row['state'],row['next_review']):raise ValueError('Case changed; refresh')
        rows.append((d['target'],'service_case',row['id'],row['state'],row['next_review'],row['due']))
    return rows

def _route(host,known,today):
    parts=host.split('.')
    domains=known&{'.'.join(parts[n:]) for n in range(len(parts))}
    if not domains:return None,'unknown_site_manual_research'
    if len(domains)!=1:return None,'ambiguous_domain_manual_research'
    domain=next(iter(domains))
    route=ROUTES.get(domain)
    if not route:return domain,'broker_research_required'
    method,pid=route
    proc=(EMAILS if method=='email' else FORMS if method=='form' else {}).get(pid)
    if not proc or not 0<=(today-date.fromisoformat(proc['reviewed'])).days<=90:
        return domain,'procedure_revalidation_required'
    return domain,'documented_route_review_required'

@reading()
def snapshot(root,vault,registry,profile_id,*,now=None):
    root,profile=_context(root,vault,registry,profile_id)
    now=now or datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset() is None:raise ValueError('Timezone required')
    known={b.domain for b in registry.list()};routes={}
    records=_records(root,vault,profile_id,now)
    counts={}
    for url,*_ in records:counts[url]=counts.get(url,0)+1
    rows=[]
    for url,kind,i,state,due_at,due in records:
        host=urlsplit(url).hostname
        if host not in routes:routes[host]=_route(host or '',known,now.date())
        domain,route=routes[host]
        rows.append({'kind':kind,'id':i,'host':host,'broker_domain':domain,'route':route,
                     'state':state,'next_review':due_at,'due':due,'overlap':counts[url]>1})
    if active_self(vault,profile_id)!=profile:raise ValueError('Profile changed')
    rows.sort(key=lambda r:(not r['due'],r['host'] or '',r['kind'],r['id']))
    return {'rows':rows,'due_rows':sum(r['due'] for r in rows),'counts_may_overlap':True,
            'external_actions':0,'verified_removals_inferred':0}

def intake(root,vault,registry,profile_id,url,*,confirmed=False,now=None):
    if confirmed is not True:raise ValueError('Explicit self URL intake required')
    root,profile=_context(root,vault,registry,profile_id)
    now=now or datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset() is None:raise ValueError('Timezone required')
    url=canonical(url)
    domain,route=_route(urlsplit(url).hostname,{b.domain for b in registry.list()},now.date())
    existing=[(kind,i) for u,kind,i,*_ in _records(root,vault,profile_id,now) if u==url]
    if active_self(vault,profile_id)!=profile:raise ValueError('Profile changed')
    if existing:
        return {'status':'existing' if len(existing)==1 else 'overlap_review_required',
                'existing_count':len(existing),'kind':existing[0][0] if len(existing)==1 else None,
                'id':existing[0][1] if len(existing)==1 else None,'broker_domain':domain,'route':route,'external_actions':0}
    # An intake is only a planned website service case; not corroborated evidence.
    i=ServiceCases(root,vault).add(profile_id,'website',url,confirmed=True,now=now)
    return {'status':'planned_case','existing_count':0,'kind':'service_case','id':i,
            'broker_domain':domain,'route':route,'external_actions':0}
