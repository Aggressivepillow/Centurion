"""Offline encrypted profile storage. Not exposed to the unauthenticated demo API."""
import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path
from .local_storage import session
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

FIELDS = {'legal_name','aliases','addresses','emails','phones','birth_date','employers','education','usernames','websites','records_email'}
SCHEMA = """CREATE TABLE IF NOT EXISTS profiles(id TEXT PRIMARY KEY, ciphertext BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS metadata(name TEXT PRIMARY KEY, value BLOB NOT NULL);"""
CHECK_AAD = b'privacy-guardian:vault:key-check:v1'

def generate_key():
    return AESGCM.generate_key(bit_length=256)

def _cipher(key):
    if not isinstance(key, bytes) or len(key)!=32:
        raise ValueError('A separate 32-byte vault key is required')
    return AESGCM(key)

def _seal(key, payload, aad):
    nonce=os.urandom(12)
    return b'PGV1'+nonce+_cipher(key).encrypt(nonce,payload,aad)

def _open(key, envelope, aad):
    if len(envelope)<32 or envelope[:4]!=b'PGV1':
        raise ValueError('Invalid vault envelope')
    return _cipher(key).decrypt(envelope[4:16],envelope[16:],aad)

def _aad(profile_id):
    return b'privacy-guardian:profile:v1:'+profile_id.encode('ascii')

def _validate(attributes, authorization):
    if not isinstance(attributes,dict) or not attributes or not set(attributes)<=FIELDS:
        raise ValueError('Unsupported or empty identity attributes')
    for value in attributes.values():
        values=value if isinstance(value,list) else [value]
        if len(values)>100 or any(not isinstance(v,str) or not v.strip() or len(v)>500 for v in values):
            raise ValueError('Identity values must be nonempty bounded strings')
    if authorization not in ('self','explicit_subject_consent'):
        raise ValueError('Explicit authorization is required')

class Vault:
    def __init__(self,path,key):
        _cipher(key)
        self.path=Path(path)
        self.key=key
        self.path.parent.mkdir(parents=True,exist_ok=True)
        # The database contains only encrypted profiles; the key is never stored in it.
        with self._db() as db:
            db.executescript(SCHEMA)
            db.execute('BEGIN IMMEDIATE')
            row=db.execute("SELECT value FROM metadata WHERE name='key_check'").fetchone()
            if row is None:
                if db.execute('SELECT count(*) FROM profiles').fetchone()[0]:
                    raise ValueError('Missing vault metadata')
                db.execute("INSERT INTO metadata VALUES ('key_check',?)",(_seal(key,b'vault-ready',CHECK_AAD),))
            elif _open(key,row[0],CHECK_AAD)!=b'vault-ready':
                raise ValueError('Invalid vault key')

    @contextmanager
    def _db(self):
        with session(self.path) as db:yield db

    def _check(self,db):
        row=db.execute("SELECT value FROM metadata WHERE name='key_check'").fetchone()
        if row is None or _open(self.key,row[0],CHECK_AAD)!=b'vault-ready':
            raise ValueError('Vault key unavailable or changed')

    def put(self,attributes,authorization):
        _validate(attributes,authorization)
        profile_id=str(uuid.uuid4())
        payload=json.dumps({'attributes':attributes,'authorization':authorization},ensure_ascii=False).encode()
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            self._check(db)
            db.execute('INSERT INTO profiles VALUES (?,?)',(profile_id,_seal(self.key,payload,_aad(profile_id))))
        return profile_id

    def get(self,profile_id):
        with self._db() as db:
            self._check(db)
            row=db.execute('SELECT ciphertext FROM profiles WHERE id=?',(profile_id,)).fetchone()
            if row is None: raise KeyError(profile_id)
            return json.loads(_open(self.key,row[0],_aad(profile_id)))

    def _update_local_profile(self,profile_id,mutator):
        """Authenticated atomic local metadata change. Never enables external actions."""
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            self._check(db)
            row=db.execute('SELECT ciphertext FROM profiles WHERE id=?',(profile_id,)).fetchone()
            if row is None:raise KeyError(profile_id)
            data=json.loads(_open(self.key,row[0],_aad(profile_id)))
            original=json.dumps({k:data[k] for k in ('attributes','authorization')},sort_keys=True)
            result=mutator(data)
            if json.dumps({k:data[k] for k in ('attributes','authorization')},sort_keys=True)!=original:
                raise ValueError('Local metadata cannot change identity or authorization')
            db.execute('UPDATE profiles SET ciphertext=? WHERE id=?',(_seal(self.key,json.dumps(data,ensure_ascii=False).encode(),_aad(profile_id)),profile_id))
            return result

    def require_external_actions(self):
        from .controls import require_running
        require_running(self.path.parent)

    def list_profiles(self):
        with self._db() as db:
            self._check(db)
            return [r[0] for r in db.execute('SELECT id FROM profiles ORDER BY id')]

    def active_self_ids(self):
        """Fresh local display/report snapshot, never an external action grant.

        Only opaque identifiers are returned. Do not persist or reuse across
        operations; action handlers must still authenticate the current profile.
        """
        with self._db() as db:
            db.execute('BEGIN')
            self._check(db)
            result=set()
            for i,blob in db.execute('SELECT id,ciphertext FROM profiles'):
                data=json.loads(_open(self.key,blob,_aad(i)))
                if data.get('authorization')=='self':result.add(i)
            return frozenset(result)

    def identification_rows(self):
        """Authenticated local name/ID summary; no address, phone or email."""
        result=[]
        with self._db() as db:
            self._check(db)
            for i,blob in db.execute('SELECT id,ciphertext FROM profiles ORDER BY id'):
                data=json.loads(_open(self.key,blob,_aad(i)))
                name=data['attributes'].get('legal_name')
                if isinstance(name,list):name=' / '.join(name)
                if not isinstance(name,str) or not name.strip():name='(no legal name)'
                # Avoid terminal/control and bidi formatting in displayed names.
                name=''.join(c if c.isprintable() else ' ' for c in name)
                result.append((i,name,data['authorization']))
        return result

    def set_aliases(self,profile_id,aliases,*,confirmed=False):
        """Edit only self-profile search aliases, retaining its stable ID and legal name."""
        from .name_variants import clean,suggestions
        if confirmed is not True or not isinstance(aliases,list) or len(aliases)>7:
            raise ValueError('Explicit bounded alias edit required')
        aliases=[clean(a) for a in aliases]
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            self._check(db)
            row=db.execute('SELECT ciphertext FROM profiles WHERE id=?',(profile_id,)).fetchone()
            if row is None:raise KeyError(profile_id)
            data=json.loads(_open(self.key,row[0],_aad(profile_id)))
            if data['authorization']!='self':raise ValueError('Active self profile required')
            if aliases:data['attributes']['aliases']=aliases
            else:data['attributes'].pop('aliases',None)
            _validate(data['attributes'],data['authorization'])
            suggestions(data)
            db.execute('UPDATE profiles SET ciphertext=? WHERE id=?',(_seal(self.key,json.dumps(data,ensure_ascii=False).encode(),_aad(profile_id)),profile_id))

    def set_addresses(self,profile_id,addresses,*,confirmed=False):
        """Store explicitly supplied addresses only; never store generated variants."""
        if confirmed is not True or not isinstance(addresses,list) or len(addresses)>8:
            raise ValueError('Explicit bounded address edit required')
        if any(not isinstance(a,str) or not a.strip() or len(a)>500 or any(not c.isprintable() for c in a) for a in addresses):
            raise ValueError('Invalid address')
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            self._check(db)
            row=db.execute('SELECT ciphertext FROM profiles WHERE id=?',(profile_id,)).fetchone()
            if row is None:raise KeyError(profile_id)
            data=json.loads(_open(self.key,row[0],_aad(profile_id)))
            if data['authorization']!='self':raise ValueError('Active self profile required')
            if addresses:data['attributes']['addresses']=addresses
            else:data['attributes'].pop('addresses',None)
            _validate(data['attributes'],data['authorization'])
            db.execute('UPDATE profiles SET ciphertext=? WHERE id=?',(_seal(self.key,json.dumps(data,ensure_ascii=False).encode(),_aad(profile_id)),profile_id))

    def set_usernames(self,profile_id,usernames,*,confirmed=False,expected=None):
        """Replace only the active owner's local search usernames; reject stale edits."""
        import re
        if confirmed is not True or not isinstance(expected,dict) or not isinstance(usernames,list) or len(usernames)>8:
            raise ValueError('Explicit bounded username edit and current profile required')
        if any(not isinstance(u,str) or not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]{1,63}',u) for u in usernames):
            raise ValueError('Invalid search username')
        usernames=list(dict.fromkeys(usernames))
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            self._check(db)
            row=db.execute('SELECT ciphertext FROM profiles WHERE id=?',(profile_id,)).fetchone()
            if row is None:raise KeyError(profile_id)
            data=json.loads(_open(self.key,row[0],_aad(profile_id)))
            if data['authorization']!='self' or data!=expected:
                raise ValueError('Active self profile changed; review again')
            if usernames:data['attributes']['usernames']=usernames
            else:data['attributes'].pop('usernames',None)
            _validate(data['attributes'],data['authorization'])
            db.execute('UPDATE profiles SET ciphertext=? WHERE id=?',(_seal(self.key,json.dumps(data,ensure_ascii=False).encode(),_aad(profile_id)),profile_id))

    def edit_search_fields(self,profile_id,changes,*,confirmed=False,expected=None):
        """Atomically edit only supported self-profile search attributes."""
        import re
        from .name_variants import clean,suggestions
        if confirmed is not True or not isinstance(expected,dict) or not isinstance(changes,dict) or not changes or not set(changes)<= {'aliases','addresses','usernames'}:
            raise ValueError('Explicit supported search-field edit required')
        checked={}
        for field,values in changes.items():
            if not isinstance(values,list) or len(values)>(7 if field=='aliases' else 8):
                raise ValueError('Invalid search field')
            if field=='aliases':
                checked[field]=[clean(a) for a in values]
            elif field=='addresses':
                if any(not isinstance(a,str) or not a.strip() or len(a)>500 or any(not c.isprintable() for c in a) for a in values):
                    raise ValueError('Invalid address')
                checked[field]=values
            else:
                if any(not isinstance(u,str) or not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]{1,63}',u) for u in values):
                    raise ValueError('Invalid search username')
                checked[field]=list(dict.fromkeys(values))
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            self._check(db)
            row=db.execute('SELECT ciphertext FROM profiles WHERE id=?',(profile_id,)).fetchone()
            if row is None:raise KeyError(profile_id)
            data=json.loads(_open(self.key,row[0],_aad(profile_id)))
            if data['authorization']!='self' or data!=expected:
                raise ValueError('Active self profile changed; reopen')
            for field,values in checked.items():
                if values:data['attributes'][field]=values
                else:data['attributes'].pop(field,None)
            _validate(data['attributes'],data['authorization'])
            if 'aliases' in checked:suggestions(data)
            db.execute('UPDATE profiles SET ciphertext=? WHERE id=?',(_seal(self.key,json.dumps(data,ensure_ascii=False).encode(),_aad(profile_id)),profile_id))


    def edit_profile_fields(self,profile_id,changes,*,confirmed=False,same_subject=False,expected=None):
        """Edit an existing self identity locally, with external actions paused.

        Only explicitly changed attributes are replaced; history and authorization
        are not rewritten. A stale full-record snapshot is rejected atomically.
        """
        import re
        from datetime import date
        from .name_variants import clean,suggestions
        from .controls import MARKER,RECOVERY,present,migration_blocked
        if confirmed is not True or same_subject is not True or not isinstance(expected,dict) or not isinstance(changes,dict) or not changes or not set(changes)<=FIELDS:
            raise ValueError('Explicit same-person profile edit confirmation required')
        checked={}
        for field,values in changes.items():
            limit={'legal_name':1,'birth_date':1,'records_email':1,'aliases':7,'addresses':8,'usernames':8,'emails':8,'phones':8}.get(field,100)
            if not isinstance(values,list) or len(values)>limit:
                raise ValueError('Invalid profile field count')
            if any(not isinstance(x,str) or not x.strip() or len(x)>500 or not x.isprintable() for x in values):
                raise ValueError('Invalid profile value')
            values=[x.strip() for x in values]
            if field=='legal_name':
                if len(values)!=1:raise ValueError('Exactly one legal name required')
                values=[clean(values[0])]
            elif field=='aliases':
                values=[clean(x) for x in values]
            elif field in ('emails','records_email'):
                if any(len(x)>254 or not x.isascii() or not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_\x60{|}~-]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+",x) for x in values):
                    raise ValueError('Invalid email address')
            elif field=='phones':
                if any(not re.fullmatch(r'\+?[0-9(). -]+',x) or not 7<=len(re.sub(r'[^0-9]','',x))<=15 for x in values):
                    raise ValueError('Invalid phone number')
            elif field=='usernames':
                if any(not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]{1,63}',x) for x in values):
                    raise ValueError('Invalid search username')
            elif field=='birth_date' and values:
                try:birth=date.fromisoformat(values[0])
                except ValueError:raise ValueError('Birth date must use YYYY-MM-DD') from None
                if birth.isoformat()!=values[0] or birth>date.today():
                    raise ValueError('Birth date must be a valid non-future YYYY-MM-DD')
            if len(set(values))!=len(values):
                raise ValueError('Duplicate profile value')
            checked[field]=values
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            self._check(db)
            root=self.path.parent
            if not present(root,MARKER) or present(root,RECOVERY) or migration_blocked(root):
                raise ValueError('Editing requires a paused active vault outside recovery or migration')
            row=db.execute('SELECT ciphertext FROM profiles WHERE id=?',(profile_id,)).fetchone()
            if row is None:raise KeyError(profile_id)
            data=json.loads(_open(self.key,row[0],_aad(profile_id)))
            if data['authorization']!='self' or data!=expected:
                raise ValueError('Active self profile changed; reopen')
            for field,values in checked.items():
                if not values:data['attributes'].pop(field,None)
                elif field in ('legal_name','birth_date','records_email'):data['attributes'][field]=values[0]
                else:data['attributes'][field]=values
            _validate(data['attributes'],data['authorization'])
            if {'legal_name','aliases'}&set(checked):suggestions(data)
            if not present(root,MARKER) or present(root,RECOVERY) or migration_blocked(root):
                raise ValueError('Profile edit controls changed; reopen')
            db.execute('UPDATE profiles SET ciphertext=? WHERE id=?',(_seal(self.key,json.dumps(data,ensure_ascii=False).encode(),_aad(profile_id)),profile_id))

    def revoke(self,profile_id):
        """Retain encrypted data for local review, but prevent future authorized use."""
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            self._check(db)
            row=db.execute('SELECT ciphertext FROM profiles WHERE id=?',(profile_id,)).fetchone()
            if row is None: raise KeyError(profile_id)
            data=json.loads(_open(self.key,row[0],_aad(profile_id)))
            data['authorization']='revoked'
            db.execute('UPDATE profiles SET ciphertext=? WHERE id=?',(_seal(self.key,json.dumps(data).encode(),_aad(profile_id)),profile_id))

    def delete(self,profile_id):
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            self._check(db)
            return db.execute('DELETE FROM profiles WHERE id=?',(profile_id,)).rowcount==1

    def pilot(self,choice=None,*,confirmed=False):
        """Vault-wide policy. Existing installations retain their separate permissions."""
        aad=b'pg-autopilot-v1'
        with self._db() as db:
            if choice is not None:db.execute('BEGIN IMMEDIATE')
            self._check(db)
            if choice is None:
                row=db.execute("SELECT value FROM metadata WHERE name='autopilot'").fetchone()
                if row is None:return 'Custom'
                choice=_open(self.key,row[0],aad).decode('ascii')
            elif confirmed is not True:raise ValueError('Confirm the mode first')
            if choice not in ('Automatic','Assisted','Manual'):raise ValueError('Unknown mode')
            if confirmed is True:
                db.execute("INSERT OR REPLACE INTO metadata VALUES ('autopilot',?)",(_seal(self.key,choice.encode('ascii'),aad),))
            return choice

    def release_checks(self,enable=None,*,confirmed=False):
        aad=b'pg-release-watch-v1'
        with self._db() as db:
            if enable is not None:db.execute('BEGIN IMMEDIATE')
            self._check(db)
            if enable is None:
                row=db.execute("SELECT value FROM metadata WHERE name='release_watch'").fetchone()
                return bool(row and _open(self.key,row[0],aad)==b'on')
            if type(enable) is not bool or confirmed is not True:raise ValueError('Confirmation required')
            db.execute("INSERT OR REPLACE INTO metadata VALUES ('release_watch',?)",(_seal(self.key,b'on' if enable else b'off',aad),))
            return enable

    def options(self,choice=None):
        """The owner's run options as saved, or None. options.py checks them; they never grant a permission."""
        import json
        aad=b'pg-options-v1'
        with self._db() as db:
            if choice is not None:db.execute('BEGIN IMMEDIATE')
            self._check(db)
            if choice is not None:
                db.execute("INSERT OR REPLACE INTO metadata VALUES ('options',?)",(_seal(self.key,json.dumps(choice,sort_keys=True).encode(),aad),))
                return choice
            row=db.execute("SELECT value FROM metadata WHERE name='options'").fetchone()
            return json.loads(_open(self.key,row[0],aad)) if row else None

    def rotate(self,new_key):
        """Caller must securely persist the new key before rotation; retain old key for old backups."""
        _cipher(new_key)
        from .verification_attempts import require_rotation_safe
        require_rotation_safe(self.path.parent)
        if any((self.path.parent/name).exists() for name in ('exposures.vault','oauth.vault','screenshots.vault')):
            raise ValueError('Integrated multi-store data-key rotation not implemented; use passphrase rewrap')
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            self._check(db)
            for profile_id,ciphertext in db.execute('SELECT id,ciphertext FROM profiles').fetchall():
                plaintext=_open(self.key,ciphertext,_aad(profile_id))
                db.execute('UPDATE profiles SET ciphertext=? WHERE id=?',(_seal(new_key,plaintext,_aad(profile_id)),profile_id))
            watch=db.execute("SELECT value FROM metadata WHERE name='release_watch'").fetchone()
            if watch:
                aad=b'pg-release-watch-v1'
                db.execute("UPDATE metadata SET value=? WHERE name='release_watch'",(_seal(new_key,_open(self.key,watch[0],aad),aad),))
            policy=db.execute("SELECT value FROM metadata WHERE name='autopilot'").fetchone()
            if policy:
                aad=b'pg-autopilot-v1'
                db.execute("UPDATE metadata SET value=? WHERE name='autopilot'",(_seal(new_key,_open(self.key,policy[0],aad),aad),))
            chosen=db.execute("SELECT value FROM metadata WHERE name='options'").fetchone()
            if chosen:
                aad=b'pg-options-v1'
                db.execute("UPDATE metadata SET value=? WHERE name='options'",(_seal(new_key,_open(self.key,chosen[0],aad),aad),))
            db.execute("UPDATE metadata SET value=? WHERE name='key_check'",(_seal(new_key,b'vault-ready',CHECK_AAD),))
        self.key=new_key

    def backup(self,destination):
        """Create a consistent encrypted-profile database snapshot. Store its key separately."""
        destination=Path(destination)
        if destination.resolve()==self.path.resolve(): raise ValueError('Separate backup required')
        destination.parent.mkdir(parents=True,exist_ok=True)
        # Exclusive creation prevents overwriting existing backups.
        fd=os.open(destination,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        os.close(fd)
        try:
            with self._db() as source:
                self._check(source)
                target=sqlite3.connect(destination)
                try: source.backup(target)
                finally: target.close()
        except Exception:
            destination.unlink(missing_ok=True)
            raise
