"""Bounded dedicated inbox review. Credentials and message content not retained."""
import argparse
import getpass
import imaplib
import json
from pathlib import Path
from .outbound import DeliveryLedger
from .inbox_review import review_inbox
from .data_location import data_root

def main():
    p=argparse.ArgumentParser()
    p.add_argument('provider',choices=['gmail','outlook'])
    p.add_argument('--root',type=Path,default=data_root())
    p.add_argument('--limit',type=int,default=20)
    a=p.parse_args()
    if input('Type DEDICATED to authorize reading this dedicated mailbox: ')!='DEDICATED':return
    address=getpass.getpass('Mailbox address: ')
    token=getpass.getpass('IMAP OAuth access token: ')
    try:
        rows=review_inbox(DeliveryLedger(a.root/'delivery.db'),a.provider,address,token,dedicated_confirmed=True,limit=a.limit)
        print(json.dumps({'mode':'untrusted_reply_review','messages':rows},indent=2,ensure_ascii=True))
    except (ValueError,OSError,imaplib.IMAP4.error):
        p.exit(2,'Inbox review failed. Check provider settings and token expiry.\n')
if __name__=='__main__':main()
