"""Explicitly approved privacy requests. No bulk sending or uncertain-delivery retries."""
from datetime import date,datetime,timedelta,timezone
from email.message import EmailMessage
from email import policy
from email.parser import BytesParser
from contextlib import contextmanager
from email.utils import make_msgid
from pathlib import Path
from .local_storage import connect_local
import hashlib
import sqlite3
import ssl
import smtplib
import uuid
from .mail_transport import xoauth2,AppPassword
from .removal import stamp
from . import laws

PROCEDURES={
 'traackr-influencer':{
  'recipient':'datarequest@traackr.com',
  'source':'https://www.traackr.com/legal/influencer-privacy-notice',
  'reviewed':'2026-12-13',
  'scope':'voluntary or applicable influencer privacy deletion request',
  'target':'influencer database',
  'sender_domain':'traackr.com',
 },
 'apollo-privacy':{
  'recipient':'privacy@apollo.io',
  'source':'https://www.apollo.io/privacy-policy',
  'reviewed':'2026-12-13',
  'scope':'business contact database opt-out and deletion request',
  'target':'business contact database',
  'sender_domain':'apollo.io',
 },
 'zoominfo-profile':{
  'recipient':'privacy@zoominfo.com',
  'source':'https://www.zoominfo.com/trust-center',
  'policy_source':'https://assets.ctfassets.net/kyld7105l6mt/1p7Oc2CKm5p9rrolTM5q6O/dae50888e08da5ac76bf7480190776b6/ZoomInfo_Privacy_Policy__Final_10.2025_.pdf',
  'reviewed':'2026-12-13',
  'scope':'individual professional profile removal',
  'target':'professional directory',
  'sender_domain':'zoominfo.com',
 }
}
from .expanded_routes import EMAILS as EXPANDED_EMAILS,NO_EMAIL,PEOPLE_SEARCH
PROCEDURES.update(EXPANDED_EMAILS)
HOSTS={'gmail':'smtp.gmail.com','outlook':'smtp.office365.com'}

def procedure(key,today=None):
    p=PROCEDURES.get(key)
    if not p: raise ValueError('Unknown approved procedure')
    if key in NO_EMAIL: raise ValueError('This company does not take this request by email. '+NO_EMAIL[key])
    age=((today or date.today())-date.fromisoformat(p['reviewed'])).days
    if not 0<=age<=90: raise ValueError('Procedure requires revalidation')
    return p

def address(value):
    import re
    if not isinstance(value,str) or len(value)>254 or not value.isascii() or not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+",value):
        raise ValueError('Valid single ASCII email address required')
    return value

def valid_email(value):
    try:address(value)
    except ValueError:return False
    return True

EMAIL_HELP='one plain address such as name@example.com, with no spaces, extra words or second address'

class ProfileIssue(ValueError):
    """A saved profile detail must be corrected first. The text says what and where, never the saved value."""

def subject(attrs,email_index=0):
    """The (name, email) a letter uses, or ProfileIssue."""
    emails=attrs.get('emails',[])
    if isinstance(emails,str):emails=[emails]
    where=' To fix it, open Home, More tools, Show my details, View / Edit Profile, '
    if type(email_index) is not int or not 0<=email_index<max(1,len(emails)):raise ValueError('Select profile email')
    if not emails:raise ProfileIssue('Your Centurion profile has no email address, and removal emails need one.'+where+'then add '+EMAIL_HELP+' under Email addresses.')
    try:email=address(emails[email_index])
    except ValueError:
        raise ProfileIssue('Email address '+str(email_index+1)+' in your Centurion profile is not a valid single address. This is not your Gmail connection.'+where+'then change Email addresses, entry '+str(email_index+1)+', to '+EMAIL_HELP+'.') from None
    name=attrs.get('legal_name')
    if isinstance(name,list):name=name[0] if name else ''
    if not isinstance(name,str) or not name.strip() or len(name)>200 or not all(c.isprintable() for c in name):
        raise ProfileIssue('The legal name in your Centurion profile is missing or has characters that cannot be used.'+where+'then correct Legal name.')
    return name,email

# These companies look people up by email. Letters to them, and only them, may name the saved records email.
BY_EMAIL=frozenset(('apollo-privacy','privacy-aidentified-com','privacy-aviato-co','privacy-circana-com','privacy-clay-com',
                    'privacy-cognism-com','privacy-convergemarketing-com','privacy-persistent-id','privacy-realsourcedata-com',
                    'privacy-siteimpact-com','privacy-snov-io','privacy-usmarketinggrp-com',
                    'privacy-trestleiq-com','privacy-affinity-co','privacy-enigma-com','privacy-outwardmedia-com','privacy-ventiveiq-com',
                    'privacy-semcasting-com','privacy-grayhairsoftware-com','privacy-anteriad-com','privacy-evorra-com','privacy-steppingblocks-com'))

def records_email(attrs,procedure_id,used):
    """The address a company may already hold, for the companies in BY_EMAIL, or ''. Never used to send or receive."""
    value=attrs.get('records_email') or ''
    if isinstance(value,list):value=value[0] if value else ''
    if procedure_id not in BY_EMAIL or not value or value.casefold()==used.casefold():return ''
    try:return address(value)
    except ValueError:
        raise ProfileIssue('Email companies may know, in your Centurion profile, is not a valid single address. To fix it, open Home, More tools, Show my details, View / Edit Profile, then change that entry to '+EMAIL_HELP+'.') from None

_STORED=object()
_STATES=frozenset('AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA PR RI SC SD TN TX UT VT VA WA WV WI WY'.split())

def city_state(attrs):
    """City and state from the first saved address, or '' when they are not clear. Never the street or postal code."""
    import re
    value=attrs.get('addresses') or ''
    if isinstance(value,list):value=value[0] if value else ''
    m=re.fullmatch(r"[^,]+(?:,[^,]+)*,\s*([A-Za-z][A-Za-z .'-]{0,60}),\s*([A-Za-z]{2})(?:\s+\d{5}(?:-\d{4})?)?(?:,\s*(?:USA|US|United States))?",value.strip()) if isinstance(value,str) and len(value)<=500 else None
    return m[1].strip()+', '+m[2].upper() if m and m[2].upper() in _STATES else ''

def letter_jurisdiction(root,profile_id):
    """The reviewed jurisdiction chosen for a profile's letters, or None for the generic letter."""
    path=Path(root)/'delivery.db'
    if not path.exists():return None
    return DeliveryLedger(path).jurisdiction(profile_id)

def build_request(vault,profile_id,procedure_id,sender,*,email_index=0,today=None,jurisdiction=_STORED):
    p=procedure(procedure_id,today)
    if jurisdiction is _STORED:jurisdiction=letter_jurisdiction(vault.path.parent,profile_id)
    law=laws.jurisdiction(jurisdiction,today) if jurisdiction is not None else None
    vault.require_external_actions()
    profile=vault.get(profile_id)
    if profile['authorization']!='self':raise ValueError('Only active self profiles may send')
    attrs=profile['attributes']
    name,subject_email=subject(attrs,email_index)
    sender=address(sender)
    msg=EmailMessage()
    msg['From']=sender
    msg['To']=p['recipient']
    msg['Subject']='Personal information privacy request'
    msg['Message-ID']=make_msgid(domain=sender.split('@')[1])
    request=f'I am requesting deletion of personal information about me that your {p["target"]} maintains, where applicable or voluntarily available.'
    if procedure_id in EXPANDED_EMAILS:
        request=f'Please process the following request for my own information at {p["target"]}, where applicable: {p["scope"]}.'
    if law:request+='\n\n'+law['paragraph']+'\n\n'
    else:request+=' '
    place=city_state(attrs) if procedure_id in PEOPLE_SEARCH else ''
    if place:place='\nCity and state: '+place
    known=records_email(attrs,procedure_id,subject_email)
    if known:place+='\nMy records may be under this email address: '+known+' (please use it only to find and remove them)'
    msg.set_content(f"""Hello,\n\n{request}Please let me know your process and any lawful limitations. If you need to verify my identity, please provide your official verification procedure.\n\nName: {name}\nAssociated email: {subject_email}{place}\n\nPlease confirm the scope and outcome of the request. Thank you.\n""")
    return msg

class DeliveryLedger:
    """Opaque identifiers and delivery states only; no email bodies or addresses."""
    def __init__(self,path):
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS delivery(id TEXT PRIMARY KEY, profile_id TEXT NOT NULL, procedure_id TEXT NOT NULL, state TEXT NOT NULL, created TEXT NOT NULL, updated TEXT NOT NULL, next_review TEXT, UNIQUE(profile_id,procedure_id))')
            columns={r['name'] for r in db.execute('PRAGMA table_info(delivery)')}
            if 'message_digest' not in columns:
                db.execute('ALTER TABLE delivery ADD COLUMN message_digest TEXT')
            if 'exposure_id' not in columns:
                db.execute('ALTER TABLE delivery ADD COLUMN exposure_id TEXT')
            if 'renewal_digest' not in columns:
                db.execute('ALTER TABLE delivery ADD COLUMN renewal_digest TEXT')
            if 'renewal_at' not in columns:
                db.execute('ALTER TABLE delivery ADD COLUMN renewal_at TEXT')
            db.execute('CREATE INDEX IF NOT EXISTS delivery_message ON delivery(message_digest)')
            db.execute('CREATE TABLE IF NOT EXISTS letter_jurisdiction(profile_id TEXT PRIMARY KEY, jurisdiction TEXT NOT NULL, updated TEXT NOT NULL)')
            db.execute('CREATE UNIQUE INDEX IF NOT EXISTS delivery_renewal ON delivery(renewal_digest)')
            db.execute('CREATE TABLE IF NOT EXISTS followup(request_id TEXT PRIMARY KEY REFERENCES delivery(id), message_digest TEXT UNIQUE NOT NULL, prior_state TEXT NOT NULL, state TEXT NOT NULL, created TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS delivery_events(id INTEGER PRIMARY KEY,request_id TEXT NOT NULL,state TEXT NOT NULL,occurred TEXT NOT NULL)')
            db.execute('CREATE INDEX IF NOT EXISTS delivery_events_request ON delivery_events(request_id)')
            db.execute('CREATE INDEX IF NOT EXISTS delivery_due ON delivery(next_review)')
            db.execute('CREATE INDEX IF NOT EXISTS delivery_state ON delivery(state)')
    def jurisdiction(self,profile_id):
        profile_id=str(uuid.UUID(profile_id))
        with self.connect() as db:
            row=db.execute('SELECT jurisdiction FROM letter_jurisdiction WHERE profile_id=?',(profile_id,)).fetchone()
        return row['jurisdiction'] if row and row['jurisdiction'] in laws.JURISDICTIONS else None
    def set_jurisdiction(self,profile_id,key,now=None):
        """Choose the reviewed law a profile's future letters cite; None returns to the generic letter."""
        profile_id=str(uuid.UUID(profile_id))
        if key is not None and key not in laws.JURISDICTIONS:raise ValueError('Unknown jurisdiction')
        with self.connect() as db:
            if key is None:db.execute('DELETE FROM letter_jurisdiction WHERE profile_id=?',(profile_id,))
            else:db.execute('INSERT INTO letter_jurisdiction VALUES (?,?,?) ON CONFLICT(profile_id) DO UPDATE SET jurisdiction=excluded.jurisdiction,updated=excluded.updated',(profile_id,key,stamp(now or datetime.now(timezone.utc))))
    def history(self,request_id):
        with self.connect() as db:
            return [dict(r) for r in db.execute('SELECT state,occurred FROM delivery_events WHERE request_id=? ORDER BY id',(request_id,))]
    @contextmanager
    def connect(self):
        db=connect_local(self.path)
        db.row_factory=sqlite3.Row
        try:
            with db: yield db
        finally: db.close()
    def reserve(self,profile_id,procedure_id,now=None,*,message_id=None,exposure_id=None):
        profile_id=str(uuid.UUID(profile_id))
        if exposure_id is not None:exposure_id=str(uuid.UUID(exposure_id))
        if procedure_id not in PROCEDURES:raise ValueError('Unknown procedure')
        now=stamp(now or datetime.now(timezone.utc))
        request_id=str(uuid.uuid4())
        try:
            with self.connect() as db:
                db.execute('INSERT INTO delivery(id,profile_id,procedure_id,state,created,updated,next_review,message_digest,exposure_id) VALUES (?,?,?,?,?,?,NULL,?,?)',(request_id,profile_id,procedure_id,'reserved',now,now,message_digest(message_id) if message_id else None,exposure_id))
                db.execute('INSERT INTO delivery_events(request_id,state,occurred) VALUES (?,?,?)',(request_id,'reserved',now))
        except sqlite3.IntegrityError:
            raise ValueError('Existing request: review ledger; no automatic duplicate sends') from None
        return request_id
    def release(self,request_id):
        """Undo a new reservation when nothing was handed to the mail server. Any other history is refused."""
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT state,renewal_digest FROM delivery WHERE id=?',(request_id,)).fetchone()
            events=[r['state'] for r in db.execute('SELECT state FROM delivery_events WHERE request_id=?',(request_id,))]
            if not row or row['state']!='reserved' or row['renewal_digest'] or events!=['reserved'] or db.execute('SELECT 1 FROM followup WHERE request_id=?',(request_id,)).fetchone():
                raise ValueError('Only an unsent new reservation can be released')
            db.execute('DELETE FROM delivery_events WHERE request_id=?',(request_id,))
            db.execute('DELETE FROM delivery WHERE id=?',(request_id,))
    def finish(self,request_id,state,now=None):
        if state not in ('smtp_accepted','delivery_uncertain'):raise ValueError('Invalid delivery state')
        now=now or datetime.now(timezone.utc)
        with self.connect() as db:
            if db.execute("UPDATE delivery SET state=?,updated=?,next_review=? WHERE id=? AND state='reserved' AND updated<=?",(state,stamp(now),stamp(now+timedelta(days=14)) if state=='smtp_accepted' else None,request_id,stamp(now))).rowcount!=1:
                raise ValueError('Invalid delivery reservation')
            db.execute('INSERT INTO delivery_events(request_id,state,occurred) VALUES (?,?,?)',(request_id,state,stamp(now)))
    def reserve_renewal(self,request_id,expected,message_id,now=None):
        """Consume a single lifetime repeat-request allowance; keep original correlation."""
        t=stamp(now or datetime.now(timezone.utc))
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT * FROM delivery WHERE id=?',(request_id,)).fetchone()
            if not row or dict(row)!=expected or row['state']!='completion_claimed' or not row['exposure_id'] or row['renewal_digest']:
                raise ValueError('Request changed or renewal unavailable')
            if db.execute("SELECT 1 FROM followup WHERE request_id=? AND state!='smtp_accepted'",(request_id,)).fetchone():
                raise ValueError('Unresolved follow-up delivery')
            db.execute("UPDATE delivery SET state='reserved',renewal_digest=?,renewal_at=?,updated=?,next_review=NULL WHERE id=?",(message_digest(message_id),t,t,request_id))
            db.execute('INSERT INTO delivery_events(request_id,state,occurred) VALUES (?,?,?)',(request_id,'renewal_reserved',t))
    def reserve_followup(self,request_id,expected,message_id,now=None):
        now=now or datetime.now(timezone.utc)
        t=stamp(now)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT * FROM delivery WHERE id=?',(request_id,)).fetchone()
            if not row or dict(row)!=expected or row['renewal_digest'] or row['state'] not in ('smtp_accepted','acknowledged') or not row['next_review'] or row['next_review']>t:
                raise ValueError('Request changed or follow-up not due')
            if db.execute('SELECT 1 FROM followup WHERE request_id=?',(request_id,)).fetchone():
                raise ValueError('Follow-up allowance already used; review manually')
            db.execute('INSERT INTO followup VALUES (?,?,?,?,?)',(request_id,message_digest(message_id),row['state'],'reserved',t))
            db.execute("UPDATE delivery SET state='followup_reserved',updated=?,next_review=NULL WHERE id=?",(t,request_id))
            db.execute('INSERT INTO delivery_events(request_id,state,occurred) VALUES (?,?,?)',(request_id,'followup_reserved',t))
    def finish_followup(self,request_id,accepted,now=None):
        if type(accepted) is not bool:raise ValueError('Invalid delivery result')
        now=now or datetime.now(timezone.utc);t=stamp(now)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT prior_state,state FROM followup WHERE request_id=?',(request_id,)).fetchone()
            current=db.execute('SELECT state,updated FROM delivery WHERE id=?',(request_id,)).fetchone()
            if not row or row['state']!='reserved' or not current or current['state']!='followup_reserved' or t<current['updated']:
                raise ValueError('Follow-up reservation needs manual reconciliation')
            result='smtp_accepted' if accepted else 'delivery_uncertain'
            db.execute('UPDATE followup SET state=? WHERE request_id=?',(result,request_id))
            db.execute('UPDATE delivery SET state=?,updated=?,next_review=? WHERE id=?',(row['prior_state'] if accepted else 'delivery_uncertain',t,stamp(now+timedelta(days=14)) if accepted else None,request_id))
            db.execute('INSERT INTO delivery_events(request_id,state,occurred) VALUES (?,?,?)',(request_id,'followup_'+result,t))
    def release_followup(self,request_id,expected):
        """Undo a follow-up reservation when nothing was handed to the mail server, so its one use is not lost."""
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT * FROM delivery WHERE id=?',(request_id,)).fetchone()
            used=db.execute('SELECT prior_state,state FROM followup WHERE request_id=?',(request_id,)).fetchone()
            last=db.execute('SELECT id,state FROM delivery_events WHERE request_id=? ORDER BY id DESC LIMIT 1',(request_id,)).fetchone()
            if (not row or row['state']!='followup_reserved' or not used or used['state']!='reserved' or used['prior_state']!=expected['state']
                or expected['id']!=request_id or not last or last['state']!='followup_reserved'):
                raise ValueError('Only an unsent follow-up reservation can be released')
            db.execute('DELETE FROM followup WHERE request_id=?',(request_id,))
            db.execute('DELETE FROM delivery_events WHERE id=?',(last['id'],))
            db.execute('UPDATE delivery SET state=?,updated=?,next_review=? WHERE id=?',(expected['state'],expected['updated'],expected['next_review'],request_id))
    def record_earlier_followup(self,request_id,*,attested=False,now=None):
        """After restoring a backup: the owner found this follow-up in their Sent folder, so its one use is spent."""
        if attested is not True:raise ValueError('Explicit operator attestation required')
        now=now or datetime.now(timezone.utc);t=stamp(now)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT state FROM delivery WHERE id=?',(request_id,)).fetchone()
            if not row or row['state'] not in ('smtp_accepted','acknowledged') or db.execute('SELECT 1 FROM followup WHERE request_id=?',(request_id,)).fetchone():
                raise ValueError('Request changed or follow-up already recorded')
            db.execute('INSERT INTO followup VALUES (?,?,?,?,?)',(request_id,hashlib.sha256(b'restored:'+request_id.encode('ascii')).hexdigest(),row['state'],'smtp_accepted',t))
            db.execute('UPDATE delivery SET updated=?,next_review=? WHERE id=?',(t,stamp(now+timedelta(days=14)),request_id))
            db.execute('INSERT INTO delivery_events(request_id,state,occurred) VALUES (?,?,?)',(request_id,'followup_smtp_accepted',t))
    def followups_since(self,when):
        """Procedures of follow-ups reserved after this time, for the daily limit."""
        with self.connect() as db:
            return [r[0] for r in db.execute('SELECT d.procedure_id FROM followup f JOIN delivery d ON d.id=f.request_id WHERE f.created>?',(when,))]
    def followup_used(self,request_id):
        with self.connect() as db:
            return bool(db.execute('SELECT 1 FROM followup WHERE request_id=?',(request_id,)).fetchone())
    def by_message(self,message_id):
        with self.connect() as db:
            digest=message_digest(message_id)
            rows=db.execute('SELECT id,procedure_id,state FROM delivery WHERE message_digest=? OR renewal_digest=? UNION SELECT d.id,d.procedure_id,d.state FROM delivery d JOIN followup f ON f.request_id=d.id WHERE f.message_digest=?',(digest,digest,digest)).fetchall()
            return dict(rows[0]) if len(rows)==1 else None
    INBOX_TRANSITIONS={'smtp_accepted':{'acknowledged','completion_claimed','manual_review'},
                       'acknowledged':{'completion_claimed','manual_review'}}
    def inbox_update(self,request_id,event,*,now=None,expected=None,vault=None):
        """Phase 2 automatic inbox handling (owner opt-in). Only for an authenticated, correlated broker reply to an
        initial request; a broker claim is never proof of removal. Renewals and follow-ups stay with the owner."""
        if self.followup_used(request_id):raise ValueError('Follow-up replies need owner review')
        return self.review(request_id,event,attested=True,now=now,expected=expected,vault=vault,transitions=self.INBOX_TRANSITIONS,automatic=True)
    def review(self,request_id,event,*,attested=False,now=None,expected=None,vault=None,transitions=None,automatic=False):
        if attested is not True: raise ValueError('Explicit operator attestation required')
        transitions=transitions or {
            'smtp_accepted':{'acknowledged','completion_claimed','manual_review'},
            'delivery_uncertain':{'smtp_accepted','acknowledged','manual_review'},
            'reserved':{'smtp_accepted','acknowledged','manual_review'},
            'followup_reserved':{'manual_review'},
            'acknowledged':{'completion_claimed','manual_review'},
            'completion_claimed':{'recurrence','manual_review','completion_claimed'},
            'recurrence':{'manual_review'},
            'manual_review':{'acknowledged','completion_claimed'},
        }
        now=now or datetime.now(timezone.utc)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT * FROM delivery WHERE id=?',(request_id,)).fetchone()
            if row and expected is not None and dict(row)!=expected:raise ValueError('Email request changed during review')
            if row and vault is not None:
                from .exposure import active_self
                if vault.path.parent.resolve()!=self.path.parent.resolve():raise ValueError('Data directory mismatch')
                active_self(vault,row['profile_id'])
            if not row or event not in transitions.get(row['state'],set()):
                raise ValueError('Invalid review transition')
            if automatic and row['renewal_digest']:raise ValueError('Renewal replies need owner review')
            if stamp(now)<row['updated']:raise ValueError('Stale review timestamp')
            delay=30 if event=='completion_claimed' else 14 if event in ('smtp_accepted','acknowledged') else None
            due=stamp(now+timedelta(days=delay)) if delay else None
            db.execute('UPDATE delivery SET state=?,updated=?,next_review=? WHERE id=?',(event,stamp(now),due,request_id))
            db.execute('INSERT INTO delivery_events(request_id,state,occurred) VALUES (?,?,?)',(request_id,event,stamp(now)))
    def list(self):
        with self.connect() as db:return [dict(r) for r in db.execute('SELECT * FROM delivery ORDER BY created')]
    def due(self,now=None):
        t=stamp(now or datetime.now(timezone.utc))
        with self.connect() as db:
            return [dict(r) for r in db.execute("SELECT * FROM delivery WHERE state IN (?,?,?,?,?) OR (next_review<>'' AND next_review<=?) ORDER BY created,id",
                       ('reserved','followup_reserved','delivery_uncertain','manual_review','recurrence',t))]

class NotSent(ValueError):
    """The mail server connection or sign-in failed before any message was handed over."""

def message_digest(value):
    if not isinstance(value,str) or not 3<=len(value)<=998 or not value.startswith('<') or not value.endswith('>') or any(c.isspace() or not c.isascii() or ord(c)<33 or ord(c)==127 for c in value):
        raise ValueError('Invalid Message-ID')
    return hashlib.sha256(value.encode('ascii')).hexdigest()

def smtp_send(provider,sender,token,message,factory=None):
    if provider not in HOSTS:raise ValueError('Unsupported provider')
    sender=address(sender)
    auth=xoauth2(sender,token).decode('ascii')
    ctx=ssl.create_default_context()
    signed_in=False
    try:
        with (factory or smtplib.SMTP)(HOSTS[provider],587,timeout=20) as conn:
            conn.ehlo()
            conn.starttls(context=ctx)
            conn.ehlo()
            if isinstance(token,AppPassword):conn.login(sender,str(token))
            else:conn.auth('XOAUTH2',lambda challenge=None: auth if challenge is None else '',initial_response_ok=True)
            signed_in=True
            refused=conn.send_message(message,from_addr=sender,to_addrs=[str(message['To'])])
            if refused:raise ValueError('Recipient not accepted')
    except Exception:
        # From here on the server may hold the message, so only earlier failures are known to be unsent.
        if signed_in:raise
        raise NotSent('Mail server connection or sign-in failed; nothing was sent') from None

def send_approved(vault,ledger,profile_id,procedure_id,provider,sender,token,*,approve,dedicated_confirmed=False,email_index=0,transport=None,today=None,exposure_id=None,preflight=None,credential_guard=None):
    if vault.path.parent.resolve()!=ledger.path.parent.resolve():raise ValueError('Data directory mismatch')
    if dedicated_confirmed is not True:raise ValueError('Dedicated authorized mailbox required')
    if provider not in HOSTS:raise ValueError('Unsupported provider')
    xoauth2(address(sender),token)
    msg=build_request(vault,profile_id,procedure_id,sender,email_index=email_index,today=today)
    # Freeze the exact candidate before calling the UI review callback.
    # Reject modifications to any header or content rather than sending a mutated object.
    frozen=msg.as_bytes(policy=policy.SMTP)
    if approve(msg) is not True:return {'state':'cancelled'}
    if msg.as_bytes(policy=policy.SMTP)!=frozen:
        raise ValueError('Request changed during approval')
    msg=BytesParser(policy=policy.default).parsebytes(frozen)
    # Re-read profile immediately before disclosure; reject changes/revocation.
    def recheck():
        if preflight is not None:preflight()
        current=build_request(vault,profile_id,procedure_id,sender,email_index=email_index,today=today)
        if current.get_content().replace('\r\n','\n')!=msg.get_content().replace('\r\n','\n') or any(str(current[h])!=str(msg[h]) for h in ('From','To','Subject')):
            raise ValueError('Profile changed; review again')
        vault.require_external_actions()
    recheck()
    if credential_guard is not None:credential_guard()
    recheck()
    request_id=ledger.reserve(profile_id,procedure_id,message_id=str(msg['Message-ID']),exposure_id=exposure_id)
    try:
        (transport or smtp_send)(provider,sender,token,msg)
    except NotSent:
        ledger.release(request_id)
        return {'state':'not_sent'}
    except Exception:
        ledger.finish(request_id,'delivery_uncertain')
        return {'state':'delivery_uncertain','id':request_id}
    ledger.finish(request_id,'smtp_accepted')
    return {'state':'smtp_accepted','id':request_id}
