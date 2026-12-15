"""Read-only aggregate comparison of operational request ledgers; never authorize replay."""
from collections import Counter,defaultdict
from contextlib import closing
from .backup_set import read_db
from .migration_inventory import validate_ledger

UNCERTAIN={'reserved','followup_reserved','delivery_uncertain'}
REVIEW=UNCERTAIN|{'manual_review','recurrence'}

def _snapshot(root):
    manual_path=root/'operations.db'
    delivery_path=root/'delivery.db'
    validate_ledger(manual_path)
    validate_ledger(delivery_path)
    with closing(read_db(manual_path)) as db:
        db.execute('BEGIN')
        manual={r[0]:r[1:] for r in db.execute('SELECT procedure_id,state,due,updated FROM tracked')}
        history=defaultdict(list)
        for procedure,action,at in db.execute('SELECT procedure_id,action,at FROM history ORDER BY id'):
            history[procedure].append((action,at))
    with closing(read_db(delivery_path)) as db:
        db.execute('BEGIN')
        delivery={}
        ids={}
        for row in db.execute('SELECT id,profile_id,procedure_id,state,created,updated,next_review,message_digest,exposure_id,renewal_digest,renewal_at FROM delivery'):
            i,profile,procedure,*data=row
            if (profile,procedure) in delivery or i in ids:raise ValueError('Duplicate delivery identity')
            delivery[profile,procedure]=(i,*data)
            ids[i]=(profile,procedure)
        events=defaultdict(list)
        for i,state,occurred in db.execute('SELECT request_id,state,occurred FROM delivery_events ORDER BY id'):
            events[ids[i]].append((state,occurred))
        followup={}
        for i,*data in db.execute('SELECT request_id,message_digest,prior_state,state,created FROM followup'):
            followup[ids[i]]=tuple(data)
    return manual,history,delivery,events,followup

def _counts(old,new):
    shared=old.keys()&new.keys()
    return {'matched':len(shared),'backup_only':len(old.keys()-new.keys()),
            'current_only':len(new.keys()-old.keys()),
            'changed':sum(old[k]!=new[k] for k in shared)}

def compare(backup,current):
    """Match manual procedures and exact profile/procedure pairs, not names or inferred identities."""
    a,ah,b,bh,bf=_snapshot(backup)
    c,ch,d,dh,df=_snapshot(current)
    manual=_counts(a,c)
    manual['state_changed']=sum(a[k][0]!=c[k][0] for k in a.keys()&c.keys())
    manual['history_changed']=sum(ah.get(k,[])!=ch.get(k,[]) for k in ah.keys()|ch.keys())
    delivery=_counts(b,d)
    shared=b.keys()&d.keys()
    delivery['request_id_changed']=sum(b[k][0]!=d[k][0] for k in shared)
    delivery['state_changed']=sum(b[k][1]!=d[k][1] for k in shared)
    delivery['history_changed']=sum(bh.get(k,[])!=dh.get(k,[]) for k in bh.keys()|dh.keys())
    delivery['followup_changed']=sum(bf.get(k)!=df.get(k) for k in bf.keys()|df.keys())
    delivery['backup_uncertain']=sum(r[1] in UNCERTAIN for r in b.values())
    delivery['current_uncertain']=sum(r[1] in UNCERTAIN for r in d.values())
    delivery['current_review_required']=sum(r[1] in REVIEW for r in d.values())
    return {'manual':manual,'delivery':delivery,'manual_review_required':True,
            'automatic_replay_authorized':False,'verified_removals_inferred':0}
