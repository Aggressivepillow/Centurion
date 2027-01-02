"""Authenticated inventory for a staged inspection migration, not an activation token."""
import hashlib
import hmac
import json
import os
from pathlib import Path
from contextlib import closing
from .backup_set import SCREENSHOTS,check_screenshots,digest,read_db,check_db,regular
from .local_keys import unlock
from .rotation import derive
from .laws import JURISDICTIONS

REQUIRED={'identity.key','identity.vault','registry.db','operations.db','delivery.db'}
OPTIONAL={'exposures.vault',SCREENSHOTS,'search-budget.db','verification-attempts.db'}
MARKER='RECOVERY_REVIEW_REQUIRED'
MANIFEST='migration-manifest.json'
TABLES={
    'registry.db':{'broker_registry'},
    'operations.db':{'tracked','history'},
    'delivery.db':{'delivery','delivery_events','followup'},
    'search-budget.db':{'budget'},
    'verification-attempts.db':{'attempts','attempt_clock'},
}
# Tables added after a ledger format shipped: accepted when present so older backups still validate.
OPTIONAL_TABLES={'delivery.db':{'letter_jurisdiction','inbox_findings','listing_rechecks','listing_looks','reply_notes','sent_receipts','search_sites','search_seen','google_asks','complaints_filed','form_attempts','form_confirmations'}}

def validate_ledger(path):
    expected=TABLES[path.name]
    if path.name=='verification-attempts.db':
        from .verification_attempts import validate_snapshot
        validate_snapshot(path)
    with closing(read_db(path)) as db:
        if db.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:raise ValueError('Operational database integrity failure')
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        if not expected<=tables<=expected|OPTIONAL_TABLES.get(path.name,set()):raise ValueError('Unexpected operational schema')
        expected=tables
        if db.execute('PRAGMA foreign_key_check').fetchone():raise ValueError('Broken operational reference')
        if path.name=='delivery.db':
            if db.execute('SELECT 1 FROM delivery_events e LEFT JOIN delivery d ON e.request_id=d.id WHERE d.id IS NULL LIMIT 1').fetchone():raise ValueError('Orphan delivery event')
            if db.execute('SELECT 1 FROM delivery GROUP BY profile_id,procedure_id HAVING count(*)>1 LIMIT 1').fetchone():raise ValueError('Duplicate request')
            if 'letter_jurisdiction' in tables and db.execute("SELECT 1 FROM letter_jurisdiction WHERE jurisdiction NOT IN ("+','.join('?'*len(JURISDICTIONS))+") LIMIT 1",tuple(JURISDICTIONS)).fetchone():raise ValueError('Unknown letter jurisdiction')
            if db.execute("SELECT 1 FROM delivery d LEFT JOIN followup f ON f.request_id=d.id WHERE d.state='followup_reserved' AND f.request_id IS NULL LIMIT 1").fetchone():raise ValueError('Missing follow-up reservation')
        return {t:db.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in sorted(expected)}

def logical_digest(path):
    # Compare schema and all rows, including historical reservations, not just counts.
    validate_ledger(path)
    with closing(read_db(path)) as db:
        h=hashlib.sha256()
        for line in db.iterdump():
            raw=line.encode('utf-8')
            h.update(len(raw).to_bytes(8,'big'));h.update(raw)
        return h.hexdigest()

def canonical(data):
    return json.dumps(data,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode('ascii')

def tag(key,data):
    return hmac.new(derive(key,b'pg-migration-inventory-v1'),canonical(data),hashlib.sha256).hexdigest()

def write_inventory(root,key,names):
    root=Path(root);names=set(names)
    if not REQUIRED<=names<=REQUIRED|OPTIONAL:raise ValueError('Incomplete migration inventory')
    data={'format':'PG-MIGRATION-1','mode':'inspection_only','files':{n:digest(root/n) for n in sorted(names)},
          'oauth_copied':False}
    fd=os.open(root/MANIFEST,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w',encoding='utf-8') as f:
        json.dump({'inventory':data,'mac':tag(key,data)},f,indent=2);f.flush();os.fsync(f.fileno())

def verify(root,passphrase):
    root=Path(root)
    if root.is_symlink() or not root.is_dir():raise ValueError('Invalid migration directory')
    regular(root/MARKER)
    p=regular(root/MANIFEST)
    with p.open('rb') as f:raw=f.read(16385)
    if len(raw)>16384:raise ValueError('Oversized inventory')
    obj=json.loads(raw);data=obj['inventory']
    key=unlock(regular(root/'identity.key'),passphrase)
    if not hmac.compare_digest(tag(key,data),obj['mac']):raise ValueError('Inventory authentication failed')
    if data.get('format')!='PG-MIGRATION-1' or data.get('mode')!='inspection_only' or data.get('oauth_copied') is not False:raise ValueError('Invalid inventory')
    names=set(data['files'])
    if not REQUIRED<=names<=REQUIRED|OPTIONAL or {p.name for p in root.iterdir()}!=names|{MARKER,MANIFEST}:raise ValueError('Unexpected migration members')
    for n in names:
        if not hmac.compare_digest(digest(root/n),data['files'][n]):raise ValueError('Migration file changed')
    check_db(root/'identity.vault',key)
    if 'exposures.vault' in names:check_db(root/'exposures.vault',key,True)
    if SCREENSHOTS in names:check_screenshots(root/SCREENSHOTS,key)
    counts={n:validate_ledger(root/n) for n in sorted(names&set(TABLES))}
    return {'mode':'inspection_only','inventory_authenticated':True,'files':sorted(names),'ledger_counts':counts,'activation_authorized':False}
