"""Read-only cross-tracker review; a possible overlap is not proof of submission."""
from urllib.parse import urlsplit

def listing_cases(ledger):
    with ledger.db() as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='service_cases'").fetchone():return []
        rows=db.execute('SELECT id,payload FROM service_cases').fetchall()
    return [(r['id'],data) for r in rows if (data:=ledger.decode(r['id'],r['payload']))['service_id']=='broker-form']

def cases_by_host(cases):
    """The same cases grouped by website, so that many listings can be compared without reading each address again."""
    grouped={}
    for i,case in cases:grouped.setdefault(urlsplit(case['target']).hostname or '',[]).append((i,case))
    return grouped

def related_cases(cases,data,broker,routes):
    return related_by_host(cases_by_host(cases),data,broker,routes)

def related_by_host(grouped,data,broker,routes):
    if broker is None:return []
    route=routes.get(broker.domain)
    related={broker.domain}|{d for d,r in routes.items() if route is not None and r==route}
    rows=[]
    for host,members in grouped.items():
        if not any(host==domain or host.endswith('.'+domain) for domain in related):continue
        for i,case in members:
            if case['profile_id']!=data['profile_id']:continue
            rows.append({'id':i,'state':case['state'],'next_review':case['next_review'],
                         'directly_linked':case['target']==data['url'],
                         'possible_overlap':True,'needs_reconciliation':case['state']!='planned'})
    return sorted(rows,key=lambda r:(not r['directly_linked'],r['id']))


def orphaned_requests(requests,owned,active,*,now):
    """Only explicit email exposure links; no inference from unbound forms or emails."""
    from .removal import stamp
    t=stamp(now)
    return [r for r in requests if r.get('exposure_id') and r['profile_id'] in active
            and r['updated']<=t and (r['profile_id'],r['exposure_id']) not in owned]

def linked_exposures(root,vault,requests,*,now,profile_id=None):
    """Read existing authenticated exposure IDs, without creating an absent ledger."""
    from pathlib import Path
    from .exposure import ExposureLedger
    from .local_storage import checked_file
    root=Path(root)
    if root.resolve()!=vault.path.parent.resolve():raise ValueError('Vault directory mismatch')
    active=set(vault.active_self_ids())
    if profile_id is not None:active=active & {profile_id}
    targets={(r['profile_id'],r['exposure_id']) for r in requests
             if r.get('exposure_id') and r['profile_id'] in active}
    if not targets:return set()
    p=root/'exposures.vault'
    if not p.exists() and not p.is_symlink():return set()
    checked_file(p)
    ledger=ExposureLedger(p,vault.key)
    owned=set()
    for profile,i in targets:
        try:data=ledger.get(i)
        except KeyError:continue
        if data['profile_id']==profile:owned.add((profile,i))
    return owned
