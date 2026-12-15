"""Offline rekey of fully attributable attempt history; no network effects."""
from contextlib import closing
from pathlib import Path
import json
from .backup_set import read_db
from .local_storage import connect_local
from .verification_attempts import validate_snapshot
from .vault import _open
from .exposure import aad,listing_url
from .rotation import derive
from .registry import Broker
from .verification_worker import keys

NAME='verification-attempts.db'

def mapped_rows(root,old,new):
    root=Path(root)
    validate_snapshot(root/NAME)
    with closing(read_db(root/NAME)) as db:
        rows=db.execute('SELECT id,listing_key,broker_key,started,expires,finished,outcome FROM attempts ORDER BY id').fetchall()
        clock=db.execute('SELECT id,latest FROM attempt_clock').fetchall()
    if not rows:return rows,clock
    if not (root/'exposures.vault').is_file():raise ValueError('Unmatched attempt history: exposure store required')
    with closing(read_db(root/'registry.db')) as db:
        brokers={i:Broker(**json.loads(raw)) for i,raw in db.execute('SELECT id,payload FROM broker_registry')}
    mapping={}
    k=derive(old,b'pg-exposure-data-v1')
    with closing(read_db(root/'exposures.vault')) as db:
        for i,raw in db.execute('SELECT id,payload FROM exposures'):
            data=json.loads(_open(k,raw,aad(i)))
            b=brokers.get(data['broker_id'])
            if b is None:continue
            b.validate()
            listing_url(data['url'],b)
            prior=keys(old,data['profile_id'],i,b)
            current=keys(new,data['profile_id'],i,b)
            if prior in mapping and mapping[prior]!=current:raise ValueError('Ambiguous attempt mapping')
            mapping[prior]=current
    result=[]
    for i,l,b,*tail in rows:
        pair=mapping.get((l,b))
        if pair is None:raise ValueError('Unmatched attempt history; retain source and reconcile before migration')
        result.append((i,*pair,*tail))
    return result,clock

def rekey(source,dest,old,new):
    expected,clock=mapped_rows(source,old,new)
    with closing(connect_local(Path(dest)/NAME)) as db,db:
        db.execute('BEGIN IMMEDIATE')
        # Replace rows as a set to avoid transient uniqueness conflicts.
        db.execute('DELETE FROM attempts')
        db.executemany('INSERT INTO attempts(id,listing_key,broker_key,started,expires,finished,outcome) VALUES (?,?,?,?,?,?,?)',expected)
        if db.execute('SELECT id,latest FROM attempt_clock').fetchall()!=clock:
            raise ValueError('Attempt clock changed')
    compare(source,dest,old,new)
    return len(expected)

def compare(source,dest,old,new):
    expected,clock=mapped_rows(source,old,new)
    path=Path(dest)/NAME
    validate_snapshot(path)
    with closing(read_db(path)) as db:
        actual=db.execute('SELECT id,listing_key,broker_key,started,expires,finished,outcome FROM attempts ORDER BY id').fetchall()
        actual_clock=db.execute('SELECT id,latest FROM attempt_clock').fetchall()
    if actual!=expected or actual_clock!=clock:raise ValueError('Migrated attempt history differs')
    return len(actual)
