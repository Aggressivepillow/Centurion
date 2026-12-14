"""Explicitly approved privacy requests. No bulk sending or uncertain-delivery retries."""
from datetime import date,datetime,timedelta,timezone
from email.message import EmailMessage
from email import policy
from email.parser import BytesParser
from contextlib import contextmanager
from email.utils import make_msgid
from pathlib import Path
import hashlib
import sqlite3
import ssl
import smtplib
import uuid
from .mail_transport import xoauth2
from .removal import stamp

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
HOSTS={'gmail':'smtp.gmail.com','outlook':'smtp.office365.com'}

def procedure(key,today=None):
    p=PROCEDURES.get(key)
    if not p: raise ValueError('Unknown approved procedure')
    age=((today or date.today())-date.fromisoformat(p['reviewed'])).days
    if not 0<=age<=90: raise ValueError('Procedure requires revalidation')
    return p

def address(value):
    import re
    if not isinstance(value,str) or len(value)>254 or not value.isascii() or not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+",value):
        raise ValueError('Valid single ASCII email address required')
    return value

def build_request(vault,profile_id,procedure_id,sender,*,email_index=0,today=None):
    p=procedure(procedure_id,today)
    vault.require_external_actions()
    profile=vault.get(profile_id)
    if profile['authorization']!='self':raise ValueError('Only active self profiles may send')
    attrs=profile['attributes']
    emails=attrs.get('emails',[])
    if isinstance(emails,str):emails=[emails]
    if type(email_index) is not int or not 0<=email_index<len(emails):raise ValueError('Select profile email')
    subject_email=address(emails[email_index])
    name=attrs.get('legal_name')
    if isinstance(name,list):name=name[0] if name else ''
    if not isinstance(name,str) or not name.strip() or len(name)>200 or not all(c.isprintable() for c in name):
        raise ValueError('Valid subject name required')
    sender=address(sender)
    msg=EmailMessage()
    msg['From']=sender
    msg['To']=p['recipient']
    msg['Subject']='Personal information privacy request'
    msg['Message-ID']=make_msgid(domain=sender.split('@')[1])
    request='I am requesting removal of my individual Professional Profile from your Directory, and deletion of associated personal information where applicable.' if procedure_id=='zoominfo-profile' else f'I am requesting deletion of personal information about me that your {p["target"]} maintains, where applicable or voluntarily available.'
    msg.set_content(f"""Hello,\n\n{request} Please let me know your process and any lawful limitations. If you need to verify my identity, please provide your official verification procedure.\n\nName: {name}\nAssociated email: {subject_email}\n\nPlease confirm the scope and outcome of the request. Thank you.\n""")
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
            db.execute('CREATE INDEX IF NOT EXISTS delivery_message ON delivery(message_digest)')
            db.execute('CREATE TABLE IF NOT EXISTS delivery_events(id INTEGER PRIMARY KEY,request_id TEXT NOT NULL,state TEXT NOT NULL,occurred TEXT NOT NULL)')
    def history(self,request_id):
        with self.connect() as db:
            return [dict(r) for r in db.execute('SELECT state,occurred FROM delivery_events WHERE request_id=? ORDER BY id',(request_id,))]
    @contextmanager
    def connect(self):
        db=sqlite3.connect(self.path,timeout=10)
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
    def finish(self,request_id,state,now=None):
        if state not in ('smtp_accepted','delivery_uncertain'):raise ValueError('Invalid delivery state')
        now=now or datetime.now(timezone.utc)
        with self.connect() as db:
            if db.execute("UPDATE delivery SET state=?,updated=?,next_review=? WHERE id=? AND state='reserved'",(state,stamp(now),stamp(now+timedelta(days=14)) if state=='smtp_accepted' else None,request_id)).rowcount!=1:
                raise ValueError('Invalid delivery reservation')
            db.execute('INSERT INTO delivery_events(request_id,state,occurred) VALUES (?,?,?)',(request_id,state,stamp(now)))
    def by_message(self,message_id):
        with self.connect() as db:
            rows=db.execute('SELECT id,procedure_id,state FROM delivery WHERE message_digest=?',(message_digest(message_id),)).fetchall()
            return dict(rows[0]) if len(rows)==1 else None
    def review(self,request_id,event,*,attested=False,now=None):
        if not attested: raise ValueError('Explicit operator attestation required')
        transitions={
            'smtp_accepted':{'acknowledged','completion_claimed','manual_review'},
            'delivery_uncertain':{'smtp_accepted','acknowledged','manual_review'},
            'reserved':{'smtp_accepted','acknowledged','manual_review'},
            'acknowledged':{'completion_claimed','manual_review'},
            'completion_claimed':{'recurrence','manual_review','completion_claimed'},
            'recurrence':{'manual_review'},
            'manual_review':{'acknowledged','completion_claimed'},
        }
        now=now or datetime.now(timezone.utc)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT state FROM delivery WHERE id=?',(request_id,)).fetchone()
            if not row or event not in transitions.get(row['state'],set()):
                raise ValueError('Invalid review transition')
            delay=30 if event=='completion_claimed' else 14 if event in ('smtp_accepted','acknowledged') else None
            due=stamp(now+timedelta(days=delay)) if delay else None
            db.execute('UPDATE delivery SET state=?,updated=?,next_review=? WHERE id=?',(event,stamp(now),due,request_id))
            db.execute('INSERT INTO delivery_events(request_id,state,occurred) VALUES (?,?,?)',(request_id,event,stamp(now)))
    def list(self):
        with self.connect() as db:return [dict(r) for r in db.execute('SELECT * FROM delivery ORDER BY created')]
    def due(self,now=None):
        t=stamp(now or datetime.now(timezone.utc))
        return [r for r in self.list() if r['state'] in ('reserved','delivery_uncertain','manual_review','recurrence') or (r['next_review'] and r['next_review']<=t)]

def message_digest(value):
    if not isinstance(value,str) or not 3<=len(value)<=998 or not value.startswith('<') or not value.endswith('>') or any(c.isspace() or not c.isascii() or ord(c)<33 or ord(c)==127 for c in value):
        raise ValueError('Invalid Message-ID')
    return hashlib.sha256(value.encode('ascii')).hexdigest()

def smtp_send(provider,sender,token,message,factory=None):
    if provider not in HOSTS:raise ValueError('Unsupported provider')
    sender=address(sender)
    auth=xoauth2(sender,token).decode('ascii')
    ctx=ssl.create_default_context()
    with (factory or smtplib.SMTP)(HOSTS[provider],587,timeout=20) as conn:
        conn.ehlo()
        conn.starttls(context=ctx)
        conn.ehlo()
        conn.auth('XOAUTH2',lambda challenge=None: auth if challenge is None else '',initial_response_ok=True)
        refused=conn.send_message(message,from_addr=sender,to_addrs=[str(message['To'])])
        if refused:raise ValueError('Recipient not accepted')

def send_approved(vault,ledger,profile_id,procedure_id,provider,sender,token,*,approve,dedicated_confirmed=False,email_index=0,transport=None,today=None,exposure_id=None,preflight=None):
    if not dedicated_confirmed:raise ValueError('Dedicated authorized mailbox required')
    if provider not in HOSTS:raise ValueError('Unsupported provider')
    xoauth2(address(sender),token)
    msg=build_request(vault,profile_id,procedure_id,sender,email_index=email_index,today=today)
    # Freeze the exact candidate before calling the UI review callback.
    # Reject modifications to any header or content rather than sending a mutated object.
    frozen=msg.as_bytes(policy=policy.SMTP)
    if not approve(msg):return {'state':'cancelled'}
    if msg.as_bytes(policy=policy.SMTP)!=frozen:
        raise ValueError('Request changed during approval')
    msg=BytesParser(policy=policy.default).parsebytes(frozen)
    # Re-read profile immediately before disclosure; reject changes/revocation.
    current=build_request(vault,profile_id,procedure_id,sender,email_index=email_index,today=today)
    if current.get_content().replace('\r\n','\n')!=msg.get_content().replace('\r\n','\n') or any(str(current[h])!=str(msg[h]) for h in ('From','To','Subject')):
        raise ValueError('Profile changed; review again')
    vault.require_external_actions()
    if preflight is not None:preflight()
    vault.require_external_actions()
    request_id=ledger.reserve(profile_id,procedure_id,message_id=str(msg['Message-ID']),exposure_id=exposure_id)
    try:
        (transport or smtp_send)(provider,sender,token,msg)
    except Exception:
        ledger.finish(request_id,'delivery_uncertain')
        return {'state':'delivery_uncertain','id':request_id}
    ledger.finish(request_id,'smtp_accepted')
    return {'state':'smtp_accepted','id':request_id}
