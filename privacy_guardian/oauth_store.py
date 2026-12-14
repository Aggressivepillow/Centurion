"""Passphrase-unlocked OAuth cache. No unattended access or plaintext token files."""
import json
import sqlite3
import uuid
from pathlib import Path
from .local_storage import connect_local
from contextlib import contextmanager
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from .vault import _seal,_open

PROVIDERS={'gmail','outlook'}
MAX_CACHE=1024*1024

class OAuthStore:
    def __init__(self,root,vault):
        self.root=Path(root)
        self.vault=vault
        if self.root.resolve()!=vault.path.parent.resolve():
            raise ValueError('Cache must use the active vault directory')
        self.guard()
        self.path=self.root/'oauth.vault'
        self.key=HKDF(algorithm=hashes.SHA256(),length=32,salt=None,info=b'pg-oauth-cache-v1').derive(vault.key)
        with self.db() as db:
            db.execute('CREATE TABLE IF NOT EXISTS oauth_meta(id INTEGER PRIMARY KEY CHECK(id=1),payload BLOB NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS oauth_cache(provider TEXT PRIMARY KEY,revision TEXT NOT NULL,payload BLOB NOT NULL)')
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT payload FROM oauth_meta WHERE id=1').fetchone()
            if row is None:
                if db.execute('SELECT count(*) FROM oauth_cache').fetchone()[0]:raise ValueError('Missing cache metadata')
                db.execute('INSERT INTO oauth_meta VALUES (1,?)',(_seal(self.key,b'ready',b'pg-oauth-check-v1'),))
            else:self.check(db)
    def guard(self):
        self.vault.require_external_actions()
        # Check actual identity key against the vault, not simply the in-memory object.
        self.vault.list_profiles()
    @contextmanager
    def db(self):
        db=connect_local(self.path)
        try:
            with db:yield db
        finally:db.close()
    def check(self,db):
        row=db.execute('SELECT payload FROM oauth_meta WHERE id=1').fetchone()
        if row is None or _open(self.key,row[0],b'pg-oauth-check-v1')!=b'ready':raise ValueError('OAuth key mismatch')
    def aad(self,provider,revision):
        if provider not in PROVIDERS:raise ValueError('Unknown provider')
        return ('pg-oauth-v1:'+provider+':'+revision).encode('ascii')
    def read(self,provider):
        self.guard()
        if provider not in PROVIDERS:raise ValueError('Unknown provider')
        with self.db() as db:
            self.check(db)
            row=db.execute('SELECT revision,payload FROM oauth_cache WHERE provider=?',(provider,)).fetchone()
            if not row:return None
            return row[0],json.loads(_open(self.key,row[1],self.aad(provider,row[0])))
    def write(self,provider,data,*,expected=None):
        self.guard()
        if not isinstance(data,dict):raise ValueError('Invalid cache')
        raw=json.dumps(data,ensure_ascii=False).encode()
        if len(raw)>MAX_CACHE:raise ValueError('Cache too large')
        revision=str(uuid.uuid4())
        payload=_seal(self.key,raw,self.aad(provider,revision))
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            self.check(db)
            row=db.execute('SELECT revision FROM oauth_cache WHERE provider=?',(provider,)).fetchone()
            if (row[0] if row else None)!=expected:raise ValueError('Cache changed; reconnect or retry review')
            db.execute('INSERT INTO oauth_cache VALUES (?,?,?) ON CONFLICT(provider) DO UPDATE SET revision=excluded.revision,payload=excluded.payload',(provider,revision,payload))
        return revision
    def disconnect(self,provider):
        self.guard()
        if provider not in PROVIDERS:raise ValueError('Unknown provider')
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            self.check(db)
            db.execute('DELETE FROM oauth_cache WHERE provider=?',(provider,))
    def status(self):
        self.guard()
        with self.db() as db:
            self.check(db)
            known={r[0] for r in db.execute('SELECT provider FROM oauth_cache')}
        return {p:p in known for p in sorted(PROVIDERS)}
