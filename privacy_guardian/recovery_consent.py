"""Aggregate read-only recovery consent comparison. No profile data is returned."""
import json
from collections import Counter
from contextlib import closing
from .backup_set import read_db
from .vault import _open,_aad
from .consent_overview import _row
from .provider_history import today_value

def _profiles(path,key,today):
    result={}
    with closing(read_db(path)) as db:
        for i,blob in db.execute('SELECT id,ciphertext FROM profiles'):
            p=json.loads(_open(key,blob,_aad(i)))
            if p.get('authorization') not in ('self','explicit_subject_consent','revoked'):
                raise ValueError('Unknown profile authorization')
            try:state=_row(p,today=today)
            except (KeyError,TypeError,AttributeError) as exc:
                raise ValueError('Invalid consent metadata') from exc
            result[i]=(state,p.get('local_consent'),p.get('case_consent'))
    return result

def compare(backup_path,backup_key,current_path,current_key,*,today=None):
    """Compare stable profile IDs at the same date, not names or inferred identity."""
    today=today_value(today)
    old=_profiles(backup_path,backup_key,today)
    new=_profiles(current_path,current_key,today)
    shared=old.keys()&new.keys()
    counts=Counter({k:0 for k in (
        'backup_only','current_only','matched','authorization_changed','currently_revoked',
        'history_consent_changed','case_consent_changed','history_permission_lost',
        'case_permission_lost','current_history_expired','current_case_not_current')})
    counts['backup_only']=len(old.keys()-new.keys())
    counts['current_only']=len(new.keys()-old.keys())
    counts['matched']=len(shared)
    for i in shared:
        a,ah,ac=old[i];b,bh,bc=new[i]
        counts['authorization_changed']+=a['authorization']!=b['authorization']
        counts['currently_revoked']+=b['authorization']=='revoked'
        counts['history_consent_changed']+=ah!=bh
        counts['case_consent_changed']+=ac!=bc
        counts['history_permission_lost']+=a['history']=='local_only' and b['history']!='local_only'
        counts['case_permission_lost']+=a['cases']=='current' and b['cases']!='current'
        counts['current_history_expired']+=b['history']=='consent_expired'
        counts['current_case_not_current']+=b['authorization']=='explicit_subject_consent' and b['cases']!='current'
    return {'as_of':today.isoformat(),'counts':dict(counts),'manual_review_required':True,
            'representative_external_authorized':False}
