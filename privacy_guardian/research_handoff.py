"""Source-backed research leads; never executable adapters or verified procedures."""
from datetime import date
from pathlib import Path
from .exposure import ExposureLedger,active_self,listing_url

LEADS={
 "cyberbackgroundchecks.com":{"form":"https://www.cyberbackgroundchecks.com/removal","source":"https://mydataprivate.com/blog/how-to-remove-yourself-from-people-search-sites","secondary":"https://golowprofile.com/tools/people-search-opt-out-tracker","note":"Secondary guides describe email confirmation and record removal. Direct retrieval failed; scope and current fields are unverified.","research_date":"2026-12-14"},
 "truepeoplesearch.com":{"form":"https://www.truepeoplesearch.com/removal","source":"https://github.com/cvs0/data-brokers-list","secondary":"https://mydataprivate.com/blog/how-to-remove-yourself-from-people-search-sites","note":"Secondary sources identify a removal page. Direct retrieval failed; confirm the provider's current scope and steps.","research_date":"2026-12-14"},
 "mylife.com":{"form":"https://www.mylife.com/privacyrequest","source":"https://github.com/cvs0/data-brokers-list","secondary":"https://databrokerfiles.com/people-search-opt-out-list","note":"Secondary sources identify a privacy request form. Direct retrieval failed; rights and eligibility may differ by state.","research_date":"2026-12-14"},
 "thatsthem.com":{"form":"https://thatsthem.com/optout","source":"https://mydataprivate.com/blog/how-to-remove-yourself-from-people-search-sites","secondary":"https://golowprofile.com/tools/people-search-opt-out-tracker","note":"Secondary guides identify a privacy opt-out. Direct retrieval failed; verify destination and current requirements before disclosure.","research_date":"2026-12-14"},
 "usphonebook.com":{"form":"https://www.usphonebook.com/opt-out","source":"https://github.com/cvs0/data-brokers-list","secondary":"https://mydataprivate.com/blog/how-to-remove-yourself-from-people-search-sites","note":"Secondary sources identify an opt-out route. Provider form not inspected; confirm current scope and steps.","research_date":"2026-12-14"},
 "searchpeoplefree.com":{"form":"https://searchpeoplefree.com/opt-out","source":"https://mydataprivate.com/blog/how-to-remove-yourself-from-people-search-sites","secondary":"https://golowprofile.com/tools/people-search-opt-out-tracker","note":"Secondary guides report a record removal workflow. Provider form not inspected; verify current route and scope.","research_date":"2026-12-14"},
 "peoplesearchnow.com":{"form":"https://peoplesearchnow.com/opt-out","source":"https://mydataprivate.com/blog/how-to-remove-yourself-from-people-search-sites","secondary":"https://golowprofile.com/tools/people-search-opt-out-tracker","note":"Secondary guides report an email-based review process. Provider form not inspected; verify current route and scope.","research_date":"2026-12-14"},
 "whitepages.com":{
    "form":"https://www.whitepages.com/suppression-requests",
    "source":"https://databrokerfiles.com/people-search-opt-out-list",
    "secondary":"https://www.keepinfohome.com/p/how-to-stop-data-brokers-from-selling-your-information",
    "note":"Secondary reports describe listing suppression and phone verification. Confirm the current official procedure and scope before entering information.",
    "research_date":"2026-12-14"},
 "peoplefinders.com":{
    "form":"https://www.peoplefinders.com/opt-out",
    "source":"https://databrokerfiles.com/people-search-opt-out-list",
    "secondary":"https://ownyoursettings.org/protect/brokers",
    "note":"Secondary reports describe email verification or record suppression. Confirm current fields and minimize disclosure; no shared-brand coverage assumed.",
    "research_date":"2026-12-14"},
 "familytreenow.com":{
    "form":"https://www.familytreenow.com/optout",
    "source":"https://databrokerfiles.com/people-search-opt-out-list",
    "secondary":"https://ownyoursettings.org/protect/brokers",
    "note":"Reports differ on request scope. Confirm whether the current form suppresses listings or only restricts sale and sharing before proceeding.",
    "research_date":"2026-12-14"},
 "fastpeoplesearch.com":{
    "form":"https://www.fastpeoplesearch.com/optout",
    "source":"https://databrokerfiles.com/people-search-opt-out-list",
    "secondary":"https://www.keepinfohome.com/p/how-to-stop-data-brokers-from-selling-your-information",
    "note":"Secondary reports describe a verification email and human security check. Complete only your own request manually; no CAPTCHA bypass.",
    "research_date":"2026-12-14"},
 "rocketreach.co":{
    "form":"https://rocketreach.co/remove-profile",
    "source":"https://databrokerfiles.com/rocketreach-opt-out",
    "secondary":"https://oag.ca.gov/node/187542",
    "note":"Recent secondary research identifies this profile-removal destination; the older California filing identifies a different rights-request address. Verify the current official policy and ownership before proceeding.",
    "research_date":"2026-12-14"},
 'spokeo.com':{
    'form':'https://www.spokeo.com/optout',
    'source':'https://oag.ca.gov/node/186310',
    'secondary':'https://databrokertracker.com/opt-out/spokeo/',
    'note':'Older California registration and newer independent guidance identify the public listing opt-out. Direct form retrieval unavailable; verify the current scope and instructions yourself.'},
 'nuwber.com':{
    'form':'https://nuwber.com/removal/link',
    'source':'https://support.norton.com/sp/en/us/home/current/solutions/v2023040613553951',
    'secondary':'https://erase-yourself.com/guides/how-to-remove-yourself-from-nuwber/',
    'note':'Independent guidance identifies a listing removal workflow. Direct policy/form not confirmed; verify the actual route on the provider site.'},
 'beenverified.com':{
    'form':'https://www.beenverified.com/svc/optout/search/comprehensive_optouts',
    'source':'https://databrokertracker.com/opt-out/beenverified/',
    'secondary':'https://erase-yourself.com/guides/how-to-remove-yourself-from-beenverified/',
    'note':'Registry reporting and independent guidance identify this rights request URL. Direct retrieval unavailable; scope, eligibility and verification require manual review.'},
}
RESEARCH_DATE=date(2026,12,13)

def lead(domain):
    r=LEADS.get(domain)
    return dict(r,domain=domain,classification='unverified_research_lead',research_date=r.get('research_date',RESEARCH_DATE.isoformat()),submission_enabled=False) if r else None

def selected(root,vault,registry,exposure_id,*,today=None):
    root=Path(root).resolve()
    if any(p.resolve()!=root for p in (vault.path.parent,registry.path.parent)):raise ValueError('Data directory mismatch')
    if not (root/'exposures.vault').is_file():raise ValueError('Recorded exposure required')
    vault.require_external_actions()
    data=ExposureLedger(root/'exposures.vault',vault.key).get(exposure_id)
    active_self(vault,data['profile_id'])
    broker=next((b for b in registry.list() if b.id==data['broker_id']),None)
    if not broker:raise ValueError('Unknown broker')
    broker.validate();listing_url(data['url'],broker)
    r=lead(broker.domain)
    if r is None:raise ValueError('No curated research lead')
    if not 0<=((today or date.today())-date.fromisoformat(r['research_date'])).days<=90:raise ValueError('Research lead requires revalidation')
    return r

def open_lead(root,vault,registry,exposure_id,kind,*,confirmed=False,opener=None,today=None):
    if confirmed is not True or kind not in ('source','secondary','form'):raise ValueError('Explicit research visit approval required')
    r=selected(root,vault,registry,exposure_id,today=today)
    # Fixed URL only; never send the saved listing, name, or profile.
    import webbrowser
    return bool((opener or webbrowser.open)(r[kind]))
