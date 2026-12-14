"""Public provider policy reference; never an authorization or submission route."""
from datetime import date
from .planning import ROUTES

REVIEWED=date(2026,12,14)
PEOPLECONNECT={'source':'https://suppression.peopleconnect.us/privacy-center','requirements':'Indexed official suppression guidance calls for consumer-signed permission identifying the consumer and an organizational certificate of good standing. The separate privacy policy also describes signed authorization. Confirm whether an individual agent qualifies; do not assume eligibility. Direct suppression policy retrieval was unavailable.'}
CATALOG={
    'adstradata.com':{"source":"https://www.adstradata.com/privacy-policy/","requirements":"For California privacy requests, the policy requires signed written permission or power of attorney and may request a notarized consumer affidavit to verify identity. Do not assume agent eligibility for other requests."},
    "datonics.com":{"source":"https://www.datonics.com/privacy/technology-privacy-policy/","requirements":"The technology privacy policy requires signed written authorization and identity verification of both consumer and agent; applicable rights and verification vary."},
    "lotame.com":{"source":"https://www.lotame.com/privacy/information-privacy-choices-services/","requirements":"Lotame requires agents to establish authority and reasonable identity verification under applicable law, or may verify directly with the consumer. It directs agents to Epsilon's privacy request form."},
    'data-axle.com':{'source':'https://www.data-axle.com/privacy-rights-request-authorized-agent/','requirements':'Dedicated agent form requires consumer contact information, agent email, request choice, authority attestation and an authorization document upload. Provider may verify authority. Do not collect documents in this app.'},
    'epsilon.com':{'source':'https://legal.epsilon.com/us/NA-products-privacy-policy','requirements':'Where applicable law permits, provider asks for a copy of authorization and requires the agent form or telephone channel. Identity verification varies by request; do not assume an individual agent is eligible.'},
    'leadpost.com':{'source':'https://leadpost.com/privacy-policy/','requirements':'Policy describes documented or notarized authorization for agents and heightened identity verification for access and deletion. Confirm exact documentation and jurisdiction before any request.'},
    'versium.com':{'source':'https://versium.com/california-privacy-policy/','requirements':'California-specific notice requires verification of identity or representative authority and sufficient request detail. Other state notices may differ. No nationwide agent eligibility inferred.'},
    **{d:dict(PEOPLECONNECT) for d in ('intelius.com','truthfinder.com','instantcheckmate.com','ussearch.com')},
}
def lookup(domain,*,today=None):
    today=today or date.today()
    if type(today) is not date or domain not in ROUTES:raise ValueError('Select an exact mapped domain')
    item=CATALOG.get(domain)
    if item is None:return {'domain':domain,'status':'not_reviewed','source':None,'requirements':'No verified agent policy reference in this catalog. Do not infer authority from the self-service route.','external_authorized':False}
    current=0<=(today-REVIEWED).days<=90
    return dict(item,domain=domain,status='reference_only' if current else 'revalidation_required',reviewed=REVIEWED.isoformat(),external_authorized=False)
