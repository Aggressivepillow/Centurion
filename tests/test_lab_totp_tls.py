import base64
import secrets
import tempfile
import unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
import ipaddress
import uuid
from fastapi.testclient import TestClient
from cryptography import x509
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from privacy_guardian.lab_totp import Totp,code,decode_seed
from privacy_guardian.lab_tls import validate
from privacy_guardian.lab_api import create_app

SEED=base64.b32encode(b'12345678901234567890').decode()
class Store:
    expected_subject=uuid.uuid4()
    def list(self):return []

class TotpTlsTests(unittest.TestCase):
    def test_vector_and_replay(self):
        self.assertEqual(code(decode_seed(SEED),1),'287082')
        t=Totp(SEED,clock=lambda:59)
        self.assertFalse(t.consume('000000'))
        self.assertTrue(t.consume('287082'))
        self.assertFalse(t.consume('287082'))
    def test_seed_validation(self):
        for seed in ('short',SEED.lower(),SEED+'=', '0'*32):
            with self.assertRaises(ValueError):decode_seed(seed)
    def test_tls_and_authenticator_required(self):
        b=secrets.token_urlsafe(32);t=Totp(SEED,clock=lambda:59)
        with self.assertRaises(ValueError):create_app(Store(),b,synthetic_confirmed=True,totp=t)
        app=create_app(Store(),b,synthetic_confirmed=True,totp=t,scheme='https')
        with TestClient(app,base_url='https://127.0.0.1:8766',client=('127.0.0.1',12345)) as c:
            h={'Authorization':'Bearer '+b}
            self.assertIn('Authenticator code',c.get('/').text)
            self.assertEqual(c.post('/session',headers=h).status_code,401)
            self.assertEqual(c.post('/session',headers=h|{'X-PG-OTP':'000000'}).status_code,401)
            r=c.post('/session',headers=h|{'X-PG-OTP':'287082'})
            self.assertEqual(r.status_code,200)
            self.assertEqual(c.post('/session',headers=h|{'X-PG-OTP':'287082'}).status_code,401)
            self.assertEqual(c.get('/records',headers={'Authorization':'Bearer '+r.json()['access_token'],'Origin':'https://127.0.0.1:8766'}).status_code,200)
            self.assertEqual(c.get('/records',headers={'Origin':'http://127.0.0.1:8766'}).status_code,403)
        with TestClient(app,base_url='http://127.0.0.1:8766',client=('127.0.0.1',12345)) as c:
            self.assertEqual(c.get('/').status_code,403)
    def test_certificate_and_key(self):
        key=ec.generate_private_key(ec.SECP256R1());now=datetime.now(timezone.utc)
        name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'synthetic-local')])
        def cert(ip):
            return x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(minutes=1)).not_valid_after(now+timedelta(days=1)).add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(ip))]),critical=False).sign(key,hashes.SHA256()).public_bytes(serialization.Encoding.PEM)
        with tempfile.TemporaryDirectory() as d:
            c=Path(d)/'cert.pem';k=Path(d)/'key.pem'
            k.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()));k.chmod(0o600)
            c.write_bytes(cert('127.0.0.1'));self.assertTrue(validate(c,k))
            c.write_bytes(cert('192.0.2.1'))
            with self.assertRaises(ValueError):validate(c,k)
