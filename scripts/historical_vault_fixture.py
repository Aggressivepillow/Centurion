"""Disposable CI fixture for compatibility of two actual source/runtime versions."""
import argparse
import hashlib
import os
import re
import sys
from pathlib import Path

PASS='synthetic-cross-runtime-fixture-only!'
OLD={'legal_name':'Synthetic Historical','emails':['historical@example.invalid']}
NEW={'legal_name':'Synthetic Current','emails':['current@example.invalid']}
BACK={'legal_name':'Synthetic Rollback','emails':['rollback@example.invalid']}

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('phase',choices=('create','upgrade','rollback','verify'))
    p.add_argument('runtime',choices=('3.12.10','3.14.11'))
    a=p.parse_args()
    if os.environ.get('GITHUB_ACTIONS')!='true' or os.environ.get('RUNNER_OS')!='Windows':
        raise ValueError('Disposable Windows CI only')
    root=a.root.resolve()
    if root.parent!=Path(os.environ['RUNNER_TEMP']).resolve() or not re.fullmatch(r'pg-cross-runtime-[a-f0-9]{32}',root.name):
        raise ValueError('Unexpected synthetic fixture location')
    if '.'.join(map(str,sys.version_info[:3]))!=a.runtime:
        raise ValueError('Wrong runtime')
    source=Path.cwd().resolve()
    if source.parent!=Path(os.environ['GITHUB_WORKSPACE']).resolve() or source.name not in ('historical','current'):
        raise ValueError('Unexpected source checkout')
    if (source.name=='historical')!=(a.runtime=='3.12.10'):
        raise ValueError('Wrong checkout/runtime combination')
    if (a.phase in ('create','rollback'))!=(source.name=='historical'):
        raise ValueError('Wrong phase runtime')
    sys.path.insert(0,str(source))
    import privacy_guardian
    from privacy_guardian.local_keys import create,unlock
    from privacy_guardian.vault import Vault
    if Path(privacy_guardian.__file__).resolve().parent!=source/'privacy_guardian':
        raise ValueError('Wrong imported source')
    key=root/'identity.key'
    db=root/'identity.vault'
    def verify(v,expected):
        found=[v.get(i) for i in v.list_profiles()]
        wanted=[{'attributes':attrs,'authorization':'self'} for attrs in expected]
        if len(found)!=len(wanted) or any(x not in found for x in wanted):
            raise ValueError('Unexpected synthetic profile contents')
    if a.phase=='create':
        if any(root.iterdir()):raise ValueError('Expected empty fixture')
        v=Vault(db,create(key,PASS))
        v.put(OLD,'self')
        verify(v,[OLD])
    else:
        before=(digest(key),digest(db))
        v=Vault(db,unlock(key,PASS))
        expected={'upgrade':[OLD],'rollback':[OLD,NEW],'verify':[OLD,NEW,BACK]}[a.phase]
        verify(v,expected)
        if (digest(key),digest(db))!=before:
            raise ValueError('Read-only verification changed fixture')
        if a.phase!='verify':
            attrs=NEW if a.phase=='upgrade' else BACK
            v.put(attrs,'self')
            verify(v,expected+[attrs])
            if digest(key)!=before[0]:raise ValueError('Wrapped key unexpectedly changed')
    print(f'{a.phase}: {source.name} CPython {a.runtime} authenticated synthetic records')
if __name__=='__main__':main()
