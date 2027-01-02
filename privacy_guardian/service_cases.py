"""Encrypted self-service privacy task tracking, separate from exposure/removal evidence."""
import hashlib
import hmac
import json
import uuid
from datetime import datetime,timezone,timedelta
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit
from .services import CATALOG,service,validate_target,draft
from .exposure import ExposureLedger,active_self
from .removal import stamp

STATES=('specialty_report_freeze_observed','credit_freeze_observed','credit_report_reviewed','identity_recovery_reviewed','device_privacy_reviewed','planned','submitted','provider_claimed','observed_search_absent','observed_listing_absent','account_closure_claimed','preference_confirmed','browser_choice_observed','privacy_signal_enabled','prescreen_opt_out_claimed','breach_reviewed','records_reviewed','place_reviewed','request_scope_reviewed','centralized_request_status_reviewed','review_required','recurrence','authorization_unavailable')
OUTCOMES={'specialty_report_freeze':'specialty_report_freeze_observed','centralized_deletion_request':'centralized_request_status_reviewed','credit_freeze':'credit_freeze_observed','credit_report_review':'credit_report_reviewed','identity_recovery_review':'identity_recovery_reviewed','device_privacy_review':'device_privacy_reviewed','search_deindexing':'observed_search_absent','public_listing_removal':'observed_listing_absent','account_closure':'account_closure_claimed','sale_opt_out':'preference_confirmed','browser_advertising_choice':'browser_choice_observed','privacy_signal':'privacy_signal_enabled','prescreen_opt_out':'prescreen_opt_out_claimed','breach_review':'breach_reviewed','records_review':'records_reviewed','place_review':'place_reviewed','broker_privacy_request':'request_scope_reviewed'}
GUIDES={'google':'https://support.google.com/websearch/answer/9673730?hl=en','bing':'https://support.microsoft.com/en-gb/bing/how-to-report-a-concern-or-contact-bing'}
FIXED_TARGETS={"freeze-chexsystems":"https://www.consumerfinance.gov/consumer-tools/credit-reports-and-scores/consumer-reporting-companies/companies-list/chex-systems/","freeze-nctue":"https://www.consumerfinance.gov/consumer-tools/credit-reports-and-scores/consumer-reporting-companies/companies-list/national-consumer-telecom-utilities-exchange/","google-security-check":"https://support.google.com/accounts/answer/12629482","online-tracking-review":"https://consumer.ftc.gov/articles/how-websites-and-apps-collect-and-use-your-information",'california-drop':'https://privacy.ca.gov/drop/',"freeze-equifax":"https://www.equifax.com/personal/credit-report-services/credit-freeze","freeze-experian":"https://www.experian.com/help/credit-freeze/","freeze-transunion":"https://www.transunion.com/credit-freeze","credit-report":"https://www.annualcreditreport.com/","identity-recovery":"https://www.identitytheft.gov/","ios-tracking":"https://support.apple.com/en-la/102420","android-tracking":"https://privacy.ca.gov/tips/limit-mobile-device-tracking/","google-ad-privacy":"https://safety.google/intl/en_us/settings/ad-settings/","microsoft-ad-privacy":"https://support.microsoft.com/en-us/accounts-billing/security/personalized-ads-and-your-privacy",'daa-webchoices':'https://optout.aboutads.info/','gpc':'https://thenai.org/gpc_signal_faqs/','prescreen':'https://www.optoutprescreen.com/',
    'records-google-results':'https://support.google.com/websearch/answer/12719076','records-google-alerts':'https://support.google.com/websearch/answer/4815696','records-breach':'https://haveibeenpwned.com/','records-court':'https://www.usa.gov/courts','records-federal':'https://www.uscourts.gov/court-records/find-a-case-pacer','records-property':'https://www.usa.gov/local-governments','records-voter':'https://www.usa.gov/confirm-voter-registration','records-usernames':'https://whatsmyname.app/','records-images':'https://lens.google.com/','records-archive':'https://web.archive.org/','records-domain':'https://crt.sh/'}
FIXED_TARGETS.update({s.id:s.guide_url for s in CATALOG if s.scope=='place_review'})
for _id in FIXED_TARGETS:GUIDES[_id]=service(_id).guide_url
# Fixed handoffs expire; new reviews require revalidation of the official procedure.
REVIEWED={"freeze-chexsystems":'2026-12-15',"freeze-nctue":'2026-12-15',"google-security-check":'2026-12-15',"online-tracking-review":'2026-12-15','california-drop':'2026-12-15',"freeze-equifax":'2026-12-14',"freeze-experian":'2026-12-14',"freeze-transunion":'2026-12-14',"credit-report":'2026-12-14',"identity-recovery":'2026-12-14',"ios-tracking":'2026-12-14',"android-tracking":'2026-12-14',"google-ad-privacy":'2026-12-14',"microsoft-ad-privacy":'2026-12-14','daa-webchoices':'2026-12-13','gpc':'2026-12-13','prescreen':'2026-12-13',
    'records-google-results':'2026-12-22','records-google-alerts':'2026-12-22','records-breach':'2026-12-22','records-court':'2026-12-22','records-federal':'2026-12-22','records-property':'2026-12-22','records-voter':'2026-12-22','records-usernames':'2026-12-22','records-images':'2026-12-22','records-archive':'2026-12-22','records-domain':'2026-12-22'}
REVIEWED.update({s.id:'2027-01-02' for s in CATALOG if s.scope=='place_review'})

def target(value):
    p=urlsplit(validate_target(value))
    if p.query or p.fragment:raise ValueError('Remove query parameters and fragments')
    return urlunsplit(('https',p.hostname,p.path or '/','',''))

class ServiceCases:
    def __init__(self,root,vault):
        root=Path(root)
        if root.resolve()!=vault.path.parent.resolve():raise ValueError('Data directory mismatch')
        vault.list_profiles();self.vault=vault
        self.ledger=ExposureLedger(root/'exposures.vault',vault.key)
        with self.ledger.db() as db:
            db.execute('CREATE TABLE IF NOT EXISTS service_cases(id TEXT PRIMARY KEY,fingerprint TEXT UNIQUE NOT NULL,payload BLOB NOT NULL)')
    def add(self,profile_id,service_id,url,*,confirmed=False,consequences_reviewed=False,now=None):
        if confirmed is not True:raise ValueError('Explicit self-service enrollment required')
        profile=active_self(self.vault,profile_id)
        item=service(service_id);url=target(url)
        if service_id in FIXED_TARGETS and url!=FIXED_TARGETS[service_id]:raise ValueError('Use the fixed service target')
        draft(service_id,authorized=True,confirmed=consequences_reviewed)
        now=now or datetime.now(timezone.utc);t=stamp(now)
        fp=hmac.new(self.ledger.index,json.dumps(['service-case',profile_id,service_id,url],separators=(',',':')).encode(),hashlib.sha256).hexdigest()
        i=str(uuid.uuid4())
        data={'profile_id':profile_id,'service_id':service_id,'target':url,'state':'planned','updated':t,'next_review':t,'history':[{'state':'planned','at':t}]}
        with self.ledger.db() as db:
            db.execute('BEGIN IMMEDIATE')
            if active_self(self.vault,profile_id)!=profile:raise ValueError('Profile changed during enrollment')
            row=db.execute('SELECT id FROM service_cases WHERE fingerprint=?',(fp,)).fetchone()
            if row:return row['id']
            db.execute('INSERT INTO service_cases VALUES (?,?,?)',(i,fp,self.ledger.seal(i,data)))
        return i
    def get(self,i):
        with self.ledger.db() as db:
            row=db.execute('SELECT payload FROM service_cases WHERE id=?',(i,)).fetchone()
            if not row:raise KeyError(i)
            data=self.ledger.decode(i,row['payload'])
        active_self(self.vault,data['profile_id'])
        return data
    def list(self,now=None,*,profile_id=None):
        t=stamp(now or datetime.now(timezone.utc));result=[]
        with self.ledger.db() as db:
            records=[(i,self.ledger.decode(i,blob)) for i,blob in db.execute('SELECT id,payload FROM service_cases ORDER BY id')]
        active_ids=self.vault.active_self_ids()
        for i,data in records:
            if profile_id is not None and data['profile_id']!=profile_id:continue
            active=data['profile_id'] in active_ids
            result.append({'id':i,'service_id':data['service_id'] if active else None,'state':data['state'] if active else 'authorization_unavailable','next_review':data['next_review'] if active else None,'due':bool(active and data['next_review'] and data['next_review']<=t)})
        return result
    def record(self,i,state,*,attested=False,now=None,expected=None):
        if attested is not True:raise ValueError('Explicit actual-event attestation required')
        now=now or datetime.now(timezone.utc);t=stamp(now)
        with self.ledger.db() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT payload FROM service_cases WHERE id=?',(i,)).fetchone()
            if not row:raise KeyError(i)
            data=self.ledger.decode(i,row['payload']);active_self(self.vault,data['profile_id'])
            if expected is not None and data!=expected:raise ValueError('Privacy service changed during review')
            outcome=OUTCOMES[service(data['service_id']).scope]
            old=data['state']
            allowed={'planned':{'submitted','review_required',outcome},'submitted':{'provider_claimed','review_required',outcome},'provider_claimed':{'review_required',outcome},'review_required':{'submitted','provider_claimed',outcome},'recurrence':{'submitted','review_required',outcome},outcome:{'review_required','recurrence',outcome}}
            if state not in allowed.get(old,set()) or t<data['updated']:raise ValueError('Invalid transition or stale observation')
            # No generic deletion state. Absence, closure claim, and preference are distinct.
            delay=14 if state in ('submitted','provider_claimed') else 7 if state in ('review_required','recurrence') else 30
            if service(data['service_id']).scope in ('credit_freeze','specialty_report_freeze') and state in ('review_required','recurrence'):delay=1
            if service(data['service_id']).scope=='place_review':delay=30 if state=='submitted' else 180
            if data['service_id']=='california-drop' and state in ('submitted','provider_claimed','centralized_request_status_reviewed'):delay=45
            if len(data['history'])>=1000:raise ValueError('History limit reached; review manually')
            data.update(state=state,updated=t,next_review=stamp(now+timedelta(days=delay)))
            data['history'].append({'state':state,'at':t})
            db.execute('UPDATE service_cases SET payload=? WHERE id=?',(self.ledger.seal(i,data),i))
        return state
    def guide(self,i,*,confirmed=False,opener=None,today=None):
        if confirmed is not True:raise ValueError('Explicit browser handoff required')
        self.vault.require_external_actions()
        data=self.get(i);url=GUIDES.get(data['service_id'])
        if not url:raise ValueError('No reviewed fixed guide for this service')
        if data['service_id'] in REVIEWED:
            from datetime import date
            if not 0<=((today or date.today())-date.fromisoformat(REVIEWED[data['service_id']])).days<=90:raise ValueError('Guide requires revalidation')
        self.vault.require_external_actions()
        if self.get(i)!=data:raise ValueError('Case changed; refresh')
        import webbrowser
        return bool((opener or webbrowser.open)(url))
