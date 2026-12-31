"""Broker discovery metadata and fail-closed integration eligibility."""
import json
import re
import sqlite3
from dataclasses import asdict, dataclass
from datetime import date
from urllib.parse import urlsplit
from pathlib import Path
from .local_storage import connect_local

METHODS={'web_form','email','api','manual','unknown'}
PRIORITIES={'high','normal','low'}
FIELDS={'legal_name','aliases','addresses','emails','phones','birth_date','employers','education','usernames','websites'}

@dataclass(frozen=True)
class Broker:
    id: str
    name: str
    domain: str
    category: str
    priority: str='normal'
    method: str='unknown'
    opt_out_url: str=''
    source_url: str=''
    verified_on: str=''
    allowed_fields: tuple=()
    interval_days: int=30
    adapter: str=''
    # No live adapter has been shipped. This is metadata, not execution authorization.

    def validate(self):
        if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,63}',self.id):
            raise ValueError('Invalid broker ID')
        if not isinstance(self.name,str) or not self.name.strip() or not isinstance(self.category,str) or not self.category.strip():
            raise ValueError('Name and category required')
        if not re.fullmatch(r'[a-z0-9-]+(?:\.[a-z0-9-]+)+',self.domain):
            raise ValueError('Expected a DNS domain')
        if self.priority not in PRIORITIES or self.method not in METHODS:
            raise ValueError('Invalid priority or method')
        if type(self.interval_days) is not int or not 7<=self.interval_days<=365:
            raise ValueError('Invalid scan interval')
        if not set(self.allowed_fields)<=FIELDS:
            raise ValueError('Unsupported disclosure field')
        for url in (self.opt_out_url,self.source_url):
            if not url: continue
            p=urlsplit(url)
            if p.scheme!='https' or not p.hostname or p.username or p.password or p.port not in (None,443):
                raise ValueError('HTTPS official URLs required')
            if p.hostname!=self.domain and not p.hostname.endswith('.'+self.domain):
                raise ValueError('Off-domain URL requires separately reviewed policy')
        if self.verified_on:
            d=date.fromisoformat(self.verified_on)
            if d>date.today() or not self.source_url or not self.opt_out_url or self.method=='unknown':
                raise ValueError('Verified metadata requires official source, procedure and valid date')
        return self

    def readiness(self,today=None):
        self.validate()
        today=today or date.today()
        if not self.verified_on: return 'unverified'
        age=(today-date.fromisoformat(self.verified_on)).days
        if age<0 or age>90: return 'revalidation_required'
        return 'procedure_documented' if not self.adapter else 'adapter_review_required'

# These are names/domains to investigate, not verified integrations or current opt-out URLs.
CANDIDATES=[
    ('inmar','Inmar','inmar.com','marketing'),
    ('equifax','Equifax','equifax.com','risk_data'),
    ('comscore','Comscore','comscore.com','marketing'),
    ("experian","Experian","experian.com","marketing"),
    ("lusha","Lusha","lusha.com","professional"),
    ("seamless-ai","Seamless.AI","seamless.ai","professional"),
    ('spokeo','Spokeo','spokeo.com','people_search'),
    ('whitepages','Whitepages','whitepages.com','people_search'),
    ('beenverified','BeenVerified','beenverified.com','people_search'),
    ('peoplefinders','PeopleFinders','peoplefinders.com','people_search'),
    ('radaris','Radaris','radaris.com','people_search'),
    ('fastpeoplesearch','FastPeopleSearch','fastpeoplesearch.com','people_search'),
    ('truepeoplesearch','TruePeopleSearch','truepeoplesearch.com','people_search'),
    ('nuwber','Nuwber','nuwber.com','people_search'),
    ('acxiom','Acxiom','acxiom.com','marketing'),
    ('data-axle','Data Axle','data-axle.com','marketing'),
    ('zoominfo','ZoomInfo','zoominfo.com','professional'),
    ('rocketreach','RocketReach','rocketreach.co','professional'),
    ('intelius','Intelius','intelius.com','people_search'),
    ('truthfinder','TruthFinder','truthfinder.com','people_search'),
    ('instant-checkmate','Instant Checkmate','instantcheckmate.com','people_search'),
    ('family-tree-now','FamilyTreeNow','familytreenow.com','people_search'),
    ('clustrmaps','ClustrMaps','clustrmaps.com','people_search'),
    ('apollo','Apollo','apollo.io','professional'),
    ('us-search','US Search','ussearch.com','people_search'),
    ('peoplelooker','PeopleLooker','peoplelooker.com','people_search'),
    ('epsilon','Epsilon','epsilon.com','marketing'),
    ('lexisnexis','LexisNexis Risk Solutions','risk.lexisnexis.com','risk_data'),
    ('mylife','MyLife','mylife.com','people_search'),
    ('clustal','Clustal','clustal.org','people_search'),
    ('nictusa','Clustal (nictusa.com)','nictusa.com','people_search'),
    ('men-stopping-violence','Men Stopping Violence','menstoppingviolence.org','people_search'),
    ('unpan','UNPAN','unpan.org','people_search'),
    ('thisnation','ThisNation','thisnation.com','people_search'),
    ('cyberbackgroundchecks','CyberBackgroundChecks','cyberbackgroundchecks.com','people_search'),
]

class Registry:
    def __init__(self,path):
        self.path=Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        self._execute('CREATE TABLE IF NOT EXISTS broker_registry(id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
    def _execute(self,query,args=()):
        db=connect_local(self.path)
        try:
            with db: return db.execute(query,args).fetchall()
        finally: db.close()
    def seed(self):
        rows=[Broker(*x,priority='high' if x[3]=='people_search' else 'normal').validate() for x in CANDIDATES]
        db=connect_local(self.path)
        try:
            with db: db.executemany('INSERT OR IGNORE INTO broker_registry VALUES (?,?)',[(x.id,json.dumps(asdict(x))) for x in rows])
        finally: db.close()
    def save(self,broker):
        broker.validate()
        self._execute('INSERT INTO broker_registry VALUES (?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload',(broker.id,json.dumps(asdict(broker))))
    def find(self, broker_id):
        rows = self._execute('SELECT payload FROM broker_registry WHERE id=?', (broker_id,))
        if not rows:
            return None
        broker = Broker(**json.loads(rows[0][0])).validate()
        if broker.id != broker_id:
            raise ValueError('Registry key mismatch')
        return broker

    def list(self):
        return [Broker(**json.loads(x[0])) for x in self._execute('SELECT payload FROM broker_registry ORDER BY id')]
    def import_candidates(self,records):
        # All imports are unverified metadata. Never accept adapter or approved fields from external data.
        if not isinstance(records,list) or len(records)>10000: raise ValueError('Expected bounded record list')
        rows=[]
        for r in records:
            rows.append(Broker(r['id'],r['name'],r['domain'],r['category']).validate())
        db=connect_local(self.path)
        try:
            with db:
                before=db.total_changes
                db.executemany('INSERT OR IGNORE INTO broker_registry VALUES (?,?)',[(x.id,json.dumps(asdict(x))) for x in rows])
                return db.total_changes-before
        finally: db.close()
    def coverage(self):
        states = [broker.readiness() for broker in self.list()]
        return {'known':len(states),'documented':sum(s in ('procedure_documented','adapter_review_required') for s in states),
                'live_integrations':0,'unverified':states.count('unverified')}
