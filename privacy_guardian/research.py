"""Attributed external research candidates, separate from validated procedures."""
import hashlib
import json
from pathlib import Path
from .registry import Broker

DATA=Path(__file__).parent/'data'
SOURCE=DATA/'research_candidates.json'
# Second, additive source: registry-derived leads whose hosts are not in SOURCE. Names, hosts and provenance only.
REGISTRY_SOURCE=DATA/'research_candidates_registries.json'
ADDITIONAL_SOURCE=DATA/'research_candidates_additional.json'
SOURCES=(SOURCE,REGISTRY_SOURCE,ADDITIONAL_SOURCE)
# Each bundled source must carry its licence and, where the licence requires it, the notice text.
LICENSES={'Mixed research notices':('license_url','license_text'),'CC BY 4.0':('license_url',),'MIT':('license_url','license_text')}
COLUMNS=['name','domain','category']

def load(path=SOURCE):
    obj=json.loads(Path(path).read_text(encoding='utf-8'))
    license_name=obj.get('license')
    if license_name not in LICENSES or obj.get('columns')!=COLUMNS or not obj.get('source') or not obj.get('source_url'):
        raise ValueError('Unexpected directory metadata')
    if any(not isinstance(obj.get(k),str) or not obj[k].strip() for k in LICENSES[license_name]):
        raise ValueError('Licence attribution missing')
    if license_name in ('MIT','Mixed research notices') and 'Permission is hereby granted' not in obj['license_text']:
        raise ValueError('MIT notice text missing')
    rows=obj['rows']
    if not isinstance(rows,list) or len(rows)>10000: raise ValueError('Unexpected directory size')
    records=[]
    for row in rows:
        if not isinstance(row,list) or len(row)!=3 or not all(isinstance(x,str) for x in row):
            raise ValueError('Unexpected directory row')
        name,domain,category=row
        key=hashlib.sha256((name.casefold()+'|'+domain).encode()).hexdigest()[:24]
        item=Broker('research-'+key,name,domain,category).validate()
        records.append(item)
    return obj,records

def import_research(registry,path=SOURCE,extra=SOURCES[1:],*,coverage=True):
    """Import the primary directory, then each additive source, as unverified research candidates only."""
    existing=registry.list()
    known={(b.name.casefold().replace(' ',''),b.domain.removeprefix('www.')) for b in existing}
    hosts={b.domain.removeprefix('www.') for b in existing}
    result=None
    for source in (path,*extra):
        meta,records=load(source)
        batch=[]
        for b in records:
            identity=(b.name.casefold().replace(' ',''),b.domain.removeprefix('www.'))
            # Keep the existing curated entry when the same brand and normalized host already exist.
            # Additive sources never add a second record for a host that is already present.
            if identity in known or (source!=path and identity[1] in hosts): continue
            known.add(identity);hosts.add(identity[1])
            batch.append({'id':b.id,'name':b.name,'domain':b.domain,'category':b.category})
        added=registry.import_candidates(batch) if batch else 0
        summary={'source':meta['source'],'source_url':meta['source_url'],'license':meta['license'],'directory_rows':len(records),'added':added}
        if result is None:
            result={'source':meta['source'],'source_blob_sha':meta['source_blob_sha'],'directory_rows':len(records),'added':added,'sources':[summary]}
        else:
            result['sources'].append(summary)
            result['added']+=added
            result['directory_rows']+=len(records)
    if coverage:result['coverage']=registry.coverage()
    result['mode']='unverified_research_only'
    return result
