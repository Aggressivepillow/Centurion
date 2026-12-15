"""Explicitly denominated local dashboard progress; no global deletion percentage."""
def _count(section,key):
    value=section.get(key,0)
    if type(value) is not int or value<0:raise ValueError('Invalid local count')
    return value

def overview(details,*,local_only=False):
    if local_only:
        return [{'area':'Historical provider reports','metric':'Locally reported records','value':sum(_count(details['provider_reported_history'],k) for k in details['provider_reported_history']),'total':None,'meaning':'Historical reports, not independently verified outcomes'},
                {'area':'Current exposure and remediation','metric':'Current self-only statistics','value':None,'total':None,'meaning':'Unavailable for representative scope'}]
    rows=[]
    def add(area,metric,value,total,meaning):
        if type(value) is not int or value<0 or (total is not None and (type(total) is not int or total<value)):raise ValueError('Inconsistent local counts; refresh')
        rows.append({'area':area,'metric':metric,'value':value,'total':total,'meaning':meaning})
    m=details['directory_route_maturity'];f=details['eligible_review_freshness'];c=details['discovery_coverage']
    add('Broker directory','Current documented routes',_count(m,'current_documented_route'),_count(c,'directory_domains'),'Reviewed procedure metadata, not live integration')
    add('Discovery','Currently eligible search domains',_count(c,'eligible_domains'),_count(c,'directory_domains'),'Supervised search eligibility, not actual exposure coverage')
    add('Discovery','Recorded review within interval',_count(f,'current_recorded_review'),_count(c,'eligible_domains'),'Outcome recorded; no inference of absence')
    add('Discovery','Review overdue or inconclusive',_count(f,'due_recorded_review')+_count(f,'inconclusive_or_deferred'),_count(c,'eligible_domains'),'Overdue recorded reviews or inconclusive/deferred outcomes')
    e=details['exposures'];total=_count(e,'total')
    for key,label in (('observed_present','Last recorded present'),('observed_recurrence','Recorded recurrence'),('operator_observed_absent','Operator-observed absence'),('due','Due listing reviews')):
        add('Listings',label,_count(e,key),total,'Local observations only; due reviews may overlap states')
    requests=details['email_request_states'];total=sum(_count(requests,k) for k in requests)
    add('Email requests','Completion claims',_count(requests,'completion_claimed'),total,'Provider claims, not verified backend deletions')
    add('Email requests','Due reviews',_count(details['email_review'],'due'),total,'Review existing requests before repetition')
    add('Post-claim follow-up','Due exact-listing reviews',_count(details['post_claim_followups'],'due'),_count(details['post_claim_followups'],'scheduled'),'Review evidence, not a removal success rate')
    for section,area,fields in (
        ('custom_removal','Custom removal',(('due_rows','Due tracker rows'),('overlap_rows','Rows with exact-URL overlap'))),
        ('account_cleanup','Account cleanup',(('due','Due account cases'),('closure_claimed','Closure claims'))),
        ('breach_remediation','Breach remediation',(('pending_cases','Cases with pending steps'),('due_cases','Due case reviews')))):
        data=details[section]
        for key,label in fields:
            add(area,label,_count(data,key),_count(data,'tracked'),'Local cases or tracker rows; not independent verification')
    if 'prevention' in details:
        p=details['prevention']
        add('Prevention','Recorded reviews within interval',_count(p,'review_recorded'),_count(p,'total_items'),'Optional catalog items, not a protection score')
        add('Prevention','Due tracked items',_count(p,'due_items'),_count(p,'total_items'),'Local reminders only; not tracked is unknown')
    add('Verification','Independently verified backend deletions',_count(details['verification'],'independently_verified_backend_deletions'),None,'Actual total unknown; no verified deletion inferred')
    return rows
