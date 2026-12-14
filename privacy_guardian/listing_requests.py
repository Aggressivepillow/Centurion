"""Listing-scoped manual broker request reminders using the encrypted service ledger."""
from pathlib import Path
from .exposure import ExposureLedger,active_self,listing_url
from .service_cases import ServiceCases

def start(root,vault,registry,exposure_id,*,confirmed=False,now=None):
    if confirmed is not True:raise ValueError('Explicit listing-specific review enrollment required')
    root=Path(root).resolve()
    if any(p.resolve()!=root for p in (vault.path.parent,registry.path.parent)):raise ValueError('Data directory mismatch')
    if not (root/'exposures.vault').is_file():raise ValueError('Recorded exposure required')
    data=ExposureLedger(root/'exposures.vault',vault.key).get(exposure_id)
    active_self(vault,data['profile_id'])
    if data['confidence']!='high_confidence' or data['state'] not in ('observed_present','observed_recurrence'):
        raise ValueError('Current corroborated listing required')
    broker=next((b for b in registry.list() if b.id==data['broker_id']),None)
    if broker is None:raise ValueError('Unknown broker')
    broker.validate()
    url=listing_url(data['url'],broker)
    return ServiceCases(root,vault).add(data['profile_id'],'broker-form',url,confirmed=True,now=now)
