"""Run a bounded monitor in a local terminal. No installed daemon."""
import argparse
import getpass
import json
from pathlib import Path
from .desktop_core import DesktopCore
from .monitor_session import run
from .data_location import data_root

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=data_root())
    p.add_argument('--provider',choices=['gmail','outlook'])
    p.add_argument('--polls',type=int,default=16)
    p.add_argument('--interval',type=int,default=900)
    a=p.parse_args()
    if input('Authorize a bounded unlocked review session'+(' including dedicated mailbox access' if a.provider else '')+'? Type MONITOR: ')!='MONITOR':return
    try:
        c=DesktopCore(a.root);v=c.unlock_vault(getpass.getpass('Vault passphrase: '))
        run(a.root,v,confirmed=True,provider=a.provider,polls=a.polls,interval=a.interval,emit=lambda r:print(json.dumps(r),flush=True))
    except KeyboardInterrupt:print('Monitoring stopped.')
    except Exception:p.exit(2,'Monitoring rejected. No private details logged.\n')
if __name__=='__main__':main()
