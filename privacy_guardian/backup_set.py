"""Validated encrypted identity/exposure backup sets; recovery to a new inspection directory."""
import hashlib
import hmac
import re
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
from .local_storage import checked_file,checked_directory,connect_local
from .vault import _open,_aad,CHECK_AAD
from .exposure import aad,observation_data

ATTEMPTS='verification-attempts.db'
SCREENSHOTS='screenshots.vault'
NAMES={'identity.key','identity.vault','exposures.vault',ATTEMPTS,SCREENSHOTS}
REQUIRED={'identity.key','identity.vault'}
OPERATIONAL_REQUIRED={'registry.db','operations.db','delivery.db'}
OPERATIONAL_OPTIONAL={'search-budget.db'}
OPERATIONAL=OPERATIONAL_REQUIRED|OPERATIONAL_OPTIONAL
MAX_FILE=256*1024*1024

def regular(path):
    path=Path(path)
    info=checked_file(path)
    if not stat.S_ISREG(info.st_mode) or getattr(info,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0) or info.st_size>MAX_FILE:
        raise ValueError('Invalid backup member')
    return path
def digest(path):
    with regular(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def read_db(path):
    return connect_local(regular(path),readonly=True)
def copy_file(src,dst):
    with regular(src).open('rb') as inp:
        fd=os.open(dst,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'wb') as out:
            shutil.copyfileobj(inp,out)
            out.flush();os.fsync(out.fileno())
def snapshot(src,dst):
    fd=os.open(dst,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);os.close(fd)
    with closing(read_db(src)) as source,closing(connect_local(dst)) as target:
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
                        data=json.loads(_open(k,blob,aad(i)))
                        if table=='service_cases':
                            from .breach_remediation import validate_payload
                            validate_payload(data)
        else:
            row=db.execute("SELECT value FROM metadata WHERE name='key_check'").fetchone()
            if not row or _open(key,row[0],CHECK_AAD)!=b'vault-ready':raise ValueError('Identity key mismatch')
            for i,blob in db.execute('SELECT id,ciphertext FROM profiles'):
                json.loads(_open(key,blob,_aad(i)))
def check_screenshots(path,key):
    from .page_screenshots import contents
    return contents(path,key)
def stable_members(root,names,*,check_optional=False,include_operations=False):
    """Require a quiescent source; digest comparisons are not a global lock."""
    root=Path(root)
    checked_directory(root)
    if check_optional:
        for optional in ('exposures.vault',ATTEMPTS,SCREENSHOTS,*sorted(OPERATIONAL_OPTIONAL if include_operations else ())):
            if ((root/optional).exists() or (root/optional).is_symlink())!=(optional in names):
                raise ValueError('Backup source membership changed')
    for name in names|{ATTEMPTS}|(OPERATIONAL if include_operations else set()):
        if name.endswith(('.vault','.db')):
            for suffix in ('-journal','-wal','-shm'):
                p=root/(name+suffix)
                if p.exists() or p.is_symlink():raise ValueError('Close other instances and resolve database sidecars')
    if (root/'identity.key.rewrap-lock').exists() or (root/'identity.key.rewrap-lock').is_symlink():
        raise ValueError('Key maintenance in progress')
    return {name:digest(root/name) for name in sorted(names)}

def manifest_mac(key,manifest):
    signing_key=HKDF(algorithm=hashes.SHA256(),length=32,salt=None,info=b'pg-backup-manifest-v3' if manifest.get('format')=='PG-BACKUP-3' else b'pg-backup-manifest-v2').derive(key)
    raw=json.dumps({k:v for k,v in manifest.items() if k!='authentication'},sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
    return hmac.new(signing_key,raw,hashlib.sha256).hexdigest()

def verify_backup(root,passphrase):
    root=Path(root)
    checked_directory(root)
    return _verify(root,lambda:unlock(root/'identity.key',passphrase))

def verify_backup_with_key(root,key):
    """Verify with an already authenticated data key (scheduled backups). Restoring still needs the passphrase."""
    if not isinstance(key,bytes) or len(key)!=32:raise ValueError('Invalid data key')
    return _verify(Path(root),lambda:key)

def _verify(root,get_key):
    checked_directory(root)
    manifest_path=regular(root/'manifest.json')
    if manifest_path.stat().st_size>16384:raise ValueError('Invalid manifest size')
    m=json.loads(manifest_path.read_text(encoding='utf-8'))
    if not isinstance(m,dict) or m.get('format') not in ('PG-BACKUP-1','PG-BACKUP-2','PG-BACKUP-3') or not isinstance(m.get('files'),dict):raise ValueError('Unsupported backup')
    names=set(m['files'])
    operational=m['format']=='PG-BACKUP-3'
    if operational:
        if not REQUIRED|OPERATIONAL_REQUIRED<=names<=NAMES|OPERATIONAL:
            raise ValueError('Incomplete operational backup members')
    elif not REQUIRED<=names<=NAMES:raise ValueError('Invalid backup members')
    if {p.name for p in root.iterdir()}!=names|{'manifest.json'}:raise ValueError('Unexpected backup members')
    before=stable_members(root,names)
    if before!=m['files']:raise ValueError('Backup checksum mismatch')
    key=get_key()
    authenticated=m['format'] in ('PG-BACKUP-2','PG-BACKUP-3')
    if ATTEMPTS in names and not authenticated:raise ValueError('Attempt history requires authenticated backup')
    if authenticated:
        mac=m.get('authentication')
        if not isinstance(mac,str) or not re.fullmatch('[0-9a-f]{64}',mac) or not hmac.compare_digest(mac,manifest_mac(key,m)):
            raise ValueError('Backup manifest authentication failed')
    check_db(root/'identity.vault',key)
    if 'exposures.vault' in names:check_db(root/'exposures.vault',key,True)
    if SCREENSHOTS in names:check_screenshots(root/SCREENSHOTS,key)
    if ATTEMPTS in names:
        from .verification_attempts import validate_snapshot
        validate_snapshot(root/ATTEMPTS)
    if operational:
        from .migration_inventory import validate_ledger
        for name in sorted(names&OPERATIONAL):validate_ledger(root/name)
    if stable_members(root,names)!=before or json.loads(manifest_path.read_text(encoding='utf-8'))!=m:
        raise ValueError('Backup changed during verification')
    return {'format':m['format'],'files':sorted(names),'created':m.get('created'),'verified':True,'manifest_authenticated':authenticated}
def create_backup(root,destination,passphrase,*,include_operations=False):
    return _create(root,destination,lambda r:unlock(regular(r/'identity.key'),passphrase),lambda d:verify_backup(d,passphrase),include_operations)

def create_backup_with_key(root,destination,key,*,include_operations=False):
    """Scheduled-backup variant using an already authenticated data key.

    The backup still contains the passphrase-wrapped identity.key, so restoring it
    requires the passphrase exactly like a manual backup.
    """
    if not isinstance(key,bytes) or len(key)!=32:raise ValueError('Invalid data key')
    return _create(root,destination,lambda r:key,lambda d:verify_backup_with_key(d,key),include_operations)

def _create(root,destination,get_key,verify,include_operations):
    if type(include_operations) is not bool:raise ValueError('Explicit operational backup option required')
    root=Path(root).resolve();dest=Path(destination)
    if dest.resolve()==root or root in dest.resolve().parents or dest.resolve() in root.parents:
        raise ValueError('Backup must be outside active data directory')
    names=set(REQUIRED)
    if include_operations:names.update(OPERATIONAL_REQUIRED)
    for optional in ('exposures.vault',ATTEMPTS,SCREENSHOTS,*sorted(OPERATIONAL_OPTIONAL if include_operations else ())):
        if (root/optional).exists() or (root/optional).is_symlink():names.add(optional)
    before=stable_members(root,names,check_optional=True,include_operations=include_operations)
    key=get_key(root)
    check_db(root/'identity.vault',key)
    if 'exposures.vault' in names:check_db(root/'exposures.vault',key,True)
    if SCREENSHOTS in names:check_screenshots(root/SCREENSHOTS,key)
    if ATTEMPTS in names:
        from .verification_attempts import validate_snapshot
        validate_snapshot(root/ATTEMPTS)
    logical={}
    if include_operations:
        from .migration_inventory import logical_digest
        logical={name:logical_digest(root/name) for name in sorted(names&OPERATIONAL)}
    dest.mkdir(mode=0o700,exist_ok=False)
    try:
        copy_file(root/'identity.key',dest/'identity.key')
        for name in sorted(names-{'identity.key'}):snapshot(root/name,dest/name)
        if include_operations and any(logical_digest(dest/name)!=expected for name,expected in logical.items()):
            raise ValueError('Operational backup snapshot mismatch')
        if stable_members(root,names,check_optional=True,include_operations=include_operations)!=before:raise ValueError('Source changed during backup')
        m={'format':'PG-BACKUP-3' if include_operations else 'PG-BACKUP-2','created':datetime.now(timezone.utc).isoformat(),'files':{n:digest(dest/n) for n in sorted(names)}}
        m['authentication']=manifest_mac(key,m)
        fd=os.open(dest/'manifest.json',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'w',encoding='utf-8') as out:
            json.dump(m,out,indent=2);out.flush();os.fsync(out.fileno())
        info=verify(dest)
        if stable_members(root,names,check_optional=True,include_operations=include_operations)!=before:raise ValueError('Source changed during verification')
        return info
    except Exception:
        shutil.rmtree(dest);raise
def recover_inspection(backup,destination,passphrase):
    backup=Path(backup);dest=Path(destination)
    info=verify_backup(backup,passphrase)
    if dest.resolve()==backup.resolve() or backup.resolve() in dest.resolve().parents or dest.resolve() in backup.resolve().parents:
        raise ValueError('Choose a separate recovery directory')
    expected=stable_members(backup,set(info['files']))
    if verify_backup(backup,passphrase)!=info or stable_members(backup,set(info['files']))!=expected:
        raise ValueError('Backup changed before recovery')
    dest.mkdir(mode=0o700,exist_ok=False)
    try:
        # Persist the inspection barrier before any recoverable identity files.
        fd=os.open(dest/'RECOVERY_REVIEW_REQUIRED',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'w',encoding='utf-8') as out:
            out.write('Inspection only. Reconcile current consent and all operational request ledgers before any external disclosure.\n')
            out.flush();os.fsync(out.fileno())
        for name in info['files']:copy_file(backup/name,dest/name)
        if stable_members(dest,set(info['files']))!=expected or stable_members(backup,set(info['files']))!=expected:
            raise ValueError('Recovery copy changed')
        key=unlock(dest/'identity.key',passphrase)
        check_db(dest/'identity.vault',key)
        if 'exposures.vault' in info['files']:check_db(dest/'exposures.vault',key,True)
        if SCREENSHOTS in info['files']:check_screenshots(dest/SCREENSHOTS,key)
        if ATTEMPTS in info['files']:
            from .verification_attempts import validate_snapshot
            validate_snapshot(dest/ATTEMPTS)
        if info['format']=='PG-BACKUP-3':
            from .migration_inventory import validate_ledger
            for name in sorted(set(info['files'])&OPERATIONAL):validate_ledger(dest/name)
        return {'mode':'inspection_only','files':info['files'],'manifest_authenticated':info['manifest_authenticated']}
    except Exception:
        shutil.rmtree(dest);raise
