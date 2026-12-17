"""Reviewed legal wording for privacy request letters, by where the requester lives.

Each entry names the statute sections that give the deletion and opt-out rights, the response period the letter
asks for, and the official regulator route the *user* can use if a company refuses or stays silent. The route is
never put in the letter and nothing here contacts a regulator.

This is not legal advice. Citations were checked against the official statute or regulator pages listed in
`sources` on the `reviewed` date and must be re-reviewed before that date is more than REVIEW_DAYS old.
A jurisdiction is a property of the person, not of the broker: a law applies only where it actually reaches the
company, so every letter also relies on the company's own privacy policy.
"""
from datetime import date
from urllib.parse import urlsplit

REVIEW_DAYS=180
REVIEWED='2026-12-17'

US_TAIL=('Please process this request within the 45 days the Act allows and tell me what you did. If you decline any part '
         'of it, please explain why and how I can appeal. Use the details in this letter only to handle this request.')

JURISDICTIONS={
 'california':{
  'label':'California',
  'law':'California Consumer Privacy Act',
  'paragraph':'I am a California resident. Under the California Consumer Privacy Act, Cal. Civ. Code section 1798.105, I request '
              'that you delete the personal information you hold about me and tell your service providers and contractors to do '
              'the same. Under section 1798.120 I also direct you not to sell or share my personal information. '
              'Section 1798.130 requires a response within 45 days. Use the details in this letter only to handle this request.',
  'deadline_days':45,
  'regulator':'California Privacy Protection Agency',
  'complaint_url':'https://cppa.ca.gov/webapplications/complaint',
  'sources':('https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=CIV&sectionNum=1798.105',
             'https://privacy.ca.gov/submit-a-complaint/ccpa-complaints/'),
  'note':'California residents can also use the state DROP service, which reaches every broker registered in California.',
 },
 'colorado':{
  'label':'Colorado',
  'law':'Colorado Privacy Act',
  'paragraph':'I am a Colorado resident and a consumer under the Colorado Privacy Act, C.R.S. 6-1-1301 et seq. Under '
              'C.R.S. 6-1-1306(1)(d) I request that you delete personal data concerning me. Under C.R.S. 6-1-1306(1)(a) I opt '
              'out of the processing of my personal data for targeted advertising, the sale of personal data and profiling. '+US_TAIL,
  'deadline_days':45,
  'regulator':'Colorado Attorney General',
  'complaint_url':'https://coag.gov/file-complaint/',
  'sources':('https://coag.gov/resources/data-privacy/',),
 },
 'connecticut':{
  'label':'Connecticut',
  'law':'Connecticut Data Privacy Act',
  'paragraph':'I am a Connecticut resident and a consumer under the Connecticut Data Privacy Act, Conn. Gen. Stat. 42-515 et seq. '
              'Under Conn. Gen. Stat. 42-518(a)(3) I request that you delete personal data provided by or obtained about me. '
              'Under 42-518(a)(5) I opt out of the processing of my personal data for targeted advertising, the sale of personal '
              'data and profiling. '+US_TAIL,
  'deadline_days':45,
  'regulator':'Connecticut Attorney General',
  'complaint_url':'https://portal.ct.gov/ag/common/complaint-form-landing-page',
  'sources':('https://portal.ct.gov/AG/Sections/Privacy/The-Connecticut-Data-Privacy-Act',),
 },
 'oregon':{
  'label':'Oregon',
  'law':'Oregon Consumer Privacy Act',
  'paragraph':'I am an Oregon resident and a consumer under the Oregon Consumer Privacy Act, ORS 646A.570 et seq. Under '
              'ORS 646A.574(1)(c) I request that you delete personal data about me, including data you obtained from other '
              'sources. Under ORS 646A.574(1)(d) I opt out of the processing of my personal data for targeted advertising, '
              'the sale of personal data and profiling. '+US_TAIL,
  'deadline_days':45,
  'regulator':'Oregon Department of Justice',
  'complaint_url':'https://www.doj.state.or.us/consumer-protection/id-theft-data-breaches/',
  'sources':('https://www.doj.state.or.us/consumer-protection/id-theft-data-breaches/',),
 },
 'texas':{
  'label':'Texas',
  'law':'Texas Data Privacy and Security Act',
  'paragraph':'I am a Texas resident and a consumer under the Texas Data Privacy and Security Act, Tex. Bus. & Com. Code '
              'chapter 541. Under section 541.051(b)(3) I request that you delete personal data provided by or obtained about '
              'me. Under section 541.051(b)(5) I opt out of the processing of my personal data for targeted advertising, the '
              'sale of personal data and profiling. '+US_TAIL,
  'deadline_days':45,
  'regulator':'Texas Attorney General',
  'complaint_url':'https://www.texasattorneygeneral.gov/consumer-protection/file-consumer-complaint',
  'sources':('https://www.texasattorneygeneral.gov/consumer-protection/file-consumer-complaint/consumer-privacy-rights/texas-data-privacy-and-security-act',),
 },
 'virginia':{
  'label':'Virginia',
  'law':'Virginia Consumer Data Protection Act',
  'paragraph':'I am a Virginia resident and a consumer under the Consumer Data Protection Act, Va. Code 59.1-575 et seq. '
              'Under Va. Code 59.1-577(A)(3) I request that you delete personal data provided by or obtained about me. Under '
              '59.1-577(A)(5) I opt out of the processing of my personal data for targeted advertising, the sale of personal '
              'data and profiling. '+US_TAIL,
  'deadline_days':45,
  'regulator':'Virginia Attorney General',
  'complaint_url':'https://www.oag.state.va.us/consumer-protection/index.php/file-a-complaint',
  'sources':('https://law.lis.virginia.gov/vacodefull/title59.1/chapter53/',),
 },
 'us_other':{
  'label':'Another US state',
  'law':'state privacy law',
  'paragraph':'Under the consumer privacy law of my state of residence, where it applies, and under your own privacy policy, '
              'I request that you delete the personal information you hold about me and opt me out of its sale, sharing, '
              'targeted advertising and profiling. Use the details in this letter only to handle this request.',
  'deadline_days':45,
  'regulator':'your state attorney general',
  'complaint_url':'https://www.usa.gov/state-attorney-general',
  'sources':('https://www.usa.gov/state-attorney-general',),
 },
 'eu':{
  'label':'European Union or EEA',
  'law':'General Data Protection Regulation',
  'paragraph':'Under Article 17(1) of the General Data Protection Regulation (GDPR) I request erasure of the personal data you '
              'hold about me. Under Article 21(2) and 21(3) I object to the processing of my personal data for direct '
              'marketing, including profiling. Under Article 19 please tell every recipient of my data about this erasure. '
              'Article 12(3) requires a response without undue delay and within one month.',
  'deadline_days':30,
  'regulator':'your national data protection authority',
  'complaint_url':'https://www.edpb.europa.eu/about-edpb/about-edpb/members_en',
  'sources':('https://eur-lex.europa.eu/eli/reg/2016/679/oj',),
 },
 'uk':{
  'label':'United Kingdom',
  'law':'UK GDPR',
  'paragraph':'Under Article 17(1) of the UK General Data Protection Regulation I request erasure of the personal data you hold '
              'about me. Under Article 21(2) and 21(3) I object to the processing of my personal data for direct marketing, '
              'including profiling. Under Article 19 please tell every recipient of my data about this erasure. Please respond '
              'without undue delay and within the one-month period the UK GDPR allows.',
  'deadline_days':30,
  'regulator':"Information Commissioner's Office (ICO)",
  'complaint_url':'https://ico.org.uk/make-a-complaint/',
  'sources':('https://ico.org.uk/for-the-public/your-right-to-get-your-data-deleted/',),
  'note':'The ICO expects you to complain to the company first and wait for its answer.',
 },
 'canada':{
  'label':'Canada (outside Quebec)',
  'law':'PIPEDA',
  'paragraph':'Under the Personal Information Protection and Electronic Documents Act (PIPEDA), I withdraw my consent to your '
              'collection, use and disclosure of my personal information (Schedule 1, Principle 4.3.8) and ask that it be '
              'destroyed, erased or made anonymous (Principle 4.5.3). Please respond within 30 days.',
  'deadline_days':30,
  'regulator':'Office of the Privacy Commissioner of Canada',
  'complaint_url':'https://www.priv.gc.ca/en/report-a-concern/',
  'sources':('https://laws-lois.justice.gc.ca/eng/acts/P-8.6/',),
 },
}

def _check(key,entry):
    for url in (entry['complaint_url'],*entry['sources']):
        p=urlsplit(url)
        if p.scheme!='https' or not p.hostname or p.username or p.password or p.port not in (None,443) or p.fragment:
            raise ValueError('Official HTTPS URL required for '+key)
    if not isinstance(entry['deadline_days'],int) or not 1<=entry['deadline_days']<=90:
        raise ValueError('Invalid response period for '+key)
    if not entry['paragraph'] or not all(c.isprintable() for c in entry['paragraph']):
        raise ValueError('Invalid letter wording for '+key)

for _key,_entry in JURISDICTIONS.items():_check(_key,_entry)

def jurisdiction(key,today=None):
    """Return the reviewed entry for a key, refusing unknown keys and stale reviews."""
    entry=JURISDICTIONS.get(key)
    if entry is None:raise ValueError('Unknown jurisdiction')
    age=((today or date.today())-date.fromisoformat(REVIEWED)).days
    if not 0<=age<=REVIEW_DAYS:raise ValueError('Letter wording requires legal re-review')
    return entry

def choices():
    return [(k,v['label']) for k,v in JURISDICTIONS.items()]

def complaint_route(key,today=None):
    """What the user (not the tool) can do after a refusal or silence. Never contacted automatically."""
    e=jurisdiction(key,today)
    return {'regulator':e['regulator'],'complaint_url':e['complaint_url'],'law':e['law'],'deadline_days':e['deadline_days'],'note':e.get('note','')}
