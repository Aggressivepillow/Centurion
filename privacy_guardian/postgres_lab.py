"""Isolated synthetic PostgreSQL queue pilot. No identity, vault or external actions.

A single control row serializes transitions in this small deployment. Server time
and lease tokens fence late workers. No transport or production migration.
"""
import re
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime,timezone,timedelta

SCHEMA_VERSION=4
KINDS={'verification','followup','recurrence_check','mail_review'}
SCHEMA=(
"""CREATE SCHEMA IF NOT EXISTS guardian_lab""",
"""CREATE TABLE IF NOT EXISTS guardian_lab.control (
    id integer PRIMARY KEY CHECK(id=1), paused boolean NOT NULL DEFAULT false)""",
"""INSERT INTO guardian_lab.control(id) VALUES (1) ON CONFLICT DO NOTHING""",
"""CREATE TABLE IF NOT EXISTS guardian_lab.tasks (
    id uuid PRIMARY KEY, job_key text UNIQUE NOT NULL,
    broker_id text NOT NULL, case_id text NOT NULL,
    kind text NOT NULL CHECK(kind IN ('verification','followup','recurrence_check','mail_review')),
    state text NOT NULL CHECK(state IN ('queued','running','completed','manual_required')),
    due timestamptz NOT NULL, attempts integer NOT NULL DEFAULT 0,
    max_attempts integer NOT NULL CHECK(max_attempts BETWEEN 1 AND 8),
    lease_token uuid, lease_until timestamptz,
    CHECK(attempts BETWEEN 0 AND max_attempts),
    CHECK((state='running' AND lease_token IS NOT NULL AND lease_until IS NOT NULL)
       OR (state<>'running' AND lease_token IS NULL AND lease_until IS NULL)))""",
"""CREATE UNIQUE INDEX IF NOT EXISTS one_running_per_broker ON guardian_lab.tasks(broker_id) WHERE state='running'""",
"""CREATE INDEX IF NOT EXISTS tasks_due ON guardian_lab.tasks(state,due,id)""",
"""CREATE TABLE IF NOT EXISTS guardian_lab.broker_limits (
    broker_id text PRIMARY KEY,next_allowed timestamptz NOT NULL)""",
"""CREATE TABLE IF NOT EXISTS guardian_lab.events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, task_id uuid NOT NULL REFERENCES guardian_lab.tasks(id),
    event text NOT NULL CHECK(event IN ('enqueued','claimed','lease_expired','completed','retry','manual_required')),
    occurred timestamptz NOT NULL DEFAULT clock_timestamp())""",
)
OUTBOX_SCHEMA=(
"""CREATE TABLE guardian_lab.outbox (
    id uuid PRIMARY KEY, effect_key text UNIQUE NOT NULL, task_id uuid NOT NULL REFERENCES guardian_lab.tasks(id),
    state text NOT NULL CHECK(state IN ('approved','dispatching','accepted','uncertain','cancelled')),
    approved_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    dispatch_token uuid, dispatch_until timestamptz,
    CHECK((state='dispatching' AND dispatch_token IS NOT NULL AND dispatch_until IS NOT NULL)
       OR (state<>'dispatching' AND dispatch_token IS NULL AND dispatch_until IS NULL)))""",
"""CREATE TABLE guardian_lab.outbox_events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, outbox_id uuid NOT NULL REFERENCES guardian_lab.outbox(id),
    event text NOT NULL CHECK(event IN ('approved','dispatching','accepted','uncertain','cancelled')),
    occurred timestamptz NOT NULL DEFAULT clock_timestamp())""",
)
SUBJECT_SCHEMA=(
"""CREATE TABLE guardian_lab.subject_logins (
    login_name name PRIMARY KEY, subject_id uuid UNIQUE NOT NULL,
    active boolean NOT NULL DEFAULT true)""",
"""CREATE TABLE guardian_lab.subject_records (
    id uuid PRIMARY KEY, subject_id uuid NOT NULL REFERENCES guardian_lab.subject_logins(subject_id),
    revision integer NOT NULL CHECK(revision BETWEEN 1 AND 2147483647),
    ciphertext bytea NOT NULL CHECK(octet_length(ciphertext) BETWEEN 32 AND 8192),
    updated timestamptz NOT NULL DEFAULT clock_timestamp())""",
"""CREATE INDEX subject_records_subject ON guardian_lab.subject_records(subject_id)""",
"""ALTER TABLE guardian_lab.subject_logins ENABLE ROW LEVEL SECURITY""",
"""ALTER TABLE guardian_lab.subject_logins FORCE ROW LEVEL SECURITY""",
"""CREATE POLICY own_active_login ON guardian_lab.subject_logins FOR SELECT
    USING (login_name=session_user AND active)""",
"""ALTER TABLE guardian_lab.subject_records ENABLE ROW LEVEL SECURITY""",
"""ALTER TABLE guardian_lab.subject_records FORCE ROW LEVEL SECURITY""",
"""CREATE POLICY own_active_records ON guardian_lab.subject_records
    USING (EXISTS(SELECT 1 FROM guardian_lab.subject_logins s
        WHERE s.login_name=session_user AND s.active AND s.subject_id=subject_records.subject_id))
    WITH CHECK (EXISTS(SELECT 1 FROM guardian_lab.subject_logins s
        WHERE s.login_name=session_user AND s.active AND s.subject_id=subject_records.subject_id))""",
)
def validate(job_key,broker_id,case_id,kind,due,max_attempts):
    # Require visibly synthetic identifiers; do not accept arbitrary URLs or PII.
    for value in (job_key,broker_id,case_id):
        if not isinstance(value,str) or not re.fullmatch(r'synthetic-[a-z0-9_-]{1,100}',value):
            raise ValueError('Synthetic identifiers only')
    if kind not in KINDS or type(max_attempts) is not int or not 1<=max_attempts<=8:
        raise ValueError('Invalid task policy')
    if not isinstance(due,datetime) or due.tzinfo is None or due.utcoffset() is None:
        raise ValueError('Timezone-aware due date required')

@dataclass(frozen=True)
class Lease:
    task_id: uuid.UUID
    token: uuid.UUID
    broker_id: str
    case_id: str
    kind: str
    attempts: int

class Queue:
    def __init__(self,dsn,*,synthetic_confirmed=False):
        if synthetic_confirmed is not True:raise ValueError('Explicit synthetic-only confirmation required')
        if not isinstance(dsn,str) or not dsn:raise ValueError('Database connection required')
        self._dsn=dsn
    @contextmanager
    def db(self):
        import psycopg
        from psycopg.rows import dict_row
        with psycopg.connect(self._dsn,row_factory=dict_row,connect_timeout=5) as conn:
            if conn.execute('SELECT current_database() AS name').fetchone()['name']!='pg_guardian_lab':
                raise ValueError('Dedicated pg_guardian_lab database required')
            conn.execute("SET LOCAL statement_timeout='10s'")
            conn.execute("SET LOCAL lock_timeout='5s'")
            yield conn
    def initialize(self):
        with self.db() as db:
            # Serialize concurrent initializers with an application-specific advisory lock.
            db.execute('SELECT pg_advisory_xact_lock(734510842)')
            db.execute('CREATE SCHEMA IF NOT EXISTS guardian_lab')
            db.execute('CREATE TABLE IF NOT EXISTS guardian_lab.schema_version (id integer PRIMARY KEY CHECK(id=1), version integer NOT NULL CHECK(version>=0))')
            db.execute('INSERT INTO guardian_lab.schema_version VALUES (1,0) ON CONFLICT DO NOTHING')
            version=db.execute('SELECT version FROM guardian_lab.schema_version WHERE id=1 FOR UPDATE').fetchone()['version']
            if version>SCHEMA_VERSION:raise ValueError('Unsupported future schema version')
            if version==0:
                for sql in SCHEMA:db.execute(sql)
                db.execute('UPDATE guardian_lab.schema_version SET version=1 WHERE id=1')
                version=1
            if version==1:
                for sql in OUTBOX_SCHEMA:db.execute(sql)
                db.execute('UPDATE guardian_lab.schema_version SET version=2 WHERE id=1')
                version=2
            if version==2:
                for sql in SUBJECT_SCHEMA:db.execute(sql)
                db.execute('UPDATE guardian_lab.schema_version SET version=3 WHERE id=1')
                version=3
            if version==3:
                db.execute('ALTER TABLE guardian_lab.subject_logins ADD COLUMN key_check bytea CHECK(key_check IS NULL OR octet_length(key_check) BETWEEN 32 AND 128)')
                db.execute('UPDATE guardian_lab.schema_version SET version=4 WHERE id=1')
    def locked(self,db):
        row=db.execute('SELECT version FROM guardian_lab.schema_version WHERE id=1').fetchone()
        if not row or row['version']!=SCHEMA_VERSION:raise ValueError('Unsupported schema version; run authorized migration')
        row=db.execute('SELECT paused FROM guardian_lab.control WHERE id=1 FOR UPDATE').fetchone()
        if row is None:raise ValueError('Queue not initialized')
        return row['paused']
    def event(self,db,i,event):
        db.execute('INSERT INTO guardian_lab.events(task_id,event) VALUES (%s,%s)',(i,event))
    def enqueue(self,job_key,broker_id,case_id,kind,due,max_attempts=4):
        validate(job_key,broker_id,case_id,kind,due,max_attempts)
        with self.db() as db:
            self.locked(db)
            row=db.execute('SELECT * FROM guardian_lab.tasks WHERE job_key=%s',(job_key,)).fetchone()
            if row:
                if (row['broker_id'],row['case_id'],row['kind'],row['max_attempts'])!=(broker_id,case_id,kind,max_attempts):
                    raise ValueError('Job key collision')
                return row['id']
            i=uuid.uuid4()
            db.execute("""INSERT INTO guardian_lab.tasks(id,job_key,broker_id,case_id,kind,state,due,max_attempts)
                         VALUES (%s,%s,%s,%s,%s,'queued',%s,%s)""",(i,job_key,broker_id,case_id,kind,due,max_attempts))
            self.event(db,i,'enqueued')
            return i
    def pause(self,value=True):
        if type(value) is not bool:raise ValueError('Boolean pause required')
        with self.db() as db:
            self.locked(db)
            db.execute('UPDATE guardian_lab.control SET paused=%s WHERE id=1',(value,))
    def claim(self,*,lease_seconds=120,broker_gap_seconds=60):
        if type(lease_seconds) is not int or not 1<=lease_seconds<=3600 or type(broker_gap_seconds) is not int or not 1<=broker_gap_seconds<=86400:
            raise ValueError('Invalid lease or throttle')
        with self.db() as db:
            paused=self.locked(db)
            now=db.execute('SELECT clock_timestamp() AS t').fetchone()['t']
            expired=db.execute("""UPDATE guardian_lab.tasks SET state=CASE WHEN attempts>=max_attempts THEN 'manual_required' ELSE 'queued' END,
                lease_token=NULL,lease_until=NULL WHERE state='running' AND lease_until<=%s RETURNING id""",(now,)).fetchall()
            for row in expired:self.event(db,row['id'],'lease_expired')
            if paused:return None
            row=db.execute("""SELECT t.* FROM guardian_lab.tasks t LEFT JOIN guardian_lab.broker_limits b USING(broker_id)
                WHERE t.state='queued' AND t.due<=%s AND t.attempts<t.max_attempts
                AND (b.next_allowed IS NULL OR b.next_allowed<=%s)
                AND NOT EXISTS(SELECT 1 FROM guardian_lab.tasks a WHERE a.broker_id=t.broker_id AND a.state='running')
                ORDER BY t.due,t.id LIMIT 1""",(now,now)).fetchone()
            if not row:return None
            token=uuid.uuid4()
            db.execute("""UPDATE guardian_lab.tasks SET state='running',attempts=attempts+1,lease_token=%s,lease_until=%s
                          WHERE id=%s""",(token,now+timedelta(seconds=lease_seconds),row['id']))
            db.execute("""INSERT INTO guardian_lab.broker_limits VALUES (%s,%s)
                          ON CONFLICT(broker_id) DO UPDATE SET next_allowed=excluded.next_allowed""",
                       (row['broker_id'],now+timedelta(seconds=broker_gap_seconds)))
            self.event(db,row['id'],'claimed')
            return Lease(row['id'],token,row['broker_id'],row['case_id'],row['kind'],row['attempts']+1)
    def finish(self,lease,outcome):
        if not isinstance(lease,Lease) or outcome not in ('completed','retry','manual_required'):raise ValueError('Invalid completion')
        with self.db() as db:
            self.locked(db)
            now=db.execute('SELECT clock_timestamp() AS t').fetchone()['t']
            row=db.execute("""SELECT * FROM guardian_lab.tasks WHERE id=%s AND state='running' AND lease_token=%s
                               AND lease_until>%s""",(lease.task_id,lease.token,now)).fetchone()
            if not row:raise ValueError('Expired or superseded lease')
            state=outcome;due=row['due']
            if outcome=='retry':
                state='manual_required' if row['attempts']>=row['max_attempts'] else 'queued'
                due=now+timedelta(seconds=min(3600,60*2**(row['attempts']-1)))
            db.execute('UPDATE guardian_lab.tasks SET state=%s,due=%s,lease_token=NULL,lease_until=NULL WHERE id=%s',(state,due,lease.task_id))
            self.event(db,lease.task_id,outcome)
            return state
    def status(self):
        with self.db() as db:
            paused=self.locked(db)
            return {'mode':'synthetic_postgres_only','paused':paused,
                    'counts':{r['state']:r['n'] for r in db.execute('SELECT state,count(*) AS n FROM guardian_lab.tasks GROUP BY state')},
                    'external_actions':0}
    def history(self,task_id):
        with self.db() as db:
            return [r['event'] for r in db.execute('SELECT event FROM guardian_lab.events WHERE task_id=%s ORDER BY id',(task_id,))]
