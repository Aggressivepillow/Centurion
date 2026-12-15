"""Offline, one-way cutover to a fresh rotated directory, initially paused.

No automated rollback. Interruption fails closed. Requires operator-controlled
quiescence; this is not a cross-process transaction or an OS security boundary.
"""
import os
from pathlib import Path
from .controls import MARKER,RETIRED,PENDING,RECOVERY,present,migration_blocked
from .rotation import stage
from .migration_inventory import REQUIRED,OPTIONAL,verify
from .backup_set import digest,regular,check_db
from .local_keys import unlock

def sync_dir(root):
    # Windows has no portable directory fsync through this API.
    if os.name=='posix':
        fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)

def marker(root,name,text,*,existing_ok=False):
    p=Path(root)/name
    try:fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    except FileExistsError:
        if existing_ok and p.is_file() and not p.is_symlink():return
        raise
    with os.fdopen(fd,'w',encoding='utf-8') as f:
        f.write(text);f.flush();os.fsync(f.fileno())
    sync_dir(root)

def fingerprint(root):
    from .attempt_migration import NAME
    if any(present(root,NAME+s) for s in ('-wal','-shm','-journal')):raise ValueError('Resolve attempt history sidecars')
    names=REQUIRED|{n for n in OPTIONAL if present(root,n)}
    values={n:digest(root/n) for n in sorted(names)}
    for n in names-{'identity.key'}:
        if any(present(root,n+s) for s in ('-wal','-shm','-journal')):
            raise ValueError('Resolve database sidecars and close all writers')
    return values

def cutover(root,destination,old_passphrase,new_passphrase,*,confirmed=False,reconciled=False):
    if confirmed is not True or reconciled is not True or old_passphrase==new_passphrase:
        raise ValueError('Explicit offline cutover and reconciliation attestations required')
    root=Path(root).resolve();dest=Path(destination).resolve()
    if not root.is_dir() or dest.exists() or dest.is_symlink() or root==dest or root in dest.parents or dest in root.parents or not dest.parent.is_dir():
        raise ValueError('Choose a new separate destination directory')
    if migration_blocked(root) or present(root,RECOVERY) or present(root,'identity.key.rewrap-lock'):
        raise ValueError('Resolve existing recovery or maintenance before cutover')
    # Validate source credentials and members before setting any markers.
    old=unlock(regular(root/'identity.key'),old_passphrase)
    check_db(root/'identity.vault',old)
    before=fingerprint(root)
    from .attempt_migration import NAME,mapped_rows
    if NAME in before:mapped_rows(root,old,old)
    # Pending also blocks resume on new versions. The ordinary pause blocks older managed paths.
    marker(root,PENDING,'Cutover started; do not resume either directory until reviewed.\n')
    marker(root,MARKER,'Migration in progress.\n',existing_ok=True)
    # Fail closed: no exception handler removes these markers.
    staged=stage(root,dest,old_passphrase,new_passphrase,confirmed=True,include_operations=True)
    if not staged['inventory']['inventory_authenticated']:raise ValueError('Missing migration verification')
    verify(dest,new_passphrase)
    if fingerprint(root)!=before:raise ValueError('Source changed during cutover')
    # Destination remains doubly blocked until the original has been retired.
    marker(dest,MARKER,'Migrated directory paused. Reconcile consent, mailbox and outstanding requests before resuming.\n')
    # Recovery marker additionally blocks ordinary resume in previous releases.
    marker(root,RECOVERY,'Retired source: inspection only. Do not resume or restore as active.\n')
    marker(root,RETIRED,'Retired after verified cutover. Preserve privately; never resume this source.\n')
    if fingerprint(root)!=before:raise ValueError('Source changed after retirement; both directories remain blocked')
    # Verify the target data files again after the pause marker was added.
    # The inventory is a point-in-time attestation; it will become historical on use.
    import json
    manifest=dest/'migration-manifest.json'
    with manifest.open('rb') as f:raw=f.read(16385)
    if len(raw)>16384:raise ValueError('Invalid inventory')
    obj=json.loads(raw)
    from .migration_inventory import tag
    import hmac
    new=unlock(dest/'identity.key',new_passphrase)
    data=obj['inventory']
    if not hmac.compare_digest(tag(new,data),obj['mac']):raise ValueError('Inventory authentication failed')
    if set(data['files'])!=set(before):raise ValueError('Destination membership mismatch')
    for n,h in data['files'].items():
        if not hmac.compare_digest(digest(dest/n),h):raise ValueError('Destination changed')
    if not present(dest,MARKER) or not present(root,RETIRED) or not present(root,RECOVERY):raise ValueError('Cutover control marker missing')
    (dest/RECOVERY).unlink()
    sync_dir(dest)
    # Keep the source pending marker too, as a redundant fail-closed safeguard.
    return {'mode':'cutover_completed_paused','source_retired':True,'destination_paused':True,
            'source_data_preserved':True,'oauth_copied':False,'automatic_rollback':False,
            'external_actions_started':False}
