"""Individually reviewed public contact channels. Do not derive recipients from imported data."""

REVIEWED='2026-12-20'
# Address, first-party source, applicable request scope.
CHANNELS=(
    ('privacy@clay.com', 'https://privacy.clay.com/policies', 'opt out of sale of personal information by Clay'),
    ('privacy@cognism.com', 'https://www.cognism.com/en/privacy-policy', 'opt out of inclusion on the Cognism platform'),
    ('help@snov.io', 'https://snov.io/privacy-policy', 'opt out of inclusion in the Snov.io service'),
    ('dataprivacy@pulsepoint.com', 'https://www.pulsepoint.com/legal/platform-privacy-policy', 'personal information deletion where applicable'),
    ('dataprivacy@siteimpact.com', 'https://siteimpact.com/privacy-policy', 'personal information deletion where applicable'),
    ('privacy@adprime.com', 'https://www.adprime.com/privacy-policy', 'NPI database removal'),
    ('support@affinity.co', 'https://www.affinity.co/legal/privacy-policy', 'deletion of my personal information and opt out of its sale'),
    ('privacy@aidentified.com', 'https://www.aidentified.com/privacy--policy', 'privacy rights request'),
    ('privacy@allantgroup.com', 'https://allantgroup.com/privacy-policy', 'personal information deletion where applicable'),
    ('privacy@aviato.co', 'https://www.aviato.co/legal/privacy', 'sale and sharing opt-out'),
    ('privacy@azira.com', 'https://www.azira.com/privacy-policy', 'personal information deletion where applicable'),
    ('privacy@biscience.com', 'https://biscience.com/privacy-policy', 'personal information deletion where applicable'),
    ('privacy@brooksim.com', 'https://www.brooksim.com/privacy-policy', 'personal information deletion where applicable'),
    ('privacy@carneydirect.com', 'https://www.carneydirect.com/privacy-policy/', 'marketing database suppression'),
    ('privacy@circana.com', 'https://www.circana.com/the-circana-group-global-privacy-policy-and-notice', 'personal information deletion where applicable'),
    ('privacy@clearcompany.com', 'https://www.clearcompany.com/privacy-policy/', 'California privacy rights request'),
    ('privacy@clickagy.com', 'https://www.clickagy.com/privacy-center/', 'personal information deletion where applicable'),
    ('privacy@convergemarketing.com', 'https://www.convergemarketing.com/lead-generation-privacy/', 'personal information deletion where applicable'),
    ('privacy@datasys.com', 'https://datasys.com/privacy-policy', 'personal information deletion where applicable'),
    ('privacy@enigma.com', 'https://www.enigma.com/legal/privacy-policy', 'personal information deletion where applicable'),
    ('privacy@evertrue.com', 'https://www.evertrue.com/privacy-policy/', 'mailing list removal'),
    ('privacy@evorra.com', 'https://evorra.com/privacy-data-policies/product-privacy-policy/', 'personal information deletion where applicable'),
    ('privacy@experience.com', 'https://www.experience.com/privacy-notice', 'personal information deletion where applicable'),
    ('privacy@getliminal.com', 'https://getliminal.com/privacypolicy', 'personal information deletion where applicable'),
    ('privacy@grayhairsoftware.com', 'https://grayhairsoftware.com/privacy-policy/', 'personal information deletion where applicable'),
    ('privacy@intentiq.com', 'https://www.intentiq.com/opt-out/', 'advertising data deletion'),
    ('privacy@irys.us', 'https://irys.us/do-not-sell-ccpa', 'personal information deletion where applicable'),
    ('privacy+ispot@ispot.tv', 'https://www.ispot.tv/hub/agreements/privacy/', 'personal information deletion where applicable'),
    ('privacy@matchbookdata.com', 'https://www.matchbookdata.com/privacy-policy/', 'marketing opt-out'),
    ('privacy@media.net', 'https://www.media.net/privacy-policy/', 'personal information deletion where applicable'),
    ('privacy@medprosystems.com', 'https://www.medprosystems.com/privacy-policy/', 'deletion of information supplied directly'),
    ('privacy@mmslists.com', 'https://www.mmslists.com/privacy-policy', 'sale opt-out'),
    ('privacy@outlogic.io', 'https://outlogic.io/opt-out-form/', 'personal information deletion where applicable'),
    ('privacy@outwardmedia.com', 'https://outwardmedia.com/privacypolicy', 'deletion of my personal information and removal from your marketing databases'),
    ('privacy@persistent.id', 'https://persistent.id/privacy-policy', 'personal information deletion where applicable'),
    ('privacy@placeexchange.com', 'https://www.placeexchange.com/privacy', 'personal information deletion where applicable'),
    ('privacy@podscribe.com', 'https://podscribe.com/privacy', 'sale opt-out'),
    ('privacy@quadrant.io', 'https://www.quadrant.io/privacy-policy', 'personal information deletion where applicable'),
    ('privacy@realsourcedata.com', 'https://www.realsourcedata.com/privacy-policy', 'marketing database suppression'),
    ('privacy@redidata.com', 'https://www.redidata.com/privacy-policy/', 'personal information deletion where applicable'),
    ('privacy@revcontent.com', 'https://www.revcontent.com/policy/privacy-policy#your-privacy-rights-and-choices', 'personal information deletion where applicable'),
    ('privacy@revenuebase.ai', 'https://revenuebase.ai/privacy-policy', 'personal information deletion where applicable'),
    ('privacy@simiocloud.com', 'https://simiocloud.com/simiocloud-products-services-privacy-policy/', 'state privacy rights request'),
    ('privacy@statsocial.com', 'https://www.statsocial.com/privacy-policy', 'account deletion'),
    ('privacy@steppingblocks.com', 'https://www.steppingblocks.com/privacy-ccpa', 'deletion of my personal information and opt out of its sale and sharing'),
    ('privacy@theorg.com', 'https://theorg.com/do-not-sell', 'professional profile opt-out'),
    ('privacy@trestleiq.com', 'https://trestleiq.com/privacy-policy/', 'personal information deletion where applicable'),
    ('privacy@unacast.com', 'https://www.unacast.com/privacy-policy', 'personal information deletion where applicable'),
    ('privacy@usmarketinggrp.com', 'https://usmarketinggrp.com/privacy-policy', 'deletion and suppression'),
    ('privacy@venntel.com', 'https://www.venntel.com/privacy-policy', 'personal information deletion where applicable'),
)

EMAILS={}
for recipient,source,scope in CHANNELS:
    domain=recipient.split('@')[1]
    pid='privacy-'+domain.replace('.','-')
    EMAILS[pid]=dict(recipient=recipient,source=source,reviewed=REVIEWED,scope=scope,target=domain,sender_domain=domain)

# People-search sites whose own pages accept privacy requests by email, read December 21, 2026.
# Letters to these also give the city and state, because a name and email rarely identify a listing.
PEOPLE_SEARCH_CHANNELS=(
    ('privacy@beenverified.com', 'https://www.beenverified.com/faq/privacy/', 'deletion of my personal information and opt out of its sale and sharing'),
    ('privacy@peoplelooker.com', 'https://www.peoplelooker.com/privacy-policy/', 'deletion of my personal information and opt out of its sale and sharing'),
    ('privacy@ownerly.com', 'https://www.ownerly.com/privacy/', 'deletion of my personal information and opt out of its sale and sharing'),
    ('privacy@infotracer.com', 'https://infotracer.com/do-not-sell-share-my-personal-information/', 'removal of my records from search results and opt out of sale and sharing'),
    ('privacy@recordsfinder.com', 'https://recordsfinder.com/do-not-sell-share-my-personal-information/', 'removal of my records from search results and opt out of sale and sharing'),
    ('privacy@staterecords.org', 'https://staterecords.org/do-not-sell-share-my-personal-information', 'removal of my records from search results and opt out of sale and sharing'),
    ('privacy@courtcasefinder.com', 'https://courtcasefinder.com/do-not-sell-share-my-personal-information', 'removal of my records from search results and opt out of sale and sharing'),
    ('privacy@searchquarry.com', 'https://www.searchquarry.com/privacy-choices/', 'deletion of my personal information and opt out of its sale and sharing'),
    ('privacy@pipl.com', 'https://pipl.com/privacy-center', 'deletion of my personal information and opt out of its sale and sharing'),
    ('privacy@courtrecords.us', 'https://courtrecords.us/do-not-sell-share-my-personal-information/', 'removal of my records from search results on CourtRecords.us and its state court record sites, and opt out of sale and sharing'),
    ('privacy@propertychecker.com', 'https://www.propertychecker.com/do-not-sell-share-my-personal-information', 'removal of my records from search results and opt out of sale and sharing'),
)
# Sites whose own opt-out page names the CourtRecords.us address, so one email covers them. Read December 21, 2026.
COURT_RECORD_STATES='''
    alabama alaska arizona arkansas california colorado connecticut delaware florida georgia hawaii idaho
    illinois indiana iowa kansas kentucky louisiana maine maryland michigan minnesota mississippi missouri
    montana nebraska nevada newhampshire newjersey newmexico newyork northcarolina northdakota ohio oklahoma
    oregon pennsylvania southcarolina southdakota tennessee texas utah vermont virginia washington
    westvirginia wisconsin wyoming'''.split()
PEOPLE_SEARCH=set()
for recipient,source,scope in PEOPLE_SEARCH_CHANNELS:
    domain=recipient.split('@')[1]
    pid='privacy-'+domain.replace('.','-')
    PEOPLE_SEARCH.add(pid)
    EMAILS[pid]=dict(recipient=recipient,source=source,reviewed='2026-12-21',scope=scope,target=domain,sender_domain=domain)

# Marketing data companies whose own pages accept requests by email, read December 21, 2026. Supervised only.
for recipient,source,scope in (
    ('privacychoice@semcasting.com', 'https://www.semcasting.com/privacy_choice', 'opt out of the use and sale of my personal information'),
    ('privacy@ventiveiq.com', 'https://ventiveiq.com/privacy-policy/', 'opt out of sale and sharing'),
    ('privacy@anteriad.com', 'https://anteriad.com/privacy-policy', 'removal of my personal information from the marketing database'),
    ('privacy@crunchbase.com', 'https://about.crunchbase.com/terms-of-service/texas-data-broker-privacy-policy', 'personal information deletion where applicable'),
):
    domain=recipient.split('@')[1]
    EMAILS['privacy-'+domain.replace('.','-')]=dict(recipient=recipient,source=source,reviewed='2026-12-21',scope=scope,target=domain,sender_domain=domain)

# Every route here was tried again on this date, public pages only: nothing was submitted or sent.
CHECKED='2026-12-22'
EMAILS['privacy-affinity-co']['reviewed']=CHECKED  # address corrected
# These companies' own pages, read on CHECKED, do not take this request by email. The entries stay so that earlier
# requests still show a name, but no new letter can be written or sent to them.
NO_EMAIL={
    'zoominfo-profile': 'Its policy shows no email address for removal. Use its web form.',
    'privacy-simiocloud-com': 'Its policy says requests sent by email will not be processed. Use its web form.',
    'privacy-clickagy-com': 'Email is for corrections only. Use the delete and opt-out buttons on its privacy page.',
    'privacy-datasys-com': 'It takes requests by web form, phone or letter. Use its web form.',
    'privacy-statsocial-com': 'Adults opt out on its web form. Email is for account questions.',
}
RECHECKED='2026-12-23'
# Routes that could not be confirmed. Their earlier review date is kept, never moved forward.
_HUMAN='the site asked for a human check, which Centurion does not get past'
UNCONFIRMED={
    **dict.fromkeys(('freepeoplesearch-assisted','zoominfo-assisted','usapeoplesearch-optout','searchpeoplefree-optout',
        'peoplesearchnow-optout','advancedbackgroundchecks-optout','spydialer-optout','fastpeoplesearch-optout',
        'usphonebook-optout','allpeople-removal','fastbackgroundcheck-optout'),_HUMAN),
    'whitepages-suppression': 'the site refused the request',
}
# Not opened again on RECHECKED, when the others above were tried a second time with the same result.
NOT_RETRIED=('whitepages-suppression','fastpeoplesearch-optout','usphonebook-optout')

# Every route was tried once more on this date, read only, and each email address was compared with the one the company gave
# California's 2026 data broker registry. Results and method: docs/broker-data-check.md. This moves no review date, even for a corrected
# route, so none stays usable longer than before.
AUDITED='2027-01-02'
_REFUSED='the site refused the automated check'
_UNREACHED='the computer running the check could not reach the site'
_EMPTY='the page stayed empty'
NOT_OPENED={
    **dict.fromkeys(('seamless-privacy','pdl-sale-optout','information-assisted','accurateappend-assisted','signalhire-assisted','idcrawl-assisted',
        'mylife-deletion','checkpeople-suppression','rocketreach-removal','lead411-privacy','peoplewin-optout','locatefamily-removal',
        'absolutepeoplesearch-optout','courtrec-optout','propertyrec-optout','targetsmart-optout','retention-optout','thatsthem-optout',
        'spokeo-optout','freepeopledirectory-optout','wyty-optout','callersmart-optout','4legalleads-removal','radaris-removal','unpan-optout',
        'thisnation-removal','unmask-optout','truepeoplesearchnet-removal','veripages-optout','truecaller-unlisting','privacy-beenverified-com',
        'publicrecordsinfo-optout','propertyrecord-optout'),_REFUSED),
    **dict.fromkeys(('experian-consumer-privacy','privacy-realsourcedata-com'),_UNREACHED),
    **dict.fromkeys(('peopleconnect-suppression','pdl-privacy','getcontact-visibility','lusha-contact-optout','realintent-optout',
        'publicrecordsus-optout','propertyrecs-optout','privacy-clay-com'),_EMPTY),
    **dict.fromkeys(('privacy-cognism-com','privacy-podscribe-com'),'only an older copy of the page could be read'),
    **dict.fromkeys(('privacy-peoplelooker-com','privacy-ownerly-com'),'its policy still took requests by email, but hid the address from the check'),
    'searchbug-optout':'the page kept redirecting',
}
# The page opened, but its form sits behind a link or a choice, or did not load.
FORM_UNSEEN=frozenset(('versium-optout','salesintel-optout','hireez-sale-optout','leadiq-removal','clickagy-privacy','datasys-privacy','agrmarketing-optout',
    'alliant-optout','rrd-optout','fourleaf-privacy','trueblueanalytics-optout','haines-optout','tunnl-removal','deeproot-removal','i360-optout',
    'giantpartners-optout','merkle-optout','infutor-optout','fullcontact-deletion','datapartners-deletion','skipsmasher-optout','faraday-optout',
    'usdatacorporation-optout','claritas-optout','resonate-optout','comscore-data-rights','liveramp-us-optout','wiland-privacy','epsilon-dms',
    'enformion-privacy','adstra-privacy','inmar-consumer-privacy','epsilon-privacy','lotame-privacy','acxiom-us-privacy','transunion-privacy',
    'equifax-consumer-privacy','hunter-claim'))
# What the company's own page asks for or limits, where Centurion's letter may not be enough.
_DEVICE='It finds people by a phone or browser advertising ID, which the letter does not have, so it may find nothing.'
EMAIL_NOTES={
    **dict.fromkeys(('privacy-pulsepoint-com','privacy-azira-com','privacy-outlogic-io','privacy-irys-us','privacy-unacast-com','privacy-venntel-com','privacy-matchbookdata-com'),_DEVICE),
    'privacy-intentiq-com':'Its opt-outs are buttons on that page. Email is for location data, corrections and questions.',
    'privacy-podscribe-com':'It asks for your IP address and browser details, which the letter does not have.',
    'privacy-biscience-com':'It asks users of its products for a Panelist ID, which the letter does not have.',
    'privacy-aidentified-com':'It also asks for your phone number, state, job title and company, to find your record. The letter does not give them, so it may ask.',
    'privacy-ventiveiq-com':'It asks for your mailing address too, so it may write back for it.',
    'privacy-usmarketinggrp-com':'It may ask for ID or three details it already holds before it acts.',
    'privacy-carneydirect-com':'It also asks for your mailing address and phone number, which the letter does not give.',
    'privacy-brooksim-com':'Its sample email also gives a full address and phone number, which the letter does not.',
    'privacy-clearcompany-com':'It also asks for your phone number. Its policy describes California and Nevada rights only.',
    'privacy-allantgroup-com':'It also asks for your address and phone number, and for a government ID before it deletes anything.',
    'privacy-revenuebase-ai':'It asks for your work email and employer.',
    'privacy-theorg-com':'It finds people by work email, so a personal address may not work.',
    'privacy-enigma-com':'It asks you to write from the email address it holds for you.',
    'privacy-getliminal-com':'It checks who you are on its web form, so an email alone may not finish the request.',
    'privacy-adprime-com':'Its California section says it does not accept requests by email, although it gives this address.',
    'privacy-ispot-tv':'Its policy describes California rights only.',
    'privacy-crunchbase-com':'This address is for Texas residents.',
}

def check_note(pid):
    """Plain sentences on whether the latest check reached this route, and what to know before using it."""
    if pid in UNCONFIRMED:return 'Not confirmed on '+(CHECKED if pid in NOT_RETRIED else RECHECKED)+': '+UNCONFIRMED[pid]+'. Check the page yourself before using it.'
    email=pid in EMAILS;last=CHECKED if email else FORM_REVIEWED.get(pid,CHECKED)
    if pid in NOT_OPENED:note='The page '+('was last read' if email else 'last opened')+' on '+last+'. Not confirmed on '+AUDITED+': '+NOT_OPENED[pid]+'. Check the page yourself before using it.'
    else:note='The page '+('was read' if email else 'opened')+' on '+AUDITED+('.' if not email else ' and gives this address.')
    if pid in FORM_UNSEEN:note+=' Its form was not read that day, so check what it asks for.'
    return ' '.join(x for x in (note,EMAIL_NOTES.get(pid)) if x)

# Fixed, first-party forms. The owner must review and submit each one.
ASSISTED={
    'freepeoplesearch-assisted': ('FreePeopleSearch', 'https://freepeoplesearch.com/remove-info/', 'listing suppression'),
    'information-assisted': ('Information.com', 'https://information.com/opt-out', 'listing suppression'),
    'quickpublicrecords-assisted': ('QuickPublicRecords', 'https://www.quickpublicrecords.com/help-center/privacy-requests', 'privacy request'),
    'attribits-assisted': ('Attribits', 'https://www.attribits.com/do-not-sell', 'sale opt-out'),
    'bdex-assisted': ('BDEX', 'https://www.bdex.com/privacy-policy/data-sharing-opt-out/', 'sharing opt-out'),
    'leadspace-assisted': ('Leadspace', 'https://www.leadspace.com/do-not-sell-form/', 'sale opt-out'),
    'onpointdatastrategy-assisted': ('OnPoint Data Strategy', 'https://onpointdatastrategy.com/opt-out/', 'marketing opt-out'),
    'bigdbm-assisted': ('BIGDBM', 'https://optout.bigdbm.com/', 'marketing opt-out'),
    'publicdatacheck-assisted': ('Public Data Check', 'https://www.publicdatacheck.com/help-center/privacy-requests', 'privacy request'),
    'adttribution-assisted': ('Adttribution', 'https://www.adttribution.com/opt-out/', 'email advertising opt-out'),
    'agedsolarleads-assisted': ('Aged Solar Leads', 'https://agedsolarleads.com/do-not-sell-or-share-my-information/', 'sale and sharing opt-out'),
    'arounddeal-assisted': ('AroundDeal', 'https://www.arounddeal.com/remove-profile', 'professional profile removal'),
    'finalscout-assisted': ('FinalScout', 'https://finalscout.com/do-not-sell-my-info', 'professional data opt-out'),
    'muraena-assisted': ('Muraena', 'https://muraena.ai/optout', 'professional profile opt-out'),
    'sprouts-assisted': ('Sprouts.ai', 'https://sprouts.ai/privacy-request', 'work email privacy request'),
    'phonevalidator-assisted': ('PhoneValidator', 'https://www.phonevalidator.com/privacy-request', 'phone suppression'),
    'zoominfo-assisted': ('ZoomInfo', 'https://privacyrequest.zoominfo.com/remove/verify', 'profile removal'),
    'syncme-remove-info': ('Sync.ME', 'https://sync.me/unsubscribe/', 'service information removal'),
    'accurateappend-assisted': ('Accurate Append', 'https://clients.accurateappend.com/public/optout/capture', 'marketing opt-out'),
    'signalhire-assisted': ('SignalHire', 'https://www.signalhire.com/opt-out', 'business profile removal'),
    'idcrawl-assisted': ('IDCrawl', 'https://www.idcrawl.com/remove-my-information', 'listing removal'),
}


# These forms require owner input, including the choice of professional address.
MANUAL_FORMS = {
    'mylife-deletion': ('MyLife', 'https://www.mylife.com/privacyrequest', 'profile deletion and sale opt-out'),
    'usapeoplesearch-optout': ('USA People Search', 'https://www.usa-people-search.com/removal', 'people search record opt-out'),
    'searchpeoplefree-optout': ('Search People FREE', 'https://www.searchpeoplefree.com/opt-out', 'people search record removal'),
    'peoplesearchnow-optout': ('People Search Now', 'https://www.peoplesearchnow.com/opt-out', 'people search record opt-out'),
    'advancedbackgroundchecks-optout': ('Advanced Background Checks', 'https://www.advancedbackgroundchecks.com/opt-out', 'sale and sharing opt-out where state law applies'),
    'checkpeople-suppression': ('CheckPeople', 'https://checkpeople.com/opt-out', 'people search suppression, not account deletion'),
    'ufind-removal': ('uFind.name', 'https://ufind.name/opt-out', 'public page removal by URL'),
    'infotracer-optout': ('InfoTracer', 'https://infotracer.com/do-not-sell-share-my-personal-information/', 'selected search records only'),
    'recordsfinder-optout': ('RecordsFinder', 'https://recordsfinder.com/do-not-sell-share-my-personal-information/', 'selected search records only'),
    'courtcasefinder-optout': ('CourtCaseFinder', 'https://courtcasefinder.com/do-not-sell-share-my-personal-information', 'selected search records only'),
    'whitepages-suppression': ('Whitepages', 'https://www.whitepages.com/suppression-requests', 'public listing removal for one profile URL'),
    'rocketreach-removal': ('RocketReach', 'https://rocketreach.co/remove-profile', 'professional profile removal'),
    'swordfish-removal': ('Swordfish AI', 'https://swordfish.ai/Optout', 'professional profile removal'),
    'salesintel-optout': ('SalesIntel', 'https://salesintel.io/opt-out/', 'hide, delete or do not sell professional data'),
    'coresignal-privacy': ('Coresignal', 'https://coresignal.com/privacy-rights/', 'sale opt-out or personal information deletion'),
    'hireez-sale-optout': ('hireEZ', 'https://hireez.com/ccpa/', 'California sale opt-out only, no deletion claim'),
    'socialcatfish-optout': ('Social Catfish', 'https://socialcatfish.com/opt-out/', 'people search sale opt-out'),
    'spydialer-optout': ('Spy Dialer', 'https://www.spydialer.com/optout', 'phone lookup sale opt-out'),
    'searchbug-optout': ('Searchbug', 'https://www.searchbug.com/privacy-requests.aspx', 'public people search suppression, not deletion'),
    'pipl-removal': ('Pipl', 'https://pipl.com/personal-information-removal-request', 'personal information deletion'),
    'wiland-privacy': ('Wiland', 'https://wiland.com/privacy-choices/', 'marketing opt-out or personal information deletion'),
    'melissa-privacy': ('Melissa', 'https://apps.melissa.com/user/consumerprivacy.aspx', 'consumer privacy request where state law applies'),
    'publicinfoservices-deletion': ('Public Information Services', 'https://www.publicinfoservices.com/help-center/privacy-requests', 'personal information deletion with manual verification'),
    'getcontact-visibility': ('Getcontact', 'https://www.getcontact.com/manage', 'phone search visibility only, no deletion claim'),
    'leadiq-removal': ('LeadIQ', 'https://privacy.leadiq.com/request-removal', 'personal data removal'),
    'uplead-deletion': ('UpLead', 'https://www.uplead.com/opt-out/', 'delete my information'),
    'hunter-claim': ('Hunter', 'https://hunter.io/claim', 'professional email removal'),
    'contactout-removal': ('ContactOut', 'https://contactout.com/optout', 'business profile removal'),
    'wiza-directory': ('Wiza', 'https://wiza.co/optout-directory', 'public directory removal'),
    'lead411-privacy': ('Lead411', 'https://www.lead411.com/your-privacy-choices/', 'personal information rights request'),
    'fastpeoplesearch-optout': ('FastPeopleSearch', 'https://www.fastpeoplesearch.com/optout', 'people search record sale opt-out'),
    'usphonebook-optout': ('USPhoneBook', 'https://www.usphonebook.com/removal', 'people search record opt-out'),
    'gladiknow-optout': ('Glad I Know', 'https://gladiknow.com/opt-out', 'people search record removal'),
    'peoplewin-optout': ('PeopleWin', 'https://peoplewin.com/optout', 'one listing per request, by profile URL'),
    'allpeople-removal': ('AllPeople', 'https://allpeople.com/removal', 'professional directory record removal'),
    'locatefamily-removal': ('LocateFamily', 'https://www.locatefamily.com/removal2.html', 'listing removal by page and line'),
    'absolutepeoplesearch-optout': ('Absolute People Search', 'https://absolutepeoplesearch.com/public.php?funct=optout', 'personal information removal'),
    'usrecords-request': ('USRecords.net', 'https://www.usrecords.net/request-portal', 'personal information deletion or sale opt-out'),
    'uswarrants-request': ('USWarrants.org', 'https://www.uswarrants.org/request-portal-2/', 'personal information deletion or sale opt-out'),
    'courtrec-optout': ('Court Rec', 'https://dashboard.courtrec.com/opt-out', 'removal by name, address and phone record'),
    'publicrecordsinfo-optout': ('PublicRecords.info', 'https://dashboard.publicrecords.info/opt-out', 'removal by name, address and phone record'),
    'publicrecordsus-optout': ('PublicRecords.us', 'https://dashboard.mypublicrecords.us/opt-out', 'removal by name, address and phone record'),
    'propertyrec-optout': ('Property Rec', 'https://dashboard.propertyrec.com/opt-out', 'removal by name, address and phone record'),
    'propertyrecord-optout': ('Property Record', 'https://dashboard.propertyrecord.com/opt-out', 'removal by name, address and phone record'),
    'propertyrecs-optout': ('Property Recs', 'https://dashboard.mypropertyrecs.com/opt-out', 'removal by name, address and phone record'),
    'truecaller-unlisting': ('Truecaller', 'https://www.truecaller.com/unlisting', 'phone number unlisting'),
    'findem-privacy': ('Findem', 'https://www.findem.ai/privacy-rights', 'professional data deletion'),
    'bookyourdata-optout': ('Bookyourdata', 'https://optout.bookyourdata.com', 'sale opt-out, deletion or both'),
    'deepsync-optout': ('Deep Sync', 'https://privacy.deepsync.com/', 'marketing sale opt-out or deletion'),
    'porchgroupmedia-optout': ('PGM Solutions (Porch Group Media)', 'https://optout.porchgroupmedia.com/', 'marketing database removal'),
    'l2data-optout': ('L2 Data', 'https://l2-data.com/optout1-667457/', 'contact information removal, outside California'),
    'simiocloud-optout': ('SimioCloud', 'https://simiocloud.com/optout/', 'sale opt-out or personal information deletion'),
    'clickagy-privacy': ('Clickagy', 'https://www.clickagy.com/privacy-center/', 'browsing data deletion or opt-out for this browser only'),
    'datasys-privacy': ('Datasys', 'https://datasys.com/your-privacy-choices', 'personal information deletion or sale opt-out'),
    'statsocial-optout': ('StatSocial', 'https://www.statsocial.com/optout/', 'marketing database opt-out'),
    'movingleads-optout': ('MovingLeads', 'https://www.movingleads.com/opt-out-new', 'sale opt-out or personal information deletion'),
}

# Forms first read on a later day than the rest, and what to know before opening one.
FORM_REVIEWED=dict.fromkeys(('simiocloud-optout','clickagy-privacy','datasys-privacy','statsocial-optout'),CHECKED)|{'mylife-deletion':RECHECKED}
# Reported by a public opt-out checklist on December 5, 2026, not confirmed on the sites themselves.
STATE_LIMIT='It is reported to refuse removing addresses in states without a privacy law. Check afterwards whether your listing is gone.'
FORM_NOTES={
    'simiocloud-optout': 'It asks for your name, email and full postal address, and does not process requests sent by email.',
    'clickagy-privacy': 'Open it in every browser and device you use: each request covers only the browser it is made from.',
    **dict.fromkeys(('fastpeoplesearch-optout','usphonebook-optout'),STATE_LIMIT),
    'hireez-sale-optout': 'Use the "opt-out form" link on the page. It describes this as a right of California residents.',
    'coresignal-privacy': 'It also requires the address of your LinkedIn profile.',
    'arounddeal-assisted': 'It also requires your company name, LinkedIn link and country.',
    'wiland-privacy': 'Use the links "I want to opt out of marketing programs for myself" and "I want to delete personal information for myself".',
    'melissa-privacy': 'It sends a code to your email, which you enter to send the request.',
    'datasys-privacy': 'Pick a request on the page. The form opens on privacy.datasys.com.',
    'porchgroupmedia-optout': 'It says removal takes no longer than 10 business days.',
    'mylife-deletion': 'It requires your name, state, city, ZIP code and birth year. Your email is optional and brings a confirmation.',
}

# Data brokers on California's 2026 registry (https://cppa.ca.gov/data_broker_registry/) that had no route here. Each form
# was opened on the company's own site on CHECKED or RECHECKED and nothing was submitted. By hand only: none is emailed or approved.
# Five publishers run these lookup sites with the same two-part form.
PRIVACY_REQUEST_SITES={
    'peoplesearcher.com':'PeopleSearcher','secretinfo.org':'SecretInfo','privaterecords.net':'PrivateRecords',
    'peoplesearch123.com':'PeopleSearch123','backgroundcheckers.net':'BackgroundCheckers','personsearchers.com':'PersonSearchers',
    'checksecrets.com':'CheckSecrets','peoplesearchusa.org':'PeopleSearchUSA','sealedrecords.net':'SealedRecords',
    'weinform.org':'WeInform','truthrecord.org':'TruthRecord','privatereports.com':'PrivateReports',
    'mugshotlook.com':'MugshotLook','publicsearcher.com':'PublicSearcher',
}
REGISTRY_FORMS={pid:(name,'https://www.'+domain+'/api/helper/optOutLight/search','sale and sharing opt-out, or listing removal')
    for domain,name in PRIVACY_REQUEST_SITES.items() for pid in (domain.split('.')[0]+'-privacy',)}
_LISTED='"Remove My Information" also requires your date of birth, so use it only if the site lists you. "Your Privacy Choices" needs just an email address or a phone number, but does not remove a listing.'
REGISTRY_NOTES=dict.fromkeys(REGISTRY_FORMS,_LISTED)
for pid,name,url,scope,note in (
    ('searchpublicrecords-privacy','SearchPublicRecords','https://www.searchpublicrecords.com/help-center/privacy-requests','public records profile suppression','Choose "Suppress My Public Records Profile". It also requires your age.'),
    ('kidslivesafe-privacy','KidsLiveSafe','https://www.kidslivesafe.com/help-center/privacy-requests','public records profile suppression','Choose "Suppress My Public Records Profile". It also requires your age.'),
    ('enformion-privacy','Enformion','https://www.enformion.com/opt-out/','sale opt-out or personal information deletion','One request also covers Tracers.com and Endato.com. Pick a form on the page first, such as "Right to Delete". It asks for your name and email.'),
    ('dealmachine-removal','DealMachine','https://privacyrequest.dealmachine.com/remove','property owner profile removal','It lists property owners. It asks for your name and email. The phone number is optional and brings a one-time code.'),
    ('tracerfy-privacy','Tracerfy','https://www.tracerfy.com/privacy-choices','sale opt-out or personal information deletion','It finds contact details for property owners. It asks for your name, street address, and a phone number or email.'),
    ('focus-usa-optout','Focus USA','https://www.focus-usa.com/your-privacy-choices/','marketing database opt-out','It requires your name, email and postal address.'),
    ('agrmarketing-optout','AGR Marketing Solutions','https://agrmarketingsolutions.com/','marketing database opt-out','The opt-out form is on the home page. It requires your name, email, phone number and postal address.'),
    ('speedeon-optout','Speedeon','https://optout.speedeondata.com/','marketing sale opt-out or deletion','It requires your name, email and postal address, and adds them to a suppression list.'),
    ('audienceacuity-optout','Audience Acuity','https://optout.audienceacuity.com/','marketing sale opt-out','It accepts residents of any US state and requires your name, email and postal address.'),
    ('achcoop-optout','Address Clearing House','https://www.achcoop.com/do-not-sell-my-personal-info','marketing sale opt-out','It requires your name and postal address.'),
    ('idm-optout','IDM','https://www.idm.us.com/do-not-sell-my-personal-information/','marketing sale opt-out','It requires your name, email and postal address.'),
    ('usdatacorporation-optout','US Data Corporation','https://www.usdatacorporation.com/opt-out','marketing database opt-out or deletion','It requires only your email, a state law and a request type. Your name and postal address help it find you. Leave the date of birth empty.'),
    ('postie-optout','Postie','https://optout.postie.com/','direct mail opt-out','It requires your name and postal address.'),
    ('dataline-optout','Dataline','https://datalinedata.com/do-not-sell-my-information/','marketing sale opt-out','It requires your name, email and postal address, and treats a deletion request as a do-not-sell request.'),
    ('milestonemarketing-optout','Milestone Marketing Solutions','https://www.milestonemarketingsolutions.com/do-not-sell-my-information','marketing sale opt-out','It requires your name and postal address.'),
    ('alliant-optout','Alliant','https://alliantinsight.com/alliant-privacy-policy/','marketing sale and sharing opt-out','Use the "Do Not Sell Or Share My Personal Information" link at the bottom of the page. The form requires your name and email. The postal address is optional. Its AnalyticsIQ business has a separate form, linked in the policy.'),
    ('rrd-optout','RRD (Valassis)','https://www.rrd.com/do-not-sell','marketing sale opt-out','Use the "web form" link on the page. The form requires your name and postal address. Email and phone are optional.'),
    ('faraday-optout','Faraday','https://faraday.ai/privacy-options','marketing sale opt-out or deletion','It requires your name and email. Leave the date of birth empty.'),
    ('realintent-optout','Real Intent','https://www.realintent.co/do-not-sell','sale opt-out where state law applies','Its form asks only for your email and describes this as a right of California residents.'),
    ('5x5data-optout','5x5 Data','https://privacy.5x5data.com/5x5/opt-out','marketing data opt-out','It requires your name, email and country.'),
    ('fourleaf-privacy','FourLeaf','https://fourleafdata.com/privacy-policy','marketing data opt-out or deletion','Use the "Manage privacy" link on the page. It requires your email and a request type.'),
    ('trueblueanalytics-optout','True Blue Analytics','https://trueblueanalytics.org/dont-sell/','marketing sale opt-out','It requires your name, email, country and state.'),
):
    REGISTRY_FORMS[pid]=(name,url,scope)
    REGISTRY_NOTES[pid]=note
FORM_REVIEWED.update(dict.fromkeys(REGISTRY_FORMS,CHECKED))
FORM_REVIEWED.update(dict.fromkeys(('usdatacorporation-optout','realintent-optout','fourleaf-privacy'),RECHECKED))
# Read on RECHECKED.
for pid,name,url,scope,note in (
    ('realeflow-removal','Realeflow','https://data-removal.realeflow.com/submit','sale opt-out or personal information deletion','It lists property owners and accepts residents of any state. It requires your name, phone number and postal address.'),
    ('haines-optout','Haines & Company','https://optout.haines.com/','deletion or sale opt-out','It lists property owners, not renters. It requires your email, a state law and a request type. Your name and postal address help it find you. Leave the date of birth empty.'),
    ('tunnl-removal','Tunnl','https://privacy.tunnldata.com/','personal information deletion or sale opt-out','It builds audiences for political and issue campaigns. Choose "Delete your data". It requires your name and postal address.'),
    ('deeproot-removal','Deep Root Analytics','https://privacy.deeprootanalytics.com/','personal information deletion','It builds audiences for political campaigns. Choose "Delete your data". It requires your name and postal address.'),
    ('i360-optout','i360','https://www.i-360.com/ccpa/','sale opt-out or personal information deletion where state law applies','It holds voter data. Use the "Do Not Sell or Share My Personal Information" link on the page. The form requires your name, email and state.'),
    ('targetsmart-optout','TargetSmart','https://privacy.targetsmart.com/','consumer privacy request','It holds voter data. Use the "Consumer Privacy Webform" link. It checks your email first, then asks for your name and postal address. It may finish the request by postal mail.'),
    ('statara-deletion','Statara Solutions','https://statara.com/consumerdeletion/','personal information deletion where state law applies','It holds voter data. It requires your name, email, phone number and postal address.'),
    ('giantpartners-optout','Giant Partners','https://giantpartners.com/do-not-sell-my-personal-info-all-other-states/','marketing sale opt-out or deletion, outside California','It requires your name, email and postal address.'),
    ('claritas-optout','Claritas','https://claritas.com/privacy-legal/','marketing sale opt-out or deletion','Use a "form here" link in the policy. It accepts residents of any US state and requires your name, email, phone number and postal address.'),
    ('merkle-optout','Merkle','https://www.merkle.com/en/privacy-policy/data-product-privacy-notice/control-your-personal-information.html','marketing privacy request where state law applies','It requires your name, email and postal address. Confirm the email it sends within 3 days or the request lapses.'),
    ('infutor-optout','Infutor','https://infutor.com/privacy-center/','marketing data opt-out','Use the "Individual Privacy Rights Form" link. It offers the opt-out to people in every state and asks for your country and state first.'),
    ('fullcontact-deletion','FullContact','https://app.fullcontact.com/your-privacy-choices','sale opt-out or personal information deletion','It accepts requests from anyone. Choose "Delete My Data". It asks for your country first.'),
    ('resonate-optout','Resonate','https://www.resonate.com/submit-consumer-privacy-request/','sale opt-out or personal information deletion','It requires your name, email and state.'),
    ('webbula-optout','Webbula','https://webbula.com/opt-out-request/','marketing sale opt-out','It requires your name, email and postal address, and covers only the address you enter.'),
    ('wealthfeed-optout','WealthFeed','https://portal.wealthfeed.com/opt-out','personal information removal','It holds wealth and life-event data. It asks for your name, email and postal address.'),
    ('retention-optout','Retention.com','https://app.retention.com/optout/','sale opt-out','It matches website visitors to email addresses and accepts any US resident. It asks for your email and ZIP code.'),
    ('m1data-optout','M1 Data & Analytics','https://m1-data.com/unsubscribe/','marketing sale opt-out','It requires your name and a request type. Your postal address is optional and helps it find you.'),
    ('xcelerated-optout','Xcelerated Data','https://xcelerated.com/unsubscribe/','marketing sale opt-out','It requires your name, email, phone number and postal address.'),
    ('telephonelists-optout','TelephoneLists.biz (EVS7)','https://www.evs7.com/personal-information-request','personal information request','It sells residential phone lists. It accepts any state and requires your name, email, phone number and postal address. It may ask for proof of identity.'),
    ('decisionlinks-optout','DecisionLinks','https://www.decisionlinks.com/legal-pages/opt-out','marketing data deletion','It accepts residents of any US state. It requires your name and postal address.'),
    ('datapartners-deletion','Data Partners','https://www.datapartners.com/delete-my-information-request/','marketing data deletion','It requires your name, email and state.'),
    ('idatabasesolutions-optout','Innovative Database Solutions','https://idatabasesolutions.com/personal-information-request-all-other-states/','marketing sale opt-out and deletion, outside California','It keeps a list of people to leave out of its mailings. It requires your name, email and postal address.'),
    ('nfocus-optout','NFocus Consulting','https://www.n-focus.com/consumer-privacy-request/','marketing sale opt-out or deletion where state law applies','One form covers every request, so tick the opt-out and deletion boxes. It requires your name, email and postal address. The phone number is optional.'),
    ('everleads-removal','Everleads','https://everleads.com/do-not-sell','marketing data deletion and sale opt-out','It requires only your name. Your postal address or email is optional and helps it find you.'),
):
    REGISTRY_FORMS[pid]=(name,url,scope)
    REGISTRY_NOTES[pid]=note
    FORM_REVIEWED[pid]=RECHECKED
# NFocus replaced its separate request pages with one form, read on MOVED.
MOVED='2026-12-31'
FORM_REVIEWED['nfocus-optout']=MOVED
# Read on ADDED. These were not picked from the registry, so a company may hold nothing about you.
ADDED='2026-12-24'
for pid,name,url,scope,note in (
    ('thatsthem-optout','ThatsThem','https://thatsthem.com/optout','public search listing removal','It requires your name, postal address, email and phone number, and has a human check.'),
    ('spokeo-optout','Spokeo','https://www.spokeo.com/optout','one listing per request, by profile URL','It requires the address of your listing and your email. Repeat it for each listing.'),
    ('freepeopledirectory-optout','Free People Directory','https://www.freepeopledirectory.com/optout','one listing per request, by profile URL','It asks only for the address of your listing.'),
    ('coloradoresidentdirectory-optout','Colorado Resident Directory','https://www.coloradoresidentdirectory.com/opt-out','one record per request, by profile URL','It asks for the address of your record and a short sum.'),
    ('wyty-optout','Wyty','https://www.wyty.com/remove/','sale opt-out','It is a phone and name lookup. It asks you to enter as much as you can, so enter only what finds your record. It has a number check.'),
    ('skipsmasher-optout','Skip Smasher','https://www.skipsmasher.com/Consumers/','consumer opt-out, not criminal records','It sells public records to investigators. Click "Start". It asks for your state first and every address you want removed.'),
    ('callersmart-optout','CallerSmart','https://www.callersmart.com/opt-out','phone number listing removal','It needs a free account and a code sent to the phone number. Use it only if it lists your number.'),
    ('rooftopdigital-optout','Rooftop Digital','https://rooftopdigital.com/do-not-sell-my-information/','marketing data opt-out or deletion where state law applies','Click "Submit a Request". It requires your name, email, state and a request type.'),
    ('healthwisedata-optout','HealthWise Data','https://healthwisedata.com/compliance-optout/','sale opt-out or personal information deletion where state law applies','It holds health marketing data on consumers. It requires your name and email, and a code it sends to that email. Your postal address is optional.'),
    ('homeownersmarketingservices-removal','Homeowners Marketing Services','https://homeownersmarketingservices.com/list-removal-request-new/','mailing list removal','It lists property owners and removes only an exact name and address match.'),
    ('teamdms-optout','DMS (Direct Marketing Solutions)','https://teamdms.com/optout','marketing data opt-out or deletion','Choose what to remove, such as your mailing address, then fill in what it shows.'),
    ('4legalleads-removal','4LegalLeads','https://4legalleads.com/removal/','opt-out of sharing your details with third parties','It passes on details people gave when asking for a lawyer. It requires your name, phone number and email.'),
    ('heartbeat-optout','Heartbeat.ai','https://heartbeat.ai/optout','contact record suppression','It sells contact details to recruiters. It requires your name and email.'),
    ('aeroleads-removal','AeroLeads','https://aeroleads.com/remove-my-data','one profile page per request','It sells business contacts. Use it only if you found your page there. It requires that page, your name and your email.'),
    ('relpro-optout','RelPro','https://relpro.com/opt-out','business contact database removal','It sells business contacts. It also requires your job title and company.'),
    ('datafy-optout','Datafy','https://www.datafy.com/opt-out','sale opt-out or deletion where state law applies','It studies visitor and location data. It requires your name, email, country, state and a signature.'),
):
    REGISTRY_FORMS[pid]=(name,url,scope)
    REGISTRY_NOTES[pid]=note
    FORM_REVIEWED[pid]=ADDED
# People-search sites found by comparing the catalog with a public opt-out checklist (docs/opt-out-checklist.md). Each page was
# read on MOVED. By hand only, and only useful once a listing was found there.
for pid,name,url,scope,note in (
    ('radaris-removal','Radaris','https://radaris.com/control-privacy','one listing per request, by profile URL','It asks for the address of your page and your email, then sends a link and a code. Its other website names may still show you, so search again later.'),
    ('unpan-optout','UNPAN','https://unpan.org/opt-out','one listing per request, by profile URL','This people-search site uses the name of a former United Nations program. It asks for the address of your page and your email.'),
    ('thisnation-removal','ThisNation','https://www.thisnation.com/remove-my-info/','one listing per request, by record URL','EveryJoe.com now leads here. Open the removal form from this page. It asks for the address of your record and your email, and removes it once you click the emailed link.'),
    ('unmask-optout','UnMask','https://unmask.com/opt-out/','public search listing suppression','It asks for your email and sends a link to the next step.'),
    ('truepeoplesearchnet-removal','TruePeopleSearch.net','https://truepeoplesearch.net/remove-my-info','one listing per request','This is not TruePeopleSearch.com. The page leads to a form hosted by Google. Send one request for each listing.'),
    ('veripages-optout','Veripages','https://veripages.com/inner/control-privacy','one listing per request, by profile URL','Follow the steps on the page and choose opt-out. It asks for the address of your profile and an email it can verify. You do not need an account.'),
):
    REGISTRY_FORMS[pid]=(name,url,scope)
    REGISTRY_NOTES[pid]=note
    FORM_REVIEWED[pid]=MOVED
# Shown with every one of these, before the form is opened.
SHARES='Sending it gives this company your details, even if it holds nothing about you.'
REGISTRY_NOTES={pid:note+' '+SHARES for pid,note in REGISTRY_NOTES.items()}
MANUAL_FORMS.update(REGISTRY_FORMS)
FORM_NOTES.update(REGISTRY_NOTES)

# State arrest-record sites of one publisher. Each page was read December 21, 2026 and offers "Delete my personal information".
ARREST_PORTALS=(
    ('request-portal', '''
    alaska arkansas california colorado fl georgia hawaii illinois iowa kentucky louisiana michigan
    minnesota missouri montana ms nh nm ny pennsylvania ri sc tennessee virginia washington wisconsin wv
    wyoming'''),
    ('the-privacy-request-portal', '''
    kansas maine nebraska nevada texas utah'''),
    ('privacy-request-portal', '''
    alabama'''),
    ('data-portal', '''
    nj'''),
)
for path,names in ARREST_PORTALS:
    for name in names.split():
        MANUAL_FORMS[name+'arrests-request']=(name+'arrests.org','https://www.'+name+'arrests.org/'+path,'personal information deletion or sale opt-out')


# The supervised planner can prepare a request. It does not authorize a probe,
# a recurring search or a scheduled send. Only catalog data supplies addresses.
def supervised_routes():
    from urllib.parse import urlsplit
    routes={}
    for pid,p in EMAILS.items():
        if pid in NO_EMAIL:continue
        domain=p['target']
        host=urlsplit(p['source']).hostname or ''
        if host==domain or host.endswith('.'+domain):
            routes[domain]=('email',pid)
    for pid,(_,url,_) in {**ASSISTED, **MANUAL_FORMS}.items():
        domain=urlsplit(url).hostname.removeprefix('www.')
        domain={'dashboard.courtrec.com':'courtrec.com','dashboard.publicrecords.info':'publicrecords.info',
                'dashboard.mypublicrecords.us':'publicrecords.us','dashboard.propertyrec.com':'propertyrec.com',
                'dashboard.propertyrecord.com':'propertyrecord.com','dashboard.mypropertyrecs.com':'propertyrecs.com',
                'optout.bookyourdata.com':'bookyourdata.com','privacy.deepsync.com':'deepsync.com',
                'optout.porchgroupmedia.com':'porchgroupmedia.com','privacy.leadiq.com':'leadiq.com','optout.bigdbm.com':'bigdbm.com','clients.accurateappend.com':'accurateappend.com','apps.melissa.com':'melissa.com',
                'optout.speedeondata.com':'speedeondata.com','optout.audienceacuity.com':'audienceacuity.com',
                'optout.postie.com':'postie.com','privacy.5x5data.com':'5x5data.com',
                'privacyrequest.dealmachine.com':'dealmachine.com','data-removal.realeflow.com':'realeflow.com','optout.haines.com':'haines.com',
                'privacy.tunnldata.com':'tunnldata.com','privacy.deeprootanalytics.com':'deeprootanalytics.com','privacy.targetsmart.com':'targetsmart.com',
                'app.fullcontact.com':'fullcontact.com','portal.wealthfeed.com':'wealthfeed.com','app.retention.com':'retention.com'}.get(domain,domain)
        # An email route the owner can pre-approve comes before the same site's manual form.
        if pid not in ('syncme-remove-info','zoominfo-assisted') and routes.get(domain,('',''))[1] not in PEOPLE_SEARCH:
            routes[domain]=('form',pid)
    routes['tracers.com']=('form','enformion-privacy')  # its opt-out page sends people to this form
    for state in COURT_RECORD_STATES:routes[state+'courtrecords.us']=('email','privacy-courtrecords-us')
    return routes
