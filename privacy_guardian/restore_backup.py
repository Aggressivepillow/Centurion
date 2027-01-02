"""Put a verified backup back into use. Offline; see docs/restore-backup.md.

What is in the data folder now is copied beside it first and never deleted. The restored folder starts paused and stays
blocked until confirm() records the emails that were sent after the backup, because the backup does not know about them.
Sign-ins, daily access keys, approvals and standing permissions are never restored, so nothing can send by itself.
"""
import json
import os
import shutil
import uuid
from datetime import datetime,timezone
from pathlib import Path

from .backup_set import OPERATIONAL,copy_file,digest,read_db,verify_backup
from .controls import MARKER,PENDING,RECOVERY,RESTORED,RETIRED,migration_blocked,present
from .local_storage import checked_directory

STARTED='Restore in progress'
FORMAT='PG-RESTORE-1'

class NotRestored(ValueError):
    """Stopped with a message that is safe to show."""

def find(folder):
    """The chosen backup, or the newest one directly inside the chosen folder."""
    folder=Path(folder)
    if (folder/'manifest.json').is_file():return folder
    found=[]
    try:entries=list(folder.iterdir())
    except OSError:entries=[]
    for entry in entries:
        try:found.append((str(json.loads((entry/'manifest.json').read_text(encoding='utf-8'))['created']),entry))
        except (OSError,ValueError,KeyError,TypeError):continue
    if not found:raise NotRestored('There is no Centurion backup in that folder. Choose the folder that holds manifest.json, or the folder your scheduled backups are in.')
    return max(found,key=lambda item:item[0])[1]

def _write(path,text):
    with open(path,'w',encoding='utf-8') as out:
        out.write(text);out.flush();os.fsync(out.fileno())

def _lock_file(name):
    # Left in place: replacing a held lock file would let a second run start.
    return name.startswith('.') and name.endswith('.lock')

def _swap(root,staging,old,names,stay):
    """Move the present files into `old` and the restored ones into place by renaming. Undoes itself if one is in use."""
    out=[];into=[]
    try:
        for entry in sorted(root.iterdir()):
            if entry.name in stay or _lock_file(entry.name):continue
            os.rename(entry,old/entry.name);out.append(entry.name)
        for name in sorted(names):os.rename(staging/name,root/name);into.append(name)
    except BaseException:
        for name in into:os.rename(root/name,staging/name)
        for name in out:os.rename(old/name,root/name)
        raise

def _usable(path):
    from .migration_inventory import validate_ledger
    try:validate_ledger(path)
    except Exception:return False
    return True

def _resumable(root):
    """An earlier restore that was cut off may be started again. Any other migration may not."""
    if present(root,RETIRED) or present(root,RECOVERY) or present(root,'identity.key.rewrap-lock'):return False
    if not present(root,PENDING):return True
    try:return (root/PENDING).read_text(encoding='utf-8').startswith(STARTED)
    except (OSError,ValueError):return False

def restore(root,backup,passphrase,*,confirmed=False,now=None):
    """Replace the working data with the backup. Returns where the previous data was kept."""
    from .data_location import _files
    if confirmed is not True:raise ValueError('Explicit restore approval required')
    root=Path(root).resolve();backup=Path(backup).resolve();now=now or datetime.now(timezone.utc)
    checked_directory(root)
    if not _resumable(root):raise NotRestored('This data folder is a recovery or moved copy. Restore into the folder Centurion normally uses.')
    if root==backup or root in backup.parents or backup in root.parents:raise NotRestored('The backup must be outside the Centurion data folder.')
    try:info=verify_backup(backup,passphrase)
    except Exception as e:
        if type(e).__name__=='InvalidTag':raise NotRestored('That passphrase does not open this backup. A backup keeps the passphrase you had when it was made.') from None
        raise NotRestored('This backup is damaged or incomplete, so nothing was changed. Try an older one.') from None
    if not info['manifest_authenticated']:raise NotRestored('This backup is from a version that did not sign its contents, so it cannot be put back into use.')
    names=set(info['files']);expected={n:digest(backup/n) for n in names}
    kept=root.with_name(root.name+'-before-restore-'+now.strftime('%Y%m%d-%H%M%S'))
    if kept.exists():raise NotRestored('Try again in a moment.')
    had_pause=present(root,MARKER);tag=uuid.uuid4().hex[:8];staging=root/('.restore-'+tag);old=root/('.replaced-'+tag)
    _write(root/PENDING,STARTED+'. Do not use this folder until it has finished.\n')
    try:
        before=_files(root);before.pop(PENDING)
        shutil.copytree(root,kept)
        (kept/PENDING).unlink()
        if _files(kept)!=before:raise NotRestored('Your current data could not be copied safely, so nothing was changed. Close other Centurion windows and try again.')
        staging.mkdir(mode=0o700);old.mkdir(mode=0o700)
        for name in sorted(names):copy_file(backup/name,staging/name)
        if {n:digest(staging/n) for n in names}!=expected:raise NotRestored('The backup changed while it was read, so nothing was changed.')
        # The spare copy must never send: it does not know what happens from now on.
        _write(kept/RETIRED,'Replaced by a restored backup. Kept as a spare; never used for sending.\n')
        # A backup made without request history leaves the history that is here now.
        stay={n for n in OPERATIONAL if not names&OPERATIONAL and (root/n).is_file() and _usable(root/n)}
        _write(root/MARKER,'')
        # Written before the swap, so an interruption can never leave restored data free to send.
        _write(root/RESTORED,json.dumps({'format':FORMAT,'created':info['created'],'restored':now.isoformat(),'kept':str(kept),'history':bool(names&OPERATIONAL)}))
        _swap(root,staging,old,names,{PENDING,MARKER,RESTORED,staging.name,old.name}|stay)
    except BaseException as error:
        if any(old.glob('*')):
            # The undo itself failed. PENDING stays, which blocks everything until a restore completes.
            raise NotRestored('Restoring stopped halfway. Nothing is lost: your data from before is in '+str(kept)+'. Close every Centurion window and restore again.') from None
        for folder in (staging,old,kept):shutil.rmtree(folder,ignore_errors=True)
        (root/RESTORED).unlink(missing_ok=True)
        if not had_pause:(root/MARKER).unlink(missing_ok=True)
        (root/PENDING).unlink(missing_ok=True)
        if isinstance(error,NotRestored) or not isinstance(error,Exception):raise
        raise NotRestored('A file was in use or could not be written, so your data was left as it was. Close other Centurion windows, wait for any daily run to end, check free disk space and try again.') from None
    shutil.rmtree(staging,ignore_errors=True);shutil.rmtree(old,ignore_errors=True)
    (root/PENDING).unlink()
    return {'kept':str(kept),'created':info['created'],'history':bool(names&OPERATIONAL)}

def review(root):
    """What the restored folder is waiting for, or None."""
    path=Path(root)/RESTORED
    if not present(root,RESTORED):return None
    try:data=json.loads(path.read_text(encoding='utf-8'))
    except (OSError,ValueError):data={}
    return data if isinstance(data,dict) else {}

def _earlier(kept):
    """Requests and follow-ups recorded in the data that was replaced, when it can still be read."""
    from contextlib import closing
    try:
        with closing(read_db(Path(kept)/'delivery.db')) as db:
            return ({tuple(r) for r in db.execute('SELECT profile_id,procedure_id FROM delivery')},
                    {r[0] for r in db.execute('SELECT request_id FROM followup')})
    except Exception:return set(),set()

def candidates(core,vault,today=None):
    """Every email that could be sent again by mistake. `known` marks the ones the replaced data had on record."""
    from .auto_send import DESTINATIONS
    data=review(core.root) or {}
    firsts,follows=_earlier(data['kept']) if isinstance(data.get('kept'),str) else (set(),set())
    have=core.delivery.list();used={(r['profile_id'],r['procedure_id']) for r in have};own=sorted(vault.active_self_ids())
    rows=[{'kind':'first','profile':i,'procedure':p,'known':(i,p) in firsts} for i in own for p in sorted(DESTINATIONS) if (i,p) not in used]
    rows+=[{'kind':'followup','request':r['id'],'procedure':r['procedure_id'],'known':r['id'] in follows} for r in have
           if r['profile_id'] in own and r['state'] in ('smtp_accepted','acknowledged') and not r.get('renewal_digest') and not core.delivery.followup_used(r['id'])]
    return sorted(rows,key=lambda r:not r['known'])

def confirm(core,vault,sent,*,checked=False,now=None):
    """Record the emails the owner found in their Sent folder, then lift the restore block. External actions stay paused."""
    if checked is not True or review(core.root) is None or migration_blocked(core.root):raise ValueError('Check your sent emails first')
    current=candidates(core,vault);key=lambda r:(r['kind'],r.get('request') or r['profile'],r['procedure'])
    allowed={key(r):r for r in current}
    if any(key(r) not in allowed for r in sent):raise ValueError('The list changed; open it again')
    for row in sent:
        if row['kind']=='first':core.delivery.finish(core.delivery.reserve(row['profile'],row['procedure'],now=now),'smtp_accepted',now=now)
        else:core.delivery.record_earlier_followup(row['request'],attested=True,now=now)
    (Path(core.root)/RESTORED).unlink()
    return len(sent)
