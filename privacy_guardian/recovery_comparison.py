"""Conservative, read-only comparison of an authenticated backup with surviving current data."""
from pathlib import Path
from .backup_set import (REQUIRED,NAMES,OPERATIONAL_REQUIRED,OPERATIONAL_OPTIONAL,
                         ATTEMPTS,SCREENSHOTS,check_screenshots,stable_members,verify_backup,regular,check_db)
from .local_keys import unlock
from .local_storage import checked_directory
from .migration_inventory import logical_digest
from .controls import present,migration_blocked

def _current_allowed(root):
    checked_directory(root)
    if present(root,'RECOVERY_REVIEW_REQUIRED') or migration_blocked(root):
        raise ValueError('Current reference must not be a recovery or retired/pending migration')

def compare_recovery(backup,current,backup_passphrase,current_passphrase):
    """Report member-level differences and aggregate consent changes; never merge, clear barriers or authorize activation."""
    backup=Path(backup);current=Path(current)
    checked_directory(backup);_current_allowed(current)
    b,c=backup.resolve(),current.resolve()
    if b==c or b in c.parents or c in b.parents:
        raise ValueError('Independent current reference required')
    info=verify_backup(backup,backup_passphrase)
    if info['format']!='PG-BACKUP-3':
        raise ValueError('Authenticated operational backup required')
    saved=set(info['files'])
    backup_before=stable_members(backup,saved,include_operations=True)
    names=REQUIRED|OPERATIONAL_REQUIRED
    names=names|{n for n in (NAMES-REQUIRED)|OPERATIONAL_OPTIONAL if present(current,n)}
    current_before=stable_members(current,names,check_optional=True,include_operations=True)
    key=unlock(regular(current/'identity.key'),current_passphrase)
    check_db(current/'identity.vault',key)
    if 'exposures.vault' in names:check_db(current/'exposures.vault',key,True)
    if SCREENSHOTS in names:check_screenshots(current/SCREENSHOTS,key)
    if ATTEMPTS in names:
        from .verification_attempts import validate_snapshot
        validate_snapshot(current/ATTEMPTS)
    operations=OPERATIONAL_REQUIRED|OPERATIONAL_OPTIONAL
    live_logical={n:logical_digest(current/n) for n in names&operations}
    backup_logical={n:logical_digest(backup/n) for n in saved&operations}
    comparisons={}
    for n in sorted(saved|names):
        if n not in saved:state='current_only'
        elif n not in names:state='backup_only'
        elif n in operations:state='unchanged' if live_logical[n]==backup_logical[n] else 'different'
        else:state='unchanged' if current_before[n]==backup_before[n] else 'different'
        comparisons[n]=state
    from .recovery_consent import compare as compare_consent
    backup_key=unlock(regular(backup/'identity.key'),backup_passphrase)
    consent=compare_consent(backup/'identity.vault',backup_key,current/'identity.vault',key)
    from .recovery_requests import compare as compare_requests
    requests=compare_requests(backup,current)
    if (verify_backup(backup,backup_passphrase)!=info or
        stable_members(backup,saved,include_operations=True)!=backup_before or
        stable_members(current,names,check_optional=True,include_operations=True)!=current_before):
        raise ValueError('Data changed during comparison')
    _current_allowed(current)
    return {'mode':'inspection_only','activation_authorized':False,
            'current_consent_review_required':True,'request_reconciliation_required':True,
            'members':comparisons,'consent':consent,'requests':requests,'differences_detected':any(v!='unchanged' for v in comparisons.values())}
