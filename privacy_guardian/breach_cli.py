"""Interactive free breach assistance; never pass passwords on command lines."""
import argparse
import getpass
import json
from pathlib import Path
from .breach import assess,open_guide
from .data_location import data_root

def main():
    p=argparse.ArgumentParser()
    p.add_argument('command',choices=['password','email_check','notifications','password_check'])
    p.add_argument('--root',type=Path,default=data_root())
    a=p.parse_args()
    try:
        if a.command=='password':
            if input('Check one of your own passwords? Only five SHA-1 hash characters will be transmitted. Type CHECK: ')!='CHECK':return
            secret=getpass.getpass('Password (not stored): ')
            r=assess(a.root,secret,confirmed=True)
            del secret
            print(json.dumps(r))
        elif input('Open the official HIBP website? Type OPEN: ')=='OPEN':open_guide(a.root,a.command,confirmed=True)
    except Exception:p.exit(2,'Breach check rejected or unavailable. No password details logged.\n')
if __name__=='__main__':main()
