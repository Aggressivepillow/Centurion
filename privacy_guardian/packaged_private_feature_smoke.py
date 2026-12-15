"""Cross-feature synthetic acceptance rehearsal for frozen Windows and source runs."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from .desktop_core import DesktopCore
from . import account_cleanup as accounts,breach_remediation as breaches,custom_removal as custom
from .profile_dashboard import snapshot
from .backup_set import verify_backup,recover_inspection,digest
from .controls import require_running
from .provider_history import record_consent
from .review_queue import queue

def _require(condition):
    if not condition:raise ValueError('Synthetic cross-feature rehearsal failed')

def _reject(fn):
    try:fn()
    except ValueError:return
    raise ValueError('Synthetic cross-feature refusal failed')

def run():
    with TemporaryDirectory(prefix='pg-private-feature-smoke-') as directory:
        base=Path(directory)
        core=DesktopCore(base/'active')
        secret='synthetic-private-feature-passphrase'
        v=core.initialize_vault(secret)
        owner=v.put({'legal_name':'Fictional Smoke Owner','emails':'owner@example.invalid','phones':'5555550100'},'self')
        other=v.put({'legal_name':'Fictional Smoke Other'},'self')
        adult=v.put({'legal_name':'Fictional Smoke Adult'},'explicit_subject_consent')
        # Fixed fictional timeline makes route-expiry tests reproducible.
        now=datetime(2026,12,15,tzinfo=timezone.utc)
        record_consent(v,adult,adult_confirmed=True,subject_confirmed=True,local_only_confirmed=True,today=now.date())
        core.set_paused(True,confirmed=True)
        a=accounts.add(core.root,v,owner,'account.example.invalid',confirmed=True,consequences_reviewed=True,now=now)
        b=breaches.add(core.root,v,owner,'breach.example.invalid',confirmed=True,now=now)
        c=custom.intake(core.root,v,core.registry,owner,'https://custom.example.invalid/fictional-listing',confirmed=True,now=now)
        _require(a['status']=='planned' and b['status']=='planned' and c['status']=='planned_case')
        _require(accounts.add(core.root,v,owner,'account.example.invalid',confirmed=True,consequences_reviewed=True,now=now)['id']==a['id'])
        _require(custom.intake(core.root,v,core.registry,owner,'https://custom.example.invalid/fictional-listing',confirmed=True,now=now)['id']==c['id'])
        row=breaches.snapshot(core.root,v,owner,now=now)['rows'][0]
        breaches.record(core.root,v,owner,row,'password_reset','completed',attested=True,now=now)
        _reject(lambda:breaches.record(core.root,v,other,row,'mfa_review','completed',attested=True,now=now))
        _reject(lambda:accounts.add(core.root,v,adult,'example.invalid',confirmed=True,consequences_reviewed=True,now=now))
        def dashboard(c,v,i):return snapshot(c.root,v,c.registry,c.delivery,i,now=now)
        before=dashboard(core,v,owner)
        detail=before['details']
        _require(detail['account_cleanup']['tracked']==1 and detail['breach_remediation']['pending_cases']==1 and detail['custom_removal']['tracked']==1)
        _require(not before['verified_deletion_inferred'] and before['external_requests']==0)
        _require(dashboard(core,v,other)['details']['account_cleanup']['tracked']==0)
        _require('account_cleanup' not in dashboard(core,v,adult)['details'])
        _require('example.invalid' not in str(before) and owner not in str(before))
        _require({a['id'],b['id'],c['id']}<={r['id'] for r in queue(core.root,v,now) if r['kind']=='privacy_service_review'})
        raw=(core.root/'exposures.vault').read_bytes()
        _require(b'example.invalid' not in raw and b'fictional-listing' not in raw)
        backup=base/'backup'
        info=core.backup_identity(backup,secret,include_operations=True)
        _require(verify_backup(backup,secret)==info)
        recovered=base/'inspection'
        _require(recover_inspection(backup,recovered,secret)['mode']=='inspection_only')
        rc=DesktopCore(recovered);rv=rc.unlock_vault(secret)
        _require(dashboard(rc,rv,owner)==before)
        restored=breaches.snapshot(recovered,rv,owner,now=now)['rows'][0]
        _require(restored['steps']['password_reset']['status']=='completed')
        _reject(lambda:require_running(recovered))
        _reject(lambda:rc.set_paused(False,confirmed=True))
        # Current data changes after backup; recovery never overrides them.
        v.revoke(owner)
        _reject(lambda:dashboard(core,v,owner))
        _reject(lambda:breaches.snapshot(core.root,v,owner,now=now))
        saved={name:digest(backup/name) for name in info['files']}
        current={name:digest(core.root/name) for name in info['files']}
        comparison=core.compare_operational_backup(backup,secret,secret,confirmed=True)
        _require(comparison['consent']['counts']['currently_revoked']==1)
        _require(not comparison['activation_authorized'])
        _require(saved=={name:digest(backup/name) for name in info['files']})
        _require(current=={name:digest(core.root/name) for name in info['files']})
        _require(core.is_paused())
    return True
