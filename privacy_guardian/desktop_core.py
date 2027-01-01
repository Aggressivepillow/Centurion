"""Shared local desktop operations. No automated submissions or external scanning."""
from pathlib import Path
from .local_storage import checked_directory,checked_file
from .operations import Operations,ACTIONS
from .registry import Registry
from .research import import_research
from .vault import Vault
from .local_keys import create,unlock
from .browser_assist import open_procedure
from .outbound import DeliveryLedger,send_approved
from .mail_review import review_mailbox
from .exposure import ExposureLedger,launch_search
from .backup_set import create_backup
from .oauth_store import OAuthStore
from .oauth_sessions import enroll,review_saved,review_saved_detail
from .maintenance import health,change_local_passphrase
from .controls import paused,set_paused,require_running
from .planning import plan
from .execution import inspect,send_exposure,open_exposure_form
from .search_api import search as api_search
from .discovery_watch import DiscoveryWatch
from .followup import send as send_followup
from .data_location import data_root

def filter_brokers(rows,query='',category='All',priority='All'):
    q=query.strip().casefold()
    if len(q)>250: raise ValueError('Search too long')
    return sorted((b for b in rows if
        (not q or q in (' '.join((b.name,b.domain,b.category))).casefold())
        and (category=='All' or b.category==category)
        and (priority=='All' or b.priority==priority)),
        key=lambda b:(b.name.casefold(),b.id))

class DesktopCore:
    def __init__(self,root=None):
        self.root=Path(root) if root else data_root()
        self.root.mkdir(mode=0o700,parents=True,exist_ok=True)
        checked_directory(self.root)
        for name in ('identity.key','identity.vault','exposures.vault','screenshots.vault','oauth.vault','registry.db','operations.db','delivery.db','search-budget.db','service-credential.vault'):
            checked_file(self.root/name,missing_ok=True)
        self.registry=Registry(self.root/'registry.db')
        self.registry.seed()
        self.import_info=import_research(self.registry,coverage=False)
        from .incogni_benchmark import import_benchmark_gaps
        import_benchmark_gaps(self.registry)
        self.import_info['coverage']=self.registry.coverage()
        self.operations=Operations(self.root/'operations.db')
        self.delivery=DeliveryLedger(self.root/'delivery.db')
        self.keyfile=self.root/'identity.key'
        self.vaultfile=self.root/'identity.vault'
    def procedures(self):
        status=self.operations.status()
        tracked={x['procedure_id']:x for x in status['cases']}
        return [dict(x,state=tracked.get(x['id'],{}).get('state','not_tracked'),
            due=tracked.get(x['id'],{}).get('due')) for x in self.operations.catalog()]
    def actions(self,procedure_id):
        row=next((x for x in self.procedures() if x['id']==procedure_id),None)
        if not row: raise ValueError('Unknown procedure')
        if row['state']=='not_tracked': return ['start']
        return list(ACTIONS.get(row['state'],{}))
    def record(self,procedure_id,action,*,confirmed=False):
        if confirmed is not True: raise ValueError('Explicit attestation required')
        if action=='start': self.operations.start(procedure_id)
        else: self.operations.record(procedure_id,action,attested=True)
    def due(self):
        return self.operations.status()['due']
    def outbound_rows(self):
        return [{k:r[k] for k in ('id','procedure_id','state','updated','next_review')} for r in self.delivery.list()]
    def outbound_review(self,request_id,event,*,confirmed=False):
        self.delivery.review(request_id,event,attested=confirmed)
    def followup_email(self,vault,request_id,provider,sender,token,**kwargs):
        return send_followup(self.root,vault,self.registry,self.delivery,self.operations,request_id,provider,sender,token,**kwargs)
    def renew_email(self,vault,request_id,provider,sender,token,**kwargs):
        from .renewal import send
        return send(self.root,vault,self.registry,self.delivery,self.operations,request_id,provider,sender,token,**kwargs)
    def outbound_due(self):
        return self.delivery.due()
    def launch(self,procedure_id,*,confirmed=False):
        require_running(self.root)
        return open_procedure(procedure_id,confirmed=confirmed)
    def browser_prefill(self,vault,profile_id,procedure_id,**kwargs):
        from .playwright_assist import session
        if vault.path.parent.resolve()!=self.root.resolve():raise ValueError('Vault directory mismatch')
        return session(vault,profile_id,procedure_id=procedure_id,**kwargs)
    def one_click_form(self,vault,profile_id,procedure_id,**kwargs):
        """Roadmap Phase 3: fill and submit a reviewed form once. Allowed only while the tracked request has not been
        submitted (or a listing came back), so it can never resubmit by itself. Records the submission it observed."""
        from .playwright_assist import session,SUBMITTED
        from .expanded_routes import ASSISTED
        if procedure_id in ASSISTED:raise ValueError('Supervised prefill only')
        if vault.path.parent.resolve()!=self.root.resolve():raise ValueError('Vault directory mismatch')
        self.operations.start(procedure_id)
        row=next(r for r in self.operations.status()['cases'] if r['procedure_id']==procedure_id)
        if row['state'] not in ('not_started','recurrence'):raise ValueError('Already submitted; follow the tracker instead of resubmitting')
        result=session(vault,profile_id,procedure_id=procedure_id,submit=True,**kwargs)
        if result in SUBMITTED:self.operations.record(procedure_id,'record_submitted',attested=True,expected=row)
        return result
    def initialize_vault(self,passphrase):
        from .first_run import status
        if status(self)!='fresh':
            raise ValueError('Vault already exists, residual data present or recovery required')
        return Vault(self.vaultfile,create(self.keyfile,passphrase))
    def unlock_vault(self,passphrase):
        from .backup_set import check_db
        checked_file(self.keyfile);checked_file(self.vaultfile)
        key=unlock(self.keyfile,passphrase)
        # Authenticate existing metadata before opening a constructor that can
        # initialize schema in an empty database. Never silently rebuild it.
        check_db(self.vaultfile,key)
        return Vault(self.vaultfile,key)
    def exposure_ledger(self,vault):
        return ExposureLedger(self.root/'exposures.vault',vault.key)
    def broker(self,broker_id):
        item=self.registry.find(broker_id)
        if item is None:raise ValueError('Unknown broker')
        return item
    def search_listing(self,vault,profile_id,broker_id,engine='google',*,confirmed=False,opener=None,approved_names=None,approved_addresses=None,address_confirmed=False):
        return launch_search(vault,profile_id,self.broker(broker_id),engine,confirmed=confirmed,opener=opener,approved_names=approved_names,approved_addresses=approved_addresses,address_confirmed=address_confirmed)
    def discovery_watch(self,vault):
        return DiscoveryWatch(self.root,vault)
    def search_candidates(self,vault,profile_id,broker_id,key,**kwargs):
        return api_search(self.root,vault,profile_id,self.broker(broker_id),key,**kwargs)
    def add_listing(self,vault,profile_id,broker_id,url,attrs,*,confirmed=False):
        return self.exposure_ledger(vault).add(vault,profile_id,self.broker(broker_id),url,attrs,attested=confirmed)
    def record_listing_excerpt(self,vault,exposure_id,url,text,*,confirmed=False):
        ledger=self.exposure_ledger(vault)
        data=ledger.get(exposure_id)
        return ledger.record_excerpt(vault,exposure_id,self.broker(data['broker_id']),url,text,attested=confirmed)
    def backup_identity(self,destination,passphrase,*,include_operations=False):
        return create_backup(self.root,destination,passphrase,include_operations=include_operations)
    def compare_operational_backup(self,backup,backup_passphrase,current_passphrase,*,confirmed=False):
        if confirmed is not True or not self.is_paused():
            raise ValueError('Explicit offline confirmation and paused external actions required')
        from .recovery_comparison import compare_recovery
        result=compare_recovery(backup,self.root,backup_passphrase,current_passphrase)
        if not self.is_paused():raise ValueError('External action pause changed during comparison')
        return result
    def is_paused(self):
        return paused(self.root)
    def set_paused(self,value,*,confirmed=False):
        return set_paused(self.root,value,confirmed=confirmed)
    def removal_plan(self,vault):
        return plan(self.root,vault,self.registry,self.delivery,self.operations)
    def inspect_plan_item(self,vault,exposure_id,**kwargs):
        return inspect(self.root,vault,self.registry,self.delivery,self.operations,exposure_id,**kwargs)
    def send_plan_item(self,vault,exposure_id,provider,sender,token,**kwargs):
        return send_exposure(self.root,vault,self.registry,self.delivery,self.operations,exposure_id,provider,sender,token,**kwargs)
    def open_plan_form(self,vault,exposure_id,**kwargs):
        return open_exposure_form(self.root,vault,self.registry,self.delivery,self.operations,exposure_id,**kwargs)
    def operational_report(self,vault,**kwargs):
        from .operational_report import report
        return report(self.root,vault,self.registry,self.delivery,self.operations,**kwargs)
    def export_operational_report(self,vault,destination,**kwargs):
        from .operational_report import export
        return export(self.root,vault,self.registry,self.delivery,self.operations,destination,**kwargs)
    def health(self):
        return health(self.root)
    def stage_rotation(self,destination,old,new,*,confirmed=False,include_operations=False):
        from .rotation import stage
        return stage(self.root,destination,old,new,confirmed=confirmed,include_operations=include_operations)
    def change_passphrase(self,old,new,*,confirmed=False):
        return change_local_passphrase(self.root,old,new,confirmed=confirmed)
    def oauth_status(self,vault):
        return OAuthStore(self.root,vault).status()
    def oauth_enroll(self,vault,provider,mailbox,client,*,confirmed=False,**kwargs):
        return enroll(OAuthStore(self.root,vault),provider,mailbox,client,confirmed=confirmed,**kwargs)
    def oauth_review(self,vault,provider,*,confirmed=False,**kwargs):
        return review_saved(OAuthStore(self.root,vault),self.delivery,provider,confirmed=confirmed,**kwargs)
    def oauth_reply_detail(self,vault,provider,**kwargs):
        return review_saved_detail(OAuthStore(self.root,vault),self.delivery,provider,**kwargs)
    def send_saved_gmail(self,vault,action,identifier,**kwargs):
        from .saved_send import send
        return send(self.root,vault,self.registry,self.delivery,self.operations,OAuthStore(self.root,vault),action,identifier,**kwargs)
    def oauth_disconnect(self,vault,provider,*,confirmed=False):
        if not confirmed:raise ValueError('Explicit local disconnect approval required')
        OAuthStore(self.root,vault).disconnect(provider)
    def send_email(self,vault,profile_id,procedure_id,provider,address,token,*,approved,dedicated_confirmed=False,transport=None,today=None):
        return send_approved(vault,self.delivery,profile_id,procedure_id,provider,address,token,approve=approved,dedicated_confirmed=dedicated_confirmed,transport=transport,today=today)
    def review_mail(self,provider,address,token,*,confirmed=False,factory=None):
        require_running(self.root)
        return review_mailbox(provider,address,token,self.delivery,dedicated_confirmed=confirmed,factory=factory)
