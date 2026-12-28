"""Durable fenced aggregate review runs. No external effects or identity data."""
import sqlite3
import json
import hashlib
import uuid
from contextlib import contextmanager,closing
from datetime import datetime,timezone,timedelta
from pathlib import Path
from .removal import stamp
from .service_review import calculate,publish,credential_stamp
from .service_credentials import load
from .backup_set import regular,read_db
from .local_storage import connect_local,checked_file

class Runs:
    def __init__(self,root):
        self.root=Path(root)
        if not self.root.is_dir():raise ValueError('Existing local directory required')
        self.path=self.root/'service-runs.db'
        if self.path.exists() or self.path.is_symlink():regular(self.path)
        with self.db() as db:
            db.executescript("""CREATE TABLE IF NOT EXISTS runs(
                id TEXT PRIMARY KEY, started TEXT NOT NULL, until_at TEXT NOT NULL,
                finished TEXT, state TEXT NOT NULL CHECK(state IN ('running','ok','unavailable','expired')));
                CREATE UNIQUE INDEX IF NOT EXISTS single_run ON runs(state) WHERE state='running';""")
            db.execute('BEGIN IMMEDIATE')
            if 'snapshot_digest' not in {r['name'] for r in db.execute('PRAGMA table_info(runs)')}:
                db.execute('ALTER TABLE runs ADD COLUMN snapshot_digest TEXT')
    @contextmanager
    def db(self):
        db=connect_local(self.path);db.row_factory=sqlite3.Row
        try:
            with db:yield db
        finally:db.close()
    def claim(self,now):
        t=stamp(now)
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            last=db.execute('SELECT max(CASE WHEN finished IS NOT NULL AND finished>started THEN finished ELSE started END) AS last FROM runs').fetchone()['last']
            if last and t<last:raise ValueError('Clock rollback')
            db.execute("UPDATE runs SET state='expired',finished=? WHERE state='running' AND until_at<=?",(t,t))
            if db.execute("SELECT 1 FROM runs WHERE state='running'").fetchone():return None
            # Bound retained aggregate metadata. No automatic catch-up or replay.
            db.execute("DELETE FROM runs WHERE state<>'running' AND finished<?",(stamp(now-timedelta(days=30)),))
            if db.execute('SELECT count(*) FROM runs').fetchone()[0]>=4096:raise ValueError('Review history capacity reached')
            i=str(uuid.uuid4())
            db.execute("INSERT INTO runs(id,started,until_at,finished,state) VALUES (?,?,?,NULL,'running')",(i,t,stamp(now+timedelta(minutes=5))))
            return i
    def finish(self,i,result,now,*,guard=None):
        if result['status'] not in ('ok','unavailable'):raise ValueError('Invalid aggregate outcome')
        t=stamp(now)
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute("SELECT started,until_at FROM runs WHERE id=? AND state='running'",(i,)).fetchone()
            if not row or not row['started']<=t<row['until_at']:raise ValueError('Expired or superseded run')
            # Publish only while holding the current lease transaction. A crash
            # between file replacement and commit can leave an unmatched run.
            if guard is not None:guard()
            snapshot=dict(result,run_id=i,finished_at=t)
            publish(self.root,snapshot)
            db.execute('UPDATE runs SET state=?,finished=?,snapshot_digest=? WHERE id=?',
                       (result['status'],t,snapshot_digest(snapshot),i))
    def summary(self):
        with self.db() as db:return {r['state']:r['n'] for r in db.execute('SELECT state,count(*) AS n FROM runs GROUP BY state')}

def snapshot_digest(snapshot):
    return hashlib.sha256(json.dumps(snapshot,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def publication_status(root,now=None):
    """Validate scheduled publication against the latest completed run, without writes.

    Only fixed status metadata is returned, not raw snapshot contents.
    """
    root=Path(root);now=now or datetime.now(timezone.utc)
    p=root/'service-review-status.json'
    if not p.exists() and not p.is_symlink():return {'publication':'not_recorded'}
    try:
        if checked_file(p).st_size>16384:raise ValueError('Oversized snapshot')
        with p.open('rb') as f:raw=f.read(16385)
        if len(raw)>16384:raise ValueError('Oversized snapshot')
        snapshot=json.loads(raw)
        if not isinstance(snapshot,dict) or snapshot.get('format')!='PG-SERVICE-REVIEW-1':raise ValueError('Invalid snapshot')
        run_id=snapshot.get('run_id')
        if not isinstance(run_id,str) or str(uuid.UUID(run_id))!=run_id:raise ValueError('Unbound snapshot')
        with closing(read_db(root/'service-runs.db')) as db:
            row=db.execute("SELECT id,state,started,finished,snapshot_digest FROM runs ORDER BY started DESC,rowid DESC LIMIT 1").fetchone()
        if not row or row[0]!=run_id or row[1] not in ('ok','unavailable') or row[1]!=snapshot.get('status') or row[3]!=snapshot.get('finished_at') or row[4]!=snapshot_digest(snapshot):
            raise ValueError('Uncommitted, superseded or changed snapshot')
        finished=datetime.fromisoformat(row[3])
        if now.tzinfo is None or finished.tzinfo is None or finished>now+timedelta(minutes=2):raise ValueError('Invalid publication time')
        if now-finished>timedelta(minutes=90):return {'publication':'stale'}
        result={'publication':'committed','status':row[1],'finished_at':stamp(finished)}
        health=snapshot.get('verification_health')
        if row[1]=='ok' and health is not None:
            allowed=('not_configured','current','unavailable')
            if (not isinstance(health,dict) or health.get('readiness') not in allowed
                or health.get('rehearsal') not in allowed or health.get('external_authorized') is not False):
                raise ValueError('Invalid verification health')
            result['verification_health']={k:health[k] for k in ('readiness','rehearsal','external_authorized')}
        return result
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,OverflowError):
        return {'publication':'unverified'}

def scheduled(root,*,backend=None,clock=lambda:datetime.now(timezone.utc)):
    ledger=Runs(root);now=clock();i=ledger.claim(now)
    if i is None:return {'status':'busy','due_counts':None}
    try:generation=credential_stamp(root)
    except Exception:generation=None
    result=calculate(root,now=now,backend=backend)
    finished=clock()
    if result['status']=='ok':
        try:
            if generation is None or credential_stamp(root)!=generation:raise ValueError('Credential changed')
            load(root,now=finished,backend=backend)
            if credential_stamp(root)!=generation:raise ValueError('Credential changed')
        except Exception:
            result.update(status='unavailable',due_counts=None,review_counts=None,verification_health=None)
    def guard():
        if result['status']=='ok' and credential_stamp(root)!=generation:
            raise ValueError('Credential changed before publication')
    ledger.finish(i,result,finished,guard=guard)
    if result['status']=='ok':
        try:
            from .vault import Vault
            from .autopilot import alerts
            from .popups import show
            root=Path(root)
            alerts(root,Vault(root/'identity.vault',load(root,now=finished,backend=backend)),lambda text:show(root,text))
        except Exception:pass  # Notification failures must not change a published run.
    return result
