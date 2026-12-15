"""Local durable attempt reservation; no network or evidence mutations."""
import re
import uuid
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path
from .local_storage import connect_local
from .removal import stamp

OUTCOMES=frozenset(('reachable_status_only','not_found_status_hint','redirect_not_followed',
    'access_blocked_or_limited','head_not_supported','inconclusive_status','network_unavailable','cancelled'))
SCHEMA="""CREATE TABLE IF NOT EXISTS attempts(
    id TEXT PRIMARY KEY, listing_key TEXT NOT NULL, broker_key TEXT NOT NULL,
    started TEXT NOT NULL, expires TEXT NOT NULL, finished TEXT, outcome TEXT);
CREATE INDEX IF NOT EXISTS attempts_listing ON attempts(listing_key,started);
CREATE INDEX IF NOT EXISTS attempts_broker ON attempts(broker_key,started);
CREATE UNIQUE INDEX IF NOT EXISTS active_broker ON attempts(broker_key) WHERE outcome IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS active_listing ON attempts(listing_key) WHERE outcome IS NULL;
CREATE TABLE IF NOT EXISTS attempt_clock(id INTEGER PRIMARY KEY CHECK(id=1), latest TEXT NOT NULL);"""

def opaque(value):
    if not isinstance(value,str) or not re.fullmatch('[0-9a-f]{64}',value):
        raise ValueError('Opaque keyed digest required')
    return value

def require_rotation_safe(root):
    """Opaque prior-key attempt digests cannot be reconstructed for rotation."""
    from .controls import present
    if any(present(root,'verification-attempts.db'+suffix) for suffix in ('','-wal','-shm','-journal')):
        raise ValueError('Verification attempt history requires migration support before data-key rotation; retain the ledger')

def validate_snapshot(path):
    """Read-only structural and lifecycle validation, not proof of provenance."""
    from contextlib import closing
    from datetime import datetime
    def checked_time(value):
        t=datetime.fromisoformat(value)
        if stamp(t)!=value:raise ValueError('Noncanonical attempt timestamp')
        return t
    with closing(connect_local(path,readonly=True)) as db:
        if db.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:
            raise ValueError('Attempt ledger integrity failure')
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if tables!={'attempts','attempt_clock'}:raise ValueError('Unexpected attempt schema')
        clocks=db.execute('SELECT id,latest FROM attempt_clock').fetchall()
        if len(clocks)>1 or (clocks and clocks[0][0]!=1):raise ValueError('Invalid attempt clock')
        latest=checked_time(clocks[0][1]) if clocks else None
        count=0;active_listings=set();active_brokers=set()
        for i,l,b,started,expires,finished,outcome in db.execute('SELECT id,listing_key,broker_key,started,expires,finished,outcome FROM attempts'):
            count+=1
            if count>100000 or str(uuid.UUID(i))!=i:raise ValueError('Invalid attempt record')
            opaque(l);opaque(b)
            s=checked_time(started);e=checked_time(expires)
            if latest is None or s>latest or e!=s+timedelta(minutes=2):raise ValueError('Invalid attempt interval')
            if outcome is None:
                if finished is not None or l in active_listings or b in active_brokers:raise ValueError('Invalid active reservation')
                active_listings.add(l);active_brokers.add(b)
            else:
                if outcome not in OUTCOMES|{'interrupted'}:raise ValueError('Invalid attempt outcome')
                end=checked_time(finished)
                if not s<=end<=latest or (outcome=='interrupted' and end<e) or (outcome!='interrupted' and end>=e):
                    raise ValueError('Invalid attempt completion')
        return count

class Attempts:
    def __init__(self,root):
        self.path=Path(root)/'verification-attempts.db'
        with self.db() as db:db.executescript(SCHEMA)

    @contextmanager
    def db(self):
        db=connect_local(self.path)
        try:
            with db:yield db
        finally:db.close()

    @staticmethod
    def advance(db,now):
        t=stamp(now)
        row=db.execute('SELECT latest FROM attempt_clock WHERE id=1').fetchone()
        if row and t<row[0]:raise ValueError('Clock rollback')
        db.execute('INSERT INTO attempt_clock VALUES (1,?) ON CONFLICT(id) DO UPDATE SET latest=excluded.latest',(t,))
        db.execute("UPDATE attempts SET outcome='interrupted',finished=? WHERE outcome IS NULL AND expires<=?",(t,t))
        return t

    def reserve(self,listing_key,broker_key,*,now,interval_days):
        opaque(listing_key);opaque(broker_key)
        if type(interval_days) is not int or not 7<=interval_days<=90:
            raise ValueError('Invalid interval')
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            t=self.advance(db,now)
            # Interrupted or cancelled reservations consume the interval too.
            if db.execute('SELECT 1 FROM attempts WHERE listing_key=? AND (outcome IS NULL OR started>?)',
                          (listing_key,stamp(now-timedelta(days=interval_days)))).fetchone():return None
            if db.execute('SELECT 1 FROM attempts WHERE broker_key=? AND (outcome IS NULL OR started>?)',
                          (broker_key,stamp(now-timedelta(hours=1)))).fetchone():return None
            db.execute('DELETE FROM attempts WHERE outcome IS NOT NULL AND finished<?',(stamp(now-timedelta(days=180)),))
            if db.execute('SELECT count(*) FROM attempts').fetchone()[0]>=100000:
                raise ValueError('Attempt history capacity reached')
            i=str(uuid.uuid4())
            db.execute('INSERT INTO attempts(id,listing_key,broker_key,started,expires) VALUES (?,?,?,?,?)',
                       (i,listing_key,broker_key,t,stamp(now+timedelta(minutes=2))))
            return i

    def finish(self,i,outcome,*,now):
        if outcome not in OUTCOMES:raise ValueError('Invalid hint outcome')
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            t=self.advance(db,now)
            changed=db.execute('UPDATE attempts SET outcome=?,finished=? WHERE id=? AND outcome IS NULL AND started<=? AND expires>?',
                               (outcome,t,i,t,t)).rowcount
        # Commit expired-reservation recovery even when completion is rejected.
        if changed!=1:raise ValueError('Expired or superseded reservation')
        return outcome

    def require_active(self,i,listing_key,broker_key,*,now):
        opaque(listing_key);opaque(broker_key)
        t=stamp(now)
        with self.db() as db:
            row=db.execute('SELECT latest FROM attempt_clock WHERE id=1').fetchone()
            if not row or t<row[0]:raise ValueError('Clock rollback or missing clock')
            active=db.execute('SELECT 1 FROM attempts WHERE id=? AND listing_key=? AND broker_key=? AND outcome IS NULL AND started<=? AND expires>?',
                              (i,listing_key,broker_key,t,t)).fetchone()
            if not active:raise ValueError('Reservation unavailable')

    def last_attempt(self,listing_key):
        from datetime import datetime
        opaque(listing_key)
        with self.db() as db:
            row=db.execute('SELECT max(started) FROM attempts WHERE listing_key=?',(listing_key,)).fetchone()
        return datetime.fromisoformat(row[0]) if row[0] else None

    def summary(self):
        with self.db() as db:
            return dict(db.execute("SELECT coalesce(outcome,'reserved'),count(*) FROM attempts GROUP BY outcome"))
