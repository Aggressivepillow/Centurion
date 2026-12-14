import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.oauth_store import OAuthStore
from privacy_guardian.monitor_session import run

class Stop:
    def __init__(self):self.stopped=False;self.waits=[]
    def is_set(self):return self.stopped
    def wait(self,seconds):self.waits.append(seconds);return self.stopped
class MonitorSessionTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.c=DesktopCore(self.root);self.v=Vault(self.root/'identity.vault',generate_key())
        self.i=self.v.put({'legal_name':'Synthetic Person'},'self')
        self.c.discovery_watch(self.v).add(self.i,self.c.broker('apollo'),confirmed=True,now=datetime.now(timezone.utc)-timedelta(days=1))
        self.events=[];self.stop=Stop()
    def monitor(self,**kwargs):
        opts={'confirmed':True,'polls':2,'interval':900,'emit':self.events.append,'stop':self.stop,'clock':lambda:0}|kwargs
        return run(self.root,self.v,**opts)
    def test_local_counts(self):
        self.assertEqual(self.monitor(),2)
        self.assertEqual(self.events[0]['due_counts'],{'discovery_review':1})
        self.assertIsNone(self.events[0]['possible_reply_requests'])
        self.assertEqual(self.stop.waits,[900])
        self.assertFalse((self.root/'oauth.vault').exists())
        self.assertNotIn(self.i,str(self.events))
        self.assertEqual(self.events[-1]['status'],'finished')
    def test_mail_only_counts_active_correlated_requests(self):
        store=OAuthStore(self.root,self.v);store.write('gmail',{'mailbox':'synthetic@example.invalid'})
        i=self.c.delivery.reserve(self.i,'apollo-privacy')
        def review(*args,**kwargs):
            return [{'classification':'possible_reply','request_id':i,'private':'never log'}]*2
        self.assertEqual(self.monitor(provider='gmail',reviewer=review),2)
        self.assertEqual(self.events[0]['possible_reply_requests'],1)
        self.assertNotIn('private',str(self.events));self.assertNotIn(i,str(self.events))
        self.assertEqual(self.c.delivery.list()[0]['state'],'reserved')
        self.v.revoke(self.i);self.events.clear()
        self.monitor(provider='gmail',reviewer=review)
        self.assertEqual(self.events[0]['possible_reply_requests'],0)
    def test_pause_and_stop(self):
        self.c.set_paused(True,confirmed=True)
        self.assertEqual(self.monitor(),0)
        self.assertEqual(self.events[-1]['status'],'review_stopped')
        self.c.set_paused(False,confirmed=True)
        self.stop.stopped=True
        self.assertEqual(self.monitor(),0)
    def test_failure_stops(self):
        OAuthStore(self.root,self.v).write('gmail',{'mailbox':'synthetic@example.invalid'})
        def fail(*a,**k):raise OSError('private secret')
        self.assertEqual(self.monitor(provider='gmail',reviewer=fail),0)
        self.assertEqual(self.events[-1]['status'],'review_stopped')
        self.assertNotIn('private secret',str(self.events))
    def test_session_limits(self):
        for kw in ({'confirmed':False},{'interval':10},{'polls':33},{'polls':10,'interval':3600},{'provider':'other'}):
            with self.assertRaises(ValueError):self.monitor(**kw)

    def test_delta_counts_and_no_identifiers(self):
        watch=self.c.discovery_watch(self.v)
        prior=watch.list()[0]['id']
        def emit(event):
            self.events.append(event)
            if event['status']=='reviewed' and event['completed_polls']==1:
                watch.record(prior,'reviewed',attested=True)
                watch.add(self.i,self.c.broker('zoominfo'),confirmed=True,now=datetime.now(timezone.utc)-timedelta(days=1))
        self.assertEqual(self.monitor(emit=emit),2)
        self.assertIsNone(self.events[0]['newly_due_reviews'])
        self.assertEqual(self.events[1]['newly_due_reviews'],1)
        self.assertEqual(self.events[1]['no_longer_due_reviews'],1)
        self.assertEqual(self.events[1]['changed_due_reviews'],0)
        self.assertNotIn(prior,str(self.events))
    def test_mail_delta_counts_and_pause_after_fetch(self):
        OAuthStore(self.root,self.v).write('gmail',{'mailbox':'synthetic@example.invalid'})
        i=self.c.delivery.reserve(self.i,'apollo-privacy')
        calls=[]
        def review(*args,**kwargs):
            calls.append(1)
            return [] if len(calls)==1 else [{'classification':'possible_reply','request_id':i}]
        self.assertEqual(self.monitor(provider='gmail',reviewer=review),2)
        self.assertIsNone(self.events[0]['newly_correlated_requests'])
        self.assertEqual(self.events[1]['newly_correlated_requests'],1)
        self.assertNotIn(i,str(self.events))
        self.events.clear()
        def pause(*args,**kwargs):
            self.c.set_paused(True,confirmed=True)
            return []
        self.assertEqual(self.monitor(provider='gmail',reviewer=pause),0)
        self.assertEqual(self.events[-1]['status'],'review_stopped')
    def test_disconnect_during_mail_fetch(self):
        OAuthStore(self.root,self.v).write('gmail',{'mailbox':'synthetic@example.invalid'})
        def disconnect(store,*args,**kwargs):
            store.disconnect('gmail')
            return []
        self.assertEqual(self.monitor(provider='gmail',reviewer=disconnect),0)
        self.assertEqual(self.events[-1]['status'],'review_stopped')

    def test_overlapping_session_refused_and_release_on_failure(self):
        from privacy_guardian.review_lock import exclusive
        with exclusive(self.root,'interactive'):
            self.assertEqual(self.monitor(),0)
            self.assertEqual(self.events[-1]['reason'],'another_session_running')
        self.events.clear()
        self.assertEqual(self.monitor(),2)
        self.events.clear()
        self.assertEqual(self.monitor(),2)

    def test_pause_during_local_queue_prevents_publication(self):
        from unittest.mock import patch
        from privacy_guardian.review_queue import queue
        def paused(root,vault):
            result=queue(root,vault)
            self.c.set_paused(True,confirmed=True)
            return result
        with patch('privacy_guardian.monitor_session.queue',side_effect=paused):
            self.assertEqual(self.monitor(),0)
        self.assertEqual(self.events[-1]['status'],'review_stopped')

    def test_maximum_simulated_session(self):
        self.assertEqual(self.monitor(polls=32),32)
        self.assertEqual(len(self.stop.waits),31)
        self.assertEqual(sum(self.stop.waits),27900)
        self.assertEqual(self.events[-1]['status'],'finished')
