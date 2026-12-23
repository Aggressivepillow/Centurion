"""Local aggregate operational report; not the synthetic demo or a removal guarantee."""
from collections import Counter
from datetime import datetime,timezone,date
from pathlib import Path
from .local_storage import reading
import json
import os
from .exposure import ExposureLedger
from .discovery_watch import DiscoveryWatch
from .operations import PROCEDURES as FORMS
from .outbound import PROCEDURES as EMAILS,NO_EMAIL
from .planning import ROUTES
from .review_queue import queue
from .controls import paused
from .playwright_assist import PREFILL as SUPPORTED

EXPOSURE_STATES=('observed_present','observed_recurrence','operator_observed_absent','identity_review_required','review_required','authorization_unavailable')
EMAIL_STATES=('reserved','followup_reserved','smtp_accepted','delivery_uncertain','acknowledged','completion_claimed','manual_review','recurrence','authorization_unavailable')
MANUAL_STATES=('not_started','submitted','acknowledged','completion_claimed','manual_review','recurrence')
DUE_KINDS=('manual_request','email_review','authorization_review','listing_review','discovery_review','privacy_service_review','phone_privacy_review','adult_consent_review','adult_case_review','post_claim_followup','enrolled_listing_review')

def counts(values,allowed):
    c=Counter(v if v in allowed else 'unknown' for v in values)
    return {k:c[k] for k in (*allowed,'unknown')}

@reading()
def report(root,vault,registry,delivery,operations,*,now=None):
    root=Path(root)
    if any(p.resolve()!=root.resolve() for p in (vault.path.parent,registry.path.parent,delivery.path.parent,operations.path.parent)):
        raise ValueError('Use one active data directory')
    now=now or datetime.now(timezone.utc)
    if now.tzinfo is None:raise ValueError('Timezone-aware timestamp required')
    now=now.astimezone(timezone.utc);today=now.date()
    ids=vault.list_profiles()
    active={i for i in ids if vault.get(i)['authorization']=='self'}
    brokers=registry.list()
    domains={b.domain for b in brokers}
    def current(p):
        return 0<=(today-date.fromisoformat(p['reviewed'])).days<=90
    current_forms={i for i,p in FORMS.items() if current(p)}
    current_emails={i for i,p in EMAILS.items() if i not in NO_EMAIL and current(p)}
    mapped_domains={d for d,(kind,pid) in ROUTES.items() if d in domains and pid in (current_emails if kind=='email' else current_forms)}
    from .service_cases import ServiceCases,STATES as SERVICE_STATES
    exposures=[];watches=[];services=[]
    if (root/'exposures.vault').exists():
        exposures=ExposureLedger(root/'exposures.vault',vault.key).list(vault,now)
        watches=DiscoveryWatch(root,vault).list(now)
        services=ServiceCases(root,vault).list(now)
    delivery_rows=delivery.list()
    manual=operations.status(now)['cases']
    exposure_states=counts((r['state'] for r in exposures),EXPOSURE_STATES)
    email_states=counts((r['state'] if r['profile_id'] in active else 'authorization_unavailable' for r in delivery_rows),EMAIL_STATES)
    active_watches=[r for r in watches if r['state']=='active']
    due=counts((r['kind'] for r in queue(root,vault,now)),DUE_KINDS)
    return {
        'format':'PG-OPERATIONAL-REPORT-1',
        'generated_at':now.isoformat(),
        'mode':'local_operator_observations',
        'scope':'all_local_ledgers_not_a_single_profile',
        'active_self_profiles':len(active),
        'coverage':{'research_directory_records':len(brokers),'unique_directory_domains':len(domains),
                    'current_documented_form_procedures':len(current_forms),'current_documented_email_procedures':len(current_emails),
                    'current_browser_prefill_procedures':len(current_forms&set(SUPPORTED)),
                    'directory_domains_with_current_routes':len(mapped_domains),
                    'live_integrations_verified':0},
        'exposures':{'states':exposure_states,
                     'observed_present_or_recurring':exposure_states['observed_present']+exposure_states['observed_recurrence'],
                     'operator_observed_absent_not_backend_deletion':exposure_states['operator_observed_absent'],
                     'absent_recheck_overdue':sum(r['state']=='operator_observed_absent' and r['due'] for r in exposures),
                     'active_listing_reviews_due':sum(bool(r['due']) for r in exposures)},
        'email_requests':{'states':email_states,'linked_active_requests':sum(r['profile_id'] in active and bool(r.get('exposure_id')) for r in delivery_rows),
                          'active_renewal_allowances_used':sum(r['profile_id'] in active and bool(r.get('renewal_digest')) for r in delivery_rows),
                          'active_followup_allowances_used':sum(r['profile_id'] in active and delivery.followup_used(r['id']) for r in delivery_rows)},
        'manual_tracker':{'states':counts((r['state'] for r in manual),MANUAL_STATES),'profile_attribution':'unavailable_legacy_single_subject_tracker'},
        'discovery_watches':{'active':len(active_watches),'due':sum(bool(r['due']) for r in active_watches),
                             'authorization_unavailable':len(watches)-len(active_watches)},
        'privacy_services':{'states':counts((r['state'] for r in services),SERVICE_STATES),'due':sum(r['due'] for r in services)},
        'due_reviews':due,
        'controls':{'external_actions_paused':paused(root),'inspection_recovery':(root/'RECOVERY_REVIEW_REQUIRED').exists() or (root/'RECOVERY_REVIEW_REQUIRED').is_symlink()},
        'independently_verified_backend_deletions':0,
        'limitations':['Operator observations are not independently authenticated by the application.',
                       'Broker claims, SMTP acceptance and suppression are not verified deletion.',
                       'Counts describe tracked records only, not all possible exposures.',
                       'Multiple records can refer to one broker or subject; no removal percentage is inferred.',
                       'Separate stores are read sequentially, not as one atomic snapshot.']
    }

def export(root,vault,registry,delivery,operations,destination,*,confirmed=False,now=None):
    if not confirmed:raise ValueError('Explicit report export approval required')
    dest=Path(destination)
    if dest.suffix.lower()!='.json':raise ValueError('Choose a JSON report destination')
    if dest.resolve()==Path(root).resolve() or Path(root).resolve() in dest.resolve().parents:
        raise ValueError('Choose an export outside the active data directory')
    data=report(root,vault,registry,delivery,operations,now=now)
    # Exclusive creation: do not overwrite a prior report or an unrelated file.
    fd=os.open(dest,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(data,f,indent=2,sort_keys=True);f.write('\n')
            f.flush();os.fsync(f.fileno())
    except Exception:
        dest.unlink(missing_ok=True);raise
    return data
