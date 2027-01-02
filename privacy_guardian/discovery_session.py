"""Bounded, explicitly approved due-watch discovery. Results stay in memory."""
from datetime import datetime,timezone
from pathlib import Path
from .discovery_watch import DiscoveryWatch
from .discovery_workbench import routes
from .exposure import active_self,ExposureLedger
from .search_api import search
from .removal import stamp

class Session:
    def __init__(self,root,vault,registry,profile_id,*,confirmed=False,limit=5,now=None):
        self.root=Path(root).resolve();self.vault=vault;self.registry=registry
        if confirmed is not True or type(limit) is not int or not 1<=limit<=5:
            raise ValueError('Explicit bounded session approval required')
        if any(p.resolve()!=self.root for p in (vault.path.parent,registry.path.parent)):
            raise ValueError('Data directory mismatch')
        vault.require_external_actions()
        self.profile_id=profile_id;self.profile=active_self(vault,profile_id)
        self.limit=limit;self.attempted=set();self.closed=False
        self.tasks={}
        if not (self.root/'exposures.vault').is_file():return
        now=now or datetime.now(timezone.utc)
        watch=DiscoveryWatch(self.root,vault)
        current={b.id:b for b in routes(registry,today=now.date(),include_reviewed_email=True)}
        from .planning import ROUTES
        for row in watch.list(now):
            if not row['due']:continue
            data=watch.get(row['id'])
            b=current.get(data['broker_id'])
            if b and b.domain not in ROUTES and data.get('reviewed_search') is not True:continue
            if data['profile_id']==profile_id and b and b.domain==data['domain']:
                self.tasks[row['id']]=(data,b)
    def items(self):
        if self.closed:return []
        return [{'id':i,'broker':b.name,'domain':b.domain,'due':data['next_review'],'attempted':i in self.attempted}
                for i,(data,b) in sorted(self.tasks.items(),key=lambda item:(item[1][0]['next_review'],item[1][1].priority!='high',item[1][1].name.casefold(),item[0]))]
    def guard(self,i,now,*,after=False):
        if self.closed or i not in self.tasks:raise ValueError('Session or task unavailable')
        if not after and (i in self.attempted or len(self.attempted)>=self.limit):raise ValueError('Session attempt limit reached or task already attempted')
        self.vault.require_external_actions()
        if active_self(self.vault,self.profile_id)!=self.profile:raise ValueError('Profile changed')
        data,b=self.tasks[i]
        if DiscoveryWatch(self.root,self.vault).get(i)!=data or data['next_review']>stamp(now):
            raise ValueError('Watch changed or no longer due')
        if b not in routes(self.registry,today=now.date(),include_reviewed_email=data.get("reviewed_search") is True):raise ValueError('Broker route changed or expired')
        return b
    def run_one(self,i,key,*,confirmed=False,billing_confirmed=False,now=None,transport=None,provider='brave'):
        if confirmed is not True or billing_confirmed is not True:raise ValueError('Explicit query and billing consent required')
        now=now or datetime.now(timezone.utc)
        b=self.guard(i,now)
        # Count failures as session attempts; no automatic retry or delay loop.
        self.attempted.add(i)
        r=search(self.root,self.vault,self.profile_id,b,key,confirmed=True,billing_confirmed=True,transport=transport,now=now,rank=True,provider=provider)
        self.guard(i,now,after=True)
        ledger=ExposureLedger(self.root/'exposures.vault',self.vault.key)
        known={}
        for row in ledger.list(self.vault,now):
            data=ledger.get(row['id'])
            if data['profile_id']==self.profile_id:
                known[data['url']]=data['state']
        candidates=[{'url':u,'classification':'previously_tracked' if u in known else 'new_unverified_candidate',
                     'signals':r.get('signals',{}).get(u),'prior_state':known.get(u)} for u in r['urls']]
        # New leads first; previously absent targets next, then other known URLs.
        candidates.sort(key=lambda c:(0 if c['prior_state'] is None else 1 if c['prior_state']=='operator_observed_absent' else 2,-(c['signals'] or 0)))
        return {'candidates':candidates,'broker_id':b.id,'monthly_attempts':r['monthly_attempts'],
                'remaining_session_attempts':self.limit-len(self.attempted),'watch_completed':False,'exposure_verified':False}
    def close(self):
        self.closed=True;self.tasks.clear();self.attempted.clear();self.profile=None
