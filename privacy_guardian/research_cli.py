"""Inspect/import the bundled research directory into a local registry."""
import argparse
import json
from .registry import Registry
from .research import load,import_research,SOURCES

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--db',default='data/demo-registry.sqlite3')
    p.add_argument('command',choices=['inspect','import'])
    args=p.parse_args()
    if args.command=='inspect':
        out=[]
        for source in SOURCES:
            meta,records=load(source)
            out.append({k:v for k,v in meta.items() if k not in ('rows','license_text')}|{'candidate_count':len(records)})
        print(json.dumps(out,indent=2))
    else:
        registry=Registry(args.db)
        registry.seed()
        print(json.dumps(import_research(registry),indent=2))
if __name__=='__main__': main()
