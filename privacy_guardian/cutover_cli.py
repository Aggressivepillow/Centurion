"""Offline controlled migration cutover. Never starts external operations."""
import argparse
import getpass
import json
from pathlib import Path
from .cutover import cutover
from .data_location import data_root

def main():
    p=argparse.ArgumentParser()
    p.add_argument('destination',type=Path)
    p.add_argument('--root',type=Path,default=data_root())
    a=p.parse_args()
    print('Stop ALL application instances, timers, scheduled tasks and other writers. Back up the source. Reconcile current consent, outstanding/uncertain requests and mailbox status. Do not use older versions or resume the retired directory.')
    if input('Confirm all of the above and a one-way cutover. Type CUTOVER: ')!='CUTOVER':return
    try:
        old=getpass.getpass('Current passphrase: ')
        new=getpass.getpass('New unique passphrase: ')
        if new!=getpass.getpass('Repeat new passphrase: '):raise ValueError('Passphrases differ')
        print(json.dumps(cutover(a.root,a.destination,old,new,confirmed=True,reconciled=True),indent=2))
        print('Open only the new directory with --root. It remains paused. Recheck outstanding requests before an explicit resume. Re-enroll mailbox credentials as needed.')
    except Exception:p.exit(2,'Cutover rejected or interrupted. Inspect both directories and markers; do not remove markers or resume either directory as a shortcut.\n')
if __name__=='__main__':main()
