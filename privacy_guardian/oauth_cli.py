"""Local opt-in OAuth enrollment, status, on-demand review and disconnect."""
import argparse
import getpass
import json
from pathlib import Path
from .local_keys import unlock
from .vault import Vault
from .oauth_store import OAuthStore
from .oauth_sessions import enroll,review_saved
from .outbound import DeliveryLedger
from .data_location import data_root

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=data_root())
    sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('status')
    e=sub.add_parser('enroll');e.add_argument('provider',choices=['gmail','outlook']);e.add_argument('client')
    for cmd in ('review','disconnect'):
        s=sub.add_parser(cmd);s.add_argument('provider',choices=['gmail','outlook'])
        if cmd=='review':s.add_argument('--limit',type=int,default=20)
    a=p.parse_args()
    try:
        if not (a.root/'identity.vault').is_file():raise ValueError('Initialize vault first')
        vault=Vault(a.root/'identity.vault',unlock(a.root/'identity.key',getpass.getpass('Vault passphrase: ')))
        store=OAuthStore(a.root,vault)
        if a.cmd=='status':result=store.status()
        elif a.cmd=='enroll':
            if input('Store renewable credentials for a dedicated authorized mailbox? Type ENROLL: ')!='ENROLL':return
            mailbox=getpass.getpass('Dedicated mailbox address: ')
            result=enroll(store,a.provider,mailbox,a.client,confirmed=True)
        elif a.cmd=='review':
            if input('Type REVIEW to authorize this read-only mailbox access: ')!='REVIEW':return
            result={'mode':'unverified_reply_candidates','matches':review_saved(store,DeliveryLedger(a.root/'delivery.db'),a.provider,confirmed=True,limit=a.limit)}
        else:
            if input('Type DISCONNECT to delete local credential cache (not provider consent): ')!='DISCONNECT':return
            store.disconnect(a.provider);result={'disconnected_locally':True,'provider_revocation_required':True}
        print(json.dumps(result,indent=2))
    except Exception:
        p.exit(2,'OAuth operation rejected or unavailable. Check vault, provider consent, application configuration and mailbox settings. No credentials logged.\n')
if __name__=='__main__':main()
