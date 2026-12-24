"""Dedicated mailbox reply review, using optional interactive OAuth or a supplied token."""
import argparse
import getpass
import json
from pathlib import Path
from .outbound import DeliveryLedger
from .mail_review import review_mailbox
from .data_location import data_root

def main():
    p=argparse.ArgumentParser(description='Review possible replies without changing request status')
    p.add_argument('provider',choices=['gmail','outlook'])
    p.add_argument('--google-client',type=Path)
    p.add_argument('--microsoft-client')
    p.add_argument('--root',type=Path,default=data_root())
    p.add_argument('--limit',type=int,default=20)
    a=p.parse_args()
    if (a.google_client and a.provider!='gmail') or (a.microsoft_client and a.provider!='outlook'):
        p.error('OAuth client does not match mailbox provider')
    if input('Type DEDICATED to authorize read-only review of your dedicated mailbox: ')!='DEDICATED':return
    address=getpass.getpass('Mailbox address: ')
    try:
        if a.google_client:
            from .google_oauth import sign_in
            token=sign_in(a.google_client,confirmed=True)
        elif a.microsoft_client:
            from .ms_oauth import sign_in
            token=sign_in(a.microsoft_client,confirmed=True)
        else:token=getpass.getpass('OAuth access token: ')
        result=review_mailbox(a.provider,address,token,DeliveryLedger(a.root/'delivery.db'),dedicated_confirmed=True,limit=a.limit)
        print(json.dumps({'mode':'unverified_reply_candidates','matches':result},indent=2))
    except Exception:
        p.exit(2,'Mailbox review failed. Check authorization, client configuration and provider settings. No message status was changed.\n')
if __name__=='__main__':main()
