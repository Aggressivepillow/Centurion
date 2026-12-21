"""Bounded profile-scoped chronological view of retained local privacy evidence."""
from collections import Counter
from contextlib import closing
from datetime import datetime,timezone,timedelta
import heapq
import json
from pathlib import Path
from urllib.parse import urlsplit
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from .vault import _open
from .exposure import active_self,aad,observation_data,listing_url
from .discovery_watch import DiscoveryWatch,OUTCOMES
from .local_storage import checked_directory,checked_file,connect_local
from .removal import stamp
from .service_cases import STATES
from .outbound import PROCEDURES

LISTING_EVENTS={'observed_present','identity_review_required','identity_corroborated','present','explicit_absence','blocked','uncertain','excerpt_corroborated_presence','excerpt_inconclusive'}
EMAIL_EVENTS={'reserved','smtp_accepted','delivery_uncertain','renewal_reserved','followup_reserved','followup_smtp_accepted','followup_delivery_uncertain','acknowledged','completion_claimed','manual_review','recurrence'}
LIMIT=500

def snapshot(root,vault,registry,delivery,profile_id,*,days=90,now=None,monthly=False):
    if type(days) is not int or days not in (30,90,365):raise ValueError('Select a supported time window')
    root=Path(root);checked_directory(root);root=root.resolve()
    if any(p.resolve()!=root for p in (vault.path.parent,registry.path.parent,delivery.path.parent)):
        raise ValueError('Directory mismatch')
    profile=active_self(vault,profile_id)
    now=now or datetime.now(timezone.utc);end=stamp(now);start=stamp(now-timedelta(days=days))
    brokers={b.id:b.validate() for b in registry.list()}
    domains={b.domain for b in brokers.values()}
    events=[];counts=Counter();sequence=0;legacy_unbound=0;watch_dropped=0;future_events=0
    monthly_counts=Counter()
    def emit(at,kind,label,outcome,source,allowed):
        nonlocal sequence,future_events
        if outcome not in allowed or not isinstance(at,str) or stamp(datetime.fromisoformat(at))!=at:
            raise ValueError('Invalid timeline event')
        if at>end:future_events+=1;return
        if at<start:return
        if monthly:monthly_counts[(at[:7],kind,outcome)]+=1
        counts[kind]+=1;sequence+=1
        row={'at':at,'kind':kind,'provider':label,'outcome':outcome,'source':source}
        entry=(at,sequence,row)
        if len(events)<LIMIT:heapq.heappush(events,entry)
        elif entry[:2]>events[0][:2]:heapq.heapreplace(events,entry)
    def decode(key,i,blob):
        return json.loads(_open(key,blob,aad(i)))
    p=root/'exposures.vault'
    if checked_file(p,missing_ok=True) is not None:
        key=HKDF(algorithm=hashes.SHA256(),length=32,salt=None,info=b'pg-exposure-data-v1').derive(vault.key)
        with closing(connect_local(p,readonly=True)) as db:
            db.execute('BEGIN')
            check=db.execute("SELECT value FROM exposure_meta WHERE name='keycheck'").fetchone()
            if check is None or _open(key,check[0],b'pg-exposure-keycheck-v1')!=b'ready':raise ValueError('Invalid exposure key')
            tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            for i,blob in db.execute('SELECT id,payload FROM exposures ORDER BY id'):
                data=decode(key,i,blob)
                if data['profile_id']!=profile_id:continue
                b=brokers.get(data['broker_id']);label='Unresolved broker'
                if b:
                    try:
                        if listing_url(data['url'],b)==data['url']:label=b.domain
                    except ValueError:pass
                for eid,raw in db.execute('SELECT id,payload FROM observations WHERE exposure_id=? ORDER BY rowid',(i,)):
                    event=observation_data(key,eid,i,raw)
                    if event.get('exposure_id')!=i:
                        legacy_unbound+=1;continue
                    emit(event['at'],'listing_observation',label,event['outcome'],'operator_attested',LISTING_EVENTS)
            if 'discovery_watch' in tables:
                for i,blob in db.execute('SELECT id,payload FROM discovery_watch ORDER BY id'):
                    data=decode(key,i,blob)
                    if data['profile_id']!=profile_id:continue
                    b=brokers.get(data['broker_id'])
                    label=b.domain if b and b.domain==data['domain'] else 'Unresolved broker'
                    rows,dropped=DiscoveryWatch.history_data(data)
                    if type(dropped) is not int or dropped<0:raise ValueError('Invalid history retention')
                    watch_dropped+=dropped
                    for row in rows:
                        if row['source'] not in ('operator_attested','legacy_last_result'):raise ValueError('Invalid history source')
                        emit(row['at'],'discovery_review',label,row['outcome'],row['source'],OUTCOMES)
            if 'service_cases' in tables:
                for i,blob in db.execute('SELECT id,payload FROM service_cases ORDER BY id'):
                    data=decode(key,i,blob)
                    if data['profile_id']!=profile_id or data['service_id']!='broker-form':continue
                    host=urlsplit(data['target']).hostname
                    label=host if host in domains else 'Custom broker form'
                    for row in data['history']:
                        emit(row['at'],'broker_form',label,row['state'],'operator_attested',STATES)
    # Email metadata is local SQLite, not authenticated encrypted evidence.
    # Scope through the parent request; no raw request IDs or message digests leave this view.
    with closing(connect_local(delivery.path,readonly=True)) as db:
        db.execute('BEGIN')
        for pid,state,occurred in db.execute("""SELECT d.procedure_id,e.state,e.occurred
            FROM delivery_events e JOIN delivery d ON d.id=e.request_id
            WHERE d.profile_id=? ORDER BY e.id""",(profile_id,)):
            label=pid if pid in PROCEDURES else 'Unresolved email procedure'
            emit(occurred,'email_request',label,state,'local_delivery_metadata',EMAIL_EVENTS)
    if active_self(vault,profile_id)!=profile:raise ValueError('Profile changed; refresh timeline')
    if monthly:return monthly_counts
    rows=[item[2] for item in sorted(events,key=lambda x:x[:2],reverse=True)]
    return {'rows':rows,'counts':dict(counts),'total_events':sum(counts.values()),'display_omitted':sum(counts.values())-len(rows),
            'legacy_unbound_omitted':legacy_unbound,'older_watch_events_dropped':watch_dropped,'future_events_omitted':future_events,
            'from':start,'as_of':end,'backend_deletion_verified':False,'external_actions':0,'historical_coverage':'unknown'}
