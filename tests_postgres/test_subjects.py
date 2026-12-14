"""Actual separate non-superuser login sessions in disposable PostgreSQL CI."""
import os
import secrets
import unittest
import uuid
from pathlib import Path
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo
from cryptography.exceptions import InvalidTag
from privacy_guardian.postgres_lab import Queue
from privacy_guardian.postgres_subjects import SubjectStore,provision_key
from privacy_guardian.vault import generate_key

class SubjectIntegration(unittest.TestCase):
    def setUp(self):
        self.owner=Queue(os.environ['PG_LAB_DSN'],synthetic_confirmed=True);self.owner.initialize()
        with psycopg.connect(os.environ['PG_LAB_DSN'],autocommit=True) as db:
            db.execute(Path('deploy/postgres/lab-subject-role.sql').read_text())
        self.ids=[];self.logins=[];self.stores=[];self.keys=[]
        self.addCleanup(self.cleanup)
        for _ in range(2):
            login='guardian_fixture_'+secrets.token_hex(8);password=secrets.token_urlsafe(24);subject=uuid.uuid4()
            with self.owner.db() as db:
                db.execute(sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS PASSWORD {}").format(sql.Identifier(login),sql.Literal(password)))
                db.execute(sql.SQL("GRANT guardian_lab_subject TO {}").format(sql.Identifier(login)))
                db.execute('INSERT INTO guardian_lab.subject_logins VALUES (%s,%s,true)',(login,subject))
            self.ids.append(subject);self.logins.append(login)
            key=generate_key();self.keys.append(key)
            provision_key(self.owner,subject,key,confirmed=True)
            self.stores.append(SubjectStore(make_conninfo(os.environ['PG_LAB_DSN'],user=login,password=password),key,synthetic_confirmed=True))
        self.value={'label':'synthetic-fixture','state':'planned'}
    def cleanup(self):
        for login,subject in zip(self.logins,self.ids):
            with self.owner.db() as db:
                db.execute('DELETE FROM guardian_lab.subject_records WHERE subject_id=%s',(subject,))
                db.execute('DELETE FROM guardian_lab.subject_logins WHERE subject_id=%s',(subject,))
                db.execute(sql.SQL('DROP ROLE {}').format(sql.Identifier(login)))
    def test_cross_subject_read_and_write(self):
        a,b=self.stores;i=a.create(self.value);j=b.create(self.value)
        self.assertEqual([r['id'] for r in a.list()],[i])
        self.assertEqual([r['id'] for r in b.list()],[j])
        with self.assertRaises(KeyError):b.get(i)
        with self.assertRaises(ValueError):b.update(i,1,self.value)
        with b.q.db() as db:
            self.assertEqual(db.execute('SELECT count(*) AS n FROM guardian_lab.subject_logins').fetchone()['n'],1)
            db.execute("SELECT set_config('guardian.subject_id',%s,true)",(str(self.ids[0]),))
            self.assertIsNone(db.execute('SELECT id FROM guardian_lab.subject_records WHERE id=%s',(i,)).fetchone())
            self.assertEqual(db.execute("UPDATE guardian_lab.subject_records SET revision=2 WHERE id=%s",(i,)).rowcount,0)
        with self.assertRaises(psycopg.errors.InsufficientPrivilege):
            with b.q.db() as db:
                db.execute('INSERT INTO guardian_lab.subject_records(id,subject_id,revision,ciphertext) VALUES (%s,%s,1,%s)',(uuid.uuid4(),self.ids[0],b'x'*40))
    def test_encryption_revision_and_wrong_key(self):
        a=self.stores[0];i=a.create(self.value)
        with self.owner.db() as db:
            row=db.execute('SELECT ciphertext FROM guardian_lab.subject_records WHERE id=%s',(i,)).fetchone()
            self.assertNotIn(b'synthetic-fixture',bytes(row['ciphertext']))
        self.assertEqual(a.update(i,1,dict(self.value,state='reviewed')),2)
        with self.assertRaises(ValueError):a.update(i,1,self.value)
        wrong=SubjectStore(a.q._dsn,generate_key(),synthetic_confirmed=True)
        with self.assertRaises(InvalidTag):wrong.get(i)
        with self.assertRaises(InvalidTag):wrong.update(i,2,self.value)
        with self.assertRaises(InvalidTag):wrong.create(self.value)
        self.assertEqual(len(a.list()),1)
        self.assertEqual(a.get(i)['value']['state'],'reviewed')
    def test_revocation_and_role_permissions(self):
        a=self.stores[0];i=a.create(self.value)
        for query in ('SELECT * FROM guardian_lab.tasks','UPDATE guardian_lab.subject_logins SET active=true','DELETE FROM guardian_lab.subject_records','UPDATE guardian_lab.subject_records SET subject_id=subject_id','SET ROLE guardian_lab_runtime'):
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                with a.q.db() as db:db.execute(query)
        with self.owner.db() as db:db.execute('UPDATE guardian_lab.subject_logins SET active=false WHERE subject_id=%s',(self.ids[0],))
        with self.assertRaises(ValueError):a.get(i)
        with self.assertRaises(ValueError):a.create(self.value)
        with a.q.db() as db:self.assertEqual(db.execute('SELECT count(*) AS n FROM guardian_lab.subject_records').fetchone()['n'],0)
    def test_ciphertext_swap_refused(self):
        a=self.stores[0];i=a.create(self.value);j=a.create(self.value)
        with self.owner.db() as db:
            db.execute('UPDATE guardian_lab.subject_records SET ciphertext=(SELECT ciphertext FROM guardian_lab.subject_records WHERE id=%s) WHERE id=%s',(i,j))
        with self.assertRaises(InvalidTag):a.get(j)
    def test_admin_session_refused(self):
        admin=SubjectStore(os.environ['PG_LAB_DSN'],generate_key(),synthetic_confirmed=True)
        with self.assertRaises(ValueError):admin.list()

    def test_migration_rehearsal_and_idempotence(self):
        import tempfile
        from privacy_guardian.vault import Vault
        from privacy_guardian.postgres_migration import rehearse,SOURCE
        from privacy_guardian.backup_set import digest
        a,b=self.stores
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/SOURCE;key=generate_key();v=Vault(path,key)
            ids=[uuid.UUID(v.put({'legal_name':'synthetic-fixture-'+str(n)},'self')) for n in range(3)]
            before=digest(path)
            r=rehearse(path,key,a,confirmed=True)
            self.assertEqual(r['records_verified'],3);self.assertFalse(r['cutover_authorized'])
            self.assertEqual({r['id'] for r in a.list()},set(ids))
            self.assertEqual(b.list(),[])
            self.assertEqual(rehearse(path,key,a,confirmed=True)['mode'],'already_rehearsed')
            self.assertEqual(digest(path),before)
            a.update(ids[0],1,{'label':'synthetic-fixture-0','state':'reviewed'})
            with self.assertRaises(ValueError):rehearse(path,key,a,confirmed=True)
    def test_migration_transaction_rollback_on_cross_subject_id_collision(self):
        import tempfile
        from privacy_guardian.vault import Vault,_seal,_aad
        from privacy_guardian.postgres_migration import rehearse,SOURCE
        import json
        a,b=self.stores
        i=b.create(self.value)
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/SOURCE;key=generate_key();v=Vault(path,key)
            v.put({'legal_name':'synthetic-first'},'self')
            with v._db() as db:
                db.execute('INSERT INTO profiles VALUES (?,?)',(str(i),_seal(key,json.dumps({'attributes':{'legal_name':'synthetic-collision'},'authorization':'self'}).encode(),_aad(str(i)))))
            with self.assertRaises(psycopg.errors.UniqueViolation):rehearse(path,key,a,confirmed=True)
            self.assertEqual(a.list(),[])
            self.assertEqual(b.get(i)['value'],self.value)
    def test_keyfile_subject_mismatch(self):
        import tempfile
        from privacy_guardian.postgres_subject_keys import wrap,path_for
        a=self.stores[0];subject=self.ids[0];passphrase='synthetic-passphrase-one'
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);p=path_for(root,subject)
            p.write_bytes(wrap(subject,self.keys[0],passphrase));p.chmod(0o600)
            bound=SubjectStore.from_keyfile(a.q._dsn,root,subject,passphrase,synthetic_confirmed=True)
            i=bound.create(self.value)
            self.assertEqual(bound.get(i)['value'],self.value)
            wrong=SubjectStore.from_keyfile(self.stores[1].q._dsn,root,subject,passphrase,synthetic_confirmed=True)
            with self.assertRaises(ValueError):wrong.list()

    def test_api_isolation(self):
        from fastapi.testclient import TestClient
        from privacy_guardian.lab_api import create_app
        a,b=self.stores
        a.expected_subject=self.ids[0];b.expected_subject=self.ids[1]
        i=a.create(self.value)
        secret=secrets.token_urlsafe(32)
        app=create_app(b,secret,synthetic_confirmed=True)
        with TestClient(app,base_url='http://127.0.0.1:8766',client=('127.0.0.1',12345)) as c:
            token=c.post('/session',headers={'Authorization':'Bearer '+secret}).json()['access_token']
            h={'Authorization':'Bearer '+token}
            self.assertEqual(c.get('/records/'+str(i),headers=h).status_code,404)
            self.assertEqual(c.put('/records/'+str(i),headers=h,json=dict(self.value,revision=1)).status_code,409)
            self.assertEqual(c.get('/records',headers=h).json()['records'],[])
            self.assertEqual(c.post('/records',headers=h,json=self.value).status_code,201)
            self.assertEqual(len(c.get('/records',headers=h).json()['records']),1)
            self.assertEqual(len(a.list()),1)

    def test_key_provisioning_fail_closed_and_idempotent(self):
        a=self.stores[0];subject=self.ids[0]
        self.assertFalse(provision_key(self.owner,subject,self.keys[0],confirmed=True))
        with self.assertRaises(InvalidTag):provision_key(self.owner,subject,generate_key(),confirmed=True)
        i=a.create(self.value)
        # Simulate a migrated v3 row, which has no key-check envelope.
        with self.owner.db() as db:db.execute('UPDATE guardian_lab.subject_logins SET key_check=NULL WHERE subject_id=%s',(subject,))
        with self.assertRaises(ValueError):a.list()
        with self.assertRaises(ValueError):a.create(self.value)
        with self.assertRaises(InvalidTag):provision_key(self.owner,subject,generate_key(),confirmed=True)
        self.assertTrue(provision_key(self.owner,subject,self.keys[0],confirmed=True))
        self.assertEqual(a.get(i)['value'],self.value)
        with self.assertRaises(ValueError):provision_key(a.q,subject,self.keys[0],confirmed=True)
        with self.assertRaises(psycopg.errors.InsufficientPrivilege):
            with a.q.db() as db:db.execute('UPDATE guardian_lab.subject_logins SET key_check=NULL')
