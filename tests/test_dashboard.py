import os
import sys
import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient

class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.old=os.environ.get('PG_DEMO_DB')
        os.environ['PG_DEMO_DB']=str(Path(cls.tmp.name)/'dashboard.db')
        from privacy_guardian import web
        cls.client=TestClient(web.app)
    @classmethod
    def tearDownClass(cls):
        cls.client.close()
        if cls.old is None: os.environ.pop('PG_DEMO_DB',None)
        else: os.environ['PG_DEMO_DB']=cls.old
        sys.modules.pop('privacy_guardian.web',None)
        cls.tmp.cleanup()
    def test_home_and_headers(self):
        r=self.client.get('/')
        self.assertEqual(r.status_code,200)
        self.assertIn('Synthetic development data only',r.text)
        self.assertIn('Broker research registry',r.text)
        self.assertEqual(r.headers['cache-control'],'no-store')
        self.assertIn("frame-ancestors 'none'",r.headers['content-security-policy'])
    def test_routes(self):
        self.assertEqual(self.client.get('/api/report').json()['real_removals_verified'],0)
        self.assertEqual(len(self.client.get('/api/brokers').json()),30)
        self.assertEqual(len(self.client.get('/api/services').json()),21)
        self.assertEqual(self.client.get('/api/status').status_code,200)
        self.assertEqual(self.client.post('/api/services').status_code,405)
    def test_download(self):
        r=self.client.get('/reports/download')
        self.assertIn('attachment',r.headers['content-disposition'])
        self.assertEqual(r.json()['mode'],'synthetic-only')
