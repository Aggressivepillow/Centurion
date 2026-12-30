"""Offline workflow checks. No real account, site, or outgoing message."""
import unittest
from unittest import mock
from privacy_guardian import first_listing,inbox_auto,mail_progress,self_search
from tests import test_inbox_auto as inbox,test_check_back as back

class Gmail(inbox.FakeMailbox):
    capabilities=(b'X-GM-EXT-1',)
    validity=1
    broken=False
    def list(self):return 'OK',[b'(\\All) "/" All',b'(\\Sent) "/" Sent']
    def select(self,box,readonly=False):
        assert readonly
        return 'OK',[str(len(self.messages) if box==b'All' else 0).encode()]
    def response(self,key):
        return key,[str(self.validity if key=='UIDVALIDITY' else len(self.messages)+101).encode()]
    def uid(self,command,*args):
        if command=='SEARCH':
            low,high=map(int,args[-1].split(':'))
            return 'OK',[b' '.join(str(n).encode() for n in range(max(low,101),high+1))]
        if 'HEADER.FIELDS' not in args[-1]:return super().uid(command,*args)
        assert 'PEEK' in args[-1]
        if self.broken:return 'OK',[]
        rows=[]
        for n in map(int,args[0].split(',')):
            raw=self.messages[n-101]
            label=b'\\Sent' if raw.startswith(b'X-Outgoing:') else b''
            rows.append((b'1 (X-GM-LABELS (%s) UID %d BODY[HEADER]'%(label,n),
                         raw.split(b'\r\n\r\n')[0]+b'\r\n\r\n'))
        return 'OK',rows

class Recovery(unittest.TestCase):
    def setUp(self):
        c=self.c=inbox.InboxAutoTests()
        self.addCleanup(c.doCleanups);c.setUp()
        self.mail=Gmail([])
    def check(self):
        return inbox_auto.run_with_vault(self.c.root,self.c.v,mail_factory=lambda *a,**k:self.mail,
            refresh_google=lambda d:('fresh',dict(d,token='fresh')),manual=True)
    def test_restart_over_window_reset_and_sent(self):
        reply=self.c.message('Deletion completed for this profile.')
        self.mail.messages=[reply,reply,b'X-Outgoing: yes\r\n'+reply]+[b'From: other@example.invalid\r\n\r\nx']*270
        self.mail.broken=True
        with self.assertRaises(ValueError):self.check()
        file=self.c.root/mail_progress.FILE
        self.assertFalse(file.exists())
        self.mail.broken=False
        r=self.check()
        self.assertEqual((r['headers'],r['more'],r['recorded'],r['already_seen']),(250,True,1,1))
        self.assertNotIn('example.invalid',file.read_text())
        self.assertEqual(self.check()['headers'],23)
        self.assertEqual(self.check()['headers'],0)
        self.mail.validity+=1
        self.assertEqual(self.check()['already_seen'],2)
        self.assertEqual(len(inbox_auto.findings(self.c.c.delivery)),1)
    def test_backlog_and_pause(self):
        self.mail.messages=[self.c.message('Unclear response '+str(i)) for i in range(14)]
        self.assertTrue(self.check()['more'])
        self.c.c.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):self.check()
        self.c.c.set_paused(False,confirmed=True)
        r=self.check()
        self.assertEqual((r['checked'],r['more']),(4,False))
        self.assertEqual(len(inbox_auto.findings(self.c.c.delivery)),14)

class Search(back.Setup):
    def test_due_watch_is_scoped_and_resumable(self):
        from privacy_guardian.discovery_workbench import routes
        watch=self.core.discovery_watch(self.v)
        items=[(b.id,b.domain,b.interval_days) for b in routes(self.core.registry,include_reviewed_email=True)][:6]
        watch.add_batch(self.pid,self.core.registry,items,confirmed=True,reviewed_search=True)
        q=self_search.DueSearch(self.core,self.v,self.pid)
        self.assertEqual(len(q.tasks),5)
        i=next(iter(q.tasks))
        q.record(i,'no_results')
        self.assertNotIn(i,self_search.DueSearch(self.core,self.v,self.pid).tasks)
        self.assertEqual(sum(w['due'] for w in watch.list()),5)
        self.assertFalse(self.core.exposure_ledger(self.v).list(self.v))
        self.core.set_paused(True,confirmed=True)
        with self.assertRaises(ValueError):q.record(next(iter(q.tasks)),'potential_match')

    def test_original_before_request(self):
        app=mock.Mock(core=self.core)
        def check():return first_listing.before_request(app,self.v,self.pid,'email',back.LOOKER,app.w)
        with mock.patch('tkinter.messagebox.askyesnocancel',side_effect=[None,False,True]) as prompt:
            self.assertFalse(check())
            self.assertTrue(check())
            with mock.patch.object(first_listing,'dialog',side_effect=lambda *a,**k:self.page()):
                self.assertTrue(check())
            self.assertTrue(check())
            self.assertEqual(prompt.call_count,3)
        self.assertEqual(self.core.delivery.list(),[])
        self.email()
        self.assertTrue(next(iter(self.rows().values()))['exposure'])
