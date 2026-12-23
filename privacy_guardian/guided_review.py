"""Bounded free self-review session; no automated search or removal."""
from datetime import datetime,timezone
from pathlib import Path
from .local_storage import reading
from . import discovery_workbench as work
from . import direct_discovery as direct
from .exposure import active_self
from .discovery_watch import DiscoveryWatch
from .removal import stamp

class Session:
    @reading()
    def __init__(self,root,vault,registry,profile_id,*,confirmed=False,now=None):
        if confirmed is not True:raise ValueError('Explicit session approval required')
        self.root=Path(root).resolve();self.vault=vault;self.registry=registry;self.profile_id=profile_id
        if any(p.resolve()!=self.root for p in (vault.path.parent,registry.path.parent)):raise ValueError('Directory mismatch')
        vault.require_external_actions();active_self(vault,profile_id)
        self.started=now or datetime.now(timezone.utc)
        if self.started.tzinfo is None:raise ValueError('Timezone required')
        self.watch=DiscoveryWatch(self.root,vault)
        from .discovery_priority import listing_hints,priority
        records=[(row,self.watch.get(row['id'])) for row in self.watch.list(self.started,profile_id=profile_id)]
        if any(data['profile_id']!=profile_id for _,data in records):raise ValueError('Watch scope changed')
        brokers=work.routes(registry,today=self.started.date(),include_research=True)
        hints=listing_hints(self.root,vault,profile_id,brokers,now=self.started)
        candidates=[]
        for b in brokers:
            state=work.enrollment_state(b,[d for _,d in records])
            if state=='not_enrolled':
                rank,reason=priority(None,hints.get(b.id))
                candidates.append(((1,rank,'',b.priority!='high',b.name.casefold(),b.id),b,None,None,reason))
            elif state=='already_enrolled':
                row,data=next((r,d) for r,d in records if d['broker_id']==b.id)
                if row['due']:
                    rank,reason=priority(data,hints.get(b.id))
                    candidates.append(((0,rank,row['next_review'],b.priority!='high',b.name.casefold(),b.id),b,row['id'],data,reason))
        self.entries={b.id:{'broker':b,'watch_id':wid,'prior':prior,'result':None,'launched':False,'reason':reason} for _,b,wid,prior,reason in sorted(candidates,key=lambda x:x[0])[:work.MAX_GROUP]}

    def guard(self,bid,now):
        if now.tzinfo is None or now<self.started:raise ValueError('Invalid session time')
        if bid not in self.entries:raise ValueError('Outside session')
        e=self.entries[bid]
        if e['result'] is not None:raise ValueError('Already reviewed')
        _,brokers=work.validate(self.root,self.vault,self.registry,self.profile_id,[bid],today=now.date(),include_research=True)
        if brokers[0]!=e['broker']:raise ValueError('Broker changed')
        matches=[]
        for row in self.watch.list(now):
            data=self.watch.get(row['id'])
            if data['profile_id']==self.profile_id and (data['domain']==e['broker'].domain or data['broker_id']==bid):matches.append((row['id'],data))
        expected=[] if e['watch_id'] is None else [(e['watch_id'],e['prior'])]
        if matches!=expected:raise ValueError('Watch changed; reopen session')
        return e

    def items(self):
        active_self(self.vault,self.profile_id)
        return [{'id':bid,'name':e['broker'].name,'domain':e['broker'].domain,'due':e['prior']['next_review'] if e['prior'] else None,'launched':e['launched'],'outcome':e['result'],'reason':e['reason']} for bid,e in self.entries.items()]

    def launch(self,bid,engine,*,confirmed=False,now=None,opener=None,approved_names=None,approved_addresses=None,address_confirmed=False):
        if confirmed is not True:raise ValueError('Individual visit approval required')
        now=now or datetime.now(timezone.utc);e=self.guard(bid,now)
        args=(self.root,self.vault,self.registry,self.profile_id)
        if engine=='homepage':result=direct.open_home(*args,bid,confirmed=True,today=now.date(),opener=opener)
        else:result=work.group_search(*args,[bid],engine,confirmed=True,include_research=True,today=now.date(),opener=opener,approved_names=approved_names,approved_addresses=approved_addresses,address_confirmed=address_confirmed)
        if result:e['launched']=True
        return result

    def launch_contact(self,bid,kind,identifier,engine,*,confirmed=False,contact_confirmed=False,now=None,opener=None):
        if confirmed is not True or contact_confirmed is not True:raise ValueError('Explicit individual contact disclosure required')
        now=now or datetime.now(timezone.utc);e=self.guard(bid,now)
        result=direct.contact_search(self.root,self.vault,self.registry,self.profile_id,[bid],kind,identifier,engine,confirmed=True,contact_confirmed=True,today=now.date(),opener=opener)
        if result:e['launched']=True
        return result

    def record(self,bid,outcome,*,attested=False,now=None):
        if attested is not True or outcome not in direct.OUTCOMES:raise ValueError('Actual outcome attestation required')
        now=now or datetime.now(timezone.utc);e=self.guard(bid,now)
        if not e['launched'] and outcome!='deferred':raise ValueError('Open approved review first')
        wid=e['watch_id']
        if wid is None:
            wid=self.watch.add(self.profile_id,e['broker'],confirmed=True,now=now)
            expected=self.watch.get(wid)
            if expected['last_outcome'] is not None or expected['next_review']!=stamp(now):raise ValueError('Watch changed')
        else:expected=e['prior']
        due=self.watch.record(wid,outcome,attested=True,now=now,expected=expected)
        e['result']=outcome
        return {'outcome':outcome,'next_review':due,'exposure_verified':False,'removal_verified':False}
