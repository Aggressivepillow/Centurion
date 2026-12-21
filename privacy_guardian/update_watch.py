"""Opt-in, session-only release checks with no installation authority."""
from queue import SimpleQueue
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
        self.next=clock()+86400
        generation=self.generation
        def run():
            if generation!=self.generation or not self.enabled:return
            try:message=describe(check(self.root,confirmed=True),updater_script())
            except Exception:message='Release check unavailable.'
            self.queue.put((generation,message))
        self.worker=Thread(target=run,daemon=True);self.worker.start()
        return 'Checking published release...'
