"""Record static PE imports of manifest-bound native components; no binary execution."""
import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

COMPRESSION_NAMES=frozenset({'crc32_combine','crc32_combine64','crc32_combine_gen','crc32_combine_gen64','crc32_combine_op','gzwrite','gzfwrite','gzprintf','gzputs','gzputc','gz_vacate'})

def targeted_name(raw):
    if raw is None:return None  # Ordinal-only entries do not establish absence.
    name=raw.decode('ascii',errors='replace').lower()
    return name if name in COMPRESSION_NAMES else None

def collect(root,commit):
    import pefile
    root=Path(root)
    inventory=json.loads((root/'native-inventory.json').read_text(encoding='utf-8-sig'))
    if inventory.get('format')!='PG-NATIVE-INVENTORY-1' or inventory.get('source_commit')!=commit:
        raise ValueError('Native inventory mismatch')
    rows=inventory['components']
    if not 0<len(rows)<=20000:raise ValueError('Unexpected component count')
    by_name=defaultdict(list)
    seen=set()
    for row in rows:
        path=row['path']
        p=Path(path)
        if p.is_absolute() or '..' in p.parts or '\\' in path or path.casefold() in seen:
            raise ValueError('Invalid or duplicated component path')
        seen.add(path.casefold())
        by_name[p.name.lower()].append(path)
    components=[]
    reverse=defaultdict(set)
    compression=[]
    for row in rows:
        path=row['path'];p=root/path
        if not p.is_file() or p.is_symlink() or not 0<p.stat().st_size<=256*1024*1024:
            raise ValueError('Invalid component')
        raw=p.read_bytes()
        if len(raw)!=row['bytes'] or hashlib.sha256(raw).hexdigest()!=row['sha256']:
            raise ValueError('Component differs from native inventory')
        pe=pefile.PE(data=raw,fast_load=True)
        try:
            pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_IMPORT'],pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT'],pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_EXPORT']])
            imports=[]
            for attr,kind in (('DIRECTORY_ENTRY_IMPORT','static'),('DIRECTORY_ENTRY_DELAY_IMPORT','delay')):
                for entry in getattr(pe,attr,[]):
                    name=entry.dll.decode('ascii').lower()
                    if not name or len(name)>255 or '/' in name or '\\' in name:raise ValueError('Invalid import name')
                    for symbol in entry.imports:
                        hit=targeted_name(symbol.name)
                        if hit:compression.append({'path':path,'direction':'import','kind':kind,'library':name,'symbol':hit})
                    matches=sorted(by_name.get(name,[]))
                    imports.append({'name':name,'kind':kind,'bundled_candidates':matches})
                    for match in matches:reverse[match].add(path)
            for symbol in getattr(getattr(pe,'DIRECTORY_ENTRY_EXPORT',None),'symbols',[]):
                hit=targeted_name(symbol.name)
                if hit:compression.append({'path':path,'direction':'export','symbol':hit,'forwarded':bool(symbol.forwarder)})
            components.append({'path':path,'sha256':row['sha256'],'imports':sorted(imports,key=lambda x:(x['kind'],x['name']))})
        finally:pe.close()
    return {'format':'PG-NATIVE-IMPORTS-1','source_commit':commit,'scope':'Static and delay-load PE imports only; candidate matches by basename, not verified Windows loader resolution. Dynamic imports not captured.',
            'compression_symbol_review':{'scope':'Exact named imports and exports only; ordinal-only, statically linked internal calls and runtime lookups are not resolved. No vulnerability clearance.','symbols_reviewed':sorted(COMPRESSION_NAMES),'matches':sorted(compression,key=lambda x:(x['path'],x['direction'],x['symbol'],x.get('kind',''),x.get('library','')))},
            'components':components,'bundled_importers':{p:sorted(reverse.get(p,set())) for p in sorted(row['path'] for row in rows)},'advisory_review_complete':False}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path);parser.add_argument('commit')
    a=parser.parse_args()
    report=collect(a.root,a.commit)
    with (a.root/'native-imports.json').open('x',encoding='utf-8') as out:
        json.dump(report,out,indent=2,sort_keys=True);out.write('\n')

if __name__=='__main__':main()
