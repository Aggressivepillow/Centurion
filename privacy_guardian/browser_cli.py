"""Opt-in supervised browser session using a passphrase-unlocked self profile."""
import argparse
import getpass
from pathlib import Path
from cryptography.exceptions import InvalidTag
from .vault import Vault
from .local_keys import unlock
from .playwright_assist import session

def main():
    p=argparse.ArgumentParser()
    p.add_argument('profile_id')
    p.add_argument('--root',default=str(Path.home()/'.privacy-guardian'))
    p.add_argument('--email-index',type=int,default=0)
    a=p.parse_args()
    if input('Type OPEN to open the Epsilon DMS form in an isolated browser: ')!='OPEN': return
    root=Path(a.root)
    try:
        if not (root/'identity.vault').is_file(): raise ValueError('Vault unavailable')
        key=unlock(root/'identity.key',getpass.getpass('Vault passphrase: '))
        v=Vault(root/'identity.vault',key)
        def confirm(email):
            # Do not log actual address. User selects index in local profile.
            return input('Type PREFILL to disclose your selected email to Epsilon (site scripts may receive it): ')=='PREFILL'
        print(session(v,a.profile_id,a.email_index,approved=True,confirm=confirm))
    except (ValueError,KeyError,OSError,InvalidTag,ImportError):
        p.exit(2,'Browser assistance stopped. Check vault, browser installation and current procedure; use manual form if necessary.\n')
if __name__=='__main__': main()
