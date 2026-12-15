"""Coordinated synthetic verification worker; production execution disabled."""
import hashlib
import hmac
import json
from datetime import datetime,timezone
from pathlib import Path
from .listing_verification import context
from .verification_policy import evaluate
from .verification_attempts import Attempts
from .listing_probe import classify
from .removal import stamp

def keys(key,profile_id,i,broker):
    def digest(parts):
        return hmac.new(key,json.dumps(parts,separators=(',',':')).encode(),hashlib.sha256).hexdigest()
    return (digest(['pg-verification-listing-v1',profile_id,i]),
            digest(['pg-verification-broker-v1',broker.domain]))

def recurrence_signal(data,hint):
    """Status-only prioritization; never changes evidence or proves recurrence."""
    if hint is None:return 'no_usable_hint'
    if hint=='reachable_status_only':
        prior_absence=(data.get('state')=='operator_observed_absent'
                       or (data.get('state')=='review_required' and data.get('last_conclusive')=='absent'))
        if prior_absence:return 'possible_reappearance_review'
        return 'reachable_listing_review'
    if hint=='not_found_status_hint':return 'not_found_manual_verification'
    return 'inconclusive_manual_review'

def result(reason,*,attempted=False,hint=None,signal='no_usable_hint'):
    return {'reason':reason,'attempted':attempted,'hint':hint,'synthetic':True,
            'external_actions':0,'state_changed':False,'backend_deletion_verified':False,
            'recurrence_signal':signal,'recurrence_verified':False}

def run_fixture(root,vault,registry,delivery,i,*,policies,transport,clock=lambda:datetime.now(timezone.utc)):
    """Only .invalid fixture brokers and caller-supplied synthetic transport.

    No default network transport; do not schedule against real profiles.
    Production enablement requires independent permission and recovery review.
    """
    if not callable(transport):raise ValueError('Synthetic transport required')
    root=Path(root)
    vault.require_external_actions()
    _,data,broker=context(root,vault,registry,delivery,i)
    if not broker.domain.endswith('.invalid'):raise ValueError('Synthetic broker only')
    profile_id=data['profile_id'];profile=vault.get(profile_id)
    now=clock();stamp(now)
    decision=evaluate(profile_id,profile,i,data,broker,now=now,policies=policies)
    if not decision['policy_candidate']:return result(decision['reason'])
    policy=policies[broker.id]
    attempts=Attempts(root)
    listing_key,broker_key=keys(vault.key,profile_id,i,broker)
    decision=evaluate(profile_id,profile,i,data,broker,now=now,policies=policies,
                      last_attempt=attempts.last_attempt(listing_key))
    if not decision['policy_candidate']:return result(decision['reason'])
    reservation=attempts.reserve(listing_key,broker_key,now=now,interval_days=policy.interval_days)
    if reservation is None:return result('throttled')
    def guard():
        at=clock()
        vault.require_external_actions()
        attempts.require_active(reservation,listing_key,broker_key,now=at)
        _,latest,current_broker=context(root,vault,registry,delivery,i)
        current=vault.get(profile_id)
        if latest!=data or current_broker!=broker or current!=profile or policies.get(broker.id)!=policy:
            raise ValueError('Listing, policy or authorization changed')
        if not evaluate(profile_id,current,i,latest,current_broker,now=at,policies=policies)['policy_candidate']:
            raise ValueError('Verification no longer eligible')
    attempted=False
    try:
        guard()
        attempted=True
        status=transport(data['url'],broker,policy.hosts,guard=guard)
        guard()
        hint=classify(status)['classification']
        attempts.finish(reservation,hint,now=clock())
        return result('fixture_completed',attempted=True,hint=hint,signal=recurrence_signal(data,hint))
    except (ValueError,KeyError,OSError):
        try:attempts.finish(reservation,'cancelled',now=clock())
        except (ValueError,OSError):pass
        return result('fixture_cancelled_or_interrupted',attempted=attempted)
