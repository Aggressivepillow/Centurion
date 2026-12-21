"""Opt-in scheduled encrypted backups (off by default).

Requires the optional Windows local-review key enrollment (service_credentials), which
already weakens the passphrase boundary; this feature adds no new key copy. Each run makes
an authenticated PG-BACKUP-2/3 set in a new PG-auto-<UTC time> folder inside the configured
destination, verifies it, and prunes only older PG-auto-* folders that this feature created
and that still verify, keeping the newest N. Backups contain the passphrase-wrapped key, so
restoring still needs the passphrase. No network. Status has counts and times only.
"""
import json
import os
import re
import shutil
import tempfile
from datetime import datetime,timezone
from pathlib import Path
from .backup_set import create_backup_with_key,verify_backup_with_key
from .local_storage import checked_directory

CONFIG='scheduled-backup.json'
STATUS='scheduled-backup-status.json'
PREFIX='PG-auto-'
NAME_RE=re.compile(r'PG-auto-\d{8}T\d{6}Z')

def _write_json(path,data):
    fd,name=tempfile.mkstemp(prefix='sb-',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(data,f,indent=2)
        os.replace(name,path)
    finally:Path(name).unlink(missing_ok=True)

def _destination(root,destination):
    root=Path(root).resolve();dest=Path(destination)
    if not dest.is_absolute():raise ValueError('Destination must be an absolute path')
    if dest.is_symlink() or not dest.is_dir():raise ValueError('Destination must be an existing directory')
    real=dest.resolve()
    if real==root or root in real.parents or real in root.parents:raise ValueError('Destination must be outside the data directory')
    checked_directory(real)
    return real

def enable(root,destination,*,keep=7,include_operations=False,confirmed=False):
    if confirmed is not True:raise ValueError('Explicit scheduled backup approval required')
    if type(keep) is not int or not 1<=keep<=60:raise ValueError('Keep between 1 and 60 backups')
    if type(include_operations) is not bool:raise ValueError('Explicit operational backup option required')
    root=Path(root);checked_directory(root)
    dest=_destination(root,destination)
    data={'format':'PG-SCHEDULED-BACKUP-1','enabled':True,'destination':str(dest),'keep':keep,'include_operations':include_operations}
    _write_json(root/CONFIG,data)
    return data

def disable(root,*,confirmed=False):
    if confirmed is not True:raise ValueError('Explicit confirmation required')
    p=Path(root)/CONFIG
    if p.exists():p.unlink()
    return {'enabled':False}

def config(root):
    p=Path(root)/CONFIG
    if p.is_symlink() or not p.is_file():return None
    data=json.loads(p.read_text(encoding='utf-8'))
    if not isinstance(data,dict) or data.get('format')!='PG-SCHEDULED-BACKUP-1' or data.get('enabled') is not True:raise ValueError('Invalid scheduled backup configuration')
    if type(data.get('keep')) is not int or not 1<=data['keep']<=60 or type(data.get('include_operations')) is not bool:raise ValueError('Invalid scheduled backup configuration')
    return data

def recovery_candidate(root,passphrase,*,limit=3):
    if type(limit) is not int or not 1<=limit<=12:raise ValueError('Invalid recovery search limit')
    # Bound expensive passphrase checks, newest first. Never open the active vault.
    from .backup_set import verify_backup
    cfg=config(root)
    if not cfg:raise ValueError('No scheduled backup folder')
    dest=_destination(root,cfg['destination'])
    copies=sorted((p for p in dest.iterdir() if NAME_RE.fullmatch(p.name) and not p.is_symlink()
                   and not getattr(p,'is_junction',lambda:False)() and p.is_dir()),reverse=True)
    for index,folder in enumerate(copies[:limit]):
        try:
            result=verify_backup(folder,passphrase)
            if result['verified'] and result['manifest_authenticated']:
                return {'folder':folder.name,'skipped':index,'files':len(result['files'])}
        except Exception:continue
    raise ValueError('No authenticated backup found within the search limit')

def run_once(root,*,backend=None,now=None):
    """Create, verify and prune. Returns a status dict that is also written to the data directory."""
    root=Path(root);now=now or datetime.now(timezone.utc)
    status={'format':'PG-SCHEDULED-BACKUP-STATUS-1','checked_at':now.isoformat(),'status':'unavailable','kept':None,'pruned':0}
    try:
        cfg=config(root)
        if cfg is None:
            status['status']='not_enabled'
        else:
            from .service_credentials import load
            key=load(root,now=now,backend=backend)
            dest=_destination(root,cfg['destination'])
            target=dest/(PREFIX+now.strftime('%Y%m%dT%H%M%SZ'))
            create_backup_with_key(root,target,key,include_operations=cfg['include_operations'])
            if not verify_backup_with_key(target,key)['manifest_authenticated']:
                raise ValueError('New copy requires an authenticated manifest before retention')
            ours=sorted((p for p in dest.iterdir() if NAME_RE.fullmatch(p.name) and p.is_dir() and not p.is_symlink() and not getattr(p,'is_junction',lambda:False)()),key=lambda p:p.name)
            from .backup_set import digest
            from .controls import require_running
            wrapped=digest(root/'identity.key')
            if digest(target/'identity.key')!=wrapped:
                raise ValueError('Key changed during backup')
            preserved=0
            pruned=0;kept=1
            for old in reversed(ours):
                if old.name>=target.name:continue
                # Delete only backups this feature created and that still verify as backups.
                try:
                    if digest(old/'identity.key')!=wrapped or not verify_backup_with_key(old,key)['manifest_authenticated']:
                        preserved+=1
                        continue
                except Exception:
                    preserved+=1
                    continue
                if kept<cfg['keep']:
                    kept+=1;continue
                require_running(root)
                if config(root)!=cfg or digest(root/'identity.key')!=wrapped:
                    raise ValueError('Backup settings or key changed')
                if not verify_backup_with_key(target,key)['manifest_authenticated']:
                    raise ValueError('Latest backup changed')
                checked_directory(old)
                require_running(root)
                shutil.rmtree(old);pruned+=1
            status.update(status='ok',kept=kept,pruned=pruned,preserved=preserved,latest=target.name)
    except Exception:
        status['status']='unavailable'
    try:_write_json(root/STATUS,status)
    except OSError:pass
    return status
