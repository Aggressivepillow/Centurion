"""Verified source archive extraction and source-build evidence (CI only)."""
import argparse
import json
import os
from pathlib import Path,PurePosixPath
import re
import shutil
import sys
import hashlib
import subprocess
import tarfile
from scripts.libffi_candidate import SOURCE_SHA,SOURCE_COMMIT,digest,verify_input

PREFIX='libffi-3.8.3'
def extract(archive,dest):
    verify_input(archive,1773474,SOURCE_SHA)
    dest.mkdir()
    seen=set();total=0
    with tarfile.open(archive,'r:gz') as t:
        for n,member in enumerate(t):
            if n>=10000:raise ValueError('Source archive member limit')
            path=PurePosixPath(member.name)
            if (not path.parts or path.parts[0]!=PREFIX or path.is_absolute() or '..' in path.parts
                or '\\' in member.name or ':' in member.name or any(x.endswith(('.', ' ')) for x in path.parts)
                or str(path).casefold() in seen or not (member.isfile() or member.isdir())):
                raise ValueError('Unsafe source member')
            seen.add(str(path).casefold())
            total+=member.size
            if total>64*1024*1024 or member.size>8*1024*1024:raise ValueError('Source archive expansion limit')
            out=dest.joinpath(*path.parts)
            if member.isdir():out.mkdir(parents=True,exist_ok=True)
            else:
                out.parent.mkdir(parents=True,exist_ok=True)
                with t.extractfile(member) as inp,out.open('xb') as f:shutil.copyfileobj(inp,f)
    root=dest/PREFIX
    for name in ('configure','configure.ac','msvcc.sh','LICENSE','src/x86/ffiw64.c','src/x86/win64_intel.S'):
        if not (root/name).is_file():raise ValueError('Incomplete source archive: '+name)
    return root

def evidence(root,dll,output):
    if sys.platform!='win32' or os.environ.get('GITHUB_ACTIONS')!='true':raise ValueError('Windows CI only')
    if not (root/'source-build-tests-passed').is_file():raise ValueError('Upstream test gate not satisfied')
    logs={}
    for n in ('toolchain.txt','configure.log','build.log','check.log'):
        p=root/n
        if not p.is_file() or not p.stat().st_size:raise ValueError('Missing source build log')
        logs[n]=digest(p)
    # Preserve provenance, not a binary or a claim of reproducibility.
    proof={'format':'PG-LIBFFI-SOURCE-BUILD-1','source_commit':SOURCE_COMMIT,
        'source_archive_sha256':SOURCE_SHA,'dll_sha256':digest(dll),'upstream_tests_passed':True,
        'logs_sha256':logs,'license_sha256':digest(root/PREFIX/'LICENSE'),
        'production_approved':False,'reproducible_build_verified':False}
    with output.open('x',encoding='utf-8') as f:json.dump(proof,f,indent=2)

def helpers(root,script):
    actual=subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()
    if actual!=SOURCE_COMMIT:raise ValueError('Upstream helper commit mismatch')
    pins={'.ci/ar-lib':'0baa4f607608a8e07a0e2be8ae0735791a9b1a68','.ci/site.exp':'2e3f7660b5fad643fc090e7807707e44856eaad6'}
    for name,expected in pins.items():
        p=root/name
        raw=p.read_bytes().replace(b'\r\n',b'\n')
        blob=hashlib.sha1(('blob '+str(len(raw))+'\0').encode('ascii')+raw).hexdigest()
        if blob!=expected:raise ValueError('Upstream helper blob mismatch')
        p.write_bytes(raw)
    if b'\r' in script.read_bytes():raise ValueError('Source build script must use LF line endings')

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='action',required=True)
    e=sub.add_parser('extract');e.add_argument('archive',type=Path);e.add_argument('dest',type=Path)
    h=sub.add_parser('helpers');h.add_argument('root',type=Path);h.add_argument('script',type=Path)
    q=sub.add_parser('evidence')
    for x in ('root','dll','output'):q.add_argument(x,type=Path)
    a=p.parse_args()
    if a.action=='extract':extract(a.archive,a.dest)
    elif a.action=='helpers':helpers(a.root,a.script)
    else:evidence(a.root,a.dll,a.output)
if __name__=='__main__':main()
