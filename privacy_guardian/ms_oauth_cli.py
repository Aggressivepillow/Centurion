import argparse
import getpass
import json
import imaplib
from .ms_oauth import review

def main():
    p=argparse.ArgumentParser(description='Interactive Microsoft dedicated mailbox review')
    p.add_argument('client_id')
    p.add_argument('--limit',type=int,default=20)
    a=p.parse_args()
    if input('Type DEDICATED to authorize review of your dedicated mailbox: ')!='DEDICATED':return
    address=getpass.getpass('Dedicated mailbox address: ')
    try:
        rows=review(a.client_id,address,dedicated_confirmed=True,limit=a.limit)
        print(json.dumps({'mode':'unverified_header_review','messages':rows},indent=2,ensure_ascii=True))
    except (ValueError,OSError,ImportError,imaplib.IMAP4.error):
        p.exit(2,'Sign-in or mailbox review failed. Check app registration, account, consent and IMAP settings.\n')
if __name__=='__main__':main()
