"""Read-only comparison of a staged rotated inspection copy to its quiescent source."""
import json
import hmac
from contextlib import closing
from pathlib import Path
from .backup_set import SCREENSHOTS,check_screenshots,read_db,check_db,regular
from .local_keys import unlock
from .migration_inventory import verify,logical_digest,TABLES
from .cutover import fingerprint
from .rotation import derive
from .vault import _open,_aad
from .exposure import aad
from .controls import paused,present,RECOVERY

def identity(root,key):
    with closing(read_db(root/'identity.vault')) as db:
        return {i:json.loads(_open(key,blob,_aad(i))) for i,blob in db.execute('SELECT id,ciphertext FROM profiles')}

def exposure_rows(root,key):
    p=root/'exposures.vault'
    if not present(root,p.name):return {}
    k=derive(key,b'pg-exposure-data-v1')
    result={}
    with closing(read_db(p)) as db:
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if tables-{'exposures','observations','exposure_meta','discovery_watch','service_cases'}:raise ValueError('Unexpected exposure schema')
        for table in ('exposures','observations','discovery_watch','service_cases'):
            if table not in tables:continue
            rows={}
            query='SELECT id,payload'+(',exposure_id' if table=='observations' else '')+' FROM '+table
            for row in db.execute(query):
                i,blob=row[:2];data=json.loads(_open(k,blob,aad(i)))
                if table=='observations':
                    evidence=data.get('evidence')
                    if isinstance(evidence,dict) and 'keyed_digest' in evidence:
                        # Rotation deliberately marks old-key excerpt digests as historical.
                        evidence.pop('digest_key_status',None)
                    rows[i]=(row[2],data)
                else:rows[i]=data
            result[table]=rows
        if db.execute('PRAGMA foreign_key_check').fetchone():raise ValueError('Broken exposure references')
    return result

def compare(source,destination,old_passphrase,new_passphrase,*,confirmed=False):
    if confirmed is not True:raise ValueError('Explicit offline comparison required')
    source=Path(source).resolve();dest=Path(destination).resolve()
    if source==dest or source in dest.parents or dest in source.parents:raise ValueError('Separate directories required')
    if not paused(source) or not present(dest,RECOVERY):raise ValueError('Pause source and keep destination inspection-only')
    before=fingerprint(source);target_before=fingerprint(dest)
    info=verify(dest,new_passphrase)
    if set(info['files'])!=set(before) or set(target_before)!=set(before):raise ValueError('Different inventory')
    old=unlock(regular(source/'identity.key'),old_passphrase)
    new=unlock(regular(dest/'identity.key'),new_passphrase)
    if hmac.compare_digest(old,new):raise ValueError('Distinct rotated key required')
    check_db(source/'identity.vault',old)
    if 'exposures.vault' in before:check_db(source/'exposures.vault',old,True)
    a=identity(source,old);b=identity(dest,new)
    if a!=b:raise ValueError('Identity data differs')
    x=exposure_rows(source,old);y=exposure_rows(dest,new)
    if x!=y:raise ValueError('Exposure or review history differs')
    if SCREENSHOTS in before:
        x['screenshots']=check_screenshots(source/SCREENSHOTS,old)
        if x['screenshots']!=check_screenshots(dest/SCREENSHOTS,new):raise ValueError('Screenshots differ')
    checked=[]
    for name in sorted(set(before)&set(TABLES)):
        if name=='verification-attempts.db':
            from .attempt_migration import compare as compare_attempts
            compare_attempts(source,dest,old,new)
        elif logical_digest(source/name)!=logical_digest(dest/name):raise ValueError('Operational ledger differs')
        checked.append(name)
    if fingerprint(source)!=before or fingerprint(dest)!=target_before or not paused(source) or not present(dest,RECOVERY):
        raise ValueError('Data or control changed during comparison')
    verify(dest,new_passphrase)
    return {'mode':'offline_recovery_comparison','profiles_compared':len(a),
            'encrypted_records_compared':{n:len(rows) for n,rows in x.items()},
            'operational_ledgers_compared':checked,'source_unchanged_at_check':True,
            'destination_unchanged_at_check':True,'distinct_data_key':True,
            'activation_authorized':False,'external_actions':0}
