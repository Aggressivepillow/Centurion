"""Inspect a dedicated mailbox locally; no messages sent, altered or retained."""
import argparse
import getpass
import json
import imaplib
from .mail_transport import mailbox_review

def main():
    p=argparse.ArgumentParser(description='Read-only dedicated mailbox review')
    p.add_argument('provider',choices=['gmail','outlook'])
    p.add_argument('--limit',type=int,default=20)
    a=p.parse_args()
    if input('Type DEDICATED to confirm authorized dedicated mailbox access: ')!='DEDICATED':
        p.exit(2,'Authorization required\n')
    address=getpass.getpass('Mailbox address: ')
    token=getpass.getpass('OAuth access token (not account password): ')
    try:
        rows=mailbox_review(a.provider,address,token,dedicated_confirmed=True,limit=a.limit)
        print(json.dumps({'mode':'unverified_header_review','messages':rows},indent=2,ensure_ascii=True))
    except (ValueError,OSError,imaplib.IMAP4.error):
        p.exit(2,'Mailbox connection or review failed. Check token scopes, expiry and provider settings.\n')
if __name__=='__main__': main()
