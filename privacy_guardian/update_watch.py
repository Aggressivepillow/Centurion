"""Opt-in, session-only release checks with no installation authority."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
from queue import SimpleQueue
from .scheduled_backup import _write_json
from .automation_dashboard import _status,_when

STATUS='release-watch-status.json'
from threading import Thread
from time import monotonic
from .release_check import check
from .one_folder import updater_script
from .controls import require_running

def describe(result,script):
    if result['status']=='one_folder_build_published':
        tag=result['latest']
        if not script:return 'Published '+tag+'. Compare with the installed build.'
        if tag=='build-'+script.parent.parent.name:return 'Running the published build.'
        return 'Different build published ('+tag+'). Review Check for updates.'
    return result['status'].replace('_',' ')

class Watch:
    def __init__(self,root):
        self.root=root;self.enabled=False;self.next=0;self.queue=SimpleQueue();self.worker=None
        self.generation=0
    def toggle(self,*,confirmed=False):
        if not self.enabled and confirmed is not True:raise ValueError('Consent required')
        self.enabled=not self.enabled;self.generation+=1
    def poll(self,clock=monotonic):
        if not self.enabled:return
        if not self.queue.empty():
            generation,message=self.queue.get()
            if generation==self.generation:return message
        if clock()<self.next or (self.worker and self.worker.is_alive()):return
        try:require_running(self.root)
        except (ValueError,OSError):return
        now=datetime.now(timezone.utc)
        try:
            previous=_when((_status(self.root,STATUS) or {}).get('checked_at'))
            if previous and now-previous<timedelta(days=1):
                self.next=clock()+min(86400,(previous+timedelta(days=1)-now).total_seconds())
                return 'Already checked in the last 24 hours. See Check for updates for manual review.'
            record={'checked_at':now.isoformat(),'status':'started'}
            _write_json(Path(self.root)/STATUS,record)
        except (OSError,ValueError):
            self.next=clock()+86400
            return 'Could not record release check. No request made.'
        self.next=clock()+86400
        generation=self.generation
        def run():
            if generation!=self.generation or not self.enabled:return
            try:
                message=describe(check(self.root,confirmed=True),updater_script())
                record['status']='ok'
            except Exception:
                message='Release check unavailable.'
                record['status']='unavailable'
            try:_write_json(Path(self.root)/STATUS,record)
            except OSError:pass
            self.queue.put((generation,message))
        self.worker=Thread(target=run,daemon=True);self.worker.start()
        return 'Checking published release...'
