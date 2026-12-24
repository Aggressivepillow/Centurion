import argparse
import getpass
import json
from pathlib import Path
from .service_credentials import enroll,revoke
from .service_runs import scheduled as run
from .data_location import data_root

def main():
    p=argparse.ArgumentParser()
    p.add_argument('command',choices=['enroll','revoke','review'])
    p.add_argument('--root',type=Path,default=data_root())
    a=p.parse_args()
    try:
        if a.command=='enroll':
            print('Your OS account can recover the full vault key without the passphrase for 30 days. Same-account software may recover it too. Linux requires an available unlocked Secret Service keyring.')
            if input('Type ENROLL to authorize: ')!='ENROLL':return
            r=enroll(a.root,getpass.getpass('Vault passphrase: '),confirmed=True)
        elif a.command=='revoke':
            if input('Stop active tasks first. Type REVOKE: ')!='REVOKE':return
            r=revoke(a.root,confirmed=True)
        else:r=run(a.root)
        print(json.dumps(r,indent=2))
        if r.get('status') in ('unavailable','busy'):p.exit(2)
    except Exception:p.exit(2,'Local service credential or review unavailable.\n')
if __name__=='__main__':main()
