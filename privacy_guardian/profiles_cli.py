"""Local terminal vault management; no web profile endpoint or network calls."""
import argparse
import getpass
import json
import os
from pathlib import Path
from cryptography.exceptions import InvalidTag
from .local_keys import create,unlock
from .vault import Vault
from .data_location import data_root

def main():
    p=argparse.ArgumentParser(description='Local encrypted profile management (development pilot)')
    p.add_argument('--root',default=str(data_root()))
    sub=p.add_subparsers(dest='command',required=True)
    sub.add_parser('init')
    sub.add_parser('list')
    add=sub.add_parser('add')
    add.add_argument('--family',action='store_true')
    for command in ('revoke','delete'):
        s=sub.add_parser(command);s.add_argument('id')
    backup=sub.add_parser('backup');backup.add_argument('destination')
    a=p.parse_args()
    root=Path(a.root)
    keyfile=root/'identity.key'
    db=root/'identity.vault'
    try:
        if a.command=='init':
            if keyfile.exists() or db.exists(): raise ValueError('Existing vault files; refusing to overwrite')
            secret=getpass.getpass('New vault passphrase: ')
            if secret!=getpass.getpass('Repeat passphrase: '): raise ValueError('Passphrases differ')
            key=create(keyfile,secret)
            Vault(db,key)
            print('Vault initialized. Back up the wrapped key separately; losing the passphrase prevents recovery.')
            return
        if not keyfile.is_file() or not db.is_file(): raise ValueError('Initialize or restore the vault first')
        key=unlock(keyfile,getpass.getpass('Vault passphrase: '))
        v=Vault(db,key)
        if a.command=='list':
            print(json.dumps([{'id':i,'authorization':v.get(i)['authorization']} for i in v.list_profiles()],indent=2))
        elif a.command=='add':
            if a.family and input('Confirm explicit permission from this adult subject (type CONSENT): ')!='CONSENT':
                raise ValueError('Consent required')
            if not a.family and input('Confirm this is your own profile (type SELF): ')!='SELF':
                raise ValueError('Self authorization required')
            attrs={}
            for field in ('legal_name','emails','phones','addresses'):
                value=getpass.getpass(field+' (optional; one value, input hidden): ').strip()
                if value: attrs[field]=value
            if 'legal_name' not in attrs: raise ValueError('Name required')
            print('Profile ID:',v.put(attrs,'explicit_subject_consent' if a.family else 'self'))
        elif a.command in ('revoke','delete'):
            if input('Type '+a.command.upper()+' to confirm: ')!=a.command.upper(): raise ValueError('Confirmation required')
            if a.command=='revoke': v.revoke(a.id)
            else: v.delete(a.id)
            print('Local operation completed. Existing copies and previously submitted requests are unaffected.')
        elif a.command=='backup':
            v.backup(a.destination)
            print('Encrypted database snapshot saved. Separately preserve the corresponding wrapped key.')
    except (ValueError,KeyError,OSError,InvalidTag):
        p.exit(2,'Vault operation rejected or authentication failed. No personal details logged.\n')

if __name__=='__main__': main()
