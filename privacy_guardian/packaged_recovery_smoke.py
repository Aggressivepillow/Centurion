"""Synthetic packaged-runtime recovery rehearsal. Never uses existing user data."""
from datetime import datetime,timezone,timedelta,date
from pathlib import Path
from tempfile import TemporaryDirectory
from .desktop_core import DesktopCore
from .backup_set import verify_backup,recover_inspection,digest
from .controls import require_running
from .provider_history import record_consent
from .representative_cases import grant,withdraw

def _require(condition):
    if not condition:raise ValueError('Synthetic recovery rehearsal failed')

def _reject(fn):
    try:fn()
    except ValueError:return
    raise ValueError('Synthetic recovery refusal failed')

def run():
    # No caller-selected root, actual credentials, network or real profiles.
    with TemporaryDirectory(prefix='pg-recovery-smoke-') as directory:
        base=Path(directory)
        core=DesktopCore(base/'active')
        secret='synthetic-package-rehearsal-only'
        vault=core.initialize_vault(secret)
        owner=vault.put({'legal_name':'Fictional Owner'},'self')
        adult=vault.put({'legal_name':'Fictional Adult'},'explicit_subject_consent')
        today=date.today()
        record_consent(vault,adult,adult_confirmed=True,subject_confirmed=True,local_only_confirmed=True,today=today)
        grant(vault,adult,adult_confirmed=True,subject_confirmed=True,scope_confirmed=True,today=today)
        now=datetime.now(timezone.utc)
        request=core.delivery.reserve(owner,'apollo-privacy',now=now)
        core.set_paused(True,confirmed=True)
        backup=base/'backup'
        info=core.backup_identity(backup,secret,include_operations=True)
        _require(info['format']=='PG-BACKUP-3' and verify_backup(backup,secret)==info)
        initial=core.compare_operational_backup(backup,secret,secret,confirmed=True)
        _require(initial['requests']['delivery']['backup_uncertain']==1)
        _require(not initial['activation_authorized'])
        withdraw(vault,adult,confirmed=True)
        core.delivery.finish(request,'smtp_accepted',now=now+timedelta(seconds=1))
        vault.revoke(owner)
        before={n:digest(core.root/n) for n in info['files']}
        saved={n:digest(backup/n) for n in info['files']}
        report=core.compare_operational_backup(backup,secret,secret,confirmed=True)
        _require(report['consent']['counts']['case_permission_lost']==1)
        _require(report['consent']['counts']['currently_revoked']==1)
        _require(report['requests']['delivery']['state_changed']==1)
        _require(report['requests']['delivery']['current_uncertain']==0)
        _require(not report['activation_authorized'] and not report['requests']['automatic_replay_authorized'])
        _require(before=={n:digest(core.root/n) for n in info['files']})
        _require(saved=={n:digest(backup/n) for n in info['files']})
        recovered=base/'inspection'
        _require(recover_inspection(backup,recovered,secret)['mode']=='inspection_only')
        _reject(lambda:require_running(recovered))
        _require(core.is_paused())
        with (backup/'delivery.db').open('ab') as stream:stream.write(b'synthetic tamper')
        _reject(lambda:core.compare_operational_backup(backup,secret,secret,confirmed=True))
        _require(core.is_paused())
    return True
