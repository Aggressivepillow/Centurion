"""Local backup and inspection recovery. No network requests."""
import argparse
import getpass
import json
import sqlite3
from pathlib import Path
from cryptography.exceptions import InvalidTag
from .backup_set import create_backup,verify_backup,recover_inspection

from .recovery_comparison import compare_recovery
from .data_location import data_root

def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest='cmd',required=True)
    c=sub.add_parser('create');c.add_argument('destination',type=Path);c.add_argument('--root',type=Path,default=data_root())
    c.add_argument('--include-operations',action='store_true',help='Include sensitive, not separately encrypted operational metadata; use encrypted storage')
    v=sub.add_parser('verify');v.add_argument('backup',type=Path)
    r=sub.add_parser('recover');r.add_argument('backup',type=Path);r.add_argument('destination',type=Path)
    q=sub.add_parser('compare');q.add_argument('backup',type=Path);q.add_argument('current',type=Path)
    a=p.parse_args()
    try:
        secret=getpass.getpass('Vault passphrase: ')
        if a.cmd=='create':
            if input('Close other instances; type BACKUP to continue: ')!='BACKUP':return
            if a.include_operations and input('Operational ledgers are not separately encrypted. Use encrypted storage. Type INCLUDE to confirm: ')!='INCLUDE':return
            result=create_backup(a.root,a.destination,secret,include_operations=a.include_operations)
        elif a.cmd=='verify':result=verify_backup(a.backup,secret)
        elif a.cmd=='compare':
            if input('Close all instances and stop scheduled reviews. Type COMPARE: ')!='COMPARE':return
            current_secret=getpass.getpass('Current reference vault passphrase: ')
            result=compare_recovery(a.backup,a.current,secret,current_secret)
        else:
            if input('Inspection-only recovery into a NEW folder. Type RECOVER: ')!='RECOVER':return
            result=recover_inspection(a.backup,a.destination,secret)
        print(json.dumps(result,indent=2))
    except (ValueError,KeyError,OSError,InvalidTag,sqlite3.Error):
        p.exit(2,'Backup or recovery rejected. No existing destination overwritten.\n')
if __name__=='__main__':main()
