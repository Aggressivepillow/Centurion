"""Opt-in saved mailbox sign-ins: delegated OAuth credentials, or a Gmail app password."""
import json
import uuid
from .google_oauth import client_config,interactive_credentials,SCOPES as GOOGLE_SCOPES,TOKEN
from .ms_oauth import SCOPES as MS_SCOPES
from .mail_transport import connect,xoauth2,AppPassword,app_password
from .mail_review import review_mailbox
from .outbound import address

AUTHORITY='https://login.microsoftonline.com/common'

class EnrollmentError(ValueError):
    """Fixed diagnostic code only; never include provider exceptions or credentials."""
    MESSAGES={
        'PG-MAIL-01':'Google sign-in or token exchange did not finish successfully. Check consent and retry.',
        'PG-MAIL-02':'Google did not return usable renewable full-mail authorization. Check app consent.',
        'PG-MAIL-03':'Could not reach the mailbox over TLS. Check network, firewall and system clock.',
        'PG-MAIL-04':'Mailbox authentication or read-only inbox access was rejected. Check the dedicated address and provider consent.',
        'PG-MAIL-05':'Gmail did not accept that app password. Check the address, make a new app password and paste all 16 letters.',
        'PG-MAIL-06':'Encrypted authorization could not be stored. Check pause status, vault and existing enrollment.',
    }
    def __init__(self,code):
        self.code=code
        super().__init__(code+': '+self.MESSAGES[code])


def google_data(creds):
    data=json.loads(creds.to_json())
    # Whitelist only the installed-app fields needed for refresh; reject other endpoints.
    if data.get('token_uri')!=TOKEN or not data.get('refresh_token') or not data.get('client_id') or not data.get('client_secret'):
        raise ValueError('Google refresh authorization unavailable')
    granted=getattr(creds,'granted_scopes',None) or data.get('scopes',[])
    if not set(GOOGLE_SCOPES)<=set(granted):raise ValueError('Required Google scope not granted')
    return {k:data[k] for k in ('token','refresh_token','token_uri','client_id','client_secret','expiry') if k in data}|{'scopes':GOOGLE_SCOPES}

def ms_factory(client_id,cache):
    from msal import PublicClientApplication
    return PublicClientApplication(client_id,authority=AUTHORITY,token_cache=cache)
def ms_cache():
    from msal import SerializableTokenCache
    return SerializableTokenCache()
def ms_token(app,mailbox):
    accounts=app.get_accounts(username=mailbox)
    if len(accounts)!=1 or str(accounts[0].get('username','')).casefold()!=mailbox.casefold():
        raise ValueError('Exactly one matching Microsoft mailbox account required')
    result=app.acquire_token_silent(MS_SCOPES,account=accounts[0])
    token=result.get('access_token') if isinstance(result,dict) else None
    if not isinstance(token,str) or not token:raise ValueError('Sign-in required again')
    return token

def reconnect_google(store,*,confirmed=False,google_factory=None,mail_factory=None,stopped=None):
    """Sign in again for the same mailbox with the saved Google client. The old sign-in stays until the new one works."""
    saved=store.read('gmail')
    if saved is None:raise ValueError('No enrolled mailbox')
    if 'app_password' in saved[1]:raise ValueError('This mailbox uses an app password')
    old=saved[1]['credentials']
    return enroll(store,'gmail',saved[1]['mailbox'],client_config(old.get('client_id'),old.get('client_secret')),confirmed=confirmed,
                  google_factory=google_factory,mail_factory=mail_factory,replacing=saved[0],stopped=stopped)

def enroll(store,provider,mailbox,client,*,confirmed=False,google_factory=None,cache_factory=None,app_factory=None,mail_factory=None,replacing=None,stopped=None):
    """stopped is an Event: once set, a sign-in finished later in the browser is not saved."""
    if confirmed is not True:raise ValueError('Explicit permission to retain renewable mailbox credentials required')
    mailbox=address(mailbox)
    if replacing is None and store.read(provider) is not None:raise ValueError('Disconnect existing cache before enrolling')
    if provider=='gmail':
        try:
            creds=interactive_credentials(client,confirmed=True,factory=google_factory)
        except Exception:
            raise EnrollmentError('PG-MAIL-01') from None
        try:
            record={'mailbox':mailbox,'credentials':google_data(creds)}
            token=creds.token
        except Exception:
            raise EnrollmentError('PG-MAIL-02') from None
    elif provider=='outlook':
        client=str(uuid.UUID(client))
        cache=(cache_factory or ms_cache)()
        app=(app_factory or ms_factory)(client,cache)
        result=app.acquire_token_interactive(scopes=MS_SCOPES,prompt='select_account',login_hint=mailbox)
        if not isinstance(result,dict) or not result.get('access_token'):raise ValueError('Microsoft consent failed')
        token=ms_token(app,mailbox)
        record={'mailbox':mailbox,'client_id':client,'cache':cache.serialize()}
    else:raise ValueError('Unsupported provider')
    # Prove usable access to the exact nominated mailbox before retaining credentials.
    try:
        store.guard()
    except Exception:
        raise EnrollmentError('PG-MAIL-06') from None
    try:
        with connect(provider,mailbox,token,mail_factory):pass
    except OSError:
        raise EnrollmentError('PG-MAIL-03') from None
    except Exception:
        raise EnrollmentError('PG-MAIL-04') from None
    if stopped is not None and stopped.is_set():raise ValueError('Sign-in cancelled')
    try:
        store.write(provider,record,expected=replacing)
    except Exception:
        raise EnrollmentError('PG-MAIL-06') from None
    return {'provider':provider,'connected':True,'mode':'read_only_review'}

def enroll_app_password(store,mailbox,password,*,confirmed=False,separate_mailbox=False,mail_factory=None,replacing=None):
    """Save a Gmail app password, encrypted like the Google sign-in. It opens the whole mailbox."""
    if confirmed is not True:raise ValueError('Explicit permission to retain renewable mailbox credentials required')
    if separate_mailbox is not True:raise ValueError('Confirm this is a separate address used only for opt-out email')
    mailbox=address(mailbox)
    password=app_password(password)
    if replacing is None and store.read('gmail') is not None:raise ValueError('Disconnect existing cache before enrolling')
    try:
        store.guard()
    except Exception:
        raise EnrollmentError('PG-MAIL-06') from None
    try:
        with connect('gmail',mailbox,password,mail_factory):pass
    except OSError:
        raise EnrollmentError('PG-MAIL-03') from None
    except Exception:
        raise EnrollmentError('PG-MAIL-05') from None
    try:
        store.write('gmail',{'mailbox':mailbox,'app_password':str(password)},expected=replacing)
    except Exception:
        raise EnrollmentError('PG-MAIL-06') from None
    return {'provider':'gmail','connected':True,'mode':'app_password'}

def google_refresh(data):
    if data.get('token_uri')!=TOKEN or data.get('scopes')!=GOOGLE_SCOPES:raise ValueError('Unexpected cached Google configuration')
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    creds=Credentials.from_authorized_user_info(data,scopes=GOOGLE_SCOPES)
    if not creds.valid:creds.refresh(Request())
    return creds.token,google_data(creds)

def token_for_review(store,provider,*,confirmed=False,refresh_google=None,cache_factory=None,app_factory=None,include_revision=False):
    if confirmed is not True:raise ValueError('Explicit mailbox review approval required')
    saved=store.read(provider)
    if saved is None:raise ValueError('No enrolled mailbox')
    revision,record=saved
    mailbox=address(record['mailbox'])
    if provider=='gmail' and 'app_password' in record:
        token=app_password(record['app_password'])  # nothing to renew
    elif provider=='gmail':
        token,updated=(refresh_google or google_refresh)(record['credentials'])
        record['credentials']=updated
    elif provider=='outlook':
        cache=(cache_factory or ms_cache)()
        cache.deserialize(record['cache'])
        app=(app_factory or ms_factory)(str(uuid.UUID(record['client_id'])),cache)
        token=ms_token(app,mailbox)
        record['cache']=cache.serialize()
    else:raise ValueError('Unsupported provider')
    xoauth2(mailbox,token)
    # Fail closed on concurrent disconnection/replacement rather than reviving an old session.
    revision=store.write(provider,record,expected=revision)
    return (mailbox,token,revision) if include_revision else (mailbox,token)

def review_saved(store,ledger,provider,*,confirmed=False,limit=20,mail_factory=None,**kwargs):
    mailbox,token=token_for_review(store,provider,confirmed=confirmed,**kwargs)
    store.guard()
    return review_mailbox(provider,mailbox,token,ledger,dedicated_confirmed=True,limit=limit,factory=mail_factory)

def review_saved_detail(store,ledger,provider,*,confirmed=False,choose,limit=20,mail_factory=None,**kwargs):
    from .reply_detail import review_selected
    mailbox,token,revision=token_for_review(store,provider,confirmed=confirmed,include_revision=True,**kwargs)
    def guard():
        current=store.read(provider)
        if current is None or current[0]!=revision or current[1]['mailbox']!=mailbox:raise ValueError('Mailbox authorization changed')
    guard()
    def guarded_choose(rows):
        guard()
        active=[]
        for index,row in enumerate(rows):
            request=next((r for r in ledger.list() if r['id']==row['request_id']),None)
            if request:
                try:
                    from .exposure import active_self
                    active_self(store.vault,request['profile_id']);active.append((index,row))
                except (KeyError,ValueError):pass
        if not active:return None
        selected=choose([dict(r) for _,r in active])
        if selected is None:return None
        if type(selected) is not int or not 0<=selected<len(active):raise ValueError('Invalid reply selection')
        guard()
        return active[selected][0]
    result=review_selected(provider,mailbox,token,ledger,confirmed=True,choose=guarded_choose,limit=limit,factory=mail_factory)
    guard()
    if result is not None:
        from .reply_review import prepare
        prepare(store.vault,ledger,result)
    return result
