"""Read-only, profile-scoped recommendations; never submits or marks removal."""
from datetime import date
from pathlib import Path
from .local_storage import reading
from .controls import paused
from .operations import PROCEDURES as FORMS
from .outbound import PROCEDURES as EMAILS
from .exposure import ExposureLedger
from .request_reconciliation import cases_by_host,listing_cases,related_by_host

# Exact explicitly mapped domains only; no fuzzy brand matching or imported URLs.
ROUTES={
    'sync.me':('form','syncme-remove-info'),
    'adstradata.com':('form','adstra-privacy'),
    "datonics.com":('form',"datonics-privacy"),
    "lotame.com":('form',"lotame-privacy"),
 "stirista.com":('form',"stirista-privacy"),
 "versium.com":('form',"versium-optout"),
 "leadpost.com":('form',"leadpost-privacy"),

 'fastbackgroundcheck.com':('form','fastbackgroundcheck-optout'),
 'inmar.com':('form','inmar-consumer-privacy'),
 'equifax.com':('form','equifax-consumer-privacy'),
 'comscore.com':('form','comscore-data-rights'),
 'experian.com':('form','experian-consumer-privacy'),
 'lusha.com':('form','lusha-contact-optout'),
 'seamless.ai':('form','seamless-privacy'),
 'apollo.io':('email','apollo-privacy'),
 'zoominfo.com':('form','zoominfo-assisted'),
 'traackr.com':('email','traackr-influencer'),
 'intelius.com':('form','peopleconnect-suppression'),
 'truthfinder.com':('form','peopleconnect-suppression'),
 'instantcheckmate.com':('form','peopleconnect-suppression'),
 'ussearch.com':('form','peopleconnect-suppression'),
 # Both say on their own pages that Intelius powers them (read December 31, 2026).
 'addresses.com':('form','peopleconnect-suppression'),
 'publicrecords.com':('form','peopleconnect-suppression'),
 'data-axle.com':('form','data-axle-privacy'),
 'epsilon.com':('form','epsilon-privacy'),
 'peopledatalabs.com':('form','pdl-privacy'),
 'risk.lexisnexis.com':('form','lexisnexis-state'),
 'acxiom.com':('form','acxiom-us-privacy'),
 'liveramp.com':('form','liveramp-us-optout'),
 'atdata.com':('form','atdata-optout'),
 'transunion.com':('form','transunion-privacy'),
}

from .expanded_routes import supervised_routes
PLANNING_ROUTES={**supervised_routes(),**ROUTES}

# Which sites to search and ask first: well-known sites that show home addresses, and requests that cover several sites at once.
# Centurion's own order (docs/opt-out-checklist.md). It changes only the order, never whether a request is allowed.
DO_FIRST=('spokeo.com','whitepages.com','411.com','beenverified.com','peoplelooker.com','intelius.com','truthfinder.com','instantcheckmate.com',
    'ussearch.com','addresses.com','radaris.com','peoplefinders.com','smartbackgroundchecks.com','truepeoplesearch.com','mylife.com','thatsthem.com',
    'checkpeople.com','clustal.org','nictusa.com','menstoppingviolence.org')

def first_rank(domain):
    """Position in DO_FIRST. Every other site shares the place after it."""
    return DO_FIRST.index(domain) if domain in DO_FIRST else len(DO_FIRST)

@reading()
def plan(root,vault,registry,delivery,operations,*,today=None):
    root=Path(root);today=today or date.today()
    if any(p.resolve()!=root.resolve() for p in (vault.path.parent,registry.path.parent,delivery.path.parent,operations.path.parent)):raise ValueError('Data directory mismatch')
    vault.list_profiles()
    if not (root/'exposures.vault').exists():return []
    locked=paused(root) or (root/'RECOVERY_REVIEW_REQUIRED').exists()
    brokers={b.id:b for b in registry.list()}
    sent={(r['profile_id'],r['procedure_id']):r['state'] for r in delivery.list()}
    manual={r['procedure_id']:r['state'] for r in operations.status()['cases']}
    ledger=ExposureLedger(root/'exposures.vault',vault.key)
    # Whether earlier requests overlap depends only on the profile and the site, so it is worked out once for each pair.
    grouped=cases_by_host(listing_cases(ledger));overlaps={}
    def overlap(data,broker):
        key=(data['profile_id'],broker and broker.domain)
        if key not in overlaps:overlaps[key]=any(r['needs_reconciliation'] for r in related_by_host(grouped,data,broker,PLANNING_ROUTES))
        return overlaps[key]
    rows=[]
    for item in ledger.list(vault):
        data=ledger.get(item['id'])
        broker=brokers.get(item['broker_id'])
        route=PLANNING_ROUTES.get(broker.domain) if broker else None
        method,pid=route or (None,None)
        proc=(EMAILS if method=='email' else FORMS).get(pid)
        if locked:action='external_actions_paused'
        elif item['state']=='authorization_unavailable':action='authorization_review'
        elif item['confidence']!='high_confidence' or item['state'] in ('review_required','identity_review_required'):action='identity_or_listing_review'
        elif item['state']=='operator_observed_absent':action='scheduled_listing_recheck'
        elif overlap(data,broker):action='reconcile_listing_requests'
        elif not proc:action='research_procedure'
        elif not 0<=(today-date.fromisoformat(proc['reviewed'])).days<=90:action='revalidate_procedure'
        elif method=='email' and (data['profile_id'],pid) in sent:action='review_existing_email'
        elif method=='form' and pid in manual:action='review_existing_manual_tracker'
        else:action='review_email_request' if method=='email' else 'review_official_form'
        rows.append({'exposure_id':item['id'],'broker_id':item['broker_id'],'state':item['state'],
            'method':method,'procedure_id':pid,'recommended_action':action,'next_review':item['next_review']})
    return rows
