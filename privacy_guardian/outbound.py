"""Explicitly approved privacy requests. No bulk sending or uncertain-delivery retries."""
from datetime import date,datetime,timedelta,timezone
from email.message import EmailMessage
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
    msg.set_content(f'Hello,\n\nI am requesting deletion of personal information about me that your influencer database maintains, where applicable or voluntarily available. Please let me know your process and any lawful limitations. If you need to verify my identity, please provide your official verification procedure.\n\nName: {name}\nAssociated email: {subject_email}\n\nPlease confirm the scope and outcome of the request. Thank you.\n')
    return msg

class DeliveryLedger:
    """Opaque identifiers and delivery states only; no email bodies or addresses."""
    def __init__(self,path):
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS delivery(id TEXT PRIMARY KEY, profile_id TEXT NOT NULL, procedure_id TEXT NOT NULL, state TEXT NOT NULL, created TEXT NOT NULL, updated TEXT NOT NULL, next_review TEXT, UNIQUE(profile_id,procedure_id))')
    def connect(self):
        db=sqlite3.connect(self.path,timeout=10);db.row_factory=sqlite3.Row;return db
    def reserve(self,profile_id,procedure_id,now=None):
        profile_id=str(uuid.UUID(profile_id))
        if procedure_id not in PROCEDURES:raise ValueError('Unknown procedure')
        now=stamp(now or datetime.now(timezone.utc))
        request_id=str(uuid.uuid4())
        try:
            with self.connect() as db:
                db.execute('INSERT INTO delivery VALUES (?,?,?,?,?,?,NULL)',(request_id,profile_id,procedure_id,'reserved',now,now))
        except sqlite3.IntegrityError:
            raise ValueError('Existing request: review ledger; no automatic duplicate sends') from None
        return request_id
    def finish(self,request_id,state,now=None):
        if state not in ('smtp_accepted','delivery_uncertain'):raise ValueError('Invalid delivery state')
        now=now or datetime.now(timezone.utc)
        with self.connect() as db:
            if db.execute("UPDATE delivery SET state=?,updated=?,next_review=? WHERE id=? AND state='reserved'",(state,stamp(now),stamp(now+timedelta(days=14)) if state=='smtp_accepted' else None,request_id)).rowcount!=1:
                raise ValueError('Invalid delivery reservation')
    def list(self):
        with self.connect() as db:return [dict(r) for r in db.execute('SELECT * FROM delivery ORDER BY created')]
    def due(self,now=None):
        t=stamp(now or datetime.now(timezone.utc))
        return [r for r in self.list() if r['state'] in ('reserved','delivery_uncertain') or (r['next_review'] and r['next_review']<=t)]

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

def send_approved(vault,ledger,profile_id,procedure_id,provider,sender,token,*,approve,dedicated_confirmed=False,email_index=0,transport=None,today=None):
    if not dedicated_confirmed:raise ValueError('Dedicated authorized mailbox required')
    if provider not in HOSTS:raise ValueError('Unsupported provider')
    xoauth2(address(sender),token)
    msg=build_request(vault,profile_id,procedure_id,sender,email_index=email_index,today=today)
    if not approve(msg):return {'state':'cancelled'}
    # Re-read profile immediately before disclosure; reject changes/revocation.
    current=build_request(vault,profile_id,procedure_id,sender,email_index=email_index,today=today)
    if current.get_content()!=msg.get_content():raise ValueError('Profile changed; review again')
    request_id=ledger.reserve(profile_id,procedure_id)
    try:
        (transport or smtp_send)(provider,sender,token,msg)
    except Exception:
        ledger.finish(request_id,'delivery_uncertain')
        return {'state':'delivery_uncertain','id':request_id}
    ledger.finish(request_id,'smtp_accepted')
    return {'state':'smtp_accepted','id':request_id}
