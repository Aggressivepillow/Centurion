"""Offline verification of reviewed CPython binary-dependency identities."""
import argparse
import hashlib
import json
from pathlib import Path

PINS = [
  [
    "libtommath.dll",
    "1.3.0",
    "tcltk-9.0.5.0",
    "amd64/bin/libtommath.dll",
    "856af88d7e51af58d705d9b187a0b151880bafee",
    "2d760fefb452665b6af8c8d9d29f3a8378f10fc0847cdd9938ea0cb5edf1d573"
  ],
  [
    "zlib1.dll",
    "1.4",
    "tcltk-9.0.5.0",
    "amd64/bin/zlib1.dll",
    "1f9d727522c999766596be3e645a28bad7a09c8c",
    "4dd2da3ccd0a7a13c2a27aaefe487c52570c3bb44557afbdaa5ea49cfb90d4f8"
  ],
  [
    "libffi-8.dll",
    "3.4.4",
    "libffi-3.4.4",
    "amd64/libffi-8.dll",
    "8ebbbe8d5f3be43c2c27a2454e76d809954185fd",
    "eff52743773eb550fcc6ce3efc37c85724502233b6b002a35496d828bd7b280a"
  ]
]

def collect(root,commit,*,require_upgraded_libffi=False):
    root=Path(root)
    inv=json.loads((root/'native-inventory.json').read_text(encoding='utf-8-sig'))
    if inv.get('format')!='PG-NATIVE-INVENTORY-1' or inv.get('source_commit')!=commit:
        raise ValueError('Native inventory mismatch')
    rows=[]
    for name,version,tag,upstream_path,blob,sha in PINS:
        matches=[r for r in inv['components'] if Path(r['path']).name.casefold()==name.casefold()]
        if len(matches)!=1:raise ValueError('Expected unique '+name)
        row=matches[0]
        p=root/row['path']
        if p.is_symlink() or not p.is_file() or not 0<p.stat().st_size<=10*1024*1024:
            raise ValueError('Invalid native file')
        raw=p.read_bytes()
        if name=='libffi-8.dll' and require_upgraded_libffi:
            from privacy_guardian.libffi_release import verify_package,proof,DLL_SHA,VERSION
            if row['sha256']!=DLL_SHA or len(raw)!=row['bytes']:raise ValueError('Unexpected upgraded libffi inventory')
            verify_package(root,commit,p)
            rows.append({'path':row['path'],'version_source_baseline':VERSION,'sha256':DLL_SHA,'upstream_repository':'libffi/libffi','release_evidence':proof(commit)})
            continue
        if len(raw)!=row['bytes'] or row['sha256']!=sha or hashlib.sha256(raw).hexdigest()!=sha:
            raise ValueError('Unreviewed binary change: '+name)
        if hashlib.sha1(('blob '+str(len(raw))+'\0').encode('ascii')+raw).hexdigest()!=blob:
            raise ValueError('Upstream blob mismatch: '+name)
        rows.append({'path':row['path'],'version_source_baseline':version,'upstream_repository':'python/cpython-bin-deps','tag':tag,'upstream_path':upstream_path,'git_blob_sha1':blob,'sha256':sha})
    return {'format':'PG-NATIVE-PROVENANCE-1','source_commit':commit,'components':rows,'scope':'Reviewed binary identities and associated upstream source versions; not reproducible build attestation or vulnerability clearance.','advisory_review_complete':False}

def main():
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('commit');p.add_argument('--require-upgraded-libffi',action='store_true');a=p.parse_args()
    evidence=collect(a.root,a.commit,require_upgraded_libffi=a.require_upgraded_libffi)
    with (a.root/'native-provenance.json').open('x',encoding='utf-8') as out:
        json.dump(evidence,out,indent=2,sort_keys=True);out.write('\n')
if __name__=='__main__':main()
