"""Results files for Search for me, and ready-made search links. Local only.

A results file comes from outside Centurion, so every field is untrusted: only known sites and valid page addresses are
kept, a label is a hint, and nothing is saved until the owner ticks a page and confirms having looked at it.
"""
import csv
import io
import json
from pathlib import Path
from urllib.parse import urlencode,urlsplit
from .exposure import listing_url
from .first_listing import find_broker

MAX_BYTES=1024*1024
MAX_ROWS=1000
LABELS={'likely':'likely','likely you':'likely','possible':'possible','none':'none','nothing found':'none','not found':'none',
        'unchecked':'unchecked','blocked':'unchecked',"couldn't check":'unchecked','couldn’t check':'unchecked'}
SHOWN={'name':'legal_name','email':'emails','phone':'phones','address':'addresses','birth_date':'birth_date'}
ENGINES={'Google':'https://www.google.com/search','Bing':'https://www.bing.com/search','DuckDuckGo':'https://duckduckgo.com/'}

def _rows(name,raw):
    text=raw.decode('utf-8-sig');kind=Path(name).suffix.casefold()
    if kind=='.json':
        data=json.loads(text)
        if isinstance(data,dict):data=data.get('results')
        if not isinstance(data,list):raise ValueError('No results list')
        return data
    if kind=='.csv':return list(csv.DictReader(io.StringIO(text)))
    if kind=='.txt':return [{'url':line} for line in text.splitlines() if line.strip()]
    raise ValueError('Use a .json, .csv or .txt file')

def _texts(value):
    items=value if isinstance(value,list) else value.split(';') if isinstance(value,str) else []
    items=[' '.join(x.split()) for x in items if isinstance(x,str) and x.strip()]
    if len(items)>20 or any(len(x)>300 or not x.isprintable() for x in items):raise ValueError('Invalid detail')
    return items

def load(path,brokers):
    """Read a results file. Returns {'sites': {broker_id: {'result','leads'}}, 'skipped': n}. Saves nothing."""
    path=Path(path)
    with path.open('rb') as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError('File too large')
    rows=_rows(path.name,raw)
    if len(rows)>MAX_ROWS:raise ValueError('Too many rows')
    by_id={b.id:b for b in brokers};found={};skipped=0;seen=set()
    for row in rows:
        try:
            if not isinstance(row,dict):raise ValueError('Not a row')
            row={str(k).strip().casefold():v for k,v in row.items() if k is not None}
            text=lambda k:row[k].strip() if isinstance(row.get(k),str) else ''
            url=text('url');site=text('site').casefold()
            broker=find_broker(brokers,url or 'https://'+site+'/')
            if broker is None:raise ValueError('Unknown site')
            label=LABELS.get(text('result').casefold(),'possible' if url else 'unchecked')
            if url and label in ('likely','possible'):
                p=urlsplit(url)
                if p.scheme!='https' or p.username or p.password or p.port not in (None,443) or len(url)>2048 or '\\' in url or any(ord(c)<33 or ord(c)==127 for c in url):raise ValueError('Invalid address')
                if p.path in ('','/') and not p.query:raise ValueError('Home page')
                try:save=listing_url(url,broker)
                except ValueError:save=None
                shown={field:values for key,field in SHOWN.items() if (values:=_texts(row.get(key)))}
                # The ledger expects one name and one birth date.
                for field in ('legal_name','birth_date'):
                    if field in shown:shown[field]=shown[field][0]
                title=' '.join(''.join(c if c.isprintable() else ' ' for c in text('title')).split())[:150]
                names=[k.replace('_',' ') for k,f in SHOWN.items() if f in shown]
                lead={'result':label,'why':'From your results file'+(', which lists: '+', '.join(names) if names else ''),
                      'title':title,'url':url,'save_url':save,'shown':shown}
                if (save or url) in seen:continue
                seen.add(save or url)
            elif label in ('likely','possible'):raise ValueError('No address')
            else:lead=None
        except (ValueError,UnicodeError):skipped+=1;continue
        entry=found.setdefault(broker.id,{'result':label,'leads':[]})
        if lead:entry['leads'].append(lead)
    for entry in found.values():
        if entry['leads']:
            entry['leads'].sort(key=lambda x:x['result']!='likely')
            entry['result']=entry['leads'][0]['result']
    return {'sites':found,'skipped':skipped,'brokers':{i:by_id[i] for i in found}}

def terms(profile):
    """Ready-made searches from the owner's own profile: {what it is: quoted query}."""
    from .address_variants import clean
    from .direct_discovery import identifiers
    from .discovery import values
    from .name_variants import suggestions
    from .self_search import places
    names=suggestions(profile);result={'Name: '+n:'"'+n+'"' for n in names}
    for place in places(profile):result['Name and city: '+names[0]+', '+place]='"'+names[0]+'" "'+place[:-3]+'" '+place[-2:]
    for x in identifiers(profile,'phones'):
        a,b,c=x[:3],x[3:6],x[6:]
        result[f'Phone: ({a}) {b}-{c}']=f'"{a}-{b}-{c}" OR "({a}) {b}-{c}"'
    for x in identifiers(profile,'emails'):result['Email: '+x]='"'+x+'"'
    for x in values(profile['attributes'],'addresses'):
        try:x=clean(x)
        except ValueError:continue
        result['Address: '+x]='"'+x.split(',')[0]+'" "'+names[0]+'"'
    return result

def link(profile,term,engine,domain=None):
    query=terms(profile)[term]
    if domain:query='site:'+domain+' '+('('+query+')' if ' OR ' in query else query)
    return ENGINES[engine]+'?'+urlencode({'q':query})
