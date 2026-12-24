"""One optional authorized search, displayed transiently in the terminal."""
import argparse
import getpass
from pathlib import Path
from .desktop_core import DesktopCore
from .data_location import data_root
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=data_root())
    p.add_argument('profile_id');p.add_argument('broker_id')
    a=p.parse_args()
    if input('Send self-profile name and selected domain to Brave Search API? Confirm terms and provider-side zero-overage limit. Type SEARCH: ')!='SEARCH':return
    try:
        c=DesktopCore(a.root)
        v=c.unlock_vault(getpass.getpass('Vault passphrase: '))
        result=c.search_candidates(v,a.profile_id,a.broker_id,getpass.getpass('Brave API key: '),confirmed=True,billing_confirmed=True)
        print('Unverified candidates — Brave Search API. Do not save or redirect this output.')
        for url in result['urls']:print(url)
        print('Local attempts:',result['monthly_attempts'],'/',result['monthly_limit'])
    except Exception:p.exit(2,'Search rejected or unavailable. No retry or credentials logged.\n')
if __name__=='__main__':main()
