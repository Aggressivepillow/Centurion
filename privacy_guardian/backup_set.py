"""Validated encrypted identity/exposure backup sets; recovery to a new inspection directory."""
import hashlib
import json
import os
import shutil
import sqlite3
import stat
from contextlib import closing
from datetime import datetime,timezone
from pathlib import Path
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from .local_keys import unlock
from .vault import _open,_aad,CHECK_AAD
from .exposure import aad,observation_data

NAMES={'identity.key','identity.vault','exposures.vault'}
REQUIRED={'identity.key','identity.vault'}
MAX_FILE=256*1024*1024

def regular(path):
    path=Path(path)
    try:info=path.lstat()
    except OSError as exc:raise ValueError('Invalid backup member') from exc
    if not stat.S_ISREG(info.st_mode) or getattr(info,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0) or info.st_size>MAX_FILE:
        raise ValueError('Invalid backup member')
    return path
def digest(path):
    with regular(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def read_db(path):
    return sqlite3.connect(regular(path).resolve().as_uri()+'?mode=ro',uri=True)
def copy_file(src,dst):
    with regular(src).open('rb') as inp:
        fd=os.open(dst,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'wb') as out:
            shutil.copyfileobj(inp,out)
def snapshot(src,dst):
    fd=os.open(dst,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);os.close(fd)
    with closing(read_db(src)) as source,closing(sqlite3.connect(dst)) as target:
        source.backup(target)
def check_db(path,key,exposure=False):
    with closing(read_db(path)) as db:
        if db.execute('PRAGMA quick_check').fetchall()!=[('ok',)]:raise ValueError('Database integrity check failed')
        if exposure:
            k=HKDF(algorithm=hashes.SHA256(),length=32,salt=None,info=b'pg-exposure-data-v1').derive(key)
            row=db.execute("SELECT value FROM exposure_meta WHERE name='keycheck'").fetchone()
            if not row or _open(k,row[0],b'pg-exposure-keycheck-v1')!=b'ready':raise ValueError('Exposure key mismatch')
            tables=['exposures','observations']
            for optional in ('discovery_watch','service_cases'):
                if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(optional,)).fetchone():tables.append(optional)
            if db.execute('PRAGMA foreign_key_check').fetchone():raise ValueError('Broken observation references')
            for table in tables:
                if table=='observations':
                    for i,parent,blob in db.execute('SELECT id,exposure_id,payload FROM observations'):
                        observation_data(k,i,parent,blob)
                else:
                    for i,blob in db.execute('SELECT id,payload FROM '+table):
                        json.loads(_open(k,blob,aad(i)))
        else:
            row=db.execute("SELECT value FROM metadata WHERE name='key_check'").fetchone()
            if not row or _open(key,row[0],CHECK_AAD)!=b'vault-ready':raise ValueError('Identity key mismatch')
            for i,blob in db.execute('SELECT id,ciphertext FROM profiles'):
                json.loads(_open(key,blob,_aad(i)))
def verify_backup(root,passphrase):
    root=Path(root)
    if root.is_symlink() or not root.is_dir():raise ValueError('Invalid backup folder')
    manifest_path=regular(root/'manifest.json')
    if manifest_path.stat().st_size>16384:raise ValueError('Invalid manifest size')
    m=json.loads(manifest_path.read_text(encoding='utf-8'))
    if m.get('format')!='PG-BACKUP-1' or not isinstance(m.get('files'),dict):raise ValueError('Unsupported backup')
    names=set(m['files'])
    if not REQUIRED<=names<=NAMES:raise ValueError('Invalid backup members')
    if {p.name for p in root.iterdir()}!=names|{'manifest.json'}:raise ValueError('Unexpected backup members')
    for name in names:
        if digest(root/name)!=m['files'][name]:raise ValueError('Backup checksum mismatch')
    key=unlock(root/'identity.key',passphrase)
    check_db(root/'identity.vault',key)
    if 'exposures.vault' in names:check_db(root/'exposures.vault',key,True)
    return {'format':m['format'],'files':sorted(names),'created':m.get('created'),'verified':True}
def create_backup(root,destination,passphrase):
    root=Path(root).resolve();dest=Path(destination)
    if dest.resolve()==root or root in dest.resolve().parents:
        raise ValueError('Backup must be outside active data directory')
    key=unlock(regular(root/'identity.key'),passphrase)
    check_db(root/'identity.vault',key)
    names=set(REQUIRED)
    if (root/'exposures.vault').exists() or (root/'exposures.vault').is_symlink():
        check_db(root/'exposures.vault',key,True);names.add('exposures.vault')
    dest.mkdir(mode=0o700,exist_ok=False)
    try:
        copy_file(root/'identity.key',dest/'identity.key')
        for name in names-{'identity.key'}:snapshot(root/name,dest/name)
        m={'format':'PG-BACKUP-1','created':datetime.now(timezone.utc).isoformat(),'files':{n:digest(dest/n) for n in sorted(names)}}
        fd=os.open(dest/'manifest.json',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'w',encoding='utf-8') as out:json.dump(m,out,indent=2)
        return verify_backup(dest,passphrase)
    except Exception:
        shutil.rmtree(dest);raise
def recover_inspection(backup,destination,passphrase):
    backup=Path(backup);dest=Path(destination)
    info=verify_backup(backup,passphrase)
    if dest.resolve()==backup.resolve() or backup.resolve() in dest.resolve().parents:
        raise ValueError('Choose a separate recovery directory')
    dest.mkdir(mode=0o700,exist_ok=False)
    try:
        for name in info['files']:copy_file(backup/name,dest/name)
        key=unlock(dest/'identity.key',passphrase)
        check_db(dest/'identity.vault',key)
        if 'exposures.vault' in info['files']:check_db(dest/'exposures.vault',key,True)
        (dest/'RECOVERY_REVIEW_REQUIRED').write_text('Inspection only. Reconcile current consent and all operational request ledgers before any external disclosure.\n',encoding='utf-8')
        return {'mode':'inspection_only','files':info['files']}
    except Exception:
        shutil.rmtree(dest);raise
