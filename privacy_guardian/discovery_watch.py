"""Encrypted recurring self-search watchlist. Browser handoff only; no crawling."""
import hashlib
import hmac
import json
import uuid
from datetime import datetime,timezone,timedelta
from pathlib import Path
from .exposure import ExposureLedger,active_self,launch_search
from .removal import stamp

OUTCOMES={'reviewed','blocked','deferred','no_results','paywalled','potential_match'}
HISTORY_LIMIT=100
class DiscoveryWatch:
    def __init__(self,root,vault):
        root=Path(root)
        if root.resolve()!=vault.path.parent.resolve():raise ValueError('Vault directory mismatch')
        vault.list_profiles()
        self.vault=vault
        self.ledger=ExposureLedger(root/'exposures.vault',vault.key)
        with self.ledger.db() as db:
            db.execute('CREATE TABLE IF NOT EXISTS discovery_watch(id TEXT PRIMARY KEY,fingerprint TEXT UNIQUE NOT NULL,payload BLOB NOT NULL)')
    def add(self,profile_id,broker,*,confirmed=False,now=None):
        if confirmed is not True:raise ValueError('Explicit watch enrollment required')
        active_self(self.vault,profile_id);broker.validate()
        now=now or datetime.now(timezone.utc)
        fingerprint=hmac.new(self.ledger.index,json.dumps(['discovery-watch',profile_id,broker.id],separators=(',',':')).encode(),hashlib.sha256).hexdigest()
        i=str(uuid.uuid4())
        data={'profile_id':profile_id,'broker_id':broker.id,'domain':broker.domain,
              'interval_days':broker.interval_days,'next_review':stamp(now),'last_outcome':None,'last_review':None}
        with self.ledger.db() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT id,payload FROM discovery_watch WHERE fingerprint=?',(fingerprint,)).fetchone()
            if row:
                prior=self.ledger.decode(row['id'],row['payload'])
                if prior['domain']!=broker.domain:raise ValueError('Broker changed; remove and enroll again')
                return row['id']
            db.execute('INSERT INTO discovery_watch VALUES (?,?,?)',(i,fingerprint,self.ledger.seal(i,data)))
        return i
    def get(self,i):
        with self.ledger.db() as db:
            row=db.execute('SELECT payload FROM discovery_watch WHERE id=?',(i,)).fetchone()
            if row is None:raise KeyError(i)
            return self.ledger.decode(i,row['payload'])
    def list(self,now=None,*,profile_id=None):
        current=stamp(now or datetime.now(timezone.utc))
        result=[]
        with self.ledger.db() as db:
            records=[(row['id'],self.ledger.decode(row['id'],row['payload'])) for row in db.execute('SELECT id,payload FROM discovery_watch')]
        active_ids=self.vault.active_self_ids()
        for i,data in records:
            if profile_id is not None and data['profile_id']!=profile_id:continue
            active=data['profile_id'] in active_ids
            result.append({'id':i,'broker_id':data['broker_id'],'state':'active' if active else 'authorization_unavailable',
                           'next_review':data['next_review'] if active else None,
                           'due':active and data['next_review']<=current,'last_outcome':data['last_outcome'] if active else None,
                           'last_review':self.last_review(data) if active else None,
                           'pattern':self.pattern(data) if active else None,
                           'review_priority':self.review_priority(data) if active else None})
        return sorted(result,key=lambda x:(not x['due'],x['next_review'] or '',x['broker_id'] or '',x['id']))
    @staticmethod
    def last_review(data):
        # Existing encrypted records have no last_review field. Recover it from
        # the previous outcome's deterministic scheduling interval.
        if 'last_review' in data:return data['last_review']
        if data['last_outcome'] is None:return None
        delay=data['interval_days'] if data['last_outcome'] in ('reviewed','no_results') else 7
        return stamp(datetime.fromisoformat(data['next_review'])-timedelta(days=delay))
    @classmethod
    def history_data(cls,data):
        """Return bounded retained events; legacy last result is explicitly reconstructed."""
        if 'review_history' in data:
            return [dict(row) for row in data['review_history']],data.get('history_dropped',0)
        if data['last_outcome'] is None:return [],0
        return [{'at':cls.last_review(data),'outcome':data['last_outcome'],'source':'legacy_last_result'}],0

    def history(self,i,profile_id):
        active_self(self.vault,profile_id)
        data=self.get(i)
        if data['profile_id']!=profile_id:raise ValueError('Watch does not belong to selected profile')
        rows,dropped=self.history_data(data)
        active_self(self.vault,profile_id)
        return {'events':rows,'dropped':dropped,'absence_verified':False,'removal_verified':False}

    @classmethod
    def pattern(cls,data):
        rows,_=cls.history_data(data)
        outcomes=[r['outcome'] for r in rows]
        if not outcomes:return 'not_reviewed'
        if outcomes[-1]=='potential_match':
            if 'no_results' in outcomes[:-1]:return 'potential_match_after_no_results'
            if outcomes.count('potential_match')>1:return 'repeated_potential_match'
        if len(outcomes)>=2 and all(o in ('blocked','paywalled') for o in outcomes[-2:]):return 'repeated_access_limit'
        return 'no_specific_pattern'

    @classmethod
    def review_priority(cls,data):
        """Rank already-due work only; never infer a confirmed exposure."""
        pattern=cls.pattern(data)
        if pattern=='potential_match_after_no_results':return 0
        if pattern=='repeated_potential_match':return 1
        if data['last_outcome']=='potential_match':return 2
        if pattern=='repeated_access_limit':return 3
        return 4

    def launch(self,i,registry,engine='google',*,confirmed=False,opener=None,approved_names=None,approved_addresses=None,address_confirmed=False):
        if confirmed is not True:raise ValueError('Explicit search disclosure approval required')
        if registry.path.parent.resolve()!=self.vault.path.parent.resolve():raise ValueError('Registry directory mismatch')
        data=self.get(i)
        broker=next((b for b in registry.list() if b.id==data['broker_id']),None)
        if not broker or broker.domain!=data['domain']:raise ValueError('Broker changed; review watch')
        broker.validate()
        return launch_search(self.vault,data['profile_id'],broker,engine,confirmed=True,opener=opener,approved_names=approved_names,approved_addresses=approved_addresses,address_confirmed=address_confirmed)
    def record(self,i,outcome,*,attested=False,now=None,expected=None):
        if attested is not True or outcome not in OUTCOMES:raise ValueError('Actual review outcome must be attested')
        now=now or datetime.now(timezone.utc)
        with self.ledger.db() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT payload FROM discovery_watch WHERE id=?',(i,)).fetchone()
            if not row:raise KeyError(i)
            data=self.ledger.decode(i,row['payload'])
            active_self(self.vault,data['profile_id'])
            if expected is not None and data!=expected:raise ValueError('Watch changed during review')
            current=stamp(now)
            previous=self.last_review(data)
            if (previous is not None and current<=previous) or (previous is None and current<data['next_review']):
                raise ValueError('Review timestamp must follow enrollment and any prior review')
            delay=data['interval_days'] if outcome in ('reviewed','no_results') else 7
            history,dropped=self.history_data(data)
            history.append({'at':current,'outcome':outcome,'source':'operator_attested'})
            excess=max(0,len(history)-HISTORY_LIMIT)
            data.update(review_history=history[excess:],history_dropped=dropped+excess,
                        last_outcome=outcome,last_review=current,next_review=stamp(now+timedelta(days=delay)))
            db.execute('UPDATE discovery_watch SET payload=? WHERE id=?',(self.ledger.seal(i,data),i))
        return data['next_review']
    def remove(self,i,*,confirmed=False):
        if confirmed is not True:raise ValueError('Explicit watch removal approval required')
        with self.ledger.db() as db:
            return db.execute('DELETE FROM discovery_watch WHERE id=?',(i,)).rowcount==1
