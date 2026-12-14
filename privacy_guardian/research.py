"""Attributed external research candidates, separate from validated procedures."""
import hashlib
import json
from pathlib import Path
from .registry import Broker

SOURCE=Path(__file__).parent/'data'/'research_candidates.json'

def load(path=SOURCE):
    obj=json.loads(Path(path).read_text(encoding='utf-8'))
    if obj.get('license')!='CC BY 4.0' or obj.get('columns')!=['name','domain','category']:
        raise ValueError('Unexpected directory metadata')
    rows=obj['rows']
    if not isinstance(rows,list) or len(rows)>10000: raise ValueError('Unexpected directory size')
    records=[]
    for name,domain,category in rows:
        key=hashlib.sha256((name.casefold()+'|'+domain).encode()).hexdigest()[:24]
        item=Broker('research-'+key,name,domain,category).validate()
        records.append(item)
    return obj,records

def import_research(registry,path=SOURCE):
    meta,records=load(path)
    # Keep the existing curated entry when the same brand and normalized host already exist.
    known={(b.name.casefold().replace(' ',''),b.domain.removeprefix('www.')) for b in registry.list()}
    batch=[]
    for b in records:
        identity=(b.name.casefold().replace(' ',''),b.domain.removeprefix('www.'))
        if identity in known: continue
        known.add(identity)
        batch.append({'id':b.id,'name':b.name,'domain':b.domain,'category':b.category})
    added=registry.import_candidates(batch)
    return {'source':meta['source'],'source_blob_sha':meta['source_blob_sha'],'directory_rows':len(records),'added':added,'coverage':registry.coverage(),'mode':'unverified_research_only'}
