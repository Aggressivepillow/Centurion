"""Opt-in version check. No artifact download, installation or publisher authentication."""
import json
import re
import ssl
from urllib.request import Request,build_opener,ProxyHandler,HTTPSHandler,HTTPRedirectHandler
from urllib.error import HTTPError,URLError
from . import __version__
from .controls import require_running
from .data_location import data_root

REPO='https://github.com/Aggressivepillow/Centurion'
ENDPOINT='https://api.github.com/repos/Aggressivepillow/Centurion/releases/latest'
MAX_RESPONSE=512*1024
BUILD_TAG=re.compile(r'build-[0-9a-f]{12}')
VERSION=re.compile(r'v?(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})')

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def version(value):
    if not isinstance(value,str) or not (m:=VERSION.fullmatch(value)):raise ValueError('Unsupported release version')
    return tuple(int(n) for n in m.groups())

def request_latest():
    req=Request(ENDPOINT,headers={'Accept':'application/vnd.github+json','User-Agent':'PrivacyGuardian-release-check'},method='GET')
    op=build_opener(ProxyHandler({}),NoRedirect(),HTTPSHandler(context=ssl.create_default_context()))
    try:
        with op.open(req,timeout=15) as response:
            if response.status!=200:raise ValueError('Release service unavailable')
            return response.read(MAX_RESPONSE+1)
    except HTTPError as e:
        if e.code==404:return None
        raise ValueError('Release service unavailable') from None
    except (URLError,OSError):raise ValueError('Release service unavailable') from None

def check(root,*,confirmed=False,transport=None,installed=__version__):
    if confirmed is not True:raise ValueError('Explicit version check consent required')
    require_running(root)
    current=version(installed)
    raw=(transport or request_latest)()
    require_running(root)
    if raw is None:
        return {'status':'no_public_release_found','installed':installed,'release_page':REPO+'/releases',
                'publisher_verified':False,'downloaded':False,'installed_update':False}
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_RESPONSE:raise ValueError('Invalid release response')
    data=json.loads(raw)
    if not isinstance(data,dict) or data.get('draft') is not False or data.get('prerelease') is not False:
        raise ValueError('Expected a published stable release')
    tag=data.get('tag_name')
    if isinstance(tag,str) and BUILD_TAG.fullmatch(tag):
        return {'status':'one_folder_build_published','installed':installed,'latest':tag,'release_page':REPO+'/releases/tag/'+tag,
                'publisher_verified':False,'downloaded':False,'installed_update':False}
    latest=version(tag)
    return {'status':'newer_release_available' if latest>current else 'no_newer_release','installed':installed,
            'latest':'.'.join(str(n) for n in latest),'release_page':REPO+'/releases/tag/'+tag,
            'publisher_verified':False,'downloaded':False,'installed_update':False}

def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=data_root())
    a=p.parse_args()
    if input('Check public GitHub releases (no download)? Type CHECK: ')!='CHECK':return
    try:print(json.dumps(check(a.root,confirmed=True),indent=2))
    except Exception:p.exit(2,'Release check unavailable.\n')
if __name__=='__main__':main()
