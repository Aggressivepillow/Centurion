"""Opt-in scheduled self-discovery that only notifies (off by default).

What it does when enrolled: on each scheduled run it performs up to `limit` (1-5) due
discovery-watch searches for ONE enrolled active self profile through the existing
bounded Brave Search API path (discovery_session.Session), spacing requests by the
existing 60-second budget, then shows a count-only local reminder. It never records
observations, completes watches, contacts brokers, sends email or submits anything.

Boundaries that loosen the manual design, accepted explicitly by the owner:
- The search runs unattended and sends the profile's legal name and broker domain to the
  search provider (exactly the fields the manual search sends).
- The API key is persisted, protected by the OS credential provider (DPAPI on Windows)
  and bound to this data directory, with a 30-day expiry. Revoke at any time.
- It needs the optional local review key (service_credentials) to unlock the vault.

Provider terms restrict storing results, so only per-broker counts of new unverified
candidates and timestamps are written. Review the actual candidates with Exposure review
> Due API searches.
"""
import hashlib
import json
import os
import tempfile
import time
from datetime import datetime,timezone,timedelta
from pathlib import Path

NAME='scheduled-discovery.vault'
STATUS='scheduled-discovery-status.json'
LIFETIME=timedelta(days=30)
GAP_SECONDS=61

def context(root):
    return hashlib.sha256(('PG-SCHEDULED-DISCOVERY-1:'+os.path.normcase(str(Path(root).resolve()))).encode('utf-8')).digest()

def _backend(backend):
    if backend is not None:return backend
    from .service_credentials import select_backend
    return select_backend()

def _write(path,data,binary=False):
    fd,name=tempfile.mkstemp(prefix='sd-',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'wb' if binary else 'w',**({} if binary else {'encoding':'utf-8'})) as f:
            if binary:f.write(data)
            else:json.dump(data,f,indent=2)
        os.replace(name,path)
    finally:Path(name).unlink(missing_ok=True)

def enroll(root,vault,profile_id,api_key,*,limit=3,confirmed=False,billing_confirmed=False,backend=None,now=None,provider='brave'):
    if confirmed is not True or billing_confirmed is not True:
        raise ValueError('Explicit unattended search and provider billing-limit confirmation required')
    if type(limit) is not int or not 1<=limit<=5:raise ValueError('Limit must be 1-5 searches per run')
    from .search_api import PROVIDERS
    if provider not in PROVIDERS:raise ValueError('Unsupported search provider')
    if not isinstance(api_key,str) or not 1<=len(api_key)<=512 or any(not 33<=ord(c)<=126 for c in api_key):
        raise ValueError('Valid API key required')
    from .exposure import active_self
    root=Path(root).resolve()
    if vault.path.parent.resolve()!=root:raise ValueError('Vault directory mismatch')
    active_self(vault,profile_id)
    now=(now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    payload=json.dumps({'format':'PG-SCHEDULED-DISCOVERY-1','profile_id':profile_id,'api_key':api_key,'limit':limit,'provider':provider,
                        'issued':now.isoformat(),'expires':(now+LIFETIME).isoformat()}).encode()
    _write(root/NAME,_backend(backend).protect(payload,context(root)),binary=True)
    return {'enrolled':True,'profile_id':profile_id,'limit':limit,'expires':(now+LIFETIME).isoformat()}

def revoke(root,*,confirmed=False):
    if confirmed is not True:raise ValueError('Explicit revocation required')
    p=Path(root)/NAME
    if p.exists() or p.is_symlink():p.unlink()
    return {'enrolled':False}

def _load(root,backend,now):
    p=Path(root)/NAME
    if p.is_symlink() or not p.is_file():return None
    if p.stat().st_size>16384:raise ValueError('Invalid enrollment')
    data=json.loads(_backend(backend).unprotect(p.read_bytes(),context(root)))
    from .search_api import PROVIDERS
    if not isinstance(data,dict) or data.get('format')!='PG-SCHEDULED-DISCOVERY-1':
        raise ValueError('Invalid enrollment')
    data.setdefault('provider','brave')
    if set(data)!={'format','profile_id','api_key','limit','issued','expires','provider'} or data['provider'] not in PROVIDERS:
        raise ValueError('Invalid enrollment')
    issued=datetime.fromisoformat(data['issued']);expires=datetime.fromisoformat(data['expires'])
    if expires-issued!=LIFETIME or not issued<=now<expires:raise ValueError('Enrollment expired or clock changed')
    if type(data['limit']) is not int or not 1<=data['limit']<=5:raise ValueError('Invalid enrollment')
    return data

def message(status):
    n=status.get('new_candidates') or 0;sites=len(status.get('brokers_with_new') or [])
    return ('Scheduled discovery found '+str(n)+' new unverified candidate link(s) on '+str(sites)+' broker site(s). '
             +str(status.get('strong_candidates',0))+' matched all three signals. '+str(status.get('possible_returns',0))+' previously absent URLs appeared in search. Open Exposure review > Due API searches to look at them. Nothing was recorded or submitted.')

from .autopilot import guard as pilot_guard,Held

def run_once(root,*,backend=None,transport=None,clock=lambda:datetime.now(timezone.utc),sleep=time.sleep,show=None):
    root=Path(root).resolve();started=clock()
    status={'format':'PG-SCHEDULED-DISCOVERY-STATUS-1','checked_at':started.isoformat(),'status':'unavailable',
            'searches':0,'failed':0,'new_candidates':None,'brokers_with_new':None}
    try:
        cfg=_load(root,backend,started)
        if cfg is None:
            status['status']='not_enrolled'
        else:
            from .service_credentials import load as load_key
            from .vault import Vault
            from .registry import Registry
            from .discovery_session import Session
            vault=Vault(root/'identity.vault',load_key(root,now=started,backend=backend))
            pilot_guard(vault,"Discovery")
            session=Session(root,vault,Registry(root/'registry.db'),cfg['profile_id'],confirmed=True,limit=cfg['limit'],now=started)
            from .search_api import SearchRefused
            new={};strong=0;returns=0
            status['provider']=cfg['provider']
            try:
                from .autopilot import rotate
                from . import options
                chosen=options.load(vault)
                items=[i for i in session.items() if not options.skips_site(chosen,i['domain'])]
                if vault.pilot()!='Custom':items=rotate(items,cfg['limit'],started)
                for index,item in enumerate(items[:cfg['limit']]):
                    if index:sleep(GAP_SECONDS)
                    pilot_guard(vault,"Discovery")
                    if _load(root,backend,clock()) != cfg:
                        raise ValueError('Discovery enrollment changed')
                    status['searches']+=1
                    try:
                        r=session.run_one(item['id'],cfg['api_key'],confirmed=True,billing_confirmed=True,now=clock(),transport=transport,provider=cfg['provider'])
                    except SearchRefused:
                        status['failed']+=1
                        status['problem']='provider_refused'
                        break
                    except Exception:
                        status['failed']+=1;continue
                    count=sum(1 for c in r['candidates'] if c['classification']=='new_unverified_candidate')
                    returns+=sum(c.get('prior_state')=='operator_observed_absent' for c in r['candidates'])
                    strong+=sum(c.get('signals')==3 and c['classification']=='new_unverified_candidate' for c in r['candidates'])
                    if count:new[r['broker_id']]=count
            finally:session.close()
            status.update(status='ok',strong_candidates=strong,possible_returns=returns,new_candidates=sum(new.values()),brokers_with_new=sorted(new))
            if status['new_candidates'] or returns:
                if show is None:
                    from functools import partial;from .popups import show as popup;show=partial(popup,root)
                from .monitoring import settings
                try:
                    if settings(root)['discovery']:show(message(status))
                except Exception:pass
    except Held:
        status['status']='held'
    except Exception:
        status['status']='unavailable'
    try:_write(root/STATUS,status)
    except OSError:pass
    return status
