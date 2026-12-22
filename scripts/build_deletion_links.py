"""Rebuild privacy_guardian/data/account_deletion_links.json from JustDeleteMe's sites.json (MIT, github.com/jdm-contrib/jdm).

Usage: python scripts/build_deletion_links.py sites.json <commit> <YYYY-MM-DD>
Keeps one HTTPS link per website, only when the link is on that same website, plus how hard the site makes it.
"""
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

def build(rows):
    links={}
    for row in rows:
        url=row.get('url') or '';p=urlsplit(url)
        if p.scheme!='https' or not p.hostname or p.username or p.password or not url.isascii() or len(url)>500 or any(c.isspace() for c in url):continue
        if row.get('difficulty') not in ('easy','medium','hard','limited','impossible'):continue
        for host in row.get('domains') or ():
            host=host.lower().removeprefix('www.')
            if p.hostname==host or p.hostname.endswith('.'+host):links.setdefault(host,[row['difficulty'],url])
    return dict(sorted(links.items()))

if __name__=='__main__':
    source,commit,day=sys.argv[1:]
    links=build(json.loads(Path(source).read_text(encoding='utf-8')))
    out=Path(__file__).resolve().parents[1]/'privacy_guardian'/'data'/'account_deletion_links.json'
    out.write_text(json.dumps({'source':'https://github.com/jdm-contrib/jdm','commit':commit,'copied':day,'links':links},indent=0,ensure_ascii=True)+'\n',encoding='utf-8',newline='\n')
    print(len(links),'websites')
