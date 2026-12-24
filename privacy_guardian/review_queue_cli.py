import argparse
import getpass
import json
from pathlib import Path
from .vault import Vault
from .local_keys import unlock
from .review_queue import queue
from .data_location import data_root

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=data_root())
    a=p.parse_args()
    try:
        if not (a.root/'identity.vault').is_file():raise ValueError('Initialize vault')
        v=Vault(a.root/'identity.vault',unlock(a.root/'identity.key',getpass.getpass('Vault passphrase: ')))
        print(json.dumps({'mode':'local_review_only','items':queue(a.root,v)},indent=2))
    except Exception:p.exit(2,'Review queue unavailable. No personal information logged.\n')
if __name__=='__main__':main()
