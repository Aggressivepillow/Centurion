"""Profile-scoped discovery ordering hints, not exposure or removal findings."""
from pathlib import Path
from .local_storage import reading
from .exposure import ExposureLedger,active_self,listing_url
from .removal import stamp
from .discovery_watch import DiscoveryWatch

@reading()
def listing_hints(root,vault,profile_id,brokers,*,now):
    root=Path(root).resolve()
    if root!=vault.path.parent.resolve():raise ValueError('Directory mismatch')
    profile=active_self(vault,profile_id)
    current=stamp(now)
    path=root/'exposures.vault'
    if not path.exists() and not path.is_symlink():return {}
    by_id={b.id:b for b in brokers}
    ledger=ExposureLedger(path,vault.key)
    hints={}
    for row in ledger.list(vault,now,profile_id=profile_id):
        data=ledger.get(row['id'])
        if data['profile_id']!=profile_id:raise ValueError('Listing scope changed')
        b=by_id.get(data['broker_id'])
        if not b or data['updated']>current or data['confidence']!='high_confidence':continue
        try:listing_url(data['url'],b)
        except ValueError:continue
        state=data['state']
        if state=='observed_recurrence':hint=(0,'Recorded listing recurrence')
        elif state=='operator_observed_absent' and row['due']:hint=(2,'Previously absent listing due for review')
        elif state=='observed_present' and row['due']:hint=(3,'Previously observed listing due for review')
        elif state=='review_required' and row['due']:hint=(4,'Unresolved listing due for review')
        else:continue
        if b.id not in hints or hint<hints[b.id]:hints[b.id]=hint
    if active_self(vault,profile_id)!=profile:raise ValueError('Profile changed')
    return hints

def priority(data,hint=None):
    if data is None:base=(9,'New discovery review')
    else:
        rank=DiscoveryWatch.review_priority(data)
        base=((1,'Possible match after no results'),(3,'Repeated possible matches'),(4,'Possible match'),(6,'Repeated access limits'),(7,'Ordinary due watch'))[rank]
    return min(base,hint) if hint is not None else base
