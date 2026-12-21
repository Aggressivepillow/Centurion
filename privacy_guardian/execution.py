"""Execute a selected exposure's reviewed route with explicit consent.
No arbitrary destinations, bulk submission, or inference of removal.
"""
from datetime import date
from pathlib import Path
from .planning import plan
from .exposure import ExposureLedger,active_self,listing_url
from .outbound import send_approved
from .browser_assist import open_procedure

def selection(root,vault,registry,delivery,operations,exposure_id,*,today=None):
    root=Path(root)
    if root.resolve()!=vault.path.parent.resolve():raise ValueError('Vault directory mismatch')
    if not (root/'exposures.vault').is_file():raise ValueError('No recorded exposure')
    row=next((r for r in plan(root,vault,registry,delivery,operations,today=today) if r['exposure_id']==exposure_id),None)
    if row is None:raise ValueError('Unknown exposure')
    data=ExposureLedger(root/'exposures.vault',vault.key).get(exposure_id)
    broker=next((b for b in registry.list() if b.id==data['broker_id']),None)
    if broker is None:raise ValueError('Unknown broker')
    listing_url(data['url'],broker)
    return row,data

def inspect(root,vault,registry,delivery,operations,exposure_id,*,today=None):
    row,data=selection(root,vault,registry,delivery,operations,exposure_id,today=today)
    active_self(vault,data['profile_id'])
    requests=[{'id':r['id'],'state':r['state'],'next_review':r['next_review'],
               'directly_linked':r.get('exposure_id')==exposure_id}
              for r in delivery.list() if r['profile_id']==data['profile_id'] and r['procedure_id']==row['procedure_id'] and row['method']=='email']
    from .planning import PLANNING_ROUTES as ROUTES
    from .request_reconciliation import listing_cases,related_cases
    broker=next((b for b in registry.list() if b.id==data['broker_id']),None)
    cases=related_cases(listing_cases(ExposureLedger(Path(root)/'exposures.vault',vault.key)),data,broker,ROUTES)
    legacy=[{'procedure_id':r['procedure_id'],'state':r['state'],'next_review':r['due'],'subject_attributed':False}
            for r in operations.status()['cases'] if row['method']=='form' and r['procedure_id']==row['procedure_id']]
    from .listing_verification import review
    return dict(row,requests=requests,listing_requests=cases,legacy_manual_requests=legacy,
                listing_verification=review(root,vault,registry,delivery,exposure_id),removal_verified=False)

def eligible(root,vault,registry,delivery,operations,exposure_id,action,today):
    vault.require_external_actions()
    row,data=selection(root,vault,registry,delivery,operations,exposure_id,today=today)
    if row['recommended_action']!=action:
        raise ValueError('Selected exposure is not eligible for this operation')
    active_self(vault,data['profile_id'])
    return row,data

def send_exposure(root,vault,registry,delivery,operations,exposure_id,provider,sender,token,
                  *,approve,dedicated_confirmed=False,email_index=0,transport=None,today=None,credential_guard=None):
    args=(root,vault,registry,delivery,operations,exposure_id,'review_email_request',today)
    row,data=eligible(*args)
    def preflight():
        current,latest=eligible(*args)
        if current['procedure_id']!=row['procedure_id'] or latest!=data:
            raise ValueError('Exposure or route changed; review again')
    return send_approved(vault,delivery,data['profile_id'],row['procedure_id'],provider,sender,token,
                         approve=approve,dedicated_confirmed=dedicated_confirmed,email_index=email_index,
                         transport=transport,today=today,exposure_id=exposure_id,preflight=preflight,credential_guard=credential_guard)

def open_exposure_form(root,vault,registry,delivery,operations,exposure_id,*,confirmed=False,opener=None,today=None):
    if confirmed is not True:raise ValueError('Explicit browser handoff approval required')
    row,_=eligible(root,vault,registry,delivery,operations,exposure_id,'review_official_form',today)
    return open_procedure(row['procedure_id'],confirmed=True,opener=opener,today=today)
