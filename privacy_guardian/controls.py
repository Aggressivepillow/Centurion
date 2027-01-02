"""Persistent local pause for new application-managed external operations."""
import os
from pathlib import Path
from .local_storage import checked_directory

MARKER='EXTERNAL_ACTIONS_PAUSED'
RETIRED='MIGRATION_RETIRED'
PENDING='MIGRATION_CUTOVER_PENDING'
RECOVERY='RECOVERY_REVIEW_REQUIRED'
# A restored backup: blocked until the owner says which emails were sent after it was made (restore_backup.py).
RESTORED='RESTORE_REVIEW_REQUIRED'

def present(root,name):
    p=Path(root)/name
    try:p.lstat()
    except FileNotFoundError:return False
    return True

def migration_blocked(root):
    return any(present(root,n) for n in (RETIRED,PENDING))

def paused(root):
    return present(root,MARKER) or migration_blocked(root)

def require_running(root):
    checked_directory(root)
    if paused(root):raise ValueError('External operations are paused')
    if present(root,RECOVERY):raise ValueError('Inspection recovery: external actions disabled')
    if present(root,RESTORED):raise ValueError('Restored backup: confirm earlier emails first')

def set_paused(root,value,*,confirmed=False):
    if type(value) is not bool or confirmed is not True:raise ValueError('Explicit control confirmation required')
    root=Path(root)
    checked_directory(root)
    p=root/MARKER
    if value:
        try:
            fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            os.close(fd)
        except FileExistsError:pass
    else:
        if present(root,RECOVERY) or migration_blocked(root):raise ValueError('Inspection recovery or retired/pending migration cannot resume')
        if present(root,RESTORED):raise ValueError('Restored backup: confirm earlier emails first')
        p.unlink(missing_ok=True)
    return {'external_actions_paused':paused(root)}
