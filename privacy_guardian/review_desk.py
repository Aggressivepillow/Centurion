"""Actionable local due queue. No outbound action without a distinct visit approval."""
from datetime import datetime,timezone
from pathlib import Path
from .review_queue import queue
from .exposure import ExposureLedger,active_self,listing_url
from .discovery_watch import DiscoveryWatch
from .service_cases import ServiceCases,OUTCOMES,GUIDES
from .services import service
from .operations import Operations,PROCEDURES,ACTIONS
from .outbound import DeliveryLedger
from .listing_verification import open_original

# Deliberately omit reserved/in-flight resolution, resubmission, and repeat
# completion claims. The specialized tracker remains available for reconciliation.
EMAIL_ACTIONS={'smtp_accepted':('acknowledged','completion_claimed','manual_review'),
               'acknowledged':('completion_claimed','manual_review'),
               'completion_claimed':('manual_review',),
               'recurrence':('manual_review',),
               'manual_review':('acknowledged','completion_claimed')}

class Desk:
    def __init__(self,root,vault,registry,delivery,operations):
        self.root=Path(root).resolve();self.vault=vault;self.registry=registry
        self.delivery=delivery;self.operations=operations
        if any(p.resolve()!=self.root for p in (vault.path.parent,registry.path.parent,delivery.path.parent,operations.path.parent)):
            raise ValueError('Data directory mismatch')
    def items(self,now=None):
        return queue(self.root,self.vault,now)
    def due(self,kind,i,now):
        item=next((r for r in self.items(now) if r['kind']==kind and r['id']==i),None)
        if item is None:raise ValueError('Task no longer due; refresh')
        return item
    def company(self,procedure_id):
        from .reply_sort import domain_of
        try:domain=domain_of(procedure_id)
        except KeyError:return procedure_id
        return next((b.name for b in self.registry.list() if b.domain==domain),domain)
    def name(self,item,now=None):
        """Readable name for one row of items(); it decides nothing."""
        try:return self.snapshot(item['kind'],item['id'],now=now,item=item)['label']
        except Exception:return 'Changed or unavailable. Refresh.'
    def snapshot(self,kind,i,*,now=None,item=None):
        now=now or datetime.now(timezone.utc)
        item=item or self.due(kind,i,now)
        actions=();visit=();label=kind;data=None
        if kind=='manual_request':
            data=next(r for r in self.operations.status(now)['due'] if r['procedure_id']==i)
            label=PROCEDURES[i]['broker']+' (legacy, unattributed)'
            # No new submissions or generic recheck that could be mistaken for verification.
            actions=tuple(a for a in ACTIONS.get(data['state'],{}) if a in ('record_acknowledged','record_completion_claim','record_denied','record_uncertain'))
        elif kind=='email_review':
            data=next(r for r in self.delivery.due(now) if r['id']==i)
            active_self(self.vault,data['profile_id'])
            label=self.company(data['procedure_id'])
            actions=EMAIL_ACTIONS.get(data['state'],())
        elif kind=='orphaned_request_review':
            label='Linked exposure unavailable — reconcile original email request locally; do not resend or reassign'
        elif kind=='listing_review':
            ledger=ExposureLedger(self.root/'exposures.vault',self.vault.key);data=ledger.get(i)
            active_self(self.vault,data['profile_id'])
            broker=next(b for b in self.registry.list() if b.id==data['broker_id'])
            listing_url(data['url'],broker);label=broker.name
            actions=('blocked','uncertain');visit=('listing',)
        elif kind=='enrolled_listing_review':
            from .listing_verification import context
            _,data,broker=context(self.root,self.vault,self.registry,self.delivery,i)
            label=broker.name+' — enrolled local reminder; scheduled network checks disabled'
            visit=('listing',)
        elif kind=='post_claim_followup':
            if item['state']=='correlation_unavailable':
                label='Unresolved listing correlation — review current broker mapping and original request locally'
            else:
                from .listing_verification import context
                _,data,broker=context(self.root,self.vault,self.registry,self.delivery,i)
                label=broker.name+' — use Post-claim follow-ups for guided evidence recording'
                visit=('listing',)
        elif kind=='discovery_review':
            watch=DiscoveryWatch(self.root,self.vault);data=watch.get(i)
            active_self(self.vault,data['profile_id'])
            broker=next(b for b in self.registry.list() if b.id==data['broker_id'] and b.domain==data['domain'])
            label=broker.name+' — '+watch.pattern(data).replace('_',' ');actions=('reviewed','no_results','potential_match','blocked','paywalled','deferred');visit=('google','bing')
        elif kind=='privacy_service_review':
            data=ServiceCases(self.root,self.vault).get(i);s=service(data['service_id'])
            label=s.name;outcome=OUTCOMES[s.scope]
            old=data['state']
            # Do not fabricate submission, recurrence or listing absence from a queue action.
            actions=('review_required',) if old!='review_required' else ()
            if old in ('submitted','review_required'):actions+=('provider_claimed',)
            if data['service_id'] in GUIDES:visit=('guide',)
        elif kind=='phone_privacy_review':
            from .phone_privacy import due_details,STATES
            data=next((d for task,d in due_details(self.vault,now=now) if task==item),None)
            if data is None:raise ValueError('Phone review changed')
            label=data['registry']+' registry — phone ending '+data['number'][-4:]
            actions=STATES;visit=('phone_guide',)
        elif kind in ('adult_consent_review','adult_case_review'):
            label="Older profile for another adult — revoke or delete it on Home > Show my details"
            # No queue-based renewal, status update or external visit.
        elif kind=='authorization_review':
            label='Authorization unavailable — no action'
        else:raise ValueError('Unknown queue kind')
        return {'item':item,'label':label,'actions':actions,'visit':visit,'snapshot':data}
    def current(self,selected,now):
        current=self.snapshot(selected['item']['kind'],selected['item']['id'],now=now)
        if current!=selected:raise ValueError('Task changed; refresh and review')
        return current
    def record(self,selected,action,*,attested=False,now=None):
        if attested is not True:raise ValueError('Explicit actual-event attestation required')
        now=now or datetime.now(timezone.utc)
        current=self.current(selected,now)
        if action not in current['actions']:raise ValueError('Action unavailable in due queue')
        kind=current['item']['kind'];i=current['item']['id'];data=current['snapshot']
        if kind=='manual_request':return self.operations.record(i,action,attested=True,now=now,expected=data)
        if kind=='email_review':return self.delivery.review(i,action,attested=True,now=now,expected=data,vault=self.vault)
        if kind=='listing_review':return ExposureLedger(self.root/'exposures.vault',self.vault.key).record(self.vault,i,action,attested=True,now=now,expected=data)
        if kind=='discovery_review':return DiscoveryWatch(self.root,self.vault).record(i,action,attested=True,now=now,expected=data)
        if kind=='privacy_service_review':return ServiceCases(self.root,self.vault).record(i,action,attested=True,now=now,expected=data)
        if kind=='phone_privacy_review':
            from .phone_privacy import record
            return record(self.vault,data['profile_id'],data['number'],data['registry'],action,attested=True,now=now,expected=data['prior'])
        raise ValueError('Review unavailable')
    def visit(self,selected,action,*,confirmed=False,now=None,opener=None):
        if confirmed is not True:raise ValueError('Explicit browser handoff required')
        self.vault.require_external_actions()
        now=now or datetime.now(timezone.utc)
        current=self.current(selected,now)
        if action not in current['visit']:raise ValueError('Visit unavailable')
        i=current['item']['id']
        if action=='listing':return open_original(self.root,self.vault,self.registry,self.delivery,i,confirmed=True,opener=opener)
        if action in ('google','bing'):return DiscoveryWatch(self.root,self.vault).launch(i,self.registry,action,confirmed=True,opener=opener)
        if action=='guide':return ServiceCases(self.root,self.vault).guide(i,confirmed=True,opener=opener,today=now.date())
        if action=='phone_guide':
            from .phone_privacy import open_guide
            return open_guide(self.root,current['snapshot']['registry'],confirmed=True,opener=opener)
        raise ValueError('Unknown visit')
