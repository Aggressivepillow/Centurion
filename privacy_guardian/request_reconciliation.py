"""Read-only cross-tracker review; a possible overlap is not proof of submission."""
from urllib.parse import urlsplit

def listing_cases(ledger):
    with ledger.db() as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='service_cases'").fetchone():return []
        rows=db.execute('SELECT id,payload FROM service_cases').fetchall()
    return [(r['id'],data) for r in rows if (data:=ledger.decode(r['id'],r['payload']))['service_id']=='broker-form']

def related_cases(cases,data,broker,routes):
    if broker is None:return []
    route=routes.get(broker.domain)
    related={broker.domain}|{d for d,r in routes.items() if route is not None and r==route}
    rows=[]
    for i,case in cases:
        if case['profile_id']!=data['profile_id']:continue
        host=urlsplit(case['target']).hostname or ''
        if not any(host==domain or host.endswith('.'+domain) for domain in related):continue
        rows.append({'id':i,'state':case['state'],'next_review':case['next_review'],
                     'directly_linked':case['target']==data['url'],
                     'possible_overlap':True,'needs_reconciliation':case['state']!='planned'})
    return sorted(rows,key=lambda r:(not r['directly_linked'],r['id']))
