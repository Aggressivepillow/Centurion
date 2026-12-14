"""Synthetic-only irreversible-effect reservation. No transport is implemented."""
import re
import uuid
from datetime import timedelta
from dataclasses import dataclass

@dataclass(frozen=True)
class Dispatch:
    id: uuid.UUID
    token: uuid.UUID

class Outbox:
    def __init__(self,queue):self.q=queue
    def event(self,db,i,state):
        db.execute('INSERT INTO guardian_lab.outbox_events(outbox_id,event) VALUES (%s,%s)',(i,state))
    def approve(self,task_id,effect_key,*,confirmed=False):
        if confirmed is not True or not isinstance(effect_key,str) or not re.fullmatch(r'synthetic-[a-z0-9_-]{1,100}',effect_key):
            raise ValueError('Explicit synthetic effect approval required')
        with self.q.db() as db:
            if self.q.locked(db):raise ValueError('Queue paused')
            task=db.execute('SELECT state FROM guardian_lab.tasks WHERE id=%s',(task_id,)).fetchone()
            if not task or task['state']!='completed':raise ValueError('Completed synthetic review required')
            prior=db.execute('SELECT id,task_id FROM guardian_lab.outbox WHERE effect_key=%s',(effect_key,)).fetchone()
            if prior:
                if prior['task_id']!=task_id:raise ValueError('Effect key collision')
                return prior['id']
            i=uuid.uuid4()
            db.execute("INSERT INTO guardian_lab.outbox(id,effect_key,task_id,state) VALUES (%s,%s,%s,'approved')",(i,effect_key,task_id))
            self.event(db,i,'approved')
            return i
    def reserve(self,i,*,confirmed=False,lease_seconds=120):
        if confirmed is not True or type(lease_seconds) is not int or not 1<=lease_seconds<=3600:raise ValueError('Explicit dispatch reservation required')
        with self.q.db() as db:
            if self.q.locked(db):raise ValueError('Queue paused')
            token=uuid.uuid4()
            row=db.execute("""UPDATE guardian_lab.outbox SET state='dispatching',dispatch_token=%s,
                dispatch_until=clock_timestamp()+%s WHERE id=%s AND state='approved' RETURNING id""",
                (token,timedelta(seconds=lease_seconds),i)).fetchone()
            if not row:raise ValueError('Effect not available; never retry uncertain delivery')
            self.event(db,i,'dispatching')
            return Dispatch(i,token)
    def finish(self,dispatch,*,accepted):
        if not isinstance(dispatch,Dispatch) or type(accepted) is not bool:raise ValueError('Invalid dispatch completion')
        state='accepted' if accepted else 'uncertain'
        with self.q.db() as db:
            self.q.locked(db)
            row=db.execute("""UPDATE guardian_lab.outbox SET state=%s,dispatch_token=NULL,dispatch_until=NULL
                WHERE id=%s AND state='dispatching' AND dispatch_token=%s AND dispatch_until>clock_timestamp() RETURNING id""",
                (state,dispatch.id,dispatch.token)).fetchone()
            if not row:raise ValueError('Expired or superseded dispatch; reconcile manually')
            self.event(db,dispatch.id,state)
            return state
    def reconcile_expired(self):
        with self.q.db() as db:
            self.q.locked(db)
            rows=db.execute("""UPDATE guardian_lab.outbox SET state='uncertain',dispatch_token=NULL,dispatch_until=NULL
                WHERE state='dispatching' AND dispatch_until<=clock_timestamp() RETURNING id""").fetchall()
            for row in rows:self.event(db,row['id'],'uncertain')
            return len(rows)
    def cancel(self,i,*,confirmed=False):
        if confirmed is not True:raise ValueError('Explicit cancellation required')
        with self.q.db() as db:
            self.q.locked(db)
            row=db.execute("UPDATE guardian_lab.outbox SET state='cancelled' WHERE id=%s AND state='approved' RETURNING id",(i,)).fetchone()
            if not row:raise ValueError('Only unreserved approval can be cancelled')
            self.event(db,i,'cancelled')
    def status(self):
        with self.q.db() as db:
            self.q.locked(db)
            return {'mode':'synthetic_outbox_only','counts':{r['state']:r['n'] for r in db.execute('SELECT state,count(*) AS n FROM guardian_lab.outbox GROUP BY state')},'external_actions':0}
