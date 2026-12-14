"""Local health diagnostics and authenticated key rewrapping; no network access."""
import os
import stat
import sqlite3
from pathlib import Path
from contextlib import closing
from .backup_set import check_db,read_db
from .local_keys import change_passphrase,unlock
from .operations import PROCEDURES as FORMS
from .outbound import PROCEDURES as EMAILS
from datetime import date
from .oauth_store import OAuthStore
from .vault import Vault
from .controls import migration_blocked,present,RETIRED,PENDING,RECOVERY

DATABASES=('identity.vault','exposures.vault','oauth.vault','registry.db','operations.db','delivery.db')
def health(root,today=None):
    root=Path(root);today=today or date.today()
    checks={}
    for name in DATABASES:
        p=root/name
        if p.is_symlink():status='unsafe_symlink'
        elif not p.exists():status='not_initialized'
        elif not p.is_file():status='invalid_file'
        else:
            try:
                with closing(read_db(p)) as db:
                    status='sqlite_ok' if db.execute('PRAGMA quick_check').fetchall()==[('ok',)] else 'integrity_failed'
            except (OSError,ValueError,sqlite3.Error):status='unreadable'
        checks[name]=status
    key=root/'identity.key'
    if key.is_symlink():key_status='unsafe_symlink'
    elif not key.exists():key_status='not_initialized'
    elif not key.is_file() or key.stat().st_size!=80:key_status='invalid_file'
    elif os.name=='posix' and stat.S_IMODE(key.stat().st_mode)&0o077:key_status='permissions_too_broad'
    else:key_status='present_acl_review_required' if os.name=='nt' else 'present'
    counts={'form_procedures':len(FORMS),'email_procedures':len(EMAILS),'stale_procedures':sum(not 0<=(today-date.fromisoformat(p['reviewed'])).days<=90 for p in [*FORMS.values(),*EMAILS.values()])}
    return {'mode':'local_diagnostics','databases':checks,'wrapped_key':key_status,
            'recovery_mode':present(root,RECOVERY),'migration_retired':present(root,RETIRED),'migration_pending':present(root,PENDING),
            'rewrap_lock_present':(root/'identity.key.rewrap-lock').exists(),
            'provider_credentials_verified':False,'live_integrations_verified':False,
            'database_payloads_verified':False,**counts}

def validate_encrypted(root,key):
    root=Path(root)
    check_db(root/'identity.vault',key)
    if (root/'exposures.vault').exists():check_db(root/'exposures.vault',key,True)
    if (root/'oauth.vault').exists():
        # Verify all credential envelopes without exposing their values.
        v=Vault(root/'identity.vault',key)
        cache=OAuthStore(root,v)
        for provider in ('gmail','outlook'):cache.read(provider)

def change_local_passphrase(root,old,new,*,confirmed=False):
    root=Path(root)
    if present(root,RECOVERY) or migration_blocked(root):raise ValueError('Inspection-only recovery or migration')
    change_passphrase(root/'identity.key',old,new,confirmed=confirmed,
                      validate=lambda key:validate_encrypted(root,key))
    return {'mode':'key_rewrapped','data_key_rotated':False,'old_backups_unchanged':True}
