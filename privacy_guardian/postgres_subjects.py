"""Synthetic-only subject storage using PostgreSQL RLS and client-side AES-GCM.

A dedicated authenticated database login must be provisioned for each subject.
No user-supplied session variable is used for authorization. Keys never reach SQL.
"""
import json
import re
import uuid
from .postgres_lab import Queue,SCHEMA_VERSION

def payload(value):
    if not isinstance(value,dict) or set(value)!={'label','state'} or not isinstance(value['label'],str) or not re.fullmatch(r'synthetic-[a-z0-9_-]{1,100}',value['label']) or value['state'] not in ('planned','reviewed','closed'):
        raise ValueError('Synthetic fixture record required')
    return json.dumps(value,sort_keys=True,separators=(',',':')).encode()

def aad(subject,i,revision):
    return ('PG-POSTGRES-SUBJECT-1:'+str(subject)+':'+str(i)+':'+str(revision)).encode('ascii')

def check_aad(subject):
    return b'PG-SUBJECT-KEY-CHECK-1:'+uuid.UUID(str(subject)).bytes

def provision_key(owner,subject,key,*,confirmed=False):
    """Privileged local provisioning. Never replace an existing key check."""
    from .vault import _seal,_open
    if confirmed is not True or not isinstance(key,bytes) or len(key)!=32:
        raise ValueError('Explicit synthetic provisioning and random key required')
    subject=uuid.UUID(str(subject))
    with owner.db() as db:
        role=db.execute('SELECT rolsuper FROM pg_roles WHERE rolname=current_user').fetchone()
        if not role or not role['rolsuper']:raise ValueError('Lab administrator required')
        ver=db.execute('SELECT version FROM guardian_lab.schema_version WHERE id=1').fetchone()
        if not ver or ver['version']!=SCHEMA_VERSION:raise ValueError('Unsupported schema')
        db.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))',('guardian-subject:'+str(subject),))
        row=db.execute('SELECT active,key_check FROM guardian_lab.subject_logins WHERE subject_id=%s FOR UPDATE',(subject,)).fetchone()
        if not row or not row['active']:raise ValueError('Active subject required')
        if row['key_check'] is not None:
            if _open(key,bytes(row['key_check']),check_aad(subject))!=b'synthetic-key-ready':raise ValueError('Key mismatch')
            return False
        rows=db.execute('SELECT id,revision,ciphertext FROM guardian_lab.subject_records WHERE subject_id=%s LIMIT 1001',(subject,)).fetchall()
        if len(rows)>1000:raise ValueError('Too many records for bounded rehearsal')
        for r in rows:
            raw=_open(key,bytes(r['ciphertext']),aad(subject,r['id'],r['revision']))
            payload(json.loads(raw))
        blob=_seal(key,b'synthetic-key-ready',check_aad(subject))
        db.execute('UPDATE guardian_lab.subject_logins SET key_check=%s WHERE subject_id=%s AND key_check IS NULL',(blob,subject))
        return True

class SubjectStore:
    def __init__(self,dsn,key,*,synthetic_confirmed=False,expected_subject=None):
        self.q=Queue(dsn,synthetic_confirmed=synthetic_confirmed)
        if not isinstance(key,bytes) or len(key)!=32:raise ValueError('Separate 32-byte synthetic subject key required')
        self._key=key
        self.expected_subject=uuid.UUID(str(expected_subject)) if expected_subject is not None else None
    @classmethod
    def from_keyfile(cls,dsn,directory,subject,passphrase,*,synthetic_confirmed=False):
        if synthetic_confirmed is not True:raise ValueError('Explicit synthetic-only confirmation required')
        from .postgres_subject_keys import unlock
        return cls(dsn,unlock(directory,subject,passphrase),synthetic_confirmed=True,expected_subject=subject)
    def lock_subject(self,db,subject):
        # Cooperative mutation serialization. Database RLS still enforces access.
        db.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))',('guardian-subject:'+str(subject),))
        if self.subject(db)!=subject:raise ValueError('Subject authorization changed')
    def subject(self,db):
        # Reject owner/superuser/BYPASSRLS sessions even if they have a mapping.
        role=db.execute("""SELECT r.rolsuper,r.rolbypassrls,session_user=current_user AS direct,
            pg_has_role(session_user,'guardian_lab_subject','MEMBER') AS member
            FROM pg_roles r WHERE r.rolname=session_user""").fetchone()
        if not role or role['rolsuper'] or role['rolbypassrls'] or not role['direct'] or not role['member']:
            raise ValueError('Restricted subject login required')
        ver=db.execute('SELECT version FROM guardian_lab.schema_version WHERE id=1').fetchone()
        if not ver or ver['version']!=SCHEMA_VERSION:raise ValueError('Unsupported schema version')
        row=db.execute('SELECT subject_id,key_check FROM guardian_lab.subject_logins WHERE login_name=session_user AND active').fetchone()
        if not row:raise ValueError('No active subject authorization')
        if self.expected_subject is not None and self.expected_subject!=row['subject_id']:raise ValueError('Authenticated subject does not match key envelope')
        from .vault import _open
        if row['key_check'] is None:raise ValueError('Subject key check not provisioned')
        if _open(self._key,bytes(row['key_check']),check_aad(row['subject_id']))!=b'synthetic-key-ready':raise ValueError('Subject key mismatch')
        return row['subject_id']
    def create(self,value):
        from .vault import _seal
        raw=payload(value);i=uuid.uuid4()
        with self.q.db() as db:
            subject=self.subject(db)
            self.lock_subject(db,subject)
            blob=_seal(self._key,raw,aad(subject,i,1))
            db.execute('INSERT INTO guardian_lab.subject_records(id,subject_id,revision,ciphertext) VALUES (%s,%s,1,%s)',(i,subject,blob))
        return i
    def decode(self,subject,row):
        from .vault import _open
        raw=_open(self._key,bytes(row['ciphertext']),aad(subject,row['id'],row['revision']))
        data=json.loads(raw);payload(data)
        return {'id':row['id'],'revision':row['revision'],'value':data}
    def get(self,i):
        with self.q.db() as db:
            subject=self.subject(db)
            row=db.execute('SELECT id,revision,ciphertext FROM guardian_lab.subject_records WHERE id=%s',(i,)).fetchone()
            if not row:raise KeyError('Record unavailable')
            return self.decode(subject,row)
    def list(self):
        with self.q.db() as db:
            subject=self.subject(db)
            return [self.decode(subject,row) for row in db.execute('SELECT id,revision,ciphertext FROM guardian_lab.subject_records ORDER BY id LIMIT 1000')]
    def update(self,i,expected_revision,value):
        from .vault import _seal
        if type(expected_revision) is not int or not 1<=expected_revision<2147483647:raise ValueError('Invalid expected revision')
        raw=payload(value);i=uuid.UUID(str(i))
        with self.q.db() as db:
            subject=self.subject(db)
            self.lock_subject(db,subject)
            row=db.execute('SELECT id,revision,ciphertext FROM guardian_lab.subject_records WHERE id=%s AND revision=%s FOR UPDATE',(i,expected_revision)).fetchone()
            if not row:raise ValueError('Record unavailable or changed')
            self.decode(subject,row) # Do not overwrite ciphertext under an incorrect key.
            revision=expected_revision+1
            blob=_seal(self._key,raw,aad(subject,i,revision))
            changed=db.execute('UPDATE guardian_lab.subject_records SET ciphertext=%s,revision=%s,updated=clock_timestamp() WHERE id=%s AND revision=%s',(blob,revision,i,expected_revision)).rowcount
            if changed!=1:raise ValueError('Record unavailable or changed')
            return revision
