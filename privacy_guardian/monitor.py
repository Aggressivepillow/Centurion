"""Locked, local reminder snapshots. No vault unlock, network calls or ledger writes."""
import argparse
import json
import os
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime,timezone,timedelta
from pathlib import Path
from .removal import stamp
from .controls import paused
from .local_storage import connect_local,checked_file
from .review_lock import exclusive,ReviewBusy
from .data_location import data_root

MAX_STATUS_BYTES=8192
STALE_AFTER=timedelta(minutes=90)
URGENT=('reserved','followup_reserved','delivery_uncertain','manual_review','recurrence')

def count(root,name,sql,params):
    p=root/name
    if p.is_symlink():raise ValueError('Unsafe ledger path')
    if not p.exists():return None
    if not p.is_file():raise ValueError('Invalid ledger path')
    with closing(connect_local(p,readonly=True)) as db:
        db.execute('PRAGMA query_only=ON')
        return db.execute(sql,params).fetchone()[0]

def status(root,now=None):
    root=Path(root)
    t=stamp(now or datetime.now(timezone.utc))
    manual=count(root,'operations.db','SELECT count(*) FROM tracked WHERE due<=?',(t,))
    delivery=count(root,'delivery.db','SELECT count(*) FROM delivery WHERE state IN (?,?,?,?,?) OR next_review<=?',(*URGENT,t))
    return {'mode':'local_review_only','manual_due':manual,'delivery_review':delivery,
            'total':manual+delivery if manual is not None and delivery is not None else None,
            'ledger_status':'available' if manual is not None and delivery is not None else 'not_initialized',
            'external_actions_paused':paused(root),
            'inspection_recovery':(root/'RECOVERY_REVIEW_REQUIRED').exists() or (root/'RECOVERY_REVIEW_REQUIRED').is_symlink(),
            'encrypted_reviews':'locked_not_checked','authorization_checked':False}

def write_status(root,now=None):
    root=Path(root);root.mkdir(mode=0o700,parents=True,exist_ok=True)
    try:
        with exclusive(root,'locked'):return _write_status(root,now)
    except ReviewBusy:return {'mode':'local_review_only','status':'busy','total':None}

def _write_status(root,now):
    now=now or datetime.now(timezone.utc)
    try:
        data=status(root,now)
        data['status']='ok' if data['ledger_status']=='available' else 'not_initialized'
    except (OSError,ValueError,sqlite3.Error):
        data={'mode':'local_review_only','status':'unavailable','manual_due':None,'delivery_review':None,'total':None,
              'ledger_status':'unavailable','external_actions_paused':paused(root),
              'inspection_recovery':(root/'RECOVERY_REVIEW_REQUIRED').exists() or (root/'RECOVERY_REVIEW_REQUIRED').is_symlink(),
              'encrypted_reviews':'locked_not_checked','authorization_checked':False}
    data['format']='PG-LOCKED-MONITOR-1'
    data['checked_at']=stamp(now)
    prior=read_status(root,now)
    # Compare only two successful recent snapshots, with strict chronology.
    # Net aggregate change is not a count of newly created or resolved tasks.
    data['change']=None
    if data['status']=='ok' and prior.get('freshness')=='recent' and prior.get('status')=='ok' and prior['checked_at']<data['checked_at']:
        data['change']={'previous_checked_at':prior['checked_at'],
                        **{k:data[k]-prior[k] for k in ('manual_due','delivery_review','total')}}
    fd,name=tempfile.mkstemp(prefix='review-',suffix='.tmp',dir=root)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(data,f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(name,root/'review-status.json')
    finally:
        Path(name).unlink(missing_ok=True)
    return data

def read_status(root,now=None):
    p=Path(root)/'review-status.json'
    if not p.exists() and not p.is_symlink():return {'freshness':'not_recorded'}
    now=now or datetime.now(timezone.utc)
    try:
        if now.tzinfo is None or checked_file(p).st_size>MAX_STATUS_BYTES:raise ValueError('Invalid status')
        with p.open('rb') as f:raw=f.read(MAX_STATUS_BYTES+1)
        if len(raw)>MAX_STATUS_BYTES:raise ValueError('Oversized status')
        data=json.loads(raw)
        if not isinstance(data,dict) or data.get('format')!='PG-LOCKED-MONITOR-1' or data.get('mode')!='local_review_only':
            raise ValueError('Unsupported status')
        if data.get('status') not in ('ok','not_initialized','unavailable'):
            raise ValueError('Invalid status')
        for key in ('manual_due','delivery_review','total'):
            v=data[key]
            if v is not None and (type(v) is not int or v<0):raise ValueError('Invalid count')
        if data['status']=='ok' and (data['manual_due'] is None or data['delivery_review'] is None or data['total']!=data['manual_due']+data['delivery_review']):
            raise ValueError('Invalid total')
        if data['status']!='ok' and data['total'] is not None:raise ValueError('Invalid unavailable total')
        checked=datetime.fromisoformat(data['checked_at'])
        if checked.tzinfo is None or checked>now+timedelta(minutes=2):raise ValueError('Invalid timestamp')
        change=None
        if data.get('change') is not None:
            raw_change=data['change']
            if data['status']!='ok' or not isinstance(raw_change,dict):raise ValueError('Invalid change')
            previous=datetime.fromisoformat(raw_change['previous_checked_at'])
            if previous.tzinfo is None or not timedelta(0)<checked-previous<=STALE_AFTER:raise ValueError('Invalid baseline timestamp')
            keys=('manual_due','delivery_review','total')
            if any(type(raw_change[k]) is not int or data[k]-raw_change[k]<0 for k in keys):
                raise ValueError('Invalid count change')
            if raw_change['total']!=raw_change['manual_due']+raw_change['delivery_review']:raise ValueError('Invalid total change')
            change={'previous_checked_at':stamp(previous),**{k:raw_change[k] for k in keys}}
        # Whitelist returned fields; never propagate arbitrary text from a local status file.
        return {'freshness':'stale' if now-checked>STALE_AFTER else 'recent',
                'status':data['status'],'checked_at':stamp(checked),
                'manual_due':data['manual_due'],'delivery_review':data['delivery_review'],'total':data['total'],'change':change,
                'encrypted_reviews':'locked_not_checked','authorization_checked':False}
    except (OSError,ValueError,TypeError,KeyError,OverflowError):
        return {'freshness':'invalid'}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=data_root())
    p.add_argument('--read-status',action='store_true')
    a=p.parse_args()
    try:
        data=read_status(a.root) if a.read_status else write_status(a.root)
        print(json.dumps(data))
        if data.get('status')=='unavailable' or data.get('freshness')=='invalid':p.exit(2)
    except (OSError,ValueError,sqlite3.Error):p.exit(2,'Local monitor unavailable.\n')
if __name__=='__main__':main()
