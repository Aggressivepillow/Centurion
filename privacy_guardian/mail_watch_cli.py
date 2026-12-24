"""Foreground local polling session. Ctrl+C stops; no installed daemon or sending."""
import argparse
import getpass
import json
from pathlib import Path
from .vault import Vault
from .local_keys import unlock
from .oauth_store import OAuthStore
from .outbound import DeliveryLedger
from .mail_watch import watch
from .data_location import data_root

def main():
    p=argparse.ArgumentParser()
    p.add_argument('provider',choices=['gmail','outlook'])
    p.add_argument('--root',type=Path,default=data_root())
    p.add_argument('--polls',type=int,default=4)
    p.add_argument('--interval',type=int,default=900)
    a=p.parse_args()
    if input('Authorize repeated read-only mailbox reviews for this local session? Type WATCH: ')!='WATCH':return
    try:
        if not (a.root/'identity.vault').is_file():raise ValueError('Initialize vault')
        vault=Vault(a.root/'identity.vault',unlock(a.root/'identity.key',getpass.getpass('Vault passphrase: ')))
        watch(OAuthStore(a.root,vault),DeliveryLedger(a.root/'delivery.db'),a.provider,confirmed=True,
              polls=a.polls,interval=a.interval,emit=lambda row:print(json.dumps(row),flush=True))
    except KeyboardInterrupt:print('Mailbox review session stopped.')
    except Exception:p.exit(2,'Mailbox watch rejected or unavailable. No credentials logged.\n')
if __name__=='__main__':main()
