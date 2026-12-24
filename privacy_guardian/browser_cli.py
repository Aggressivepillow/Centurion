"""Opt-in supervised browser session using a passphrase-unlocked self profile."""
import argparse
import getpass
from pathlib import Path
from cryptography.exceptions import InvalidTag
from .vault import Vault
from .local_keys import unlock
from .playwright_assist import session,PREFILL as SUPPORTED,PROCEDURE
from .data_location import data_root

def main():
    p=argparse.ArgumentParser()
    p.add_argument('profile_id')
    p.add_argument('--root',default=str(data_root()))
    p.add_argument('--email-index',type=int,default=0)
    p.add_argument('--procedure',choices=sorted(SUPPORTED),default=PROCEDURE)
    p.add_argument('--include-name',action='store_true',help='Optional separate full-name disclosure for PDL only')
    a=p.parse_args()
    if a.include_name and a.procedure!='pdl-sale-optout':p.error('--include-name requires pdl-sale-optout')
    label=SUPPORTED[a.procedure]
    if input('Confirm current provider terms permit supervised assistance. Type OPEN to open '+label+' in an isolated browser: ')!='OPEN': return
    root=Path(a.root)
    try:
        if not (root/'identity.vault').is_file(): raise ValueError('Vault unavailable')
        key=unlock(root/'identity.key',getpass.getpass('Vault passphrase: '))
        v=Vault(root/'identity.vault',key)
        def confirm(email):
            # Do not log actual address. User selects index in local profile.
            return input('Inspect the exact form and confirm its email field. Type PREFILL to disclose your selected email to '+label+' (site scripts may receive it): ')=='PREFILL'
        def confirm_name(name):
            return input('Inspect the unique full-name field. Type NAME to disclose your stored legal name (site scripts may receive it): ')=='NAME'
        print(session(v,a.profile_id,a.email_index,approved=True,confirm=confirm,confirm_name=confirm_name if a.include_name else None,procedure_id=a.procedure))
    except (ValueError,KeyError,OSError,InvalidTag,ImportError):
        p.exit(2,'Browser assistance stopped. Check vault, browser installation and current procedure; use manual form if necessary.\n')
if __name__=='__main__': main()
