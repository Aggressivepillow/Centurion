import argparse
import getpass
import json
from pathlib import Path
from .desktop_core import DesktopCore
from .data_location import data_root
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=data_root())
    p.add_argument('command',choices=['plan','pause','resume','status'])
    a=p.parse_args()
    try:
        core=DesktopCore(a.root)
        if a.command=='plan':
            v=core.unlock_vault(getpass.getpass('Vault passphrase: '))
            result={'mode':'recommendations_only','items':core.removal_plan(v)}
        elif a.command=='status':result={'external_actions_paused':core.is_paused()}
        else:
            if input('Type '+a.command.upper()+' to confirm: ')!=a.command.upper():return
            result=core.set_paused(a.command=='pause',confirmed=True)
        print(json.dumps(result,indent=2))
    except Exception:p.exit(2,'Local planning or control operation rejected.\n')
if __name__=='__main__':main()
