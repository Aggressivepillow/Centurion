"""Synthetic CI-only SQLite compatibility rehearsal and pinned candidate staging."""
import argparse
import hashlib
import os
import shutil
import zipfile
from pathlib import Path
from datetime import datetime,timezone,timedelta
from .desktop_core import DesktopCore

VERSION='3.55.0'
ARCHIVE_SHA3='5f7a30b2c16df8173222e9f2d32713ee894c0b8bc71e378d5880043ed3820a14'
SOURCE_ID='2026-12-07 14:18:39 c63252be05c68d554991a6c822b67595ea358916c16f2c27d1c611000e56a985'
PASSWORD='synthetic-sqlite-ci-fixture-only!'
ATTR={'legal_name':'Synthetic SQLite Owner','emails':['fixture@example.invalid']}
NOW=datetime(2026,12,14,tzinfo=timezone.utc)

def ci():
    if os.environ.get('GITHUB_ACTIONS')!='true' or os.environ.get('RUNNER_OS')!='Windows':
        raise ValueError('Disposable Windows CI only')
    return Path(os.environ['RUNNER_TEMP']).resolve()

def fixture(root,phase):
    temp=ci()
    if root is None:raise ValueError('Explicit temporary fixture root required')
    root=Path(root).resolve()
    if root.parent!=temp or not root.name.startswith('pg-sqlite-fixture-'):
        raise ValueError('Unexpected fixture directory')
    if phase=='create' and root.exists():raise ValueError('Fresh fixture required')
    if phase!='create' and (not root.is_dir() or not (root/'identity.key').is_file() or not (root/'identity.vault').is_file()):
        raise ValueError('Existing fixture required')
    core=DesktopCore(root)
    if phase=='create':
        v=core.initialize_vault(PASSWORD)
        i=v.put(ATTR,'self')
        core.discovery_watch(v).add(i,core.broker('apollo'),confirmed=True,now=NOW)
        core.set_paused(True,confirmed=True)
    else:
        v=core.unlock_vault(PASSWORD)
        ids=v.list_profiles()
        if len(ids)!=1 or v.get(ids[0])!={'attributes':ATTR,'authorization':'self'}:raise ValueError('Fixture identity changed')
        i=ids[0]
    watch=core.discovery_watch(v)
    rows=watch.list(NOW,profile_id=i)
    if len(rows)!=1 or rows[0]['broker_id']!='apollo' or not core.is_paused():raise ValueError('Fixture watch or pause changed')
    wid=rows[0]['id']
    expected={'create':[],'upgrade':[],'rollback':['no_results'],'verify':['no_results','potential_match']}[phase]
    actual=[r['outcome'] for r in watch.history(wid,i)['events']]
    if actual!=expected:raise ValueError('Fixture history mismatch')
    if phase=='upgrade':watch.record(wid,'no_results',attested=True,now=NOW+timedelta(days=1))
    if phase=='rollback':watch.record(wid,'potential_match',attested=True,now=NOW+timedelta(days=2))
    if core.delivery.list():raise ValueError('Unexpected delivery records')

def stage(archive,baseline,candidate):
    ci()
    archive=Path(archive);baseline=Path(baseline);candidate=Path(candidate)
    if archive.stat().st_size>5*1024*1024:raise ValueError('Unexpected archive size')
    raw=archive.read_bytes()
    if hashlib.sha3_256(raw).hexdigest()!=ARCHIVE_SHA3:raise ValueError('SQLite upstream digest mismatch')
    if candidate.exists() or not (baseline/'PrivacyGuardian.exe').is_file():raise ValueError('Expected fresh candidate and existing baseline')
    dlls=list(baseline.rglob('sqlite3.dll'))
    if len(dlls)!=1:raise ValueError('Expected one SQLite DLL')
    with zipfile.ZipFile(archive) as z:
        infos=[i for i in z.infolist() if i.filename=='sqlite3.dll']
        if len(infos)!=1 or not 0<infos[0].file_size<10*1024*1024:raise ValueError('Unexpected SQLite archive contents')
        dll=z.read(infos[0])
    if dll[:2]!=b'MZ':raise ValueError('Invalid candidate binary')
    shutil.copytree(baseline,candidate)
    (candidate/dlls[0].relative_to(baseline)).write_bytes(dll)
    return hashlib.sha256(dll).hexdigest()

def check_evidence(baseline,candidate):
    import json
    a=json.loads(Path(baseline).read_text(encoding='utf-8'))
    b=json.loads(Path(candidate).read_text(encoding='utf-8'))
    if a.get('frozen') is not True or b.get('frozen') is not True or a.get('sqlite',{}).get('version')!='3.50.4':
        raise ValueError('Unexpected baseline')
    if b.get('sqlite',{}).get('version')!=VERSION or b['sqlite']['source_id']!=SOURCE_ID:
        raise ValueError('Candidate runtime version/source mismatch')
    if a.keys()!=b.keys() or any(a[k]!=b[k] for k in a if k!='sqlite'):
        raise ValueError('Unrelated runtime change')
    if b['sqlite'].get('trusted_schema_off_supported') is not True or b['sqlite'].get('secure_delete_on_supported') is not True:
        raise ValueError('Candidate missing required controls')
    # Feature differences require manual review, not silent equivalence.
    print(json.dumps({'baseline_options':a['sqlite']['compile_options'],'candidate_options':b['sqlite']['compile_options'],'production_approved':False},indent=2))

def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest='command',required=True)
    s=sub.add_parser('stage');s.add_argument('archive');s.add_argument('baseline');s.add_argument('candidate')
    c=sub.add_parser('compare');c.add_argument('baseline');c.add_argument('candidate')
    a=p.parse_args()
    if a.command=='stage':print(stage(a.archive,a.baseline,a.candidate))
    else:check_evidence(a.baseline,a.candidate)

if __name__=='__main__':main()
