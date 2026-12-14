import tempfile
import unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from privacy_guardian.service_runs import Runs,scheduled

class RunTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.r=Runs(self.root)
        self.now=datetime(2026,12,14,tzinfo=timezone.utc)
        self.result={'format':'PG-SERVICE-REVIEW-1','checked_at':self.now.isoformat(),'status':'unavailable','due_counts':None}
    def test_fenced_expiry_and_persistence(self):
        i=self.r.claim(self.now)
        self.assertIsNone(Runs(self.root).claim(self.now))
        later=self.now+timedelta(minutes=5)
        j=Runs(self.root).claim(later)
        self.assertNotEqual(i,j)
        with self.assertRaises(ValueError):self.r.finish(i,self.result,later)
        self.assertFalse((self.root/'service-review-status.json').exists())
        self.r.finish(j,self.result,later)
        self.assertEqual(self.r.summary(),{'expired':1,'unavailable':1})
        self.assertTrue((self.root/'service-review-status.json').is_file())
    def test_busy_and_missing_credential(self):
        i=self.r.claim(self.now)
        self.assertEqual(scheduled(self.root,clock=lambda:self.now)['status'],'busy')
        self.r.finish(i,self.result,self.now)
        self.assertEqual(scheduled(self.root,clock=lambda:self.now)['status'],'unavailable')
        self.assertEqual(self.r.summary(),{'unavailable':2})
    def test_rollback_and_retention(self):
        i=self.r.claim(self.now);self.r.finish(i,self.result,self.now)
        with self.assertRaises(ValueError):self.r.claim(self.now-timedelta(seconds=1))
        later=self.now+timedelta(days=31)
        j=self.r.claim(later);self.r.finish(j,self.result,later)
        self.assertEqual(self.r.summary(),{'unavailable':1})

    def test_publication_binding_and_interruption(self):
        from unittest.mock import patch
        from privacy_guardian.service_runs import publication_status
        from privacy_guardian.service_review import publish
        import json
        i=self.r.claim(self.now)
        def interrupted(root,result):
            publish(root,result)
            raise KeyboardInterrupt()
        with patch('privacy_guardian.service_runs.publish',side_effect=interrupted):
            with self.assertRaises(KeyboardInterrupt):self.r.finish(i,self.result,self.now)
        self.assertEqual(publication_status(self.root,self.now),{'publication':'unverified'})
        later=self.now+timedelta(minutes=5)
        j=self.r.claim(later)
        self.r.finish(j,self.result,later)
        self.assertEqual(publication_status(self.root,later)['publication'],'committed')
        self.assertEqual(publication_status(self.root,later+timedelta(minutes=91))['publication'],'stale')
        p=self.root/'service-review-status.json'
        data=json.loads(p.read_text());data['due_counts']={'fictional':999}
        p.write_text(json.dumps(data))
        self.assertEqual(publication_status(self.root,later),{'publication':'unverified'})

    def test_process_exit_releases_review_lock_and_rolls_back(self):
        import subprocess,sys
        from privacy_guardian.review_lock import exclusive
        from privacy_guardian.local_storage import connect_local
        path=self.root/'crash-test.db'
        from contextlib import closing
        with closing(connect_local(path)) as db,db:db.execute('CREATE TABLE sample(value TEXT)')
        script="""import os,sys
from pathlib import Path
from privacy_guardian.review_lock import exclusive
from privacy_guardian.local_storage import connect_local
root=Path(sys.argv[1])
with exclusive(root,'locked'):
    db=connect_local(root/'crash-test.db')
    db.execute('BEGIN IMMEDIATE')
    db.execute("INSERT INTO sample VALUES ('synthetic')")
    os._exit(23)
"""
        self.assertEqual(subprocess.run([sys.executable,'-c',script,str(self.root)],timeout=15).returncode,23)
        with exclusive(self.root,'locked'):
            db=connect_local(path)
            try:
                self.assertEqual(db.execute('PRAGMA quick_check').fetchone()[0],'ok')
                self.assertEqual(db.execute('SELECT count(*) FROM sample').fetchone()[0],0)
            finally:db.close()
