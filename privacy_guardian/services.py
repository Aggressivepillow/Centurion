"""Assisted privacy workflow catalog. No network or account actions."""
from dataclasses import dataclass
from datetime import date
from urllib.parse import urlsplit

@dataclass(frozen=True)
class Service:
    id: str
    name: str
    scope: str
    guide_url: str
    instruction: str
    verification: str

CATALOG=(
    Service("freeze-chexsystems","ChexSystems consumer-report freeze","specialty_report_freeze","https://www.consumerfinance.gov/consumer-tools/credit-reports-and-scores/consumer-reporting-companies/companies-list/chex-systems/","Review CFPB guidance and follow the official company contact for your own report or security freeze. A freeze may affect new bank account applications. Never store verification answers, report contents or freeze credentials here.","Record only the observed freeze status for this specialty report, not a nationwide credit freeze or deletion."),
    Service("freeze-nctue","NCTUE telecom and utility report freeze","specialty_report_freeze","https://www.consumerfinance.gov/consumer-tools/credit-reports-and-scores/consumer-reporting-companies/companies-list/national-consumer-telecom-utilities-exchange/","Review CFPB guidance for your own telecom and utility report and security freeze. A freeze may affect new phone or utility applications. Follow the official contact; never import report data or verification answers.","Record only the observed freeze status for this specialty report. This does not guarantee prevention of fraud."),
    Service("google-security-check","Google account security checkup","device_privacy_review","https://support.google.com/accounts/answer/12629482","Review security recommendations for your own Google account, including recovery and signed-in devices. Do not enter passwords or recovery codes into Centurion.","Record the actual review, not proof that the account is uncompromised."),
    Service("online-tracking-review","Online tracking and browser privacy review","device_privacy_review","https://consumer.ftc.gov/articles/how-websites-and-apps-collect-and-use-your-information","Review tracking, cookies, location and permissions for your own browsers and apps. Review the effects before clearing history or changing settings. Private browsing does not prevent all tracking.","Record the actual settings review; no claim of anonymous browsing or universal tracking prevention."),
    Service('california-drop','California DROP — eligible California residents only','centralized_deletion_request',
            'https://privacy.ca.gov/drop/',
            'Free official California service for eligible California residents only. Personally confirm your current eligibility; complete residency verification and any request directly with CalPrivacy. Never enter government verification answers or documents into Centurion.',
            'Review the actual status in your own DROP account. Different broker outcomes and exemptions apply; no claim of universal or backend deletion.'),
    Service("freeze-equifax","Equifax security freeze","credit_freeze","https://www.equifax.com/personal/credit-report-services/credit-freeze","Review the free security freeze, not a paid credit lock. Place or lift it yourself; a freeze can affect your own new credit applications. Record only after checking actual status.","Confirm this bureau shows a freeze in place. If lifted, choose Needs review and recheck promptly."),
    Service("freeze-experian","Experian security freeze","credit_freeze","https://www.experian.com/help/credit-freeze/","Use the free security freeze option, not paid credit monitoring or CreditLock. Review consequences before acting.","Confirm this bureau shows a freeze in place; if lifted choose Needs review."),
    Service("freeze-transunion","TransUnion security freeze","credit_freeze","https://www.transunion.com/credit-freeze","Review the free security freeze and temporary lift choices. No paid subscription needed.","Confirm this bureau shows a freeze in place; if lifted choose Needs review."),
    Service("credit-report","Free credit report review","credit_report_review","https://www.annualcreditreport.com/","Request your own free reports through the federally authorized site. Inspect unfamiliar accounts or errors. Never import reports, SSN, or verification answers into this application.","Record only that you personally reviewed the reports selected; no assertion that all reports are clean."),
    Service("identity-recovery","FTC identity theft recovery","identity_recovery_review","https://www.identitytheft.gov/","If identity theft is suspected or experienced, review FTC guidance and report truthful information yourself if appropriate. Use your financial institution's trusted contact separately if urgent.","Record that you reviewed the recovery plan or guidance; this is not proof of recovery or a report submission."),
    Service("ios-tracking","iOS app tracking controls","device_privacy_review","https://support.apple.com/en-la/102420","On your own iPhone or iPad review Settings > Privacy & Security > Tracking. Turn off Allow Apps to Request to Track if desired. Review location and permissions separately.","Record your own settings review; this is not verification of every device or elimination of tracking."),
    Service("android-tracking","Android advertising ID controls","device_privacy_review","https://privacy.ca.gov/tips/limit-mobile-device-tracking/","Review the advertising ID and privacy settings on your own Android device. Delete the ID where supported if desired; menu paths vary by version.","Record your own settings review, not universal tracking prevention."),
    Service("google-ad-privacy","Google advertising preferences","device_privacy_review","https://safety.google/intl/en_us/settings/ad-settings/","Follow official guidance to My Ad Center, review personalized ads and partner ad settings. Turning off personalization does not remove all ads or account data.","Record actual settings review only; no claim of all tracking stopped."),
    Service("microsoft-ad-privacy","Microsoft advertising preferences","device_privacy_review","https://support.microsoft.com/en-us/accounts-billing/security/personalized-ads-and-your-privacy","Review ad preferences on your own Microsoft privacy dashboard; separately review Windows device privacy settings.","Record actual settings review; no claim that activity history or broker data has been deleted."),
    Service('google','Google Search','search_deindexing',
            'https://support.google.com/websearch/answer/9673730?hl=en',
            'Review eligibility and submit through the official personal information removal procedure.',
            'Verify the result is no longer shown for the relevant search; separately check the source website.'),
    Service('bing','Bing Search','search_deindexing',
            'https://support.microsoft.com/en-gb/bing/how-to-report-a-concern-or-contact-bing?nochrome=true',
            'Review the official reporting guidance and submit the relevant concern manually.',
            'Verify search result visibility separately from source website removal.'),
    Service('website','Independent website','public_listing_removal','',
            'Find the verified site owner or privacy contact and review a minimal disclosure request.',
            'Recheck the original page; blocked or inaccessible pages are inconclusive.'),
    Service('account','Unused online account','account_closure','',
            'Review subscription, recovery, export and linked account consequences before manually authorizing closure.',
            'Check provider confirmation and account status without attempting unauthorized access.'),
    Service('marketing','Marketing and advertising','sale_opt_out','',
            'Find the official preference or privacy request mechanism and review the exact requested scope.',
            'Record the preference or suppression confirmation; do not infer deletion.'),
    Service('records-google-results','Google Results about you','records_review',
            'https://support.google.com/websearch/answer/12719076?hl=en',
            'Free. Sign in, then enter the name, phone numbers, addresses and emails you want Google to watch for. Google emails you when a search result shows them, and you can ask it to hide the result. Skip the government ID fields unless you want Google to have them.',
            'Record only that you looked. A clean result does not prove nothing exists, and Centurion did not see the page.'),
    Service('records-google-alerts','Google Alerts for your name','records_review',
            'https://support.google.com/websearch/answer/4815696?hl=en',
            'Free. Create one alert with your full name in quotation marks and one with your name and city. Google emails you when a new page turns up.',
            'Record only that you looked. A clean result does not prove nothing exists, and Centurion did not see the page.'),
    Service('records-breach','Email in known data breaches','records_review',
            'https://haveibeenpwned.com/',
            'Free. Check each of your email addresses, then turn on alerts. Leaked data cannot be removed, but you can make it useless by changing the password.',
            'Record only that you looked. A clean result does not prove nothing exists, and Centurion did not see the page.'),
    Service('records-court','State and county court records','records_review',
            'https://www.usa.gov/courts',
            'Search your name on the official court website for every state you have lived in. The search itself is free in many states. Avoid look-alike sites that charge.',
            'Record only that you looked. A clean result does not prove nothing exists, and Centurion did not see the page.'),
    Service('records-federal','Federal court and bankruptcy records','records_review',
            'https://www.uscourts.gov/court-records/find-a-case-pacer',
            'Optional. PACER needs an account and can charge for searches and pages. Read its fee rules first, or use the free computers at a courthouse.',
            'Record only that you looked. A clean result does not prove nothing exists, and Centurion did not see the page.'),
    Service('records-property','Property and deed records','records_review',
            'https://www.usa.gov/local-governments',
            'Find your county, then look for the assessor, recorder of deeds or property search page. Search by your name and address.',
            'Record only that you looked. A clean result does not prove nothing exists, and Centurion did not see the page.'),
    Service('records-voter','Voter registration','records_review',
            'https://www.usa.gov/confirm-voter-registration',
            'Check your own registration on the official state site. In some states parts of the voter list are public, so ask the election office what is shared.',
            'Record only that you looked. A clean result does not prove nothing exists, and Centurion did not see the page.'),
    Service('records-usernames','Accounts using your usernames','records_review',
            'https://whatsmyname.app/',
            'Free. Enter only usernames that are yours. The site receives them. A match can belong to someone else, so open it before you decide.',
            'Record only that you looked. A clean result does not prove nothing exists, and Centurion did not see the page.'),
    Service('records-images','Copies of your photos','records_review',
            'https://lens.google.com/',
            'Upload a photo of yourself that you already share publicly. The service receives the picture, so do not use private photos.',
            'Record only that you looked. A clean result does not prove nothing exists, and Centurion did not see the page.'),
    Service('records-archive','Old copies of removed pages','records_review',
            'https://web.archive.org/',
            'After a page about you is gone, paste its address to see whether an old copy is still public.',
            'Record only that you looked. A clean result does not prove nothing exists, and Centurion did not see the page.'),
    Service('records-domain','A website or domain you own','records_review',
            'https://crt.sh/',
            'Optional, only for a domain you own. crt.sh lists its certificates. Shodan and Censys show what its servers expose, and may need a free account.',
            'Record only that you looked. A clean result does not prove nothing exists, and Centurion did not see the page.'),
    # Steps and buttons for these are in other_places.py.
    *(Service('place-'+i,name,'place_review',url,'Open Other places on Privacy services to see the steps.','Record only that you did this step. It does not prove the information is gone.') for i,name,url in (
        ('lexisnexis','LexisNexis file','https://consumer.risk.lexisnexis.com/consumer'),
        ('innovis','Innovis credit file','https://innovis.com/personal/lc_securityFreeze'),
        ('worknumber','The Work Number pay and job history','https://employees.theworknumber.com/employee-data-freeze'),
        ('insurance','Insurance claims file (CLUE)','https://www.consumerfinance.gov/consumer-tools/credit-reports-and-scores/consumer-reporting-companies/companies-list/comprehensive-loss-underwriting-exchange/'),
        ('other-files','Other report companies','https://www.consumerfinance.gov/consumer-tools/credit-reports-and-scores/consumer-reporting-companies/companies-list/'),
        ('streetview','Google Street View picture','https://support.google.com/maps/answer/15439776'),
        ('applemaps','Apple Maps Look Around picture','https://www.apple.com/legal/privacy/contact/ww/'),
        ('redfin','Redfin home photos','https://support.redfin.com/hc/en-us/articles/360013247432-Removing-Photos-on-a-Sold-Home'),
        ('zillow','Zillow and Trulia home photos','https://www.zillow.com/'),
        ('realtor','Realtor.com home photos','https://www.realtor.com/'),
        ('hiya','Hiya caller ID','https://spamblocker-support.hiya.com/en/articles/38-your-data-and-privacy'),
        ('chatgpt','ChatGPT answers about you','https://privacy.openai.com/'),
        ('gemini','Gemini answers about you','https://support.google.com/gemini/answer/13594961'),
        ('perplexity','Perplexity answers about you','https://www.perplexity.ai/hub/legal/privacy-notice'),
        ('maskedemail','A made-up email for sign-ups','https://duckduckgo.com/duckduckgo-help-pages/email-protection/what-is-duckduckgo-email-protection'),
        ('facebook','Facebook: who can find you','https://www.facebook.com/privacy/checkup/'),
        ('linkedin','LinkedIn public profile','https://www.linkedin.com/help/linkedin/answer/83'),
        ('venmo','Venmo payment history','https://help.venmo.com/cs/articles/manage-your-venmo-privacy-settings-vhel351'),
    )),
    Service('breach','Breach exposure','breach_review','',
            'Use a trusted authorized breach notification service; do not download leaked datasets or submit passwords.',
            'Treat a notification as a reported exposure, not evidence that records can be erased.'),
    Service('daa-webchoices','DAA WebChoices','browser_advertising_choice',
            'https://optout.aboutads.info/',
            'Review the current tool and choose participating companies in your own browser. Do not assume every device or company is covered.',
            'Check the actual choice status in that browser; recheck other browsers separately. This is not deletion.'),
    Service('gpc','Global Privacy Control','privacy_signal',
            'https://thenai.org/gpc_signal_faqs/',
            'Review GPC guidance and enable the signal yourself using supported browser settings or a trusted extension.',
            'Verify the signal is enabled in the intended browser. This does not prove a website honored the signal.'),
    Service('prescreen','Prescreened credit and insurance offers','prescreen_opt_out',
            'https://consumer.ftc.gov/articles/what-know-about-prescreened-offers-credit-and-insurance',
            'Follow FTC guidance to the official OptOutPrescreen service. Review the five-year or permanent choice; enter any required information only on the official site.',
            'Review the actual opt-out confirmation. This affects eligible prescreened offers, not credit report deletion, freezes, or all advertising.'),
    Service('broker-form','Broker privacy request','broker_privacy_request','',
            'Track a specific listing or privacy request only after personally reviewing its actual scope and the official route.',
            'Review provider response and original listing separately. A submitted request or completion claim does not establish deletion.'),
    Service('professional','Professional information','public_listing_removal','',
            'Review the public business listing and the provider’s official privacy contact.',
            'Verify the targeted listing separately from other copies.'),
)
def service(service_id):
    for item in CATALOG:
        if item.id==service_id: return item
    raise ValueError('Unknown service')

def draft(service_id,*,authorized=False,confirmed=False):
    item=service(service_id)
    if authorized is not True: raise ValueError('Subject authorization required')
    if item.scope in ('account_closure','centralized_deletion_request','specialty_report_freeze') and confirmed is not True:
        raise ValueError('Explicit consequence or eligibility review required')
    messages={
        'specialty_report_freeze':'Review and manage your own specialty consumer-report freeze through the official company contact.',
        'centralized_deletion_request':'Eligible California residents may review the official DROP service and submit their own request manually.',
        'credit_freeze':'Review and manage your own free security freeze directly with the credit bureau.',
        'credit_report_review':'Inspect your own free credit report directly through the authorized service.',
        'identity_recovery_review':'Review official identity theft recovery guidance and act personally as appropriate.',
        'device_privacy_review':'Review your own device or account privacy settings manually.',
        'search_deindexing':'Please review the specified search result under your applicable personal information removal policy.',
        'public_listing_removal':'Please review removal of the identified personal information from your public listing.',
        'broker_privacy_request':'Review the applicable broker privacy request, its exact scope and confirmation requirements before submitting yourself.',
        'account_closure':'Please explain the steps to close my account and the associated data retention policy.',
        'sale_opt_out':'Please process my applicable opt-out preference and confirm its scope.',
        'browser_advertising_choice':'Review and apply the desired participating-company advertising preferences in this browser.',
        'privacy_signal':'Review and enable a supported privacy preference signal in this browser.',
        'prescreen_opt_out':'Review and exercise the applicable prescreened credit and insurance offer opt-out.',
        'records_review':'Run this lookup yourself on the public page and record only whether you found something.',
        'place_review':'Do this step yourself on the official page and record only that you did it.',
        'breach_review':'Please provide guidance for securely reviewing and responding to a reported exposure.',
    }
    return {'mode':'manual_preview','service':item.id,'scope':item.scope,'message':messages[item.scope],
            'guide_url':item.guide_url,'verification':item.verification,'submitted':False}

def validate_target(url):
    """Syntax check only. Never fetch user-provided URLs or treat them as approved destinations."""
    if not isinstance(url,str) or len(url)>2048 or any(ord(c)<33 or ord(c)==127 for c in url) or '\\' in url:
        raise ValueError('Invalid target')
    p=urlsplit(url)
    if p.scheme!='https' or not p.hostname or p.username or p.password or p.port not in (None,443):
        raise ValueError('Expected HTTPS target')
    return url
