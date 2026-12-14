"""Interactive Microsoft public-client sign-in, in-memory tokens only."""
import uuid
from .mail_transport import mailbox_review

SCOPES=['https://outlook.office.com/IMAP.AccessAsUser.All']
def sign_in(client_id,*,confirmed=False,factory=None):
    if confirmed is not True:raise ValueError('Confirm interactive dedicated mailbox sign-in')
    try:client_id=str(uuid.UUID(client_id))
    except (ValueError,TypeError,AttributeError):raise ValueError('Valid public client application ID required')
    if factory is None:
        from msal import PublicClientApplication
        factory=PublicClientApplication
    # Use official library interactive browser flow with local redirect, not password or device-code collection.
    app=factory(client_id,authority='https://login.microsoftonline.com/common')
    result=app.acquire_token_interactive(scopes=SCOPES,prompt='select_account')
    token=result.get('access_token')
    if not isinstance(token,str) or not token:raise ValueError('Microsoft consent or sign-in failed')
    return token

def review(client_id,address,*,dedicated_confirmed=False,limit=20,factory=None,mail_factory=None):
    token=sign_in(client_id,confirmed=dedicated_confirmed,factory=factory)
    return mailbox_review('outlook',address,token,dedicated_confirmed=dedicated_confirmed,limit=limit,factory=mail_factory)
