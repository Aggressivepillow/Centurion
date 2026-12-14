"""Offline synthetic-only rehearsal from the existing SQLite vault format.

Only a specifically named fixture source with exact synthetic fields is accepted.
No production profiles, authorization transfer, or database cutover.
"""
import hmac
import json
import uuid
from contextlib import closing
from pathlib import Path
from .backup_set import digest,read_db
from .vault import _open,_seal,_aad,CHECK_AAD
from .postgres_subjects import payload,aad

SOURCE='synthetic-source.vault'
MAX_RECORDS=1000

def fingerprint(path):
    path=Path(path)
    if path.name!=SOURCE or path.is_symlink() or not path.is_file():raise ValueError('Dedicated synthetic fixture source required')
    if path.stat().st_size>32*1024*1024:raise ValueError('Fixture too large')
    for suffix in ('-wal','-shm','-journal'):
        p=path.with_name(path.name+suffix)
        if p.exists() or p.is_symlink():raise ValueError('Close source processes and resolve SQLite sidecars')
    return digest(path)

def inspect_source(path,key,*,confirmed=False):
    if confirmed is not True:raise ValueError('Explicit offline synthetic rehearsal approval required')
    path=Path(path);prior=fingerprint(path)
    records={}
    with closing(read_db(path)) as db:
        if db.execute('PRAGMA quick_check').fetchall()!=[('ok',)]:raise ValueError('Source integrity check failed')
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if tables!={'metadata','profiles'}:raise ValueError('Unexpected fixture schema')
        row=db.execute("SELECT value FROM metadata WHERE name='key_check'").fetchone()
        if not row or _open(key,row[0],CHECK_AAD)!=b'vault-ready':raise ValueError('Source key mismatch')
        rows=db.execute('SELECT id,ciphertext FROM profiles ORDER BY id LIMIT ?',(MAX_RECORDS+1,)).fetchall()
        if not 1<=len(rows)<=MAX_RECORDS:raise ValueError('Fixture record count outside bounds')
        for ident,blob in rows:
            i=uuid.UUID(ident)
            if str(i)!=ident:raise ValueError('Noncanonical fixture ID')
            data=json.loads(_open(key,blob,_aad(ident)))
            if set(data)!={'attributes','authorization'} or data['authorization']!='self' or set(data['attributes'])!={'legal_name'}:
                raise ValueError('Only active self synthetic labels may be rehearsed')
            value={'label':data['attributes']['legal_name'],'state':'planned'}
            payload(value);records[i]=value
    if fingerprint(path)!=prior:raise ValueError('Source changed during inspection')
    return prior,records

def rehearse(path,source_key,store,*,confirmed=False):
    if confirmed is not True:raise ValueError('Explicit offline synthetic rehearsal approval required')
    if not isinstance(source_key,bytes) or len(source_key)!=32:raise ValueError('Invalid source key')
    if hmac.compare_digest(source_key,store._key):raise ValueError('Separate destination key required')
    prior,records=inspect_source(path,source_key,confirmed=True)
    with store.q.db() as db:
        subject=store.subject(db)
        store.lock_subject(db,subject)
        rows=db.execute('SELECT id,revision,ciphertext FROM guardian_lab.subject_records ORDER BY id LIMIT %s',(MAX_RECORDS+1,)).fetchall()
        if rows:
            existing={r['id']:store.decode(subject,r) for r in rows}
            expected={i:{'id':i,'revision':1,'value':v} for i,v in records.items()}
            if existing!=expected:raise ValueError('Destination not empty or exact prior rehearsal; no overwrite')
            mode='already_rehearsed'
        else:
            for i,value in records.items():
                blob=_seal(store._key,payload(value),aad(subject,i,1))
                db.execute('INSERT INTO guardian_lab.subject_records(id,subject_id,revision,ciphertext) VALUES (%s,%s,1,%s)',(i,subject,blob))
            mode='rehearsed'
        verified={r['id']:store.decode(subject,r) for r in db.execute('SELECT id,revision,ciphertext FROM guardian_lab.subject_records ORDER BY id LIMIT %s',(MAX_RECORDS+1,))}
        if verified!={i:{'id':i,'revision':1,'value':v} for i,v in records.items()}:
            raise ValueError('Destination verification failed')
        if fingerprint(path)!=prior:raise ValueError('Source changed during rehearsal')
        if store.subject(db)!=subject:raise ValueError('Subject authorization changed')
    return {'mode':mode,'records_verified':len(records),'source_unchanged_at_check':True,
            'production_migration':False,'cutover_authorized':False,'external_actions':0}
