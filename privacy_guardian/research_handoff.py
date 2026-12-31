"""Source-backed research leads; never executable adapters or verified procedures."""
from datetime import date
from pathlib import Path
from .expanded_routes import STATE_LIMIT
from .exposure import ExposureLedger,active_self,listing_url

_BY_HAND=' Not a confirmed procedure. By hand only.'
LEADS={
 "peoplewhiz.com":{
    "form":"https://www.peoplewhiz.com/remove-my-info",
    "source":"https://databrokerfiles.com/people-search-opt-out-list",
    "secondary":"https://support.norton.com/sp/en/us/home/current/solutions/v2023040613553951",
    "note":"Independent November 2026 review and Norton guidance identify a record-selection route; identity verification may be required. Direct official form retrieval failed December 15. Check current requirements and scope manually, never upload identity documents into Centurion. No automated submission. On December 21 the official page stated that proof of identity is required, so no route was added.",
    "research_date":"2026-12-15","evidence_level":"secondary_corroborated","official_policy_access":"unavailable","live_form_verified":False
 },
 "usa-people-search.com":{
    "form":"https://www.usa-people-search.com/removal",
    "source":"https://github.com/cvs0/data-brokers-list/blob/main/opt-outs.csv",
    "secondary":"https://www.pa.gov/content/dam/copapwp-pagov/en/pccd/documents/victim-services/documents/2023-stop-conference/digital_exhaust_guide-law_enforcement_partners_version_2.0_final.pdf",
    "note":"October 29 secondary review reports the older manage page redirects to this removal page. Historical Pennsylvania guidance lists the manage route. Current direct retrieval failed December 15; current form, eligibility and scope remain unverified. Do not confuse similarly named domains. No automated submission. The official form was inspected December 21 and is a supervised manual route, see docs/broker-assist.md.",
    "research_date":"2026-12-15","evidence_level":"secondary_corroborated","official_policy_access":"unavailable","live_form_verified":False
 },
 "radaris.com":{
    "form":"https://radaris.com/control-privacy",
    "source":"https://databrokerfiles.com/radaris-opt-out",
    "secondary":"https://redact.dev/data-brokers/radaris-com",
    "note":"Independent November 29 and December 5, 2026 browser reviews corroborate the Remove My Info route for the .com people-search site. Direct retrieval failed December 15. Confirm the current site operator, record selection, scope and identity verification; do not confuse the separate .net paid removal service with the .com listing opt-out. No automated submission or verified deletion.",
    "research_date":"2026-12-15",
    "evidence_level":"secondary_corroborated",
    "official_policy_access":"unavailable",
    "live_form_verified":False
 },
 "peoplelooker.com":{
    "form":"https://www.peoplelooker.com/svc/optout/search/optouts",
    "source":"https://databrokerfiles.com/peoplelooker-opt-out",
    "secondary":"https://footprintfacts.com/brokers/peoplelooker",
    "note":"Independent November 29 and December 13, 2026 browser reviews corroborate a free single-record opt-out with email confirmation. Direct retrieval failed December 15. Confirm the current official scope, record and verification; additional records and property listings may need separate review. Do not infer completion for affiliated brands. No automated submission. Its own privacy page, read December 22, links this form and accepts requests by email, but it answered a real email by pointing to this form, so use the form too. The page has a human check, so its fields were not seen.",
    "research_date":"2026-12-15",
    "evidence_level":"secondary_corroborated",
    "official_policy_access":"unavailable",
    "live_form_verified":False
 },
 "socialcatfish.com":{
    "form":"https://socialcatfish.com/opt-out/",
    "source":"https://databrokertracker.com/opt-out/social-catfish/",
    "secondary":"https://unlistguide.com/guides/social-catfish/",
    "note":"Independent October and November 2026 reviews describe state selection, listing URLs and email confirmation. Direct form retrieval was unavailable on December 14. Confirm the current official form and applicable scope manually; avoid optional fields and paid offers. No automatic submission or verified removal. The official form was inspected December 21 and is a supervised manual route, see docs/broker-assist.md.",
    "research_date":"2026-12-14",
    "evidence_level":"secondary_corroborated",
    "official_policy_access":"unavailable",
    "live_form_verified":False
 },
 "cyberbackgroundchecks.com":{"form":"https://www.cyberbackgroundchecks.com/removal","source":"https://mydataprivate.com/blog/how-to-remove-yourself-from-people-search-sites","secondary":"https://golowprofile.com/tools/people-search-opt-out-tracker","note":"Secondary guides describe email confirmation and record removal. Direct retrieval failed; scope and current fields are unverified.","research_date":"2026-12-14"},
 "truepeoplesearch.com":{"form":"https://www.truepeoplesearch.com/removal","source":"https://github.com/cvs0/data-brokers-list","secondary":"https://mydataprivate.com/blog/how-to-remove-yourself-from-people-search-sites","note":"Secondary sources identify a removal page. Direct retrieval failed; confirm the provider's current scope and steps.","research_date":"2026-12-14"},
 "mylife.com":{"form":"https://www.mylife.com/privacyrequest","source":"https://github.com/cvs0/data-brokers-list","secondary":"https://databrokerfiles.com/people-search-opt-out-list","note":"Secondary sources identify a privacy request form. Direct retrieval failed; rights and eligibility may differ by state. The official form was inspected December 21 and is a supervised manual route, see docs/broker-assist.md.","research_date":"2026-12-14"},
 "thatsthem.com":{"form":"https://thatsthem.com/optout","source":"https://mydataprivate.com/blog/how-to-remove-yourself-from-people-search-sites","secondary":"https://golowprofile.com/tools/people-search-opt-out-tracker","note":"Secondary guides identify a privacy opt-out. Direct retrieval failed; verify destination and current requirements before disclosure.","research_date":"2026-12-14"},
 "usphonebook.com":{"form":"https://www.usphonebook.com/removal","source":"https://github.com/cvs0/data-brokers-list","secondary":"https://mydataprivate.com/blog/how-to-remove-yourself-from-people-search-sites","note":"Secondary sources identify an opt-out route. Confirm current scope and steps. The official form was inspected December 21 and is a supervised manual route, see docs/broker-assist.md.","research_date":"2026-12-14"},
 "searchpeoplefree.com":{"form":"https://searchpeoplefree.com/opt-out","source":"https://mydataprivate.com/blog/how-to-remove-yourself-from-people-search-sites","secondary":"https://golowprofile.com/tools/people-search-opt-out-tracker","note":"Secondary guides report a record removal workflow. Verify current route and scope. The official form was inspected December 21 and is a supervised manual route, see docs/broker-assist.md.","research_date":"2026-12-14"},
 "peoplesearchnow.com":{"form":"https://peoplesearchnow.com/opt-out","source":"https://mydataprivate.com/blog/how-to-remove-yourself-from-people-search-sites","secondary":"https://golowprofile.com/tools/people-search-opt-out-tracker","note":"Secondary guides report an email-based review process. Verify current route and scope. The official form was inspected December 21 and is a supervised manual route, see docs/broker-assist.md.","research_date":"2026-12-14"},
 "whitepages.com":{
    "form":"https://www.whitepages.com/suppression-requests",
    "source":"https://databrokerfiles.com/people-search-opt-out-list",
    "secondary":"https://www.keepinfohome.com/p/how-to-stop-data-brokers-from-selling-your-information",
    "note":"Independent guides identify listing suppression and phone verification; the official Help Center article was inaccessible on December 14. Confirm current official procedure and scope before entering information. The official form was inspected December 21 and is a supervised manual route, see docs/broker-assist.md.",
    "research_date":"2026-12-14"},
 "peoplefinders.com":{
    "form": "https://www.peoplefinders.com/opt-out",
    "source": "https://www.clearprivacylife.com/en/opt-out/peoplefinders",
    "secondary": "https://keepmehidden.com/remove/peoplefinders",
    "note": "Independent reports corroborate opt-out and email verification; historical and current guides may describe different request routes. Official opt-out URL could not be retrieved directly on December 14. Confirm live form, eligibility and scope before disclosure.",
    "research_date": "2026-12-14",
    "evidence_level": "secondary_corroborated",
    "official_policy_access": "unavailable",
    "live_form_verified": False
},
 "familytreenow.com":{
    "form": "https://www.familytreenow.com/optout",
    "source": "https://ownyoursettings.org/protect/brokers",
    "secondary": "https://erase-yourself.com/guides/how-to-remove-yourself-from-familytreenow/",
    "note": "Recent independent reports differ in form accessibility and scope; a bot check prevented one review. Confirm whether the live form limits sale/sharing or also removes listings. Provider policy could not be retrieved directly.",
    "research_date": "2026-12-14",
    "evidence_level": "secondary_corroborated",
    "official_policy_access": "unavailable",
    "live_form_verified": False
},
 "fastpeoplesearch.com":{
    "form":"https://www.fastpeoplesearch.com/optout",
    "source":"https://databrokerfiles.com/people-search-opt-out-list",
    "secondary":"https://www.keepinfohome.com/p/how-to-stop-data-brokers-from-selling-your-information",
    "note":"Secondary reports describe a verification email and human security check. Complete only your own request manually; no CAPTCHA bypass. The official form was inspected December 21 and is a supervised manual route, see docs/broker-assist.md.",
    "research_date":"2026-12-14"},
 "rocketreach.co":{
    "form": "https://rocketreach.co/remove-profile",
    "source": "https://databrokerfiles.com/rocketreach-opt-out",
    "secondary": "https://www.clearprivacylife.com/en/opt-out/rocketreach",
    "note": "Recent independent reports corroborate the profile-removal URL; JavaScript prevented one form inspection. Provider policy could not be retrieved directly. Confirm the live form and scope; no agent submission or email automation. The official form was inspected December 21 and is a supervised manual route, see docs/broker-assist.md.",
    "research_date": "2026-12-14",
    "evidence_level": "secondary_corroborated",
    "official_policy_access": "unavailable",
    "live_form_verified": False
},
 "spokeo.com":{
    "form": "https://www.spokeo.com/optout",
    "source": "https://databrokertracker.com/opt-out/spokeo/",
    "secondary": "https://databrokerfiles.com/spokeo-opt-out",
    "note": "Independent recent reports corroborate per-listing URL and email confirmation. An older archived provider policy describes public-listing suppression with exceptions, not source deletion. Current official help and form were inaccessible on December 14; confirm current scope and fields before disclosure.",
    "research_date": "2026-12-14",
    "evidence_level": "secondary_corroborated",
    "official_policy_access": "unavailable",
    "live_form_verified": False
},
 'nuwber.com':{
    'form':'https://nuwber.com/removal/link',
    'source':'https://support.norton.com/sp/en/us/home/current/solutions/v2023040613553951',
    'secondary':'https://erase-yourself.com/guides/how-to-remove-yourself-from-nuwber/',
    'note':'Norton and independent guides describe copying a specific profile URL and confirming by email. Direct removal form retrieval was unavailable on December 14. Verify actual route and scope on the provider site.'},
 'beenverified.com':{
    'form':'https://www.beenverified.com/svc/optout/search/comprehensive_optouts',
    'source':'https://databrokertracker.com/opt-out/beenverified/',
    'secondary':'https://erase-yourself.com/guides/how-to-remove-yourself-from-beenverified/',
    'note':'Independent guidance identifies several historical or alternative opt-out paths. Current authoritative destination, scope, eligibility and verification remain unresolved; verify through the provider before entering data. Its own privacy page, read December 22, links this form and accepts requests by email. The form has a human check, so its fields were not seen.'},
 'smartbackgroundchecks.com':{
    'form':'https://www.smartbackgroundchecks.com/optout',
    'source':'https://www.smartbackgroundchecks.com/optout',
    'secondary':'https://github.com/yaelwrites/Big-Ass-Data-Broker-Opt-Out-List',
    'tip':'Its own page allows up to three records per request every 72 hours, after you accept its terms.',
    'note':'Its opt-out page was read from a stored copy on December 31, 2026; the form behind the terms was not seen.'+_BY_HAND,
    'research_date':'2026-12-31'},
 '411.com':{
    'form':'https://www.411.com/your-privacy-choices',
    'source':'https://github.com/yaelwrites/Big-Ass-Data-Broker-Opt-Out-List',
    'secondary':'https://www.411.com/',
    'tip':'Whitepages runs this site. Find your page there first, because the form asks for its address.',
    'note':'Its own home page names this link for removals. The form page was not read.'+_BY_HAND,
    'research_date':'2026-12-31'},
 'clustal.org':{
    'form':'https://www.clustal.org/privacy-control',
    'source':'https://github.com/yaelwrites/Big-Ass-Data-Broker-Opt-Out-List',
    'secondary':'https://onerep.com/blog/clustal-opt-out',
    'tip':'This site now leads to nictusa.com. Other guides say it asks for the address of your full record and your email.',
    'note':'On December 31, 2026 the address redirected to nictusa.com, which refused the request.'+_BY_HAND,
    'research_date':'2026-12-31'},
 'nictusa.com':{
    'form':'https://www.clustal.org/privacy-control',
    'source':'https://github.com/yaelwrites/Big-Ass-Data-Broker-Opt-Out-List',
    'secondary':'https://onerep.com/blog/clustal-opt-out',
    'tip':'Clustal.org now leads here. Other guides say it asks for the address of your full record and your email.',
    'note':'On December 31, 2026 clustal.org redirected here and the page refused the request.'+_BY_HAND,
    'research_date':'2026-12-31'},
 'menstoppingviolence.org':{
    'form':'https://www.menstoppingviolence.org/opt-out/',
    'source':'https://github.com/yaelwrites/Big-Ass-Data-Broker-Opt-Out-List',
    'secondary':'https://onerep.com/blog/men-stopping-violence-opt-out',
    'tip':'This people-search site uses the name of a closed charity. Other guides say it asks for the address of your page and your email.',
    'note':'The site refused the request on December 31, 2026.'+_BY_HAND,
    'research_date':'2026-12-31'},
 'spyfly.com':{
    'form':'https://www.spyfly.com/help-center/privacy-requests',
    'source':'https://github.com/yaelwrites/Big-Ass-Data-Broker-Opt-Out-List',
    'secondary':'https://www.spyfly.com/',
    'tip':'Its search is paid. Use the form only if you know it lists you, and do not pay to be removed.',
    'note':'Its own home page links this form. The form refused the request on December 31, 2026.'+_BY_HAND,
    'research_date':'2026-12-31'},
 'unitedstatesphonebook.com':{
    'form':'https://www.unitedstatesphonebook.com/contact.php',
    'source':'https://github.com/yaelwrites/Big-Ass-Data-Broker-Opt-Out-List',
    'secondary':'https://www.unitedstatesphonebook.com/search.php',
    'tip':'Its own page sends listing removals to this contact form.',
    'note':'The contact form refused the request on December 31, 2026.'+_BY_HAND,
    'research_date':'2026-12-31'},
 'voterrecords.com':{
    'form':'https://voterrecords.com/contact',
    'source':'https://github.com/yaelwrites/Big-Ass-Data-Broker-Opt-Out-List',
    'secondary':'https://voterrecords.com/privacy-policy',
    'tip':'First look for the opt-out link at the bottom of your record. Its policy says voter records themselves are corrected by the election office.',
    'note':'Its privacy policy was read on December 31, 2026 and sends privacy requests to this contact page.'+_BY_HAND,
    'research_date':'2026-12-31'},
}
for _d in ('truepeoplesearch.com','familytreenow.com','cyberbackgroundchecks.com'):LEADS[_d]['tip']=STATE_LIMIT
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
