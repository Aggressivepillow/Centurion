"""Offline CycloneDX 1.6 inventory of resolved Python build distributions.

Build environment inventory, not a binary composition scan or signature.
"""
import argparse
import importlib.metadata
import json
import re
from pathlib import Path
from urllib.parse import quote

def inventory(distributions,commit):
    if not re.fullmatch(r'[0-9a-f]{40}',commit):raise ValueError('Expected full source commit SHA')
    components={}
    for dist in distributions:
        name=dist.metadata.get('Name')
        version=dist.version
        if not isinstance(name,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*',name) or not isinstance(version,str) or not version or len(version)>200 or not version.isascii() or any(ord(c)<33 or ord(c)>126 for c in version):
            raise ValueError('Invalid distribution metadata')
        canonical=re.sub(r'[-_.]+','-',name).lower()
        purl='pkg:pypi/'+canonical+'@'+quote(version,safe='')
        if canonical in components:raise ValueError('Duplicate distribution name')
        components[canonical]={'type':'library','name':canonical,'version':version,'purl':purl,'bom-ref':purl}
    if not components:raise ValueError('Empty build environment')
    return {'bomFormat':'CycloneDX','specVersion':'1.6','version':1,
            'metadata':{'component':{'type':'application','name':'Privacy Guardian','version':commit},
                        'properties':[{'name':'privacy-guardian:inventory-scope','value':'resolved-python-build-environment-not-binary-analysis'}]},
            'components':[components[name] for name in sorted(components)]}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('destination',type=Path);parser.add_argument('--commit',required=True)
    args=parser.parse_args()
    result=inventory(importlib.metadata.distributions(),args.commit)
    with args.destination.open('x',encoding='utf-8') as f:
        json.dump(result,f,indent=2,sort_keys=True);f.write('\n')

if __name__=='__main__':main()
