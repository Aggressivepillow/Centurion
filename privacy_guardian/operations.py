"""Local assisted opt-out tracking. Records operator attestations, never sends requests."""
import sqlite3
from pathlib import Path
from .local_storage import connect_local
from datetime import datetime,timedelta,timezone,date
from contextlib import contextmanager
from .removal import stamp

PROCEDURES={
    'syncme-remove-info':{'broker':'Sync.ME','scope':'service_information_removal','guide':'https://sync.me/privacy/','form':'https://sync.me/unsubscribe/','reviewed':'2026-12-15','note':'Official April 24, 2026 privacy policy links this opt-out for service information. The visible form requests name, email and phone number; review necessity and actual scope before entering your own information manually. Do not select the Daniel’s Law declaration unless actually applicable. Provider advertises processing within 24 hours, not independently verified. Separate sale/sharing rights and retention exceptions may apply. No automatic data entry, submission, verification or contact syncing.'},
    'adstra-privacy':{"broker":"Adstra","scope":"consumer_privacy_request","guide":"https://www.adstradata.com/privacy-policy/","form":"https://privacy.adstradata.com/?multibrand-group=adstra-llc","reviewed":"2026-12-14","note":"Official policy offers US residents direct-marketing disclosure opt-out and verifiable deletion requests. The linked DataGrail portal uses a fixed brand-selection parameter. Interactive fields could not be inspected; review the current choices and verify scope manually. Provider may require identity verification or a notarized affidavit and states it reimburses reasonable notarization costs. No ID documents or automatic submission in this app."},
    "datonics-privacy":{"broker":"Datonics","scope":"consumer_privacy_request","guide":"https://www.datonics.com/privacy/technology-privacy-policy/","form":"https://www.datonics.com/privacy/privacy-choices","reviewed":"2026-12-14","note":"Choose applicable browser, mobile ID or email rights. The site collects browser data when a request link is selected and may request email, residency and verification. Browser and device opt-outs have limited scope; cookie deletion or ID changes may require repeating them. No identifier collection or automatic submission by this app."},
    "lotame-privacy":{"broker":"Lotame","scope":"consumer_privacy_request","guide":"https://www.lotame.com/privacy/information-privacy-choices-services/","form":"https://legal.epsilon.com/dsr","reviewed":"2026-12-14","note":"Lotame links Epsilon's privacy rights form for email-based requests. Review the Lotame guide first and confirm the applicable request scope on the shared portal; use the separate official browser or device instructions where appropriate. Opt-out and deletion may retain identifiers for suppression. No shared-brand completion inferred or automated submission."},
 "stirista-privacy":{"broker":"Stirista","scope":"consumer_privacy_request","guide":"https://www.stirista.com/privacy-policy/","form":"https://unsubscribe.stirista.com/","reviewed":"2026-12-14","note":"Review the provider's consumer suppression and sale/sharing choices. It publishes email or offline address options and separate mobile identifiers. Use only the applicable minimum necessary fields manually. No advertising identifier collection in this app; deletion and suppression claims are not independent proof."},
 "versium-optout":{"broker":"Versium","scope":"sale_sharing_opt_out","guide":"https://versium.com/privacy-policy/","form":"https://versium.com/ccpa-opt-out/","reviewed":"2026-12-14","note":"Provider offers an opt-out for associated data and future sharing. The form is embedded; exact fields have not been independently inspected. If it does not work, its page gives optout@versium.com instead. Review eligibility, current fields and minimum disclosure. No assumption of full erasure or state-law entitlement."},
 "leadpost-privacy":{"broker":"LeadPost","scope":"consumer_privacy_request","guide":"https://leadpost.com/privacy-policy/","form":"https://app.leadpost.com/OptOut/PrivacyRequest","reviewed":"2026-12-14","note":"Official portal offers deletion, access, recipients and future-collection opt-out choices. Review applicable rights and choose the actual scope. Contact fields and verification may be required; enter only necessary information on the official site. No automated submission or agent API integration."},

 'fastbackgroundcheck-optout':{'broker':'FastBackgroundCheck','scope':'sale_sharing_opt_out','guide':'https://www.fastbackgroundcheck.com/do-not-sell','form':'https://www.fastbackgroundcheck.com/optout','reviewed':'2026-12-14','note':'Official opt-out form requires a name, email and manually completed CAPTCHA; the email link expires after 24 hours. Complete the matching-record form and confirm actual submission yourself. Provider requests three days for processing; public records may recur and underlying sources remain. Scope and eligibility depend on provider policy. Authorized agent support is described, but Centurion permits only self-profile listing workflows at present. No automatic entry, submission, or verification.'},
 "inmar-consumer-privacy":{"broker":"Inmar","scope":"consumer_privacy_request","guide":"https://www.inmar.com/about/privacy-policy","form":"https://inmar.bigidprivacy.cloud/consumer/#/N13fbJBDTu/1","reviewed":"2026-12-22","note":"Official privacy notice links this separate privacy portal. Select applicable rights and verify eligibility yourself. If Inmar processes information on behalf of a business customer, contact that customer directly. No automatic submission, device identifiers or identity documents collected."},
 "equifax-consumer-privacy":{"broker":"Equifax","scope":"consumer_privacy_request","guide":"https://www.equifax.com/privacy/privacy-statement/","form":"https://www.equifax.com/personal/my-privacy/","reviewed":"2026-12-14","note":"Choose the applicable privacy right in the official preference center. Deletion and opt-out are distinct. This is not a credit report deletion, dispute, freeze or prescreen opt-out. Complete eligibility and identity verification yourself; never enter SSN or identity documents into Centurion."},
 "comscore-data-rights":{"broker":"Comscore","scope":"consumer_privacy_request","guide":"https://www.comscore.com/About/Privacy-Policy","form":"https://www.comscore.com/data-subject-rights","reviewed":"2026-12-14","note":"Select the official form appropriate to the data category: web tagging or panel and other data. Rights depend on jurisdiction and relationship. Device identifiers or identity verification may be needed; do not collect them in this app. No automatic submission or proof of deletion."},
 "experian-consumer-privacy":{"broker":"Experian","scope":"consumer_privacy_request","guide":"https://www.experian.com/privacy/us-consumer-data-privacy-policy","form":"https://consumerprivacy.experian.com/","reviewed":"2026-12-14","note":"Consumer data rights distinct from credit reporting. Review state eligibility, exemptions and verification. Do not provide optional SSN or date of birth merely to complete this app's workflow. No automatic submission."},
 "lusha-contact-optout":{"broker":"Lusha","scope":"professional_contact_suppression","guide":"https://www.lusha.com/legal/personal-information-notice/","form":"https://www.lusha.com/privacy-center/request-removal/","reviewed":"2026-12-22","note":"Official personal-information notice links this form for B2B contact removal and suppression. Confirm the current link through the provider and complete verification manually. Suppression is not erasure of all retained information."},
 "seamless-privacy":{"broker":"Seamless.AI","scope":"consumer_privacy_request","guide":"https://seamless.ai/policies/privacy-policy","form":"https://preferences.seamless.ai/","reviewed":"2026-12-14","note":"Use the official linked Privacy Request Center for applicable rights. Identity and jurisdiction may need verification. Company records and summaries are not necessarily removed. No automatic submission or assumed eligibility."},
 'lexisnexis-marketing':{'broker':'LexisNexis Risk Solutions','scope':'marketing_opt_out','guide':'https://consumer.risk.lexisnexis.com/opt','form':'https://consumer.risk.lexisnexis.com/optrequest','reviewed':'2026-12-13','note':'Review scope and eligibility on official portal. Marketing opt-out is not full deletion. Submit manually; do not store identity documents.'},
 'lexisnexis-state':{'broker':'LexisNexis Risk Solutions','scope':'state_privacy_request','guide':'https://consumer.risk.lexisnexis.com/privacy','form':'https://consumer.risk.lexisnexis.com/request','reviewed':'2026-12-13','note':'Review applicable state rights and exemptions. Select the actual request on the official portal; do not assume eligibility or claim deletion. It requires your name, address and birth date. It says a Social Security or driver license number is not required to opt out.'},
 'data-axle-privacy':{'broker':'Data Axle','scope':'consumer_privacy_request','guide':'https://www.data-axle.com/privacy-policy/','form':'https://www.data-axle.com/privacy-rights-request/','reviewed':'2026-12-13','note':'Review the privacy choice and required identity verification in the official form. Record the actual scope separately; this tracker never treats opt-out as deletion.'},
 'epsilon-privacy':{'broker':'Epsilon','scope':'consumer_privacy_request','guide':'https://legal.epsilon.com/us/consumer-information','form':'https://legal.epsilon.com/dsr','reviewed':'2026-12-13','note':'Choose the applicable country and privacy request. Review eligibility and agent requirements; submit personally.'},
 'epsilon-dms':{'broker':'Epsilon','scope':'hashed_email_advertising_opt_out','guide':'https://www.epsilon.com/us/privacy/dms/opt-out/email','form':'https://www.epsilon.com/us/privacy/dms/opt-out/email','reviewed':'2026-12-13','note':'Limited to DMS audience-matched advertising using hashed email. Verify the email link within 30 days as directed by the official provider. Does not delete all data.'},
 'peopleconnect-suppression':{'broker':'PeopleConnect','scope':'name_search_suppression','guide':'https://suppression.peopleconnect.us/login','form':'https://suppression.peopleconnect.us/login','reviewed':'2026-12-13','note':'Shared self-service suppression for TruthFinder, Instant Checkmate, Intelius and US Search. Addresses.com and PublicRecords.com say Intelius powers them, so search those again afterwards. Complete email and identity verification yourself. Suppression is not deletion. Do not delete your suppression account as a substitute for maintaining suppression.'},
 'pdl-sale-optout':{'broker':'People Data Labs','scope':'sale_sharing_opt_out','guide':'https://privacy.peopledatalabs.com/','form':'https://www.peopledatalabs.com/do-not-sell-or-share','reviewed':'2026-12-13','note':'U.S. opt-out form requests name, state or territory, and email. Review eligibility and required acknowledgments yourself. Submission is not proof of a matching record or deletion.'},
 'pdl-privacy':{'broker':'People Data Labs','scope':'consumer_privacy_request','guide':'https://privacy.peopledatalabs.com/','form':'https://privacy.peopledatalabs.com/','reviewed':'2026-12-13','note':'Use the Privacy Request Center for deletion or other applicable rights. Do not duplicate the separate sale/sharing opt-out request. No automatic form submission.'},
 'acxiom-us-privacy':{'broker':'Acxiom','scope':'consumer_privacy_request','guide':'https://www.acxiom.com/about-us/privacy/','form':'https://www.acxiom.com/optout/','reviewed':'2026-12-13','note':'Opt-out from Acxiom marketing products, open to consumers in every US state. It needs a working email: the request counts only after you answer its confirmation email. Acxiom says it takes up to two weeks after that and does not recall data already passed on. Deletion and access are separate requests linked from the same page, and depend on your state. Do not submit identity documents through this app.'},
 'liveramp-us-optout':{'broker':'LiveRamp','scope':'sale_sharing_opt_out','guide':'https://liveramp.com/privacy','form':'https://liveramp.com/privacy/my-privacy-choices','reviewed':'2026-12-13','note':'US opt-out is available regardless of state of residence according to this portal. Select the Opt Out Request. Deletion and other rights have separate eligibility requirements. Opt-out is not proof of backend deletion.'},
 'atdata-optout':{'broker':'AtData','scope':'marketing_and_data_sharing_opt_out','guide':'https://instantdata.atdata.com/optout','form':'https://instantdata.atdata.com/optout','reviewed':'2026-12-13','note':'Official form offers choices involving sale, targeted advertising, profiling and direct marketing. Review jurisdiction requirements and required contact fields yourself. Other rights use a separate privacy request form.'},
 'transunion-privacy':{'broker':'TransUnion','scope':'consumer_privacy_request','guide':'https://www.transunion.com/consumer-privacy','form':'https://www.transunion.com/consumer-privacy','reviewed':'2026-12-13','note':'The one-time opt-out form needs no account and sends no confirmation. Deletion needs a TransUnion Service Center account or the guest option, and can take 45 to 90 days. Select the appropriate request yourself. This is not a credit report deletion, freeze, dispute or prescreen opt-out. FCRA and other statutory exemptions apply.'}
}
from .expanded_routes import ASSISTED,REVIEWED,MANUAL_FORMS,FORM_REVIEWED,FORM_NOTES,check_note
for _pid,(_name,_url,_scope) in ASSISTED.items():
    if _pid=='syncme-remove-info':
        PROCEDURES[_pid]['note']+=' Supervised email prefill is optional. Review and submit manually.'
        continue
    PROCEDURES[_pid]=dict(broker=_name,scope=_scope,form=_url,guide=_url,reviewed=REVIEWED,
        note=(FORM_NOTES.get(_pid,'')+' Supervised email prefill only. Inspect the scope, terms and field yourself. Complete other details, verification and submission manually. No automatic submission.').strip())
for _pid, (_name, _url, _scope) in MANUAL_FORMS.items():
    PROCEDURES[_pid] = dict(broker=_name, scope=_scope, form=_url, guide=_url,
                            reviewed=FORM_REVIEWED.get(_pid,'2026-12-21'),
                            note=(FORM_NOTES.get(_pid,'')+' Choose the matching profile and enter details yourself. Complete verification and submission on the provider site.').strip())
for _pid,_p in PROCEDURES.items():_p['note']+=' '+check_note(_pid)
ACTIONS={
 'not_started':{'record_submitted':'submitted'},
 'submitted':{'record_acknowledged':'acknowledged','record_completion_claim':'completion_claimed','record_denied':'manual_review','record_followup':'submitted'},
 'acknowledged':{'record_completion_claim':'completion_claimed','record_denied':'manual_review','record_followup':'acknowledged'},
 'completion_claimed':{'record_recheck':'completion_claimed','record_recurrence':'recurrence','record_uncertain':'manual_review'},
 'recurrence':{'record_submitted':'submitted','record_uncertain':'manual_review'},
 'manual_review':{'reopen':'not_started'},
}
LABELS={'manual_email_sent':'Manual email sent','record_submitted':'Record actual submission','record_acknowledged':'Record acknowledgment','record_completion_claim':'Record completion claim','record_denied':'Record denial','record_followup':'Record actual follow-up','record_recheck':'Record actual recheck','record_recurrence':'Record recurrence','record_uncertain':'Record uncertainty','reopen':'Reopen for review'}

def now_utc(): return datetime.now(timezone.utc)

class Operations:
    def __init__(self,path):
        self.path=Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.db() as db:
            db.executescript("""CREATE TABLE IF NOT EXISTS tracked(procedure_id TEXT PRIMARY KEY,state TEXT NOT NULL,due TEXT,updated TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY,procedure_id TEXT NOT NULL,action TEXT NOT NULL,at TEXT NOT NULL);""")
    @contextmanager
    def db(self):
        db=connect_local(self.path)
        db.row_factory=sqlite3.Row
        try:
            with db: yield db
        finally: db.close()
    def catalog(self,today=None):
        today=today or date.today()
        return [dict(p,id=k,review_status='current' if 0<=(today-date.fromisoformat(p['reviewed'])).days<=90 else 'revalidation_required') for k,p in PROCEDURES.items()]
    def import_manual_email(self,procedure_id,sent,acknowledged,claimed,*,confirmed=False):
        """Reconcile an earlier email under a manual procedure without claiming the form was submitted."""
        if confirmed is not True or procedure_id not in PROCEDURES or not sent<=acknowledged<=claimed<=now_utc():
            raise ValueError('Review the original request and dated replies first')
        events=[('manual_email_sent',stamp(sent)),('record_acknowledged',stamp(acknowledged)),('record_completion_claim',stamp(claimed))]
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT 1 FROM tracked WHERE procedure_id=?',(procedure_id,)).fetchone():
                raise ValueError('Already tracked')
            db.execute('INSERT INTO tracked VALUES (?,?,?,?)',(procedure_id,'completion_claimed',stamp(claimed+timedelta(days=30)),stamp(claimed)))
            db.executemany('INSERT INTO history(procedure_id,action,at) VALUES (?,?,?)',[(procedure_id,a,t) for a,t in events])
    def start(self,procedure_id,now=None):
        if procedure_id not in PROCEDURES: raise ValueError('Unknown reviewed procedure')
        t=stamp(now or now_utc())
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('INSERT OR IGNORE INTO tracked VALUES (?,?,?,?)',(procedure_id,'not_started',None,t)).rowcount:
                db.execute('INSERT INTO history(procedure_id,action,at) VALUES (?,?,?)',(procedure_id,'start',t))
    def record(self,procedure_id,action,*,attested=False,now=None,expected=None):
        if attested is not True: raise ValueError('Operator must attest that this event actually occurred')
        now=now or now_utc()
        t=stamp(now)
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT * FROM tracked WHERE procedure_id=?',(procedure_id,)).fetchone()
            if not row: raise ValueError('Start tracking first')
            if expected is not None and dict(row)!=expected:raise ValueError('Manual request changed during review')
            if t<row['updated']:raise ValueError('Stale review timestamp')
            state=ACTIONS.get(row['state'],{}).get(action)
            if not state: raise ValueError('Invalid transition')
            if action in ('record_followup','record_recheck') and (not row['due'] or t<row['due']):
                raise ValueError('Scheduled follow-up not due')
            delay=30 if state=='completion_claimed' else 14 if state in ('submitted','acknowledged') else None
            due=stamp(now+timedelta(days=delay)) if delay is not None else None
            db.execute('UPDATE tracked SET state=?,due=?,updated=? WHERE procedure_id=?',(state,due,t,procedure_id))
            db.execute('INSERT INTO history(procedure_id,action,at) VALUES (?,?,?)',(procedure_id,action,t))
            return state
    def status(self,now=None):
        t=stamp(now or now_utc())
        with self.db() as db:
            # One read transaction for cases and due rows; do not combine two snapshots.
            db.execute('BEGIN')
            return {'mode':'operator_attested_manual','cases':[dict(r) for r in db.execute('SELECT * FROM tracked ORDER BY procedure_id')],
                    'due':[dict(r) for r in db.execute('SELECT * FROM tracked WHERE due<=? ORDER BY due',(t,))],
                    'independently_verified_removals':0}
    def history(self):
        with self.db() as db: return [dict(r) for r in db.execute('SELECT procedure_id,action,at FROM history ORDER BY id')]
