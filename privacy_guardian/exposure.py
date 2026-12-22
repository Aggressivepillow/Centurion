"""Local encrypted observation ledger for user-reviewed public listings.
No unattended requests, scraping, or inferred removal from search failures.
"""
import hashlib
import hmac
import json
import re
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime,timezone,timedelta
from pathlib import Path
from .local_storage import connect_local
from urllib.parse import urlsplit,urlunsplit,urlencode
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from .vault import _seal,_open
from .discovery import Listing,Match,match
from .removal import stamp

def now_utc():return datetime.now(timezone.utc)

def active_self(vault,profile_id):
    profile=vault.get(profile_id)
    if profile.get('authorization')!='self':raise ValueError('Active self profile required')
    return profile

# Sites whose listing page is identified by one reviewed query parameter: domain -> (exact path, parameter).
LISTING_QUERY={'mylife.com':('/site/ob/init/ps-bgc.pubview','epid')}

def _listing_query(p,broker):
    """The single reviewed identifier for this exact page, or '' for every other address. Other parameters are dropped."""
    path,name=LISTING_QUERY.get(broker.domain,(None,None))
    if path is None or p.path!=path:return ''
    values=[v for k,_,v in (part.partition('=') for part in p.query.split('&')) if k==name]
    if len(values)!=1 or not re.fullmatch(r'[A-Za-z0-9._~-]{1,128}',values[0]):raise ValueError('Listing identifier missing or invalid')
    return name+'='+values[0]

def listing_url(value,broker):
    if not isinstance(value,str) or len(value)>2048 or any(ord(c)<33 or ord(c)==127 for c in value) or '\\' in value:
        raise ValueError('Invalid listing URL')
    p=urlsplit(value)
    if p.scheme!='https' or not p.hostname or p.username or p.password or p.port not in (None,443) or p.fragment:
        raise ValueError('Use the HTTPS listing URL without query parameters or fragments')
    if p.hostname!=broker.domain and not p.hostname.endswith('.'+broker.domain):
        raise ValueError('Listing is outside selected broker domain')
    if not p.path or p.path=='/':raise ValueError('Use a specific listing, not a homepage')
    query=_listing_query(p,broker)
    if p.query and not query:raise ValueError('Use the HTTPS listing URL without query parameters or fragments')
    return urlunsplit(('https',p.hostname,p.path,query,''))

def search_url(vault,profile_id,broker,engine='google',*,approved_names=None,approved_addresses=None):
    vault.require_external_actions()
    profile=active_self(vault,profile_id)
    name=profile['attributes'].get('legal_name')
    if isinstance(name,list):name=name[0] if name else ''
    if not isinstance(name,str) or not name.strip() or len(name)>200 or any(not c.isprintable() or c in '"\\' for c in name):
        raise ValueError('A valid profile name is required')
    broker.validate()
    hosts={'google':'https://www.google.com/search','bing':'https://www.bing.com/search'}
    if engine not in hosts:raise ValueError('Unsupported search engine')
    # Name and public broker domain by default. Address requires separate opt-in.
    if approved_names is not None:
        from .name_variants import clause
        names=clause(profile,approved_names)
    else:names='"'+name+'"'
    if approved_addresses is not None:
        from .address_variants import clause as address_clause
        names+=' '+address_clause(profile,approved_addresses)
    return hosts[engine]+'?'+urlencode({'q':f'site:{broker.domain} {names}'})

def launch_search(vault,profile_id,broker,engine='google',*,confirmed=False,opener=None,approved_names=None,approved_addresses=None,address_confirmed=False):
    if confirmed is not True:raise ValueError('Explicit approval to disclose name to search provider required')
    if approved_addresses is not None and address_confirmed is not True:raise ValueError('Separate address disclosure approval required')
    import webbrowser
    return bool((opener or webbrowser.open)(search_url(vault,profile_id,broker,engine,approved_names=approved_names,approved_addresses=approved_addresses)))

def recurrence_context(data):
    # An inconclusive check must not erase a previously observed recurrence.
    # Retain the context separately from current presence/absence confidence.
    return (data.get('state') in ('operator_observed_absent','observed_recurrence')
            or data.get('last_conclusive')=='absent'
            or data.get('recurrence_context') is True)

def review_delay(state):
    # Recurrence evidence is only fresh for seven days for supervised renewal.
    # Prompt a next-day review, without making any submission eligible itself.
    if state=='observed_recurrence':return 1
    if state=='review_required':return 7
    return 30

def aad(i):return b'pg-exposure-v1:'+i.encode('ascii')

def observation_data(key,event_id,exposure_id,blob):
    """Validate authenticated parent binding; legacy events remain unbound."""
    data=json.loads(_open(key,blob,aad(event_id)))
    if 'exposure_id' in data and data['exposure_id']!=exposure_id:
        raise ValueError('Observation parent binding mismatch')
    return data

class ExposureLedger:
    def __init__(self,path,key):
        if not isinstance(key,bytes) or len(key)!=32:raise ValueError('Vault key required')
        self.key=HKDF(algorithm=hashes.SHA256(),length=32,salt=None,info=b'pg-exposure-data-v1').derive(key)
        self.index=HKDF(algorithm=hashes.SHA256(),length=32,salt=None,info=b'pg-exposure-index-v1').derive(key)
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.db() as db:
            db.executescript("""CREATE TABLE IF NOT EXISTS exposures(id TEXT PRIMARY KEY, fingerprint TEXT UNIQUE NOT NULL, payload BLOB NOT NULL);
            CREATE TABLE IF NOT EXISTS exposure_meta(name TEXT PRIMARY KEY,value BLOB NOT NULL);
            CREATE TABLE IF NOT EXISTS observations(id TEXT PRIMARY KEY, exposure_id TEXT NOT NULL REFERENCES exposures(id),payload BLOB NOT NULL);""")
            db.execute('BEGIN IMMEDIATE')
            row=db.execute("SELECT value FROM exposure_meta WHERE name='keycheck'").fetchone()
            if row is None:
                if db.execute('SELECT count(*) FROM exposures').fetchone()[0]:raise ValueError('Missing key metadata')
                db.execute("INSERT INTO exposure_meta VALUES ('keycheck',?)",(_seal(self.key,b'ready',b'pg-exposure-keycheck-v1'),))
            elif _open(self.key,row[0],b'pg-exposure-keycheck-v1')!=b'ready':raise ValueError('Invalid key')
            db.execute('CREATE INDEX IF NOT EXISTS observations_exposure ON observations(exposure_id)')
    @contextmanager
    def db(self):
        db=connect_local(self.path);db.row_factory=sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            with db:yield db
        finally:db.close()
    def seal(self,i,data):
        return _seal(self.key,json.dumps(data,ensure_ascii=False).encode(),aad(i))
    def decode(self,i,data):
        return json.loads(_open(self.key,data,aad(i)))
    def event(self,db,i,outcome,now,*,evidence=None):
        eid=str(uuid.uuid4())
        data={'outcome':outcome,'at':stamp(now),'exposure_id':i}
        if evidence is not None:data['evidence']=evidence
        db.execute('INSERT INTO observations VALUES (?,?,?)',(eid,i,self.seal(eid,data)))
    def check_vault(self,vault):
        if self.path.parent.resolve()!=vault.path.parent.resolve():raise ValueError('Data directory mismatch')
    def add(self,vault,profile_id,broker,url,attributes,*,attested=False,now=None):
        if attested is not True:raise ValueError('Attest that the public listing was actually inspected')
        self.check_vault(vault)
        profile=active_self(vault,profile_id)
        broker.validate()
        url=listing_url(url,broker)
        listing=Listing(broker.id,'observed',url,attributes).validate(broker)
        confidence=match(profile,listing)
        if confidence==Match.NONE:raise ValueError('No matching identity; do not create an exposure')
        now=now or now_utc()
        fingerprint=hmac.new(self.index,json.dumps([profile_id,broker.id,url],separators=(',',':')).encode(),hashlib.sha256).hexdigest()
        i=str(uuid.uuid4())
        data={'profile_id':profile_id,'broker_id':broker.id,'url':url,'confidence':confidence.value,
              'state':'observed_present' if confidence==Match.HIGH else 'identity_review_required',
              'next_review':stamp(now+timedelta(days=30)),'updated':stamp(now)}
        # Persist no observed raw personal attributes.
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            if active_self(vault,profile_id)!=profile:raise ValueError('Profile changed during observation')
            row=db.execute('SELECT id FROM exposures WHERE fingerprint=?',(fingerprint,)).fetchone()
            if row:
                existing=db.execute('SELECT payload FROM exposures WHERE id=?',(row['id'],)).fetchone()
                prior=self.decode(row['id'],existing['payload'])
                if stamp(now)<prior['updated']:raise ValueError('Observation predates current record')
                if (prior['confidence']!=confidence.value or prior['state'] in ('operator_observed_absent','review_required')
                    or (prior['state']=='observed_recurrence' and confidence==Match.HIGH and stamp(now)>prior['updated'])):
                    recurrence=recurrence_context(prior)
                    state=('observed_recurrence' if recurrence else 'observed_present') if confidence==Match.HIGH else 'identity_review_required'
                    prior.update(confidence=confidence.value,state=state,updated=stamp(now),next_review=stamp(now+timedelta(days=review_delay(state))))
                    if confidence==Match.HIGH:prior['last_conclusive']='present'
                    prior['recurrence_context']=recurrence
                    db.execute('UPDATE exposures SET payload=? WHERE id=?',(self.seal(row['id'],prior),row['id']))
                    self.event(db,row['id'],'identity_corroborated' if confidence==Match.HIGH else 'identity_review_required',now)
                return row['id']
            db.execute('INSERT INTO exposures VALUES (?,?,?)',(i,fingerprint,self.seal(i,data)))
            self.event(db,i,data['state'],now)
        return i
    def add_excerpt(self,vault,profile_id,broker,url,text,*,attested=False,now=None):
        """Create or refresh a corroborated listing atomically from transient text."""
        if attested is not True:raise ValueError('Actual fresh single-listing inspection required')
        if self.path.parent.resolve()!=vault.path.parent.resolve():raise ValueError('Data directory mismatch')
        from .evidence import assess
        vault.require_external_actions()
        profile=active_self(vault,profile_id)
        broker.validate();url=listing_url(url,broker)
        result=assess(profile,text)
        if result['classification']!='corroborated_presence':
            return dict(result,id=None,state='not_recorded',removal_verified=False)
        now=now or now_utc();t=stamp(now)
        fingerprint=hmac.new(self.index,json.dumps([profile_id,broker.id,url],separators=(',',':')).encode(),hashlib.sha256).hexdigest()
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            vault.require_external_actions()
            if active_self(vault,profile_id)!=profile:raise ValueError('Profile changed during review')
            row=db.execute('SELECT id,payload FROM exposures WHERE fingerprint=?',(fingerprint,)).fetchone()
            if row:
                i=row['id'];data=self.decode(i,row['payload'])
                if t<data['updated']:raise ValueError('Observation predates current record')
                recurrence=recurrence_context(data)
            else:
                i=str(uuid.uuid4())
                data={'profile_id':profile_id,'broker_id':broker.id,'url':url}
                recurrence=False
            state='observed_recurrence' if recurrence else 'observed_present'
            data.update(confidence=Match.HIGH.value,state=state,last_conclusive='present',recurrence_context=recurrence,updated=t,next_review=stamp(now+timedelta(days=review_delay(state))))
            if row:db.execute('UPDATE exposures SET payload=? WHERE id=?',(self.seal(i,data),i))
            else:db.execute('INSERT INTO exposures VALUES (?,?,?)',(i,fingerprint,self.seal(i,data)))
            digest=hmac.new(self.index,b'pg-excerpt-v1:'+i.encode('ascii')+b'\x00'+text.encode('utf-8'),hashlib.sha256).hexdigest()
            self.event(db,i,'excerpt_corroborated_presence',now,evidence=dict(result,method='operator_supplied_plain_text',keyed_digest=digest))
        return dict(result,id=i,state=state,removal_verified=False)
    def get(self,i):
        with self.db() as db:
            row=db.execute('SELECT payload FROM exposures WHERE id=?',(i,)).fetchone()
            if not row:raise KeyError(i)
            return self.decode(i,row['payload'])
    def active_snapshot(self,vault):
        # Per-operation decrypted rows for read-only correlation. Never an action grant.
        self.check_vault(vault)
        active=vault.active_self_ids()
        with self.db() as db:
            for row in db.execute('SELECT id,payload FROM exposures ORDER BY id'):
                data=self.decode(row['id'],row['payload'])
                if data['profile_id'] in active:yield row['id'],data

    def list(self,vault,now=None,*,profile_id=None):
        self.check_vault(vault)
        t=stamp(now or now_utc())
        results=[]
        with self.db() as db:
            records=[(row['id'],self.decode(row['id'],row['payload'])) for row in db.execute('SELECT id,payload FROM exposures ORDER BY id')]
        active_ids=vault.active_self_ids()
        for i,data in records:
            if profile_id is not None and data['profile_id']!=profile_id:continue
            active=data['profile_id'] in active_ids
            results.append({'id':i,'broker_id':data['broker_id'],'state':data['state'] if active else 'authorization_unavailable',
                            'confidence':data['confidence'],'next_review':data['next_review'] if active else None,
                            'due':bool(active and data['next_review'] and data['next_review']<=t)})
        return results
    def target(self,vault,i):
        self.check_vault(vault)
        vault.require_external_actions()
        data=self.get(i);active_self(vault,data['profile_id']);return data['url']
    def record(self,vault,i,outcome,*,attested=False,now=None,expected=None,verification_marker=None):
        if attested is not True:raise ValueError('Actual observation must be attested')
        self.check_vault(vault)
        if outcome not in ('present','explicit_absence','blocked','uncertain'):
            raise ValueError('Unsupported observation')
        now=now or now_utc()
        if verification_marker is not None:
            if expected is None or (outcome,verification_marker) not in (('explicit_absence','explicit_listing_not_found'),('explicit_absence','http_404_or_410'),('blocked','access_blocked'),('uncertain','inconclusive')):
                raise ValueError('Invalid guided observation')
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT payload FROM exposures WHERE id=?',(i,)).fetchone()
            if not row:raise KeyError(i)
            data=self.decode(i,row['payload'])
            active_self(vault,data['profile_id'])
            if expected is not None and data!=expected:raise ValueError('Listing changed during review')
            if stamp(now)<data['updated']:raise ValueError('Observation predates current record')
            if data['confidence']!=Match.HIGH.value and outcome in ('present','explicit_absence'):
                raise ValueError('Identity is ambiguous; do not infer removal or recurrence')
            if outcome=='present':
                recurrence=recurrence_context(data)
                state='observed_recurrence' if recurrence else 'observed_present'
                data.update(last_conclusive='present',recurrence_context=recurrence)
            elif outcome=='explicit_absence':
                state='operator_observed_absent'
                data.update(last_conclusive='absent',recurrence_context=False)
            else:
                data['recurrence_context']=recurrence_context(data)
                state='review_required'
            data.update(state=state,updated=stamp(now),next_review=stamp(now+timedelta(days=review_delay(state))))
            db.execute('UPDATE exposures SET payload=? WHERE id=?',(self.seal(i,data),i))
            evidence={'method':'operator_guided_exact_listing_review','marker':verification_marker,'source_authenticated':False} if verification_marker is not None else None
            self.event(db,i,outcome,now,evidence=evidence)
            return state
    def record_excerpt(self,vault,i,broker,url,text,*,attested=False,now=None,expected=None,expected_profile=None,selected_browser=False):
        """Attested fresh single-listing text; only presence can be corroborated."""
        if attested is not True:raise ValueError('Attest actual fresh single-record inspection')
        self.check_vault(vault)
        from .evidence import assess
        broker.validate()
        url=listing_url(url,broker)
        now=now or now_utc()
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT payload FROM exposures WHERE id=?',(i,)).fetchone()
            if not row:raise KeyError(i)
            data=self.decode(i,row['payload'])
            if data['broker_id']!=broker.id or data['url']!=url:raise ValueError('Exact original listing required')
            if expected is not None and data!=expected:raise ValueError('Listing changed during review')
            if stamp(now)<data['updated']:raise ValueError('Observation predates current record')
            profile=active_self(vault,data['profile_id'])
            if expected_profile is not None and profile!=expected_profile:raise ValueError('Profile changed during review')
            if selected_browser:
                vault.require_external_actions()
                if expected is None or expected_profile is None:raise ValueError('Review snapshot required')
            result=assess(profile,text)
            digest=hmac.new(self.index,b'pg-excerpt-v1:'+i.encode('ascii')+b'\x00'+text.encode('utf-8'),hashlib.sha256).hexdigest()
            if result['classification']=='corroborated_presence':
                recurrence=recurrence_context(data)
                state='observed_recurrence' if recurrence else 'observed_present'
                data.update(confidence=Match.HIGH.value,last_conclusive='present',recurrence_context=recurrence)
                outcome='excerpt_corroborated_presence'
            else:
                data['recurrence_context']=recurrence_context(data)
                state='review_required'
                outcome='excerpt_inconclusive'
            data.update(state=state,updated=stamp(now),next_review=stamp(now+timedelta(days=review_delay(state))))
            db.execute('UPDATE exposures SET payload=? WHERE id=?',(self.seal(i,data),i))
            self.event(db,i,outcome,now,evidence=dict(result,method='operator_selected_browser_text' if selected_browser else 'operator_supplied_plain_text',keyed_digest=digest))
        return dict(result,state=state,removal_verified=False)
    def history(self,vault,i):
        self.check_vault(vault)
        data=self.get(i);active_self(vault,data['profile_id'])
        with self.db() as db:
            rows=db.execute('SELECT id,payload FROM observations WHERE exposure_id=? ORDER BY rowid',(i,)).fetchall()
            return [observation_data(self.key,r['id'],i,r['payload']) for r in rows]
