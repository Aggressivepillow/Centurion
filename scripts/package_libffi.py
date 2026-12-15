"""Stage only the independently qualified, exact upstream x64 DLL and license."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import zipfile
from scripts.libffi_candidate import extract_binary,pe_review,unique,OLD
from privacy_guardian.libffi_release import NAME,DLL_SHA,LICENSE_SHA,LICENSE_FILE,PROOF_FILE,digest,proof,verify_package
def stage(root,archive,commit):
    if sys.platform!='win32' or os.environ.get('GITHUB_ACTIONS')!='true' or commit!=os.environ.get('GITHUB_SHA'):
        raise ValueError('Windows build CI only')
    root=root.resolve(strict=True)
    old=unique(root,NAME)
    if digest(old)!=OLD or any((root/n).exists() for n in (LICENSE_FILE,PROOF_FILE,'package-manifest.json')):
        raise ValueError('Unexpected baseline state')
    with tempfile.TemporaryDirectory() as t:
        dll=Path(t)/NAME
        info=extract_binary(archive,dll)
        if info['dll_sha256']!=DLL_SHA or info['license_sha256']!=LICENSE_SHA:raise ValueError('Unqualified upstream bytes')
        pe_review(dll,old,unique(root,'_ctypes.pyd'))
        with zipfile.ZipFile(archive) as z:
            license_bytes=z.read('LICENSE')
        shutil.copyfile(dll,old)
        with (root/LICENSE_FILE).open('xb') as f:f.write(license_bytes)
        with (root/PROOF_FILE).open('x',encoding='utf-8') as f:json.dump(proof(commit),f,indent=2)
        verify_package(root,commit,old)
def main():
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('archive',type=Path);p.add_argument('commit');a=p.parse_args()
    stage(a.root,a.archive,a.commit)
if __name__=='__main__':main()
