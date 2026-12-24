"""Local recurring discovery review without API credentials."""
import argparse
import getpass
import json
from pathlib import Path
from .desktop_core import DesktopCore
from .data_location import data_root

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=data_root())
    s=p.add_subparsers(dest='cmd',required=True)
    a=s.add_parser('add');a.add_argument('profile');a.add_argument('broker')
    s.add_parser('list')
    for cmd in ('open','record','remove'):
        a=s.add_parser(cmd);a.add_argument('id')
        if cmd=='open':a.add_argument('--engine',choices=['google','bing'],default='google')
        if cmd=='record':a.add_argument('outcome',choices=['reviewed','blocked','deferred'])
    a=p.parse_args()
    try:
        c=DesktopCore(a.root);v=c.unlock_vault(getpass.getpass('Vault passphrase: '));w=c.discovery_watch(v)
        if a.cmd=='list':r=w.list()
        elif a.cmd=='add':
            if input('Create local watch? Type WATCH: ')!='WATCH':return
            r={'id':w.add(a.profile,c.broker(a.broker),confirmed=True)}
        elif a.cmd=='open':
            if input('Disclose your name and broker domain to search engine? Type SEARCH: ')!='SEARCH':return
            r={'browser_opened':w.launch(a.id,c.registry,a.engine,confirmed=True)}
        elif a.cmd=='record':
            expected=w.get(a.id)
            if input('Attest actual search review outcome? Type REVIEW: ')!='REVIEW':return
            r={'next_review':w.record(a.id,a.outcome,attested=True,expected=expected)}
        else:
            if input('Remove local watch? Type REMOVE: ')!='REMOVE':return
            r={'removed':w.remove(a.id,confirmed=True)}
        print(json.dumps(r,indent=2))
    except Exception:p.exit(2,'Watch operation rejected. No private details logged.\n')
if __name__=='__main__':main()
