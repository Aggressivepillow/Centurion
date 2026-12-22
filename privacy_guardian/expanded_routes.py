"""Individually reviewed public contact channels. Do not derive recipients from imported data."""

REVIEWED='2026-12-20'
# Address, first-party source, applicable request scope.
CHANNELS=(
    ('privacy@clay.com', 'https://www.clay.com/privacy', 'opt out of sale of personal information by Clay'),
    ('privacy@cognism.com', 'https://www.cognism.com/en/privacy-policy', 'opt out of inclusion on the Cognism platform'),
    ('help@snov.io', 'https://snov.io/privacy-policy', 'opt out of inclusion in the Snov.io service'),
    ('dataprivacy@pulsepoint.com', 'https://www.pulsepoint.com/legal/platform-privacy-policy', 'personal information deletion where applicable'),
    ('dataprivacy@siteimpact.com', 'https://www.siteimpact.com/privacypolicy.php', 'personal information deletion where applicable'),
    ('privacy@adprime.com', 'https://www.adprime.com/privacy-policy', 'NPI database removal'),
    ('privacy@affinity.co', 'https://www.affinity.co/legal/privacy-policy', 'correction or deletion of inaccurate transferred data'),
    ('privacy@aidentified.com', 'https://www.aidentified.com/privacy--policy', 'privacy rights request'),
    ('privacy@allantgroup.com', 'https://allantgroup.com/privacy-policy', 'personal information deletion where applicable'),
    ('privacy@aviato.co', 'https://www.aviato.co/legal/privacy', 'sale and sharing opt-out'),
    ('privacy@azira.com', 'https://azira.com/privacy-policy', 'personal information deletion where applicable'),
    ('privacy@biscience.com', 'https://biscience.com/privacy-policy', 'personal information deletion where applicable'),
    ('privacy@brooksim.com', 'https://www.brooksim.com/privacy-policy', 'personal information deletion where applicable'),
    ('privacy@carneydirect.com', 'https://www.carneydirect.com/privacy-policy/', 'marketing database suppression'),
    ('privacy@circana.com', 'https://www.circana.com/the-circana-group-global-privacy-policy-and-notice', 'personal information deletion where applicable'),
    ('privacy@clearcompany.com', 'https://www.clearcompany.com/privacy-policy/', 'California privacy rights request'),
    ('privacy@clickagy.com', 'https://www.clickagy.com/privacy-center/', 'personal information deletion where applicable'),
    ('privacy@convergemarketing.com', 'https://www.convergemarketing.com/privacy/', 'personal information deletion where applicable'),
    ('privacy@datasys.com', 'https://datasys.com/privacy-policy', 'personal information deletion where applicable'),
    ('privacy@enigma.com', 'https://enigma.com/company/privacy-policy', 'personal information deletion where applicable'),
    ('privacy@evertrue.com', 'https://www.evertrue.com/privacy-policy/', 'mailing list removal'),
    ('privacy@evorra.com', 'https://evorra.com/privacy-data-policies/product-privacy-policy/', 'personal information deletion where applicable'),
    ('privacy@experience.com', 'https://www.experience.com/privacy-notice', 'personal information deletion where applicable'),
    ('privacy@getliminal.com', 'https://getliminal.com/privacypolicy', 'personal information deletion where applicable'),
    ('privacy@grayhairsoftware.com', 'https://grayhairsoftware.com/privacy-policy/', 'personal information deletion where applicable'),
    ('privacy@intentiq.com', 'https://www.intentiq.com/opt-out/', 'advertising data deletion'),
    ('privacy@irys.us', 'https://irys.us/do-not-sell-ccpa', 'personal information deletion where applicable'),
    ('privacy@ispot.tv', 'https://www.ispot.tv/privacy', 'personal information deletion where applicable'),
    ('privacy@matchbookdata.com', 'https://www.matchbookdata.com/privacy-policy/', 'marketing opt-out'),
    ('privacy@media.net', 'https://www.media.net/privacy-policy/', 'personal information deletion where applicable'),
    ('privacy@medprosystems.com', 'https://www.medprosystems.com/privacy-policy/', 'deletion of information supplied directly'),
    ('privacy@mmslists.com', 'https://www.mmslists.com/privacy-policy', 'sale opt-out'),
    ('privacy@outlogic.io', 'https://outlogic.io/opt-out-form/', 'personal information deletion where applicable'),
    ('privacy@outwardmedia.com', 'https://outwardmedia.com/privacypolicy', 'California privacy rights request'),
    ('privacy@persistent.id', 'https://persistent.id/privacy-policy', 'personal information deletion where applicable'),
    ('privacy@placeexchange.com', 'https://www.placeexchange.com/privacy', 'personal information deletion where applicable'),
    ('privacy@podscribe.com', 'https://podscribe.com/privacy', 'sale opt-out'),
    ('privacy@quadrant.io', 'https://www.quadrant.io/manage-my-data', 'personal information deletion where applicable'),
    ('privacy@realsourcedata.com', 'https://www.realsourcedata.com/privacy-policy', 'marketing database suppression'),
    ('privacy@redidata.com', 'https://www.redidata.com/privacy-policy/', 'personal information deletion where applicable'),
    ('privacy@revcontent.com', 'https://www.revcontent.com/policy/privacy-policy#your-privacy-rights-and-choices', 'personal information deletion where applicable'),
    ('privacy@revenuebase.ai', 'https://revenuebase.ai/privacy-policy', 'personal information deletion where applicable'),
    ('privacy@simiocloud.com', 'https://simiocloud.com/simiocloud-products-services-privacy-policy/', 'state privacy rights request'),
    ('privacy@statsocial.com', 'https://www.statsocial.com/privacy-policy', 'account deletion'),
    ('privacy@steppingblocks.com', 'https://www.steppingblocks.com/privacy-ccpa', 'California privacy rights request'),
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
)
PEOPLE_SEARCH=set()
for recipient,source,scope in PEOPLE_SEARCH_CHANNELS:
    domain=recipient.split('@')[1]
    pid='privacy-'+domain.replace('.','-')
    PEOPLE_SEARCH.add(pid)
    EMAILS[pid]=dict(recipient=recipient,source=source,reviewed='2026-12-21',scope=scope,target=domain,sender_domain=domain)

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
}


# The supervised planner can prepare a request. It does not authorize a probe,
# a recurring search or a scheduled send. Only catalog data supplies addresses.
def supervised_routes():
    from urllib.parse import urlsplit
    routes={}
    for pid,p in EMAILS.items():
        domain=p['target']
        host=urlsplit(p['source']).hostname or ''
        if host==domain or host.endswith('.'+domain):
            routes[domain]=('email',pid)
    for pid,(_,url,_) in {**ASSISTED, **MANUAL_FORMS}.items():
        domain=urlsplit(url).hostname.removeprefix('www.')
        domain={'privacy.leadiq.com':'leadiq.com','optout.bigdbm.com':'bigdbm.com','clients.accurateappend.com':'accurateappend.com','apps.melissa.com':'melissa.com'}.get(domain,domain)
        # An email route the owner can pre-approve comes before the same site's manual form.
        if pid not in ('syncme-remove-info','zoominfo-assisted') and routes.get(domain,('',''))[1] not in PEOPLE_SEARCH:
            routes[domain]=('form',pid)
    return routes
