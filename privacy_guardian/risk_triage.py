"""Transparent local work prioritization; never a calibrated privacy risk score."""

RULES=(
    ('presence_after_claim','listing_verification',('presence_observed_after_claim',),'High',5,'Listing observed after provider completion claim','Inspect current listing and reconcile the directly linked request.'),
    ('post_claim_review','listing_verification',('post_claim_listing_review_required','single_operator_observed_absence','absence_recheck_due'),'Medium',3,'Provider completion claim needs listing recheck','Review the exact saved listing; record actual observations, not search omissions.'),
    ('correlation_unavailable','listing_verification',('correlation_unavailable',),'Medium',2,'Listing correlation unavailable','Check the current broker mapping and listing evidence.'),
    ('possible_reappearance','discovery_patterns',('potential_match_after_no_results',),'Medium',4,'Possible exposure after no-results search','Corroborate the actual listing; do not assume recurrence.'),
    ('repeated_possible_match','discovery_patterns',('repeated_potential_match',),'Medium',3,'Repeated possible matches','Inspect the specific listing and corroborate identity.'),
    ('due_possible_match','discovery_patterns',('due_potential_match',),'Medium',3,'Due potential-match reviews','Review the due watch and inspect actual evidence.'),
    ('repeated_access_limits','discovery_patterns',('repeated_access_limit',),'Medium',2,'Repeated discovery access limits','Try another approved search method; do not bypass access controls.'),
    ('adult_case_reviews','adult_subject_cases',('due',),'Medium',2,'Older profile for another adult','Profiles are for your own information. Revoke or delete this one on Home > Show my details.'),
    ('observed_recurrence','exposures',('observed_recurrence',),'High',5,'Reappeared listing','Inspect listing; review prior request and eligible follow-up.'),
    ('observed_present','exposures',('observed_present',),'High',4,'Observed listing present','Review evidence and official removal route.'),
    ('orphaned_request_review','request_link_health',('unavailable',),'High',4,'Linked request exposure unavailable','Reconcile the original request locally; do not resend or assign a new exposure automatically.'),
    ('delivery_uncertain','email_request_states',('delivery_uncertain','manual_review','recurrence'),'High',4,'Unresolved request delivery or response','Reconcile existing request before sending another.'),
    ('identity_review','exposures',('identity_review_required','review_required'),'Medium',3,'Listing needs review','Corroborate identity and current listing before disclosure.'),
    ('pending_requests','email_request_states',('reserved','followup_reserved','smtp_accepted','acknowledged'),'Medium',2,'Request awaiting resolution','Check due reviews and provider response.'),
    ('due_email_reviews','email_review',('due',),'Medium',3,'Due email request reviews','Inspect the existing request and provider response before any repeat submission.'),
    ('discovery_alias_conflicts','discovery_coverage',('alias_conflict_domains',),'Medium',3,'Conflicting discovery broker identities','Resolve the existing broker ID and domain conflict before enrolling another watch.'),
    ('listing_reviews','exposures',('due',),'Medium',2,'Due listing reviews','Open the existing exposure review queue.'),
    ('discovery_reviews','discovery',('due',),'Medium',2,'Due discovery watches','Run an approved guided review.'),
    ('phone_reviews','phone_privacy',('due',),'Medium',2,'Due phone privacy checks','Review registration or confirmation status.'),
    ('pending_breach_remediation','breach_remediation',('pending_cases',),'High',4,'Reported exposure remediation pending','Review the selected self-profile breach checklist through trusted provider channels.'),
    ('service_reviews','privacy_services',('due',),'Medium',2,'Due privacy service checks','Review existing service cases.'),
    ('prior_failed','provider_reported_history',('reported_failed','reported_pending'),'Medium',1,'Historical provider issues','Check the latest provider report; historical records may overlap.'),
)
def prioritize(report):
    if not isinstance(report,dict):raise ValueError('Local profile report required')
    limited='exposures' not in report
    result=[]
    for code,section,keys,priority,weight,label,action in RULES:
        if limited and section not in ('provider_reported_history','adult_subject_cases'):continue
        counts=report.get(section,{})
        if not isinstance(counts,dict):raise ValueError('Invalid report section')
        values=[counts.get(k,0) for k in keys]
        if any(type(n) is not int or n<0 for n in values):raise ValueError('Invalid report count')
        count=sum(values)
        if count:
            result.append({'code':code,'priority':priority,'count':count,'points':weight*min(count,5),'label':label,'action':action})
    result.sort(key=lambda row:(row['priority']!='High',-row['points'],row['code']))
    if limited:headline='Limited local history and authorized case records — current exposure risk unknown'
    elif any(row['priority']=='High' for row in result):headline='High-priority tracked work — actual overall risk unknown'
    elif result:headline='Tracked reviews need attention — actual overall risk unknown'
    else:headline='No prioritized tracked issues — unassessed exposure remains unknown'
    return {'headline':headline,'items':result,'coverage':'unknown','verified_deletion_inferred':False}
