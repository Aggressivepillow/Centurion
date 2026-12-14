"""Persistent, simulated removal lifecycle. No network calls or real PII."""
import sqlite3
from datetime import datetime, timedelta, timezone
from contextlib import contextmanager

SCHEMA = '''
CREATE TABLE IF NOT EXISTS brokers (
 id TEXT PRIMARY KEY, name TEXT NOT NULL, interval_days INTEGER NOT NULL CHECK(interval_days > 0));
CREATE TABLE IF NOT EXISTS cases (
 broker_id TEXT PRIMARY KEY REFERENCES brokers(id), state TEXT NOT NULL,
 next_check TEXT NOT NULL, observed INTEGER NOT NULL CHECK(observed IN (0,1)));
CREATE TABLE IF NOT EXISTS events (
 id INTEGER PRIMARY KEY, broker_id TEXT NOT NULL REFERENCES brokers(id),
 event TEXT NOT NULL, occurred TEXT NOT NULL);
'''
BROKERS = [('demo-a','Example People Directory',30),('demo-b','Example Marketing Registry',7),('demo-c','Example Contact Index',30)]

def utcnow():
    return datetime.now(timezone.utc)

def stamp(dt):
    if dt.tzinfo is None:
        raise ValueError('Timezone required')
    return dt.astimezone(timezone.utc).isoformat(timespec='microseconds')

@contextmanager
def connect(path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    try:
        with db:
            yield db
    finally:
        db.close()

def initialize(path, now=None):
    now = stamp(now or utcnow())
    with connect(path) as db:
        db.executescript(SCHEMA)
        db.executemany('INSERT OR IGNORE INTO brokers VALUES (?,?,?)', BROKERS)
        db.executemany('INSERT OR IGNORE INTO cases VALUES (?,?,?,?)',
                       [(b[0],'pending_scan',now,int(i!=2)) for i,b in enumerate(BROKERS)])

def set_observation(path, broker_id, present, now=None):
    """Set a synthetic observation and queue an immediate recheck."""
    with connect(path) as db:
        result = db.execute('UPDATE cases SET observed=?, next_check=? WHERE broker_id=?',
                            (int(present),stamp(now or utcnow()),broker_id))
        if result.rowcount != 1:
            raise ValueError('Unknown demo broker')

def run_due(path, now=None):
    now = now or utcnow()
    count = 0
    with connect(path) as db:
        db.execute('BEGIN IMMEDIATE')
        rows = db.execute('SELECT cases.*, interval_days FROM cases JOIN brokers ON broker_id=brokers.id WHERE next_check<=? ORDER BY broker_id',(stamp(now),)).fetchall()
        for row in rows:
            old, present = row['state'], bool(row['observed'])
            if not present:
                new = 'simulated_verified_absent' if old in ('simulated_request','simulated_verified_absent','recurrence_detected') else 'simulated_no_match'
                event = new
                delay = row['interval_days']
            elif old == 'simulated_verified_absent':
                new = event = 'recurrence_detected'
                delay = 1
            elif old == 'simulated_request':
                new = 'simulated_request'
                event = 'simulated_followup_due'
                delay = 7
            else:
                new = event = 'simulated_request'
                delay = 7
            db.execute('UPDATE cases SET state=?, next_check=? WHERE broker_id=?',(new,stamp(now+timedelta(days=delay)),row['broker_id']))
            db.execute('INSERT INTO events(broker_id,event,occurred) VALUES (?,?,?)',(row['broker_id'],event,stamp(now)))
            count += 1
    return count

def snapshot(path):
    with connect(path) as db:
        rows = db.execute('SELECT name, broker_id, state, next_check FROM cases JOIN brokers ON broker_id=brokers.id ORDER BY name').fetchall()
        events = db.execute('SELECT broker_id,event,occurred FROM events ORDER BY id DESC LIMIT 50').fetchall()
        return {'mode':'synthetic-only','cases':[dict(r) for r in rows],'events':[dict(r) for r in events]}
