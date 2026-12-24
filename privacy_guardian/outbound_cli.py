"""Send one reviewed request with explicit local approval, or inspect delivery ledger."""
import argparse
import getpass
import json
from pathlib import Path
from .outbound import DeliveryLedger,send_approved,PROCEDURES
from . import laws
from .vault import Vault
from .local_keys import unlock
from cryptography.exceptions import InvalidTag
from .data_location import data_root

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=data_root())
    sub=p.add_subparsers(dest='command',required=True)
    sub.add_parser('status');sub.add_parser('due')
    r=sub.add_parser('record');r.add_argument('request_id');r.add_argument('event',choices=['smtp_accepted','acknowledged','completion_claimed','manual_review','recurrence'])
    s=sub.add_parser('send')
    s.add_argument('procedure',choices=PROCEDURES)
    s.add_argument('profile_id')
    s.add_argument('provider',choices=['gmail','outlook'])
    s.add_argument('--email-index',type=int,default=0)
    sub.add_parser('laws',help='List reviewed jurisdictions for letter wording')
    j=sub.add_parser('jurisdiction',help='Show or choose the law a profile\'s letters cite')
    j.add_argument('profile_id');j.add_argument('key',nargs='?',help="jurisdiction key, or 'generic' for the plain letter")
    a=p.parse_args()
    if a.command=='laws':
        print(json.dumps([{'key':k,'label':v['label'],'law':v['law'],'regulator':v['regulator']} for k,v in laws.JURISDICTIONS.items()],indent=2));return
    ledger=DeliveryLedger(a.root/'delivery.db')
    if a.command=='jurisdiction':
        try:
            if a.key is not None:ledger.set_jurisdiction(a.profile_id,None if a.key=='generic' else a.key)
            key=ledger.jurisdiction(a.profile_id)
        except ValueError:p.exit(2,'Unknown profile ID or jurisdiction. Run the laws command for keys.\n')
        print(json.dumps({'jurisdiction':key or 'generic','complaint_route':laws.complaint_route(key) if key else None},indent=2));return
    if a.command=='record':
        if input('Type ATTEST to record an actual reviewed event: ')!='ATTEST':return
        try:ledger.review(a.request_id,a.event,attested=True)
        except ValueError:p.exit(2,'Review rejected.\n')
        print('Review recorded; not independent verification.');return
    if a.command!='send':
        print(json.dumps(ledger.list() if a.command=='status' else ledger.due(),indent=2));return
    if input('Type DEDICATED to confirm a dedicated authorized mailbox: ')!='DEDICATED':return
    try:
        if not (a.root/'identity.vault').is_file():raise ValueError('Vault not initialized')
        vault=Vault(a.root/'identity.vault',unlock(a.root/'identity.key',getpass.getpass('Vault passphrase: ')))
        sender=getpass.getpass('Dedicated mailbox email: ')
        token=getpass.getpass('SMTP OAuth access token: ')
        def approve(message):
            print('Recipient:',message['To'])
            print('Subject:',message['Subject'])
            print(message.get_content())
            return input('Type SEND to approve this exact request: ')=='SEND'
        print(json.dumps(send_approved(vault,ledger,a.profile_id,a.procedure,a.provider,sender,token,approve=approve,dedicated_confirmed=True,email_index=a.email_index)))
    except (ValueError,KeyError,OSError,InvalidTag):
        p.exit(2,'Request blocked or vault unavailable. Inspect the local ledger before attempting any further request.\n')
if __name__=='__main__':main()
