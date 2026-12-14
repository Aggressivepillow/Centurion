import secrets
import unittest
import uuid
from fastapi.testclient import TestClient
from privacy_guardian.lab_api import create_app

class Fake:
    expected_subject=uuid.uuid4()
    def __init__(self):self.rows={}
    def list(self):return list(self.rows.values())
    def get(self,i):return self.rows[i]
    def create(self,v):
        i=uuid.uuid4();self.rows[i]={'id':i,'revision':1,'value':v};return i
    def update(self,i,revision,v):
        if i not in self.rows or self.rows[i]['revision']!=revision:raise ValueError()
        self.rows[i].update(revision=revision+1,value=v);return revision+1

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.now=1000;self.store=Fake();self.bootstrap=secrets.token_urlsafe(32)
        self.app=create_app(self.store,self.bootstrap,synthetic_confirmed=True,clock=lambda:self.now)
        self.c=TestClient(self.app,base_url='http://127.0.0.1:8766',client=('127.0.0.1',12345));self.addCleanup(self.c.close)
    def login(self):
        r=self.c.post('/session',headers={'Authorization':'Bearer '+self.bootstrap})
        self.assertEqual(r.status_code,200)
        return {'Authorization':'Bearer '+r.json()['access_token']}
    def test_lifecycle_and_revision(self):
        h=self.login();v={'label':'synthetic-test','state':'planned'}
        r=self.c.post('/records',headers=h,json=v);self.assertEqual(r.status_code,201);i=r.json()['id']
        self.assertEqual(self.c.put('/records/'+i,headers=h,json=dict(v,revision=1,state='reviewed')).json()['revision'],2)
        self.assertEqual(self.c.put('/records/'+i,headers=h,json=dict(v,revision=1)).status_code,409)
        self.assertEqual(self.c.get('/records/'+i,headers=h).json()['value']['state'],'reviewed')
        self.assertEqual(self.c.delete('/session',headers=h).status_code,200)
        self.assertEqual(self.c.get('/records',headers=h).status_code,401)
    def test_expiry_and_bootstrap_not_session(self):
        self.assertEqual(self.c.get('/records',headers={'Authorization':'Bearer '+self.bootstrap}).status_code,401)
        h=self.login();self.now+=901
        self.assertEqual(self.c.get('/records',headers=h).status_code,401)
    def test_boundaries(self):
        h=self.login()
        for extra in ({'Host':'evil.invalid'},{'Origin':'http://evil.invalid'},{'Cookie':'x=y'}):
            self.assertEqual(self.c.get('/records',headers=h|extra).status_code,403)
        self.assertEqual(self.c.post('/records',headers=h,content=b'x'*8193).status_code,413)
        self.assertEqual(self.c.post('/records',headers=h,json={'label':'actual person','state':'planned'}).status_code,400)
        self.assertEqual(self.c.get('/records',headers=h).headers['cache-control'],'no-store')
    def test_issuance_limit(self):
        for _ in range(10):self.assertEqual(self.c.post('/session',headers={'Authorization':'Bearer '+secrets.token_urlsafe(32)}).status_code,401)
        self.assertEqual(self.c.post('/session',headers={'Authorization':'Bearer '+self.bootstrap}).status_code,429)
        self.now+=61;self.login()
    def test_explicit_bound_subject(self):
        with self.assertRaises(ValueError):create_app(self.store,self.bootstrap)
        self.store.expected_subject=None
        with self.assertRaises(ValueError):create_app(self.store,self.bootstrap,synthetic_confirmed=True)

    def test_dashboard_same_origin_and_no_persistence(self):
        page=self.c.get('/')
        self.assertEqual(page.status_code,200)
        self.assertIn('Encrypted fixtures',page.text)
        self.assertIn("script-src 'self'",page.headers['content-security-policy'])
        js=self.c.get('/dashboard.js').text
        self.assertNotIn('localStorage',js);self.assertNotIn('sessionStorage',js)
        h=self.login()
        self.assertEqual(self.c.get('/records',headers=h|{'Origin':'http://127.0.0.1:8766','Sec-Fetch-Site':'same-origin'}).status_code,200)
        self.assertEqual(self.c.get('/records',headers=h|{'Sec-Fetch-Site':'cross-site'}).status_code,403)
    def test_validation_does_not_echo_input(self):
        h=self.login()
        r=self.c.post('/records',headers=h,json={'label':'synthetic-demo','state':'planned','secret':'do-not-echo'})
        self.assertEqual(r.status_code,422)
        self.assertNotIn('do-not-echo',r.text)
    def test_single_use_bootstrap(self):
        app=create_app(self.store,self.bootstrap,synthetic_confirmed=True,single_use=True)
        with TestClient(app,base_url='http://127.0.0.1:8766',client=('127.0.0.1',12345)) as c:
            h={'Authorization':'Bearer '+self.bootstrap}
            self.assertEqual(c.post('/session',headers=h).status_code,200)
            self.assertEqual(c.post('/session',headers=h).status_code,401)
    def test_audit_metadata_and_unavailability(self):
        import tempfile
        from pathlib import Path
        from privacy_guardian.lab_audit import Audit
        with tempfile.TemporaryDirectory() as d:
            audit=Audit(d);app=create_app(self.store,self.bootstrap,synthetic_confirmed=True,audit=audit)
            with TestClient(app,base_url='http://127.0.0.1:8766',client=('127.0.0.1',12345)) as c:
                t=c.post('/session',headers={'Authorization':'Bearer '+self.bootstrap}).json()['access_token']
                h={'Authorization':'Bearer '+t}
                r=c.post('/records',headers=h,json={'label':'synthetic-sensitive-label','state':'planned'})
                self.assertEqual(r.status_code,201)
                self.assertEqual(audit.summary()['events'],4)
                self.assertEqual(audit.summary()['unmatched_attempts'],0)
                raw=Path(audit.path).read_bytes()
                for value in (t,self.bootstrap,r.json()['id'],'synthetic-sensitive-label'):
                    self.assertNotIn(value.encode(),raw)
                audit.path.unlink()
                self.assertEqual(c.post('/records',headers=h,json={'label':'synthetic-next','state':'planned'}).status_code,503)
                self.assertEqual(len(self.store.rows),1)
