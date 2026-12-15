"""Generate review-only hash requirements from actual pip wheel reports."""
import argparse
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

def identity(record):
    name=record['name'];version=record['version']
    if not isinstance(name,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*',name):
        raise ValueError('Invalid package name')
    if not isinstance(version,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.!+_-]{0,199}',version):
        raise ValueError('Invalid package version')
    return re.sub(r'[-_.]+','-',name).lower(),version

def candidate(installed,reports):
    expected={}
    for item in installed:
        name,version=identity(item)
        if name in expected:raise ValueError('Duplicate installed package')
        expected[name]=version
    entries={}
    for report in reports:
        if report['version']!='1':raise ValueError('Unsupported installation report')
        for item in report['install']:
            name,version=identity(item['metadata'])
            info=item['download_info']
            url=urlsplit(info['url'])
            digest=info['archive_info']['hashes']['sha256']
            if (item.get('is_direct') is not False or item.get('is_yanked') is not False
                or url.scheme!='https' or url.hostname!='files.pythonhosted.org'
                or url.username or url.password or url.port not in (None,443)
                or not url.path.endswith('.whl') or url.query or url.fragment
                or not isinstance(digest,str) or not re.fullmatch(r'[0-9a-f]{64}',digest)):
                raise ValueError('Unapproved or unhashed wheel source')
            if name in entries:raise ValueError('Duplicate package report')
            entries[name]=(version,digest)
    if not expected or expected!={n:v for n,(v,h) in entries.items()}:
        raise ValueError('Install report and inventory mismatch')
    lines=['# Candidate hashes for this CI platform only; review before adopting.']
    lines.extend(f'{n}=={v} --hash=sha256:{h}' for n,(v,h) in sorted(entries.items()))
    return '\n'.join(lines)+'\n'

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('installed',type=Path)
    parser.add_argument('destination',type=Path)
    parser.add_argument('reports',type=Path,nargs='+')
    args=parser.parse_args()
    load=lambda path:json.loads(path.read_text(encoding='utf-8'))
    result=candidate(load(args.installed),[load(p) for p in args.reports])
    with args.destination.open('x',encoding='utf-8') as out:out.write(result)

if __name__=='__main__':main()
