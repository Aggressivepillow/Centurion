"""Local application diagnostics and passphrase changes."""
import argparse
import getpass
import json
from pathlib import Path
from .maintenance import health,change_local_passphrase
from .data_location import data_root

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=data_root())
    p.add_argument('command',choices=['health','change-passphrase'])
    a=p.parse_args()
    try:
        if a.command=='health':result=health(a.root)
        else:
            if input('Close other instances. Confirm a current backup exists. Type REWRAP: ')!='REWRAP':return
            old=getpass.getpass('Current passphrase: ')
            new=getpass.getpass('New passphrase: ')
            if new!=getpass.getpass('Repeat new passphrase: '):raise ValueError('Passphrases differ')
            result=change_local_passphrase(a.root,old,new,confirmed=True)
        print(json.dumps(result,indent=2))
    except Exception:p.exit(2,'Maintenance operation rejected or unavailable. No secrets logged.\n')
if __name__=='__main__':main()
