"""Diagnostic inventory of setuptools-related files in an exported image.

Read a tar stream without extraction; report evidence, not a vulnerability waiver.
"""
import json
import re
import sys
import tarfile
from email.parser import BytesParser

MAX_METADATA=1024*1024
MAX_MATCHES=10000

def inventory(stream):
    records=[]
    with tarfile.open(fileobj=stream,mode='r|*') as archive:
        for member in archive:
            path=member.name
            if not re.search(r'(^|/)setuptools(?:[-_.]|/|$)',path,re.I):
                continue
            base=path.rsplit('/',1)[-1]
            # Keep distribution metadata, archives, package directory roots and
            # potential links, but not every ordinary Python module.
            metadata=base in ('METADATA','PKG-INFO') and bool(
                re.search(r'(^|/)setuptools[^/]*\.(dist|egg)-info/',path,re.I))
            archive_name=base.lower().startswith('setuptools') and base.lower().endswith(('.whl','.egg','.zip','.tar.gz'))
            marker=bool(re.fullmatch(r'setuptools(?:[^/]*\.(?:dist|egg)-info)?',base,re.I))
            if not (metadata or archive_name or marker or member.issym() or member.islnk()):
                continue
            if len(records)>=MAX_MATCHES:
                raise ValueError('Setuptools inventory exceeds diagnostic limit')
            row={'path':path,'type':'file' if member.isfile() else 'directory' if member.isdir() else 'link' if member.issym() or member.islnk() else 'other'}
            if member.issym() or member.islnk():
                row['target']=member.linkname
            if metadata and member.isfile():
                if member.size>MAX_METADATA:
                    raise ValueError('Oversized distribution metadata')
                raw=archive.extractfile(member).read(MAX_METADATA+1)
                info=BytesParser().parsebytes(raw,headersonly=True)
                row['name']=info.get('Name')
                row['version']=info.get('Version')
            records.append(row)
    return {'scope':'exported merged container filesystem; no image attestations or lower layers',
            'setuptools_paths':sorted(records,key=lambda x:x['path']),
            'security_clearance':False}

if __name__=='__main__':
    json.dump(inventory(sys.stdin.buffer),sys.stdout,indent=2,ensure_ascii=True)
    print()
