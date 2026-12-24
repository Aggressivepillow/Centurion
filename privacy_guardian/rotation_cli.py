"""Stage a rotated inspection copy without changing the active vault."""
import argparse
import getpass
import json
from pathlib import Path
from .rotation import stage
from .data_location import data_root

def main():
    p=argparse.ArgumentParser()
    p.add_argument('destination',type=Path)
    p.add_argument('--root',type=Path,default=data_root())
    p.add_argument('--include-operations',action='store_true')
    p.add_argument('--verify-migration',action='store_true')
    a=p.parse_args()
    if a.verify_migration:
        try:
            from .migration_inventory import verify
            print(json.dumps(verify(a.destination,getpass.getpass('Migration passphrase: ')),indent=2))
        except Exception:p.exit(2,'Migration inventory invalid or unavailable.\n')
        return
    if input('Close all other app/CLI instances. Create a separate rotated inspection copy, not an active vault? Type ROTATE: ')!='ROTATE':return
    try:
        old=getpass.getpass('Current passphrase: ')
        new=getpass.getpass('New unique passphrase: ')
        if new!=getpass.getpass('Repeat new passphrase: '):raise ValueError('Passphrases differ')
        print(json.dumps(stage(a.root,a.destination,old,new,confirmed=True,include_operations=a.include_operations),indent=2))
    except Exception:p.exit(2,'Rotation staging rejected or unavailable. Original vault not replaced.\n')
if __name__=='__main__':main()
