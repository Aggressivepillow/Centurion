"""Persistent local pause for new application-managed external operations."""
import os
from pathlib import Path

MARKER='EXTERNAL_ACTIONS_PAUSED'
RETIRED='MIGRATION_RETIRED'
PENDING='MIGRATION_CUTOVER_PENDING'
RECOVERY='RECOVERY_REVIEW_REQUIRED'

def present(root,name):
    p=Path(root)/name
    return p.exists() or p.is_symlink()

def migration_blocked(root):
    return any(present(root,n) for n in (RETIRED,PENDING))

def paused(root):
    p=Path(root)/MARKER
    return p.exists() or p.is_symlink() or migration_blocked(root)

def require_running(root):
    if paused(root):raise ValueError('External operations are paused')
    p=Path(root)/'RECOVERY_REVIEW_REQUIRED'
    if p.exists() or p.is_symlink():raise ValueError('Inspection recovery: external actions disabled')

def set_paused(root,value,*,confirmed=False):
    if type(value) is not bool or confirmed is not True:raise ValueError('Explicit control confirmation required')
    root=Path(root)
    if not root.is_dir():raise ValueError('Local data directory required')
    p=root/MARKER
    if value:
        try:
            fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            os.close(fd)
        except FileExistsError:pass
    else:
        if present(root,RECOVERY) or migration_blocked(root):raise ValueError('Inspection recovery or retired/pending migration cannot resume')
        p.unlink(missing_ok=True)
    return {'external_actions_paused':paused(root)}
