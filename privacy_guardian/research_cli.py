"""Inspect/import the bundled research directory into a local registry."""
import argparse
import json
from .registry import Registry
from .research import load,import_research

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--db',default='data/demo-registry.sqlite3')
    p.add_argument('command',choices=['inspect','import'])
    args=p.parse_args()
    if args.command=='inspect':
        meta,records=load()
        print(json.dumps({k:v for k,v in meta.items() if k!='rows'}|{'candidate_count':len(records)},indent=2))
    else:
        registry=Registry(args.db)
        registry.seed()
        print(json.dumps(import_research(registry),indent=2))
if __name__=='__main__': main()
