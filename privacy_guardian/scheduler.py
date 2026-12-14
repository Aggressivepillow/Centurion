"""Persistent local task queue with bounded retries and expiring lease tokens."""
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime,timedelta,timezone
from pathlib import Path
from dataclasses import dataclass
from .removal import stamp

KINDS={'verification','followup','recurrence_check','mail_review'}
SCHEMA="""
CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY, job_key TEXT UNIQUE NOT NULL,
    broker_id TEXT NOT NULL, case_id TEXT NOT NULL, kind TEXT NOT NULL, state TEXT NOT NULL,
    due TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, max_attempts INTEGER NOT NULL,
    lease_token TEXT, lease_until TEXT, result TEXT);
CREATE INDEX IF NOT EXISTS tasks_due ON tasks(state,due);
CREATE TABLE IF NOT EXISTS controls(name TEXT PRIMARY KEY,value INTEGER NOT NULL);
INSERT OR IGNORE INTO controls VALUES ('paused',0);
CREATE TABLE IF NOT EXISTS broker_limits(broker_id TEXT PRIMARY KEY,next_allowed TEXT NOT NULL);
"""

def now_utc():
    return datetime.now(timezone.utc)

@dataclass(frozen=True)
class Lease:
    task_id: str
    token: str
    broker_id: str
    case_id: str
    kind: str
    attempts: int

class Scheduler:
    def __init__(self,path):
        self.path=Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.db() as db: db.executescript(SCHEMA)
    @contextmanager
    def db(self):
        db=sqlite3.connect(self.path,timeout=10)
        db.row_factory=sqlite3.Row
        try:
            with db: yield db
        finally: db.close()
    def enqueue(self,job_key,broker_id,case_id,kind,due,max_attempts=4):
        # Only opaque IDs and operational metadata; no message bodies, URLs or identity data.
        for v in (job_key,broker_id,case_id):
            if not isinstance(v,str) or not v or len(v)>200 or not all(c.isascii() and (c.isalnum() or c in '-_:') for c in v):
                raise ValueError('Expected opaque identifier')
        if kind not in KINDS or type(max_attempts) is not int or not 1<=max_attempts<=8:
            raise ValueError('Invalid task policy')
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT * FROM tasks WHERE job_key=?',(job_key,)).fetchone()
            if row:
                if (row['broker_id'],row['case_id'],row['kind'])!=(broker_id,case_id,kind):
                    raise ValueError('Job key collision')
                return row['id']
            task_id=str(uuid.uuid4())
            db.execute('INSERT INTO tasks(id,job_key,broker_id,case_id,kind,state,due,max_attempts) VALUES (?,?,?,?,?,?,?,?)',
                       (task_id,job_key,broker_id,case_id,kind,'queued',stamp(due),max_attempts))
            return task_id
    def pause(self,paused=True):
        with self.db() as db: db.execute("UPDATE controls SET value=? WHERE name='paused'",(int(paused),))
    def claim(self,now=None,lease_seconds=120,broker_gap_seconds=60):
        now=now or now_utc()
        if not 1<=lease_seconds<=3600 or not 1<=broker_gap_seconds<=86400:
            raise ValueError('Invalid lease or throttle')
        t=stamp(now)
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute("""UPDATE tasks SET state=CASE WHEN attempts>=max_attempts THEN 'manual_required' ELSE 'queued' END,
                result='lease_expired',lease_token=NULL,lease_until=NULL
                WHERE state='running' AND lease_until<=?""",(t,))
            if db.execute("SELECT value FROM controls WHERE name='paused'").fetchone()[0]: return None
            row=db.execute("""SELECT tasks.* FROM tasks LEFT JOIN broker_limits USING(broker_id)
                WHERE state='queued' AND due<=? AND attempts<max_attempts
                AND (next_allowed IS NULL OR next_allowed<=?)
                AND NOT EXISTS (SELECT 1 FROM tasks AS active WHERE active.broker_id=tasks.broker_id AND active.state='running')
                ORDER BY due,id LIMIT 1""",(t,t)).fetchone()
            if row is None: return None
            token=str(uuid.uuid4())
            db.execute("UPDATE tasks SET state='running',lease_token=?,lease_until=?,attempts=attempts+1 WHERE id=?",
                       (token,stamp(now+timedelta(seconds=lease_seconds)),row['id']))
            db.execute('INSERT INTO broker_limits VALUES (?,?) ON CONFLICT(broker_id) DO UPDATE SET next_allowed=excluded.next_allowed',
                       (row['broker_id'],stamp(now+timedelta(seconds=broker_gap_seconds))))
            return Lease(row['id'],token,row['broker_id'],row['case_id'],row['kind'],row['attempts']+1)
    def finish(self,lease,outcome,now=None):
        now=now or now_utc()
        if outcome not in ('completed','retry','manual_required'): raise ValueError('Invalid outcome')
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute("SELECT * FROM tasks WHERE id=? AND state='running' AND lease_token=? AND lease_until>?",
                           (lease.task_id,lease.token,stamp(now))).fetchone()
            if row is None: raise ValueError('Expired or superseded lease')
            state=outcome
            due=row['due']
            if outcome=='retry':
                state='manual_required' if row['attempts']>=row['max_attempts'] else 'queued'
                due=stamp(now+timedelta(seconds=min(3600,60*2**(row['attempts']-1))))
            db.execute('UPDATE tasks SET state=?,due=?,lease_token=NULL,lease_until=NULL,result=? WHERE id=?',
                       (state,due,outcome,lease.task_id))
            return state
    def status(self):
        with self.db() as db:
            return {'paused':bool(db.execute("SELECT value FROM controls WHERE name='paused'").fetchone()[0]),
                    'counts':{r['state']:r['n'] for r in db.execute('SELECT state,count(*) AS n FROM tasks GROUP BY state')}}
    def manual_queue(self):
        with self.db() as db:
            return [dict(r) for r in db.execute("SELECT id,broker_id,case_id,kind,attempts,result FROM tasks WHERE state='manual_required' ORDER BY id")]
