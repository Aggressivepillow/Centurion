"""CI-only synthetic encrypted vault fixture. Never target a real profile."""
import argparse
import hashlib
import json
from pathlib import Path
from privacy_guardian.local_keys import create, unlock
from privacy_guardian.vault import Vault

PASSPHRASE = 'synthetic-ci-fixture-only-2026!'
ATTRIBUTES = {'legal_name':'Synthetic Install Lifecycle','emails':['fixture@example.invalid']}

def check(root):
    keyfile=root/'identity.key'
    vaultfile=root/'identity.vault'
    before={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (keyfile,vaultfile)}
    v=Vault(vaultfile,unlock(keyfile,PASSPHRASE))
    ids=v.list_profiles()
    if len(ids)!=1 or v.get(ids[0])!={'attributes':ATTRIBUTES,'authorization':'self'}:
        raise ValueError('Synthetic vault data changed')
    after={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (keyfile,vaultfile)}
    if before!=after:raise ValueError('Fixture verification modified files')
    return after

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=('create','check'))
    parser.add_argument('root',type=Path)
    a=parser.parse_args()
    if a.root.resolve()!=(Path.home()/'.privacy-guardian').resolve():
        raise ValueError('Unexpected fixture root')
    if a.action=='create':
        if not a.root.is_dir() or any(a.root.iterdir()):
            raise ValueError('Expected empty disposable runner data directory')
        v=Vault(a.root/'identity.vault',create(a.root/'identity.key',PASSPHRASE))
        v.put(ATTRIBUTES,'self')
    print(json.dumps(check(a.root),sort_keys=True))
if __name__=='__main__':main()
