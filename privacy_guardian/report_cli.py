"""Generate a local aggregate operational report after vault unlock."""
import argparse
import getpass
import json
from pathlib import Path
from .desktop_core import DesktopCore
from .data_location import data_root
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=data_root())
    p.add_argument('--output',type=Path)
    a=p.parse_args()
    try:
        c=DesktopCore(a.root);v=c.unlock_vault(getpass.getpass('Vault passphrase: '))
        if a.output:
            if input('Export local aggregate activity outside the data directory? Type EXPORT: ')!='EXPORT':return
            c.export_operational_report(v,a.output,confirmed=True)
            print('Aggregate report saved.')
        else:print(json.dumps(c.operational_report(v),indent=2))
    except Exception:p.exit(2,'Report unavailable or destination already exists. No private details logged.\n')
if __name__=='__main__':main()
