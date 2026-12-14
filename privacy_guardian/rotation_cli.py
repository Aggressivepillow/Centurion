"""Stage a rotated inspection copy without changing the active vault."""
import argparse
import getpass
import json
from pathlib import Path
from .rotation import stage

def main():
    p=argparse.ArgumentParser()
    p.add_argument('destination',type=Path)
    p.add_argument('--root',type=Path,default=Path.home()/'.privacy-guardian')
    a=p.parse_args()
    if input('Close all other app/CLI instances. Create a separate rotated inspection copy, not an active vault? Type ROTATE: ')!='ROTATE':return
    try:
        old=getpass.getpass('Current passphrase: ')
        new=getpass.getpass('New unique passphrase: ')
        if new!=getpass.getpass('Repeat new passphrase: '):raise ValueError('Passphrases differ')
        print(json.dumps(stage(a.root,a.destination,old,new,confirmed=True),indent=2))
    except Exception:p.exit(2,'Rotation staging rejected or unavailable. Original vault not replaced.\n')
if __name__=='__main__':main()
