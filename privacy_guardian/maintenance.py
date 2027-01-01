"""Local health diagnostics and authenticated key rewrapping; no network access."""
import os
import stat
import sqlite3
import json
import uuid
from pathlib import Path
from contextlib import closing
from .backup_set import SCREENSHOTS,check_db,check_screenshots,read_db,regular
from .local_keys import change_passphrase,unlock
from .operations import PROCEDURES as FORMS
from .outbound import PROCEDURES,NO_EMAIL
from datetime import date
from .oauth_store import OAuthStore
from .vault import Vault
from .controls import migration_blocked,present,RETIRED,PENDING,RECOVERY

EMAILS={pid:p for pid,p in PROCEDURES.items() if pid not in NO_EMAIL}
DATABASES=('identity.vault','exposures.vault','screenshots.vault','oauth.vault','registry.db','operations.db','delivery.db','search-budget.db','service-runs.db')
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
    if present(root,'exposures.vault'):check_db(root/'exposures.vault',key,True)
    if present(root,SCREENSHOTS):check_screenshots(root/SCREENSHOTS,key)
    if present(root,'oauth.vault'):
        # Read-only authentication, including while external operations are paused.
        from .rotation import derive
        from .vault import _open
        from .oauth_store import PROVIDERS,MAX_CACHE
        k=derive(key,b'pg-oauth-cache-v1')
        with closing(read_db(root/'oauth.vault')) as db:
            if db.execute('PRAGMA quick_check').fetchall()!=[('ok',)]:raise ValueError('Cache integrity failed')
            tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if tables!={'oauth_meta','oauth_cache'}:raise ValueError('Unexpected cache schema')
            rows=db.execute('SELECT id,payload FROM oauth_meta').fetchall()
            if len(rows)!=1 or rows[0][0]!=1 or _open(k,rows[0][1],b'pg-oauth-check-v1')!=b'ready':raise ValueError('Cache key mismatch')
            for provider,revision,blob in db.execute('SELECT provider,revision,payload FROM oauth_cache'):
                if provider not in PROVIDERS or str(uuid.UUID(revision))!=revision or len(blob)>MAX_CACHE+64:raise ValueError('Invalid cache row')
                raw=_open(k,blob,('pg-oauth-v1:'+provider+':'+revision).encode('ascii'))
                if len(raw)>MAX_CACHE or not isinstance(json.loads(raw),dict):raise ValueError('Invalid cache payload')

def authenticated_diagnostics(root,key):
    """Check existing encrypted payloads and ledger structure without changing stores."""
    root=Path(root)
    validate_encrypted(root,key)
    from .migration_inventory import TABLES,validate_ledger
    verified=[]
    for name in sorted(TABLES):
        if present(root,name):
            validate_ledger(root/name);verified.append(name)
    return {'mode':'authenticated_local_diagnostics','encrypted_payloads_authenticated':True,
            'operational_ledgers_checked':verified,'external_actions':0,
            'provider_credentials_verified':False,'live_integrations_verified':False,
            'backup_restore_rehearsed':False}


def change_local_passphrase(root,old,new,*,confirmed=False):
    root=Path(root)
    if present(root,RECOVERY) or migration_blocked(root):raise ValueError('Inspection-only recovery or migration')
    change_passphrase(root/'identity.key',old,new,confirmed=confirmed,
                      validate=lambda key:validate_encrypted(root,key))
    return {'mode':'key_rewrapped','data_key_rotated':False,'old_backups_unchanged':True}
