import tempfile
import unittest
import base64
import hmac
import hashlib
from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient
from privacy_guardian.operations_web import operations_router
from privacy_guardian.operations import Operations

class OperationsWebTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.path=Path(t.name)/'ops.db'
        self.token='x'*48
        self.header='Basic '+base64.b64encode(('guardian:'+self.token).encode()).decode()
        self.csrf=hmac.new(self.token.encode(),b'privacy-guardian-operations-v1',hashlib.sha256).hexdigest()
        app=FastAPI()
        app.include_router(operations_router(self.token,self.path))
        self.client=TestClient(app,base_url='http://127.0.0.1:8765')
        self.addCleanup(self.client.close)
    def post(self,action='start',**kwargs):
        data={'csrf':self.csrf,'procedure':'epsilon-dms','action':action,'attest':'yes'}
        data.update(kwargs)
        return self.client.post('/operations/record',data=data,headers={'Authorization':self.header,'Origin':'http://127.0.0.1:8765'},follow_redirects=False)
    def test_auth(self):
        self.assertEqual(self.client.get('/operations').status_code,401)
        r=self.client.get('/operations',headers={'Authorization':self.header})
        self.assertEqual(r.status_code,200)
        self.assertIn('Data Axle',r.text)
        self.assertIn('Independently verified removals: 0',r.text)
    def test_unconfigured(self):
        app=FastAPI()
        app.include_router(operations_router('',self.path))
        with TestClient(app) as client:
            self.assertEqual(client.get('/operations').status_code,403)
    def test_attested_start_and_submit(self):
        self.assertEqual(self.post().status_code,303)
        self.assertEqual(self.post('record_submitted').status_code,303)
        self.assertEqual(self.post('record_submitted').status_code,400)
        self.assertEqual(Operations(self.path).status()['cases'][0]['state'],'submitted')
    def test_csrf_and_origin(self):
        self.assertEqual(self.post(csrf='invalid').status_code,403)
        self.assertEqual(self.post(attest='no').status_code,403)
        r=self.client.post('/operations/record',data={'csrf':self.csrf,'procedure':'epsilon-dms','action':'start','attest':'yes'},headers={'Authorization':self.header,'Origin':'https://evil.invalid'})
        self.assertEqual(r.status_code,403)
    def test_oversize(self):
        self.assertEqual(self.post(action='x'*5000).status_code,413)
