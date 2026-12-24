"""Authorized manual discovery and evidence review. No automatic network scans."""
import argparse
import getpass
import json
import webbrowser
from pathlib import Path
from cryptography.exceptions import InvalidTag
from .vault import Vault
from .local_keys import unlock
from .registry import Registry
from .research import import_research
from .exposure import ExposureLedger,launch_search
from .data_location import data_root

def main():
    p=argparse.ArgumentParser(description='Local public listing evidence review')
    p.add_argument('--root',type=Path,default=data_root())
    sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('list')
    for cmd in ('search','add'):
        s=sub.add_parser(cmd);s.add_argument('profile_id');s.add_argument('broker_id')
        if cmd=='search':s.add_argument('--engine',choices=['google','bing'],default='google')
    for cmd in ('open','history','record'):
        s=sub.add_parser(cmd);s.add_argument('exposure_id')
        if cmd=='record':s.add_argument('outcome',choices=['present','explicit_absence','blocked','uncertain'])
    a=p.parse_args()
    try:
        if not (a.root/'identity.vault').is_file():raise ValueError('Initialize vault first')
        key=unlock(a.root/'identity.key',getpass.getpass('Vault passphrase: '))
        vault=Vault(a.root/'identity.vault',key)
        ledger=ExposureLedger(a.root/'exposures.vault',key)
        if a.cmd in ('search','add'):
            registry=Registry(a.root/'registry.db');registry.seed();import_research(registry)
            broker=next((b for b in registry.list() if b.id==a.broker_id),None)
            if not broker:raise ValueError('Unknown broker ID')
            if a.cmd=='search':
                if input('This opens a browser search revealing your name to the selected search provider. Type SEARCH: ')!='SEARCH':return
                print('Browser opened:',launch_search(vault,a.profile_id,broker,a.engine,confirmed=True))
            else:
                if input('Type OBSERVED to confirm you actually inspected your own public listing: ')!='OBSERVED':return
                url=getpass.getpass('Specific HTTPS listing URL, no query/fragment: ')
                attrs={}
                for name in ('legal_name','emails','phones','addresses','birth_date'):
                    v=getpass.getpass('Observed '+name+' (optional, hidden): ').strip()
                    if v:attrs[name]=v
                print('Exposure ID:',ledger.add(vault,a.profile_id,broker,url,attrs,attested=True))
        elif a.cmd=='list':print(json.dumps(ledger.list(vault),indent=2))
        elif a.cmd=='history':print(json.dumps(ledger.history(vault,a.exposure_id),indent=2))
        elif a.cmd=='open':
            target=ledger.target(vault,a.exposure_id)
            if input('Type OPEN to revisit the specific listing in your normal browser: ')=='OPEN':webbrowser.open(target)
        else:
            if a.outcome=='explicit_absence':
                print('Use only if the same listing is explicitly reported absent or returns a genuine not-found status. A blocked page, failed request or search omission is not absence.')
            if input('Type ATTEST to record the actual observation: ')=='ATTEST':
                print(ledger.record(vault,a.exposure_id,a.outcome,attested=True))
    except (ValueError,KeyError,OSError,InvalidTag):
        p.exit(2,'Exposure operation rejected. Check authorization, vault and listing details.\n')
if __name__=='__main__':main()
