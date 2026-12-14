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
    if not authorized: raise ValueError('Subject authorization required')
    if item.scope=='account_closure' and not confirmed:
        raise ValueError('Explicit review of account closure consequences required')
    messages={
        'search_deindexing':'Please review the specified search result under your applicable personal information removal policy.',
        'public_listing_removal':'Please review removal of the identified personal information from your public listing.',
        'broker_privacy_request':'Review the applicable broker privacy request, its exact scope and confirmation requirements before submitting yourself.',
        'account_closure':'Please explain the steps to close my account and the associated data retention policy.',
        'sale_opt_out':'Please process my applicable opt-out preference and confirm its scope.',
        'browser_advertising_choice':'Review and apply the desired participating-company advertising preferences in this browser.',
        'privacy_signal':'Review and enable a supported privacy preference signal in this browser.',
        'prescreen_opt_out':'Review and exercise the applicable prescreened credit and insurance offer opt-out.',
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
