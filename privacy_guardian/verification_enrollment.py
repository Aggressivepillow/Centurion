"""Encrypted, exact-listing enrollment for future scheduled status checks.

This is a local planning control only. No network access or worker integration.
"""
from datetime import datetime,timezone,timedelta
from .listing_verification import context
from .exposure import listing_url
from .removal import stamp

SCOPE='scheduled_head_hint_only'
MAX_ENROLLMENTS=100

def _now(now):
    now=now or datetime.now(timezone.utc)
    stamp(now)
    return now

def _binding(data,broker):
    return {'broker_id':broker.id,'url':data['url'],'domain':broker.domain}

def grant(root,vault,registry,delivery,i,*,confirmed=False,terms_permit=False,now=None):
    if confirmed is not True or terms_permit is not True:
        raise ValueError('Explicit enrollment and provider permission required')
    now=_now(now)
    vault.require_external_actions()
    _,data,broker=context(root,vault,registry,delivery,i)
    if data['confidence']!='high_confidence':
        raise ValueError('Corroborated self listing required')
    binding=_binding(data,broker)
    def update(p):
        if p['authorization']!='self':raise ValueError('Active self profile required')
        vault.require_external_actions()
        store=p.setdefault('verification_enrollments',{})
        old=store.get(i)
        if old and stamp(now)<old['recorded']:raise ValueError('Stale enrollment')
        if old is None and len(store)>=MAX_ENROLLMENTS:raise ValueError('Enrollment limit reached')
        store[i]=dict(binding,scope=SCOPE,recorded=stamp(now),expires=stamp(now+timedelta(days=30)))
        return {'recorded':store[i]['recorded'],'expires':store[i]['expires'],'external_authorized':False}
    return vault._update_local_profile(data['profile_id'],update)

def withdraw(vault,profile_id,i,*,confirmed=False):
    if confirmed is not True:raise ValueError('Explicit withdrawal required')
    def update(p):
        return p.get('verification_enrollments',{}).pop(i,None) is not None
    return vault._update_local_profile(profile_id,update)

def current_entry(profile_id,profile,i,data,broker,*,now):
    """Pure snapshot validation shared by unlocked and read-only review paths."""
    t=stamp(now)
    if profile.get('authorization')!='self' or data['profile_id']!=profile_id:
        return None
    entry=profile.get('verification_enrollments',{}).get(i)
    if not entry or entry.get('scope')!=SCOPE or data['confidence']!='high_confidence':
        return None
    try:
        broker.validate()
        if broker.id!=data['broker_id'] or listing_url(data['url'],broker)!=data['url']:
            return None
        if not all(entry.get(k)==v for k,v in _binding(data,broker).items()):
            return None
        if not entry['recorded']<=t<entry['expires'] or data['updated']>t:
            return None
    except (KeyError,ValueError,TypeError):return None
    return entry

def due_entry(profile_id,profile,i,data,broker,*,now):
    """Local reminder only, not permission to issue an external request."""
    entry=current_entry(profile_id,profile,i,data,broker,now=now)
    return bool(entry and data.get('next_review') and data['next_review']<=stamp(now))

def status(root,vault,registry,delivery,i,*,now=None):
    now=_now(now);t=stamp(now)
    _,data,broker=context(root,vault,registry,delivery,i)
    p=vault.get(data['profile_id'])
    if p['authorization']!='self':raise ValueError('Active self profile required')
    entry=current_entry(data['profile_id'],p,i,data,broker,now=now)
    current=entry is not None
    from .controls import require_running
    try:require_running(root);running=True
    except ValueError:running=False
    return {'current':current,'paused':not running,
            'expires':entry['expires'] if current else None,
            'external_authorized':False}
