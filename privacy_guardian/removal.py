"""Encrypted, persistent case lifecycle with an explicitly synthetic submission path."""
import hashlib
import hmac
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime,timedelta,timezone
from pathlib import Path
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from .vault import _seal,_open
from .discovery import Match,match

STATES={'review','ready','approved','submitted','confirmed','verified_absent','recurrence','manual_required','rejected'}
TRANSITIONS={
    'review':{'approve':'approved','reject':'rejected'},
    'ready':{'approve':'approved','reject':'rejected'},
    'approved':{'simulate_submit':'submitted','manual':'manual_required'},
    'submitted':{'confirm':'confirmed','absent':'verified_absent','inaccessible':'manual_required','followup':'submitted'},
    'confirmed':{'absent':'verified_absent','inaccessible':'manual_required','followup':'confirmed'},
    'verified_absent':{'present':'recurrence','inaccessible':'manual_required','still_absent':'verified_absent'},
    'recurrence':{'approve':'approved','reject':'rejected'},
    'manual_required':{'reopen':'review'},
    'rejected':{},
}
SCHEMA='''
CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY, fingerprint TEXT UNIQUE NOT NULL, state TEXT NOT NULL,
    payload BLOB NOT NULL, next_check TEXT, attempts INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS case_events(id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id),
    action TEXT NOT NULL, state TEXT NOT NULL, occurred TEXT NOT NULL);
'''

def stamp(value):
    if value.tzinfo is None: raise ValueError('Timezone required')
    return value.astimezone(timezone.utc).isoformat(timespec='microseconds')

def now_utc():
    return datetime.now(timezone.utc)

def aad(case_id):
    return b'privacy-guardian:removal-case:v1:'+case_id.encode('ascii')

class CaseStore:
    def __init__(self,path,key):
        if not isinstance(key,bytes) or len(key)!=32: raise ValueError('Separate case key required')
        self.key=key
        self.index_key=HKDF(algorithm=hashes.SHA256(),length=32,salt=None,info=b'pg-case-index-v1').derive(key)
        self.path=Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.db() as db:
            db.executescript(SCHEMA)
            db.execute('CREATE TABLE IF NOT EXISTS case_metadata(name TEXT PRIMARY KEY,value BLOB NOT NULL)')
            db.execute('BEGIN IMMEDIATE')
            row=db.execute("SELECT value FROM case_metadata WHERE name='key_check'").fetchone()
            if row is None:
                if db.execute('SELECT count(*) FROM cases').fetchone()[0]: raise ValueError('Missing case metadata')
                db.execute("INSERT INTO case_metadata VALUES ('key_check',?)",(_seal(key,b'case-ready',b'pg-case-key-v1'),))
            elif _open(key,row[0],b'pg-case-key-v1')!=b'case-ready': raise ValueError('Invalid key')

    @contextmanager
    def db(self):
        db=sqlite3.connect(self.path,timeout=10)
        db.row_factory=sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            with db: yield db
        finally: db.close()

    def discover(self,profile_id,profile,broker,listing,now=None):
        now=now or now_utc()
        if not broker.domain.endswith('.invalid'): raise ValueError('Synthetic broker only')
        if profile.get('authorization') not in ('self','explicit_subject_consent'): raise ValueError('Authorization required')
        broker.validate()
        listing.validate(broker)
        confidence=match(profile,listing)
        if confidence==Match.NONE: return None
        fp=hmac.new(self.index_key,json.dumps([profile_id,broker.id,listing.listing_id],separators=(',',':')).encode(),hashlib.sha256).hexdigest()
        case_id=str(uuid.uuid4())
        state='ready' if confidence==Match.HIGH else 'review'
        payload={'profile_id':profile_id,'broker_id':broker.id,'domain':broker.domain,'listing_id':listing.listing_id,'url':listing.url,'confidence':confidence.value}
        # Do not persist the discovered raw identity attributes.
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT id FROM cases WHERE fingerprint=?',(fp,)).fetchone()
            if row: return row['id']
            db.execute('INSERT INTO cases(id,fingerprint,state,payload) VALUES (?,?,?,?)',(case_id,fp,state,_seal(self.key,json.dumps(payload).encode(),aad(case_id))))
            self.event(db,case_id,'discovered',state,now)
        return case_id

    def event(self,db,case_id,action,state,now):
        db.execute('INSERT INTO case_events(case_id,action,state,occurred) VALUES (?,?,?,?)',(case_id,action,state,stamp(now)))

    def get(self,case_id):
        with self.db() as db:
            row=db.execute('SELECT * FROM cases WHERE id=?',(case_id,)).fetchone()
            if row is None: raise KeyError(case_id)
            return {'id':case_id,'state':row['state'],'attempts':row['attempts'],'next_check':row['next_check'],
                    'evidence':json.loads(_open(self.key,row['payload'],aad(case_id)))}

    def transition(self,case_id,action,now=None,*,subject_authorized=False,reviewed=False):
        now=now or now_utc()
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT * FROM cases WHERE id=?',(case_id,)).fetchone()
            if row is None: raise KeyError(case_id)
            data=json.loads(_open(self.key,row['payload'],aad(case_id)))
            old=row['state']
            new=TRANSITIONS.get(old,{}).get(action)
            if new is None: raise ValueError('Invalid or duplicate transition')
            if action=='approve' and (not subject_authorized or not reviewed):
                raise ValueError('Explicit current authorization and review required')
            if action=='simulate_submit':
                if not subject_authorized or not data['domain'].endswith('.invalid'):
                    raise ValueError('Synthetic submission only; current authorization required')
                if row['attempts']>=3: raise ValueError('Attempt budget exhausted')
            if action=='followup' and (not row['next_check'] or stamp(now)<row['next_check']):
                raise ValueError('Follow-up not due')
            attempts=row['attempts']+int(action=='simulate_submit')
            delay=30 if new=='verified_absent' else 7 if new in ('submitted','confirmed') else None
            due=stamp(now+timedelta(days=delay)) if delay is not None else None
            db.execute('UPDATE cases SET state=?,next_check=?,attempts=? WHERE id=?',(new,due,attempts,case_id))
            self.event(db,case_id,action,new,now)
            return new

    def due(self,now=None):
        with self.db() as db:
            return [r['id'] for r in db.execute('SELECT id FROM cases WHERE next_check<=? ORDER BY next_check,id',(stamp(now or now_utc()),))]
    def history(self,case_id):
        with self.db() as db:
            return [dict(r) for r in db.execute('SELECT action,state,occurred FROM case_events WHERE case_id=? ORDER BY id',(case_id,))]

def draft_request(broker,profile,kind='deletion'):
    """Local preview only. Never sends or includes fields outside the documented allowlist."""
    if kind not in ('deletion','sale_opt_out','public_listing_removal'):
        raise ValueError('Unsupported request type')
    if profile.get('authorization') not in ('self','explicit_subject_consent'):
        raise ValueError('Subject authorization required')
    if broker.readiness() not in ('procedure_documented','adapter_review_required'):
        raise ValueError('Documented current broker procedure required')
    fields={k:profile['attributes'][k] for k in broker.allowed_fields if k in profile['attributes']}
    return {'mode':'preview_only','destination':broker.opt_out_url,'request_type':kind,
            'message':'Please process this '+kind.replace('_',' ')+' request for the authorized data subject. Please confirm the scope and outcome of the request.',
            'approved_field_preview':fields}
