"""Offline staged data-key rotation. Never replaces an active vault or copies OAuth secrets."""
import hashlib
import hmac
import json
import os
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from .vault import _open,_seal,_aad,CHECK_AAD
from .exposure import aad,observation_data
from .local_keys import create,unlock
from .backup_set import SCREENSHOTS,check_screenshots,regular,snapshot,check_db,digest
from .local_storage import connect_local

def derive(key,info):
    return HKDF(algorithm=hashes.SHA256(),length=32,salt=None,info=info).derive(key)

def fingerprint(key,values):
    return hmac.new(key,json.dumps(values,separators=(',',':')).encode(),hashlib.sha256).hexdigest()

def identity(path,old,new):
    with closing(connect_local(path)) as db,db:
        db.execute('BEGIN IMMEDIATE')
        row=db.execute("SELECT value FROM metadata WHERE name='key_check'").fetchone()
        if not row or _open(old,row[0],CHECK_AAD)!=b'vault-ready':raise ValueError('Invalid source identity key')
        rows=db.execute('SELECT id,ciphertext FROM profiles').fetchall()
        for i,blob in rows:
            raw=_open(old,blob,_aad(i));json.loads(raw)
            db.execute('UPDATE profiles SET ciphertext=? WHERE id=?',(_seal(new,raw,_aad(i)),i))
        db.execute("UPDATE metadata SET value=? WHERE name='key_check'",(_seal(new,b'vault-ready',CHECK_AAD),))
        return len(rows)

def exposures(path,old,new):
    ok,nk=(derive(k,b'pg-exposure-data-v1') for k in (old,new))
    oi,ni=(derive(k,b'pg-exposure-index-v1') for k in (old,new))
    counts={}
    with closing(connect_local(path)) as db,db:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('BEGIN IMMEDIATE')
        row=db.execute("SELECT value FROM exposure_meta WHERE name='keycheck'").fetchone()
        if not row or _open(ok,row[0],b'pg-exposure-keycheck-v1')!=b'ready':raise ValueError('Invalid source exposure key')
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if tables-{'exposures','observations','exposure_meta','discovery_watch','service_cases'}:raise ValueError('Unsupported exposure schema')
        for table in ('exposures','observations','discovery_watch','service_cases'):
            if table not in tables:continue
            indexed=table!='observations'
            rows=db.execute('SELECT id,payload'+(',fingerprint' if indexed else ',exposure_id')+' FROM '+table).fetchall()
            counts[table]=len(rows)
            for row in rows:
                i,blob=row[:2];raw=_open(ok,blob,aad(i));data=json.loads(raw)
                if indexed:
                    values=([data['profile_id'],data['broker_id'],data['url']] if table=='exposures' else ['service-case',data['profile_id'],data['service_id'],data['target']] if table=='service_cases' else ['discovery-watch',data['profile_id'],data['broker_id']])
                    if not hmac.compare_digest(row[2],fingerprint(oi,values)):raise ValueError('Source index mismatch')
                    db.execute('UPDATE '+table+' SET payload=?,fingerprint=? WHERE id=?',(_seal(nk,raw,aad(i)),fingerprint(ni,values),i))
                else:
                    observation_data(ok,i,row[2],blob)
                    # Excerpt digests cannot be recomputed without the intentionally discarded text.
                    # Retain historical evidence but label its old-key provenance.
                    evidence=data.get('evidence')
                    if isinstance(evidence,dict) and 'keyed_digest' in evidence:
                        evidence['digest_key_status']='prior_key_historical_only'
                        raw=json.dumps(data,ensure_ascii=False).encode()
                    db.execute('UPDATE observations SET payload=? WHERE id=?',(_seal(nk,raw,aad(i)),i))
        db.execute("UPDATE exposure_meta SET value=? WHERE name='keycheck'",(_seal(nk,b'ready',b'pg-exposure-keycheck-v1'),))
        if db.execute('PRAGMA foreign_key_check').fetchone():raise ValueError('Broken observation references')
    return counts

def stage(root,destination,old_passphrase,new_passphrase,*,confirmed=False,include_operations=False):
    if type(include_operations) is not bool:raise ValueError('Invalid migration option')
    if confirmed is not True or old_passphrase==new_passphrase:raise ValueError('Explicit approval and distinct new passphrase required')
    root=Path(root).resolve();dest=Path(destination)
    if dest.resolve()==root or root in dest.resolve().parents or dest.resolve() in root.parents:
        raise ValueError('Separate new destination outside the source required')
    if any((root/n).exists() or (root/n).is_symlink() for n in ('RECOVERY_REVIEW_REQUIRED','RESTORE_REVIEW_REQUIRED','identity.key.rewrap-lock','MIGRATION_RETIRED')):
        raise ValueError('Resolve recovery or key maintenance first')
    from .verification_attempts import require_rotation_safe
    from .attempt_migration import NAME as ATTEMPTS
    if not include_operations:require_rotation_safe(root)
    old=unlock(regular(root/'identity.key'),old_passphrase)
    names=['identity.key','identity.vault']
    if (root/'exposures.vault').exists() or (root/'exposures.vault').is_symlink():names.append('exposures.vault')
    if (root/SCREENSHOTS).exists() or (root/SCREENSHOTS).is_symlink():names.append(SCREENSHOTS)
    ledger_names=[]
    if include_operations:
        from .migration_inventory import validate_ledger,logical_digest,write_inventory,verify
        ledger_names=['registry.db','operations.db','delivery.db']
        if (root/'search-budget.db').exists() or (root/'search-budget.db').is_symlink():ledger_names.append('search-budget.db')
        names.extend(ledger_names)
        if (root/ATTEMPTS).exists() or (root/ATTEMPTS).is_symlink():names.append(ATTEMPTS)
    def source_state():
        if not include_operations:require_rotation_safe(root)
        if any((root/(ATTEMPTS+s)).exists() or (root/(ATTEMPTS+s)).is_symlink() for s in ('-wal','-shm','-journal')):raise ValueError('Resolve attempt history sidecars')
        for optional in ('exposures.vault',SCREENSHOTS,*(['search-budget.db',ATTEMPTS] if include_operations else [])):
            if ((root/optional).exists() or (root/optional).is_symlink())!=(optional in names):raise ValueError('Source membership changed')
        result={n:digest(root/n) for n in names}
        for n in names[1:]:
            for suffix in ('-wal','-journal','-shm'):
                p=root/(n+suffix)
                if p.exists() or p.is_symlink():raise ValueError('Close all instances and resolve database sidecars before rotation')
        return result
    before=source_state()
    check_db(root/'identity.vault',old)
    if 'exposures.vault' in names:check_db(root/'exposures.vault',old,True)
    if SCREENSHOTS in names:check_screenshots(root/SCREENSHOTS,old)
    dest.mkdir(mode=0o700,exist_ok=False)
    try:
        # Marker first: any interrupted staging is inspection-only, not an active store.
        (dest/'RECOVERY_REVIEW_REQUIRED').write_text('Rotated inspection copy. Do not activate or send requests until operational ledgers and authorization are reconciled.\n',encoding='utf-8')
        new=create(dest/'identity.key',new_passphrase)
        if hmac.compare_digest(old,new):raise ValueError('New key generation failed')
        snapshot(root/'identity.vault',dest/'identity.vault')
        result={'profiles':identity(dest/'identity.vault',old,new)}
        if 'exposures.vault' in names:
            snapshot(root/'exposures.vault',dest/'exposures.vault')
            result.update(exposures(dest/'exposures.vault',old,new))
        if SCREENSHOTS in names:
            from .page_screenshots import rekey as rekey_screenshots
            snapshot(root/SCREENSHOTS,dest/SCREENSHOTS)
            result['screenshots']=rekey_screenshots(dest/SCREENSHOTS,old,new)
        for n in ledger_names:
            expected=logical_digest(root/n)
            snapshot(root/n,dest/n)
            if logical_digest(dest/n)!=expected:raise ValueError('Operational snapshot mismatch')
        if ATTEMPTS in names:
            from .attempt_migration import rekey
            snapshot(root/ATTEMPTS,dest/ATTEMPTS)
            result['verification_attempts']=rekey(root,dest,old,new)
        if source_state()!=before:raise ValueError('Source changed during staging; close all other instances')
        if not hmac.compare_digest(unlock(dest/'identity.key',new_passphrase),new):raise ValueError('New wrapped key mismatch')
        check_db(dest/'identity.vault',new)
        if 'exposures.vault' in names:check_db(dest/'exposures.vault',new,True)
        if SCREENSHOTS in names:check_screenshots(dest/SCREENSHOTS,new)
        info={'mode':'rotated_inspection_copy','data_key_rotated_in_copy':True,'source_replaced':False,
                'oauth_copied':False,'operational_ledgers_copied':include_operations,'counts':result}
        if include_operations:
            write_inventory(dest,new,names)
            info['inventory']=verify(dest,new_passphrase)
            if source_state()!=before:raise ValueError('Source changed during migration verification')
        return info
    except Exception:
        shutil.rmtree(dest)
        raise
