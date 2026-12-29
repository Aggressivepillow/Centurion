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
    def add_batch(self,profile_id,registry,selection,*,confirmed=False,now=None,reviewed_search=False):
        """Enroll an explicitly previewed set of current search-only routes atomically."""
        from .discovery_workbench import routes
        if confirmed is not True:raise ValueError('Explicit batch enrollment required')
        if registry.path.parent.resolve()!=self.vault.path.parent.resolve():raise ValueError('Registry directory mismatch')
        if not isinstance(selection,(list,tuple)) or not 1<=len(selection)<=25:
            raise ValueError('Select one to 25 brokers')
        if any(not isinstance(b,(list,tuple)) or len(b)!=3 or not isinstance(b[0],str) or not isinstance(b[1],str) or type(b[2]) is not int for b in selection):
            raise ValueError('Expected broker ID, domain and interval preview')
        if len({b[0] for b in selection})!=len(selection) or len({b[1] for b in selection})!=len(selection):
            raise ValueError('Duplicate broker or domain')
        now=now or datetime.now(timezone.utc)
        current=stamp(now)
        profile=active_self(self.vault,profile_id)
        if type(reviewed_search) is not bool:raise ValueError('Invalid search choice')
        if reviewed_search:self.vault.require_external_actions()
        def latest():
            return {b.id:b for b in routes(registry,today=now.date(),include_research=not reviewed_search,
                                           include_reviewed_email=reviewed_search)}
        allowed=latest()
        chosen=[]
        for bid,domain,interval in selection:
            b=allowed.get(bid)
            if b is None or (b.domain,b.interval_days)!=(domain,interval):
                raise ValueError('Broker route or interval changed; refresh preview')
            chosen.append(b)
        added=[];existing=[]
        with self.ledger.db() as db:
            db.execute('BEGIN IMMEDIATE')
            by_id={};by_domain={}
            for row in db.execute('SELECT id,payload FROM discovery_watch'):
                data=self.ledger.decode(row['id'],row['payload'])
                if data['profile_id']==profile_id:
                    by_id.setdefault(data['broker_id'],[]).append((row['id'],data))
                    by_domain.setdefault(data['domain'],[]).append((row['id'],data))
            for b in chosen:
                matches=by_id.get(b.id,[])
                domains=by_domain.get(b.domain,[])
                if matches or domains:
                    if len(matches)!=1 or matches!=domains or matches[0][1]['domain']!=b.domain:
                        raise ValueError('Existing alias or changed domain; resolve manually')
                    existing.append(matches[0][0]);continue
                i=str(uuid.uuid4())
                fingerprint=hmac.new(self.ledger.index,json.dumps(['discovery-watch',profile_id,b.id],separators=(',',':')).encode(),hashlib.sha256).hexdigest()
                data={'profile_id':profile_id,'broker_id':b.id,'domain':b.domain,
                      'interval_days':b.interval_days,'next_review':current,'last_outcome':None,'last_review':None}
                if reviewed_search:data['reviewed_search']=True
                db.execute('INSERT INTO discovery_watch VALUES (?,?,?)',(i,fingerprint,self.ledger.seal(i,data)))
                added.append(i)
            if active_self(self.vault,profile_id)!=profile:raise ValueError('Profile changed')
            if reviewed_search:self.vault.require_external_actions()
            fresh=latest()
            if any(fresh.get(b.id)!=b for b in chosen):raise ValueError('Broker registry changed')
        return {'added':len(added),'existing':len(existing),'watch_ids':added+existing,'external_requests':0}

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
        broker=registry.find(data['broker_id'])
        if not broker or broker.domain!=data['domain']:raise ValueError('Broker changed; review watch')
        broker.validate()
        return launch_search(self.vault,data['profile_id'],broker,engine,confirmed=True,opener=opener,approved_names=approved_names,approved_addresses=approved_addresses,address_confirmed=address_confirmed)
    def record_public(self,i,profile_id,registry,outcome,*,expected,confirmed=False,now=None):
        """Log a completed external public-index review, never a listing observation."""
        from .discovery_session import Session
        from .autopilot import guard
        if confirmed is not True or outcome not in ('no_results','potential_match','blocked','deferred'):
            raise ValueError('Confirm a completed public search')
        now=now or datetime.now(timezone.utc)
        guard(self.vault,'Discovery')
        session=Session(self.vault.path.parent,self.vault,registry,profile_id,confirmed=True,now=now)
        try:
            session.guard(i,now)
            if expected!=session.tasks[i][0]:raise ValueError('Refresh this watch')
            return self.record(i,outcome,attested=True,now=now,expected=expected,_public=True)
        finally:session.close()

    def record(self,i,outcome,*,attested=False,now=None,expected=None,_public=False):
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
            if _public:
                from .autopilot import guard
                guard(self.vault,'Discovery')
                self.vault.require_external_actions()
                history[-1]['method']='public_index'
            excess=max(0,len(history)-HISTORY_LIMIT)
            data.update(review_history=history[excess:],history_dropped=dropped+excess,
                        last_outcome=outcome,last_review=current,next_review=stamp(now+timedelta(days=delay)))
            db.execute('UPDATE discovery_watch SET payload=? WHERE id=?',(self.ledger.seal(i,data),i))
        return data['next_review']
    def remove(self,i,*,confirmed=False,expected=None,profile_id=None):
        if confirmed is not True:raise ValueError('Explicit watch removal approval required')
        if profile_id is not None and expected is None:
            raise ValueError('Scoped removal requires reviewed watch')
        with self.ledger.db() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT payload FROM discovery_watch WHERE id=?',(i,)).fetchone()
            if row is None:
                if expected is not None:raise ValueError('Watch changed during review')
                return False
            if expected is not None or profile_id is not None:
                data=self.ledger.decode(i,row['payload'])
                if data!=expected:raise ValueError('Watch changed during review')
                if profile_id is not None:
                    if data['profile_id']!=profile_id:raise ValueError('Watch scope changed')
                    active_self(self.vault,profile_id)
            return db.execute('DELETE FROM discovery_watch WHERE id=?',(i,)).rowcount==1
