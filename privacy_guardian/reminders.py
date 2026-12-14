"""Local, read-only reminders for actual manually tracked requests."""
from datetime import datetime,timezone
import time

def due_summary(operations,now=None):
    status=operations.status(now or datetime.now(timezone.utc))
    return {'mode':'manual_review_reminders','due_count':len(status['due']),
            'due':[{'procedure_id':x['procedure_id'],'state':x['state'],'due':x['due']} for x in status['due']]}
def watch(operations,seconds=3600,emit=print):
    if not 60<=seconds<=86400: raise ValueError('Interval must be 60–86400 seconds')
    previous=None
    while True:
        data=due_summary(operations)
        signature=tuple((x['procedure_id'],x['state'],x['due']) for x in data['due'])
        if signature!=previous:
            emit(data)
            previous=signature
        time.sleep(seconds)
