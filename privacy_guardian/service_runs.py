"""Durable fenced aggregate review runs. No external effects or identity data."""
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime,timezone,timedelta
from pathlib import Path
from .removal import stamp
from .service_review import calculate,publish,credential_stamp
from .service_credentials import load
from .backup_set import regular,read_db
from .local_storage import connect_local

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
            db.execute("INSERT INTO runs VALUES (?,?,?,NULL,'running')",(i,t,stamp(now+timedelta(minutes=5))))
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
            publish(self.root,result)
            db.execute('UPDATE runs SET state=?,finished=? WHERE id=?',(result['status'],t,i))
    def summary(self):
        with self.db() as db:return {r['state']:r['n'] for r in db.execute('SELECT state,count(*) AS n FROM runs GROUP BY state')}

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
            result.update(status='unavailable',due_counts=None,review_counts=None)
    def guard():
        if result['status']=='ok' and credential_stamp(root)!=generation:
            raise ValueError('Credential changed before publication')
    ledger.finish(i,result,finished,guard=guard)
    return result
