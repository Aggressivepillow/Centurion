"""Build-time file inventory and local verification. Not a digital signature."""
import argparse
import hashlib
import json
import os
import re
import stat
from pathlib import Path
from . import __version__

MANIFEST='package-manifest.json'
MAX_MANIFEST=8*1024*1024
MAX_FILES=20000

def regular(path):
    info=path.lstat()
    if not stat.S_ISREG(info.st_mode) or getattr(info,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0):
        raise ValueError('Package contains a non-regular file')
    return info

def inventory(root):
    root=Path(root)
    if root.is_symlink() or not root.is_dir() or getattr(root.lstat(),'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0):
        raise ValueError('Invalid package directory')
    result={}
    seen=set()
    def fail(error):raise error
    for base,dirs,files in os.walk(root,followlinks=False,onerror=fail):
        for name in dirs:
            p=Path(base)/name
            info=p.lstat()
            if not stat.S_ISDIR(info.st_mode) or getattr(info,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0):
                raise ValueError('Package contains a linked directory')
        for name in files:
            p=Path(base)/name
            rel=p.relative_to(root).as_posix()
            info=regular(p)
            if rel==MANIFEST:continue
            if not rel.isprintable() or '\\' in rel or ':' in rel or rel.casefold() in seen:
                raise ValueError('Unsafe or duplicate package path')
            seen.add(rel.casefold())
            with p.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
            after=regular(p)
            if (after.st_size,after.st_mtime_ns)!=(info.st_size,info.st_mtime_ns):
                raise ValueError('Package changed during inventory')
            result[rel]={'bytes':info.st_size,'sha256':digest}
            if len(result)>MAX_FILES:raise ValueError('Package too large')
    if 'PrivacyGuardian.exe' not in result:raise ValueError('Missing desktop executable')
    return result

def create(root,commit):
    if not isinstance(commit,str) or not re.fullmatch('[0-9a-f]{40}',commit):
        raise ValueError('Full source commit SHA required')
    root=Path(root)
    data={'format':'PG-PACKAGE-1','version':__version__,'source_commit':commit,
          'files':inventory(root)}
    raw=(json.dumps(data,sort_keys=True,indent=2)+'\n').encode()
    if len(raw)>MAX_MANIFEST:raise ValueError('Manifest exceeds limit')
    with (root/MANIFEST).open('xb') as f:f.write(raw)
    return {'files':len(data['files']),'version':data['version'],'source_commit':commit}

def verify(root,expected_commit=None):
    root=Path(root);p=root/MANIFEST
    if regular(p).st_size>MAX_MANIFEST:raise ValueError('Manifest exceeds limit')
    with p.open('rb') as f:manifest=json.loads(f.read(MAX_MANIFEST+1))
    if not isinstance(manifest,dict) or manifest.get('format')!='PG-PACKAGE-1':
        raise ValueError('Unsupported manifest')
    sha=manifest.get('source_commit')
    if not isinstance(sha,str) or not re.fullmatch('[0-9a-f]{40}',sha):
        raise ValueError('Invalid source commit')
    if expected_commit is not None and sha!=expected_commit:raise ValueError('Unexpected source commit')
    if manifest.get('files')!=inventory(root):raise ValueError('Missing, modified or unexpected package files')
    return {'integrity_verified':True,'source_commit':sha,'version':manifest.get('version'),
            'files':len(manifest['files']),'signature_verified':False}

def main():
    p=argparse.ArgumentParser(description='Package integrity (not publisher authentication)')
    sub=p.add_subparsers(dest='command',required=True)
    c=sub.add_parser('create');c.add_argument('directory',type=Path);c.add_argument('commit')
    v=sub.add_parser('verify');v.add_argument('directory',type=Path);v.add_argument('--expected-commit')
    a=p.parse_args()
    try:
        result=create(a.directory,a.commit) if a.command=='create' else verify(a.directory,a.expected_commit)
        print(json.dumps(result,indent=2))
    except (OSError,ValueError,TypeError):p.exit(2,'Package integrity check failed. Do not run this package.\n')
if __name__=='__main__':main()
