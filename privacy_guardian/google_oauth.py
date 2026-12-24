"""Google installed-app OAuth; official endpoints, loopback, PKCE, transient token."""
import json
from pathlib import Path
SCOPES=['https://mail.google.com/']
AUTH='https://accounts.google.com/o/oauth2/auth'
AUTH_V2='https://accounts.google.com/o/oauth2/v2/auth'
TOKEN='https://oauth2.googleapis.com/token'

def load_config(path):
    with Path(path).open('rb') as f:raw=f.read(65537)
    if len(raw)>65536:raise ValueError('Client configuration too large')
    data=json.loads(raw)
    installed=data.get('installed') if isinstance(data,dict) else None
    if not isinstance(installed,dict):raise ValueError('Google desktop application configuration required')
    if installed.get('auth_uri') not in (AUTH,AUTH_V2) or installed.get('token_uri')!=TOKEN:
        raise ValueError('Unexpected OAuth endpoint')
    return client_config(installed.get('client_id'),installed.get('client_secret'),installed['auth_uri'])

def downloaded_client(folder=None):
    """The newest usable desktop client file in Downloads, or None. Only client_secret*.json names are opened."""
    folder=Path(folder) if folder else Path.home()/'Downloads'
    try:found=sorted(folder.glob('client_secret*.json'),key=lambda p:p.stat().st_mtime,reverse=True)
    except OSError:return None
    for path in found[:10]:
        try:load_config(path)
        except (OSError,ValueError,KeyError,UnicodeError,RecursionError):continue
        return path
    return None

def client_config(cid,secret,auth_uri=AUTH):
    if not isinstance(cid,str) or not cid.endswith('.apps.googleusercontent.com') or len(cid)>300 or not isinstance(secret,str) or not secret or len(secret)>500:
        raise ValueError('Invalid Google desktop client')
    return {'installed':{'client_id':cid,'client_secret':secret,'auth_uri':auth_uri,'token_uri':TOKEN,'redirect_uris':['http://localhost']}}

def interactive_credentials(path,*,confirmed=False,factory=None):
    if confirmed is not True:raise ValueError('Explicit dedicated mailbox consent required')
    config=path if isinstance(path,dict) else load_config(path)  # a dict comes only from client_config
    if factory is None:
        from google_auth_oauthlib.flow import InstalledAppFlow
        factory=InstalledAppFlow.from_client_config
    flow=factory(config,scopes=SCOPES,autogenerate_code_verifier=True)
    creds=flow.run_local_server(host='127.0.0.1',port=0,open_browser=True,timeout_seconds=180,
        authorization_prompt_message='Opening Google sign-in in your browser.',
        success_message='Authorization complete. Return to Centurion.')
    token=getattr(creds,'token',None)
    granted=getattr(creds,'granted_scopes',None)
    if not isinstance(token,str) or not token or (granted is not None and not set(SCOPES)<=set(granted)):
        raise ValueError('Required Gmail permission not granted')
    return creds

def sign_in(path,*,confirmed=False,factory=None):
    return interactive_credentials(path,confirmed=confirmed,factory=factory).token
