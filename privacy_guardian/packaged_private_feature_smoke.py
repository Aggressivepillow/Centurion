"""Cross-feature synthetic acceptance rehearsal for frozen Windows and source runs."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from .desktop_core import DesktopCore
from . import account_cleanup as accounts,breach_remediation as breaches,custom_removal as custom
from .profile_dashboard import snapshot
from .backup_set import verify_backup,recover_inspection,digest
from .controls import require_running
from .provider_history import record_consent,history,import_history
from . import representative_cases as adult_cases,consent_overview as consent,prevention_checklist as prevention,exposure_timeline as timeline
from .direct_discovery import contact_search
from .service_cases import ServiceCases,FIXED_TARGETS
from urllib.parse import urlsplit,parse_qs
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
        owner=v.put({'legal_name':'Fictional Smoke Owner','emails':'owner@example.invalid','phones':'5555550100','usernames':'fictional.smoke'},'self')
        other=v.put({'legal_name':'Fictional Smoke Other'},'self')
        adult=v.put({'legal_name':'Fictional Smoke Adult'},'explicit_subject_consent')
        # Fixed fictional timeline makes route-expiry tests reproducible.
        now=datetime(2026,12,15,tzinfo=timezone.utc)
        record_consent(v,adult,adult_confirmed=True,subject_confirmed=True,local_only_confirmed=True,today=now.date())
        adult_cases.grant(v,adult,adult_confirmed=True,subject_confirmed=True,scope_confirmed=True,today=now.date())
        old_consent=consent.status(v,adult,today=now.date())
        old_profile=v.get(adult)
        record_consent(v,adult,adult_confirmed=True,subject_confirmed=True,local_only_confirmed=True,today=now.date())
        _require(consent.status(v,adult,today=now.date())['cases']=='consent_required')
        adult_cases.grant(v,adult,adult_confirmed=True,subject_confirmed=True,scope_confirmed=True,today=now.date())
        _reject(lambda:consent.withdraw(v,adult,'cases_only',expected=old_consent,confirmed=True,today=now.date()))
        _reject(lambda:adult_cases.record(v,adult,'apollo.io','planned',attested=True,today=now.date(),expected=old_profile))
        adult_cases.record(v,adult,'apollo.io','planned',attested=True,today=now.date())
        import_history(v,adult,'provider,broker_domain,reported_date,status\nincogni,example.com,2026-12-15,reported_removed\n',confirmed=True,today=now.date())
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
        hosts=['account.example.invalid','second.example.invalid','SECOND.example.invalid','third.example.invalid']
        preview=accounts.preview_batch(core.root,v,owner,hosts,now=now)
        _require(preview['new_count']==2)
        _reject(lambda:accounts.add_batch(core.root,v,other,hosts,preview,confirmed=True,consequences_reviewed=True,now=now))
        _require(accounts.add_batch(core.root,v,owner,hosts,preview,confirmed=True,consequences_reviewed=True,now=now)['created']==2)
        _reject(lambda:accounts.add_batch(core.root,v,owner,hosts,preview,confirmed=True,consequences_reviewed=True,now=now))
        def prevention_row(c,v,i):
            return next(r for r in prevention.snapshot(c.root,v,i,now=now)['rows'] if r['service_id']=='freeze-chexsystems')
        pr=prevention_row(core,v,owner)
        _require(pr['status']=='not_tracked')
        prevention.enroll(core.root,v,owner,pr,confirmed=True,consequences_reviewed=True,now=now)
        pr=prevention_row(core,v,owner)
        _reject(lambda:prevention.guide(core.root,v,owner,pr,confirmed=True,now=now,opener=lambda _:False))
        prevention.record(core.root,v,owner,pr,observed=True,attested=True,now=now)
        _require(prevention_row(core,v,owner)['status']=='review_recorded')
        _require(prevention_row(core,v,other)['status']=='not_tracked')
        service=ServiceCases(core.root,v)
        _reject(lambda:service.add(owner,'california-drop',FIXED_TARGETS['california-drop'],confirmed=True,now=now))
        drop=service.add(owner,'california-drop',FIXED_TARGETS['california-drop'],confirmed=True,consequences_reviewed=True,now=now)
        service.record(drop,'centralized_request_status_reviewed',attested=True,now=now)
        _require(datetime.fromisoformat(service.get(drop)['next_review'])==now+timedelta(days=45))
        past=now-timedelta(days=1)
        attrs={'legal_name':'Fictional Smoke Owner','emails':'owner@example.invalid','phones':'5555550100'}
        ledger=core.exposure_ledger(v)
        e=ledger.add(v,owner,core.broker('apollo'),'https://apollo.io/fictional-smoke',attrs,attested=True,now=past)
        ledger.record(v,e,'explicit_absence',attested=True,now=past+timedelta(hours=1))
        _require(ledger.record(v,e,'present',attested=True,now=past+timedelta(hours=2))=='observed_recurrence')
        req=core.delivery.reserve(owner,'apollo-privacy',past,exposure_id=e)
        core.delivery.finish(req,'smtp_accepted',past)
        core.delivery.review(req,'completion_claimed',attested=True,now=past+timedelta(hours=3))
        w=core.discovery_watch(v)
        wid=w.add(owner,core.broker('apollo'),confirmed=True,now=past)
        w.record(wid,'no_results',attested=True,now=past)
        form=service.add(owner,'broker-form','https://apollo.io/fictional-smoke',confirmed=True,now=past)
        service.record(form,'submitted',attested=True,now=past)
        def exposure_history(c,v,i):return timeline.snapshot(c.root,v,c.registry,c.delivery,i,now=now)
        history_before=exposure_history(core,v,owner)
        _require(history_before['counts']=={'listing_observation':3,'discovery_review':1,'broker_form':2,'email_request':3})
        _require(not history_before['backend_deletion_verified'] and 'fictional-smoke' not in str(history_before))
        _require(not exposure_history(core,v,other)['rows'])
        _reject(lambda:exposure_history(core,v,adult))
        args=(core.root,v,core.registry,owner,['apollo'],'usernames','fictional.smoke','bing')
        seen=[]
        opener=lambda url:seen.append(url) or True
        _reject(lambda:contact_search(*args,confirmed=True,contact_confirmed=True,today=now.date(),opener=opener))
        core.set_paused(False,confirmed=True)
        _reject(lambda:contact_search(*args,confirmed=True,today=now.date(),opener=opener))
        _require(contact_search(*args,confirmed=True,contact_confirmed=True,today=now.date(),opener=opener))
        _require(len(seen)==1 and parse_qs(urlsplit(seen[0]).query)['q']==['("fictional.smoke") (site:apollo.io)'])
        core.set_paused(True,confirmed=True)
        def dashboard(c,v,i):return snapshot(c.root,v,c.registry,c.delivery,i,now=now)
        before=dashboard(core,v,owner)
        detail=before['details']
        _require(detail['account_cleanup']['tracked']==3 and detail['breach_remediation']['pending_cases']==1 and detail['custom_removal']['tracked']>=1 and detail['prevention']['review_recorded']==1)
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
        _require(exposure_history(rc,rv,owner)==history_before)
        _require(prevention_row(rc,rv,owner)['status']=='review_recorded')
        _require(len(adult_cases.cases(rv,adult,today=now.date()))==1)
        _require(len(history(rv,adult,today=now.date()))==1)
        restored=breaches.snapshot(recovered,rv,owner,now=now)['rows'][0]
        _require(restored['steps']['password_reset']['status']=='completed')
        _reject(lambda:require_running(recovered))
        _reject(lambda:rc.set_paused(False,confirmed=True))
        # Current data changes after backup; recovery never overrides them.
        consent.withdraw(v,adult,'history_and_cases',expected=consent.status(v,adult,today=now.date()),confirmed=True,today=now.date())
        _reject(lambda:history(v,adult,today=now.date()))
        _reject(lambda:adult_cases.cases(v,adult,today=now.date()))
        v.revoke(owner)
        _reject(lambda:exposure_history(core,v,owner))
        _reject(lambda:prevention_row(core,v,owner))
        _reject(lambda:dashboard(core,v,owner))
        _reject(lambda:breaches.snapshot(core.root,v,owner,now=now))
        saved={name:digest(backup/name) for name in info['files']}
        current={name:digest(core.root/name) for name in info['files']}
        comparison=core.compare_operational_backup(backup,secret,secret,confirmed=True)
        _require(comparison['consent']['counts']['currently_revoked']==1 and comparison['consent']['counts']['case_permission_lost']==1 and comparison['consent']['counts']['history_permission_lost']==1)
        _require(not comparison['activation_authorized'])
        _require(saved=={name:digest(backup/name) for name in info['files']})
        _require(current=={name:digest(core.root/name) for name in info['files']})
        _require(core.is_paused())
    return True
