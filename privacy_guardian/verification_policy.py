"""Fail-closed policy gate for future scheduled HEAD-only listing checks.

The production catalog is deliberately empty until provider-specific evidence
has been reviewed. This module does not execute or authorize network actions.
"""
from dataclasses import dataclass
from datetime import date,datetime,timedelta,timezone
from types import MappingProxyType
from urllib.parse import urlsplit
from .exposure import listing_url
from .verification_enrollment import due_entry
from .removal import stamp

@dataclass(frozen=True)
class VerificationPolicy:
    broker_id: str
    domain: str
    hosts: tuple
    source_url: str
    reviewed_on: date
    expires_on: date
    interval_days: int = 7
    method: str = 'HEAD'

# Source-reviewed policies only; never populated from broker imports or enrollment.
POLICIES=MappingProxyType({})

def policy_current(policy,broker,*,today):
    try:
        broker.validate()
        if not isinstance(policy,VerificationPolicy) or (policy.broker_id,policy.domain)!=(broker.id,broker.domain):
            return False
        if policy.method!='HEAD' or type(policy.interval_days) is not int or not 7<=policy.interval_days<=90:
            return False
        if type(policy.reviewed_on) is not date or type(policy.expires_on) is not date or type(today) is not date:
            return False
        if not policy.reviewed_on<=today<policy.expires_on<=policy.reviewed_on+timedelta(days=90):
            return False
        if type(policy.hosts) is not tuple or not policy.hosts or not set(policy.hosts)<={broker.domain,'www.'+broker.domain}:
            return False
        if not isinstance(policy.source_url,str) or any(ord(c)<33 or ord(c)==127 for c in policy.source_url) or '\\' in policy.source_url:
            return False
        source=urlsplit(policy.source_url)
        return bool(source.scheme=='https' and source.hostname in (broker.domain,'www.'+broker.domain)
                    and not source.username and not source.password and source.port in (None,443)
                    and source.path and source.path!='/' and not source.query and not source.fragment)
    except (ValueError,TypeError,AttributeError):return False

def evaluate(profile_id,profile,i,data,broker,*,now,last_attempt=None,policies=None):
    """Pure planning decision, never a grant to send a request.

    last_attempt is an authenticated historical attempt timestamp supplied by a
    future worker; this module neither persists it nor enforces a shared throttle.
    """
    stamp(now)
    now=now.astimezone(timezone.utc)
    def result(reason):
        return {'reason':reason,'policy_candidate':reason=='policy_candidate',
                'external_authorized':False,'backend_deletion_verified':False}
    if not due_entry(profile_id,profile,i,data,broker,now=now):
        return result('enrollment_not_due_or_current')
    policy=(POLICIES if policies is None else policies).get(broker.id)
    if policy is None:return result('no_reviewed_policy')
    if not policy_current(policy,broker,today=now.date()):return result('policy_invalid_or_expired')
    if urlsplit(listing_url(data['url'],broker)).hostname not in policy.hosts:
        return result('host_not_permitted')
    if last_attempt is not None:
        if not isinstance(last_attempt,datetime) or last_attempt.tzinfo is None or last_attempt.utcoffset() is None:
            return result('invalid_attempt_time')
        if last_attempt>now:return result('clock_rollback')
        if now-last_attempt<timedelta(days=policy.interval_days):return result('interval_not_elapsed')
    return result('policy_candidate')
