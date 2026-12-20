"""Local, transient worksheet for documented form fields; no network or clipboard writes."""
from pathlib import Path
from .browser_assist import reviewed_url
from .operations import PROCEDURES
from .exposure import active_self
from .playwright_assist import select_email

# Deliberately narrow: do not infer required fields from a general rights portal.
FIELDS={
    'epsilon-dms':('email',),
    'peopleconnect-suppression':('email',),
    'atdata-optout':('email',),
    'pdl-sale-optout':('legal_name','email'),
}
MANUAL={
    'epsilon-dms':'Review scope and complete the provider email verification yourself.',
    'peopleconnect-suppression':'Complete consent and identity verification yourself.',
    'atdata-optout':'Review the applicable opt-out choices and other required fields yourself.',
    'pdl-sale-optout':'Select your actual state or territory and required acknowledgments yourself. If the form separates first and last name, enter those accurately yourself.',
}

from .expanded_routes import ASSISTED
for _pid in ASSISTED:
    FIELDS[_pid]=('email',)
    MANUAL[_pid]='Review the exact form and purpose. Complete all other fields, confirmation and submission yourself.'

def prepare(root,vault,profile_id,procedure_id,*,confirmed=False,email_index=0,today=None):
    if confirmed is not True:raise ValueError('Explicit local display approval required')
    if Path(root).resolve()!=vault.path.parent.resolve():raise ValueError('Data directory mismatch')
    if procedure_id not in FIELDS:raise ValueError('No documented worksheet for this procedure')
    url=reviewed_url(procedure_id,today)
    vault.require_external_actions()
    profile=active_self(vault,profile_id)
    email=select_email(profile,email_index)
    fields=[]
    for key in FIELDS[procedure_id]:
        if key=='email':
            fields.append({'label':'Selected email','value':email})
        elif key=='legal_name':
            name=profile['attributes'].get('legal_name')
            if isinstance(name,list) and len(name)==1:name=name[0]
            if not isinstance(name,str) or not name.strip() or len(name)>200 or any(not c.isprintable() for c in name):
                raise ValueError('A single valid legal name is required; complete manually')
            fields.append({'label':'Legal name (unsplit)','value':name})
    vault.require_external_actions()
    if active_self(vault,profile_id)!=profile or reviewed_url(procedure_id,today)!=url:
        raise ValueError('Profile or procedure changed; review again')
    proc=PROCEDURES[procedure_id]
    return {'broker':proc['broker'],'scope':proc['scope'],'form':url,'fields':fields,
            'manual_steps':MANUAL[procedure_id],'note':proc['note'],
            'external_requests':0,'submitted':False,'removal_verified':False}
