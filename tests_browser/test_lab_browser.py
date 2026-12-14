"""Disposable real Chromium / Uvicorn / PostgreSQL smoke; synthetic fixtures only."""
import os
import secrets
import tempfile
import threading
import time
import unittest
import uuid
from pathlib import Path
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo
import uvicorn
from playwright.sync_api import sync_playwright,expect
from privacy_guardian.postgres_lab import Queue
from privacy_guardian.postgres_subjects import SubjectStore,provision_key
from privacy_guardian.vault import generate_key
from privacy_guardian.lab_api import create_app
from privacy_guardian.lab_audit import Audit

class BrowserLab(unittest.TestCase):
    def test_full_dashboard(self):
        dsn=os.environ['PG_LAB_DSN']
        owner=Queue(dsn,synthetic_confirmed=True);owner.initialize()
        with psycopg.connect(dsn,autocommit=True) as db:
            db.execute(Path('deploy/postgres/lab-subject-role.sql').read_text())
        login='guardian_browser_'+secrets.token_hex(8);password=secrets.token_urlsafe(24);subject=uuid.uuid4()
        with owner.db() as db:
            db.execute(sql.SQL('CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS PASSWORD {}').format(sql.Identifier(login),sql.Literal(password)))
            db.execute(sql.SQL('GRANT guardian_lab_subject TO {}').format(sql.Identifier(login)))
            db.execute('INSERT INTO guardian_lab.subject_logins VALUES (%s,%s,true)',(login,subject))
        def cleanup():
            with owner.db() as db:
                db.execute('DELETE FROM guardian_lab.subject_records WHERE subject_id=%s',(subject,))
                db.execute('DELETE FROM guardian_lab.subject_logins WHERE subject_id=%s',(subject,))
                db.execute(sql.SQL('DROP ROLE {}').format(sql.Identifier(login)))
        self.addCleanup(cleanup)
        key=generate_key();provision_key(owner,subject,key,confirmed=True)
        store=SubjectStore(make_conninfo(dsn,user=login,password=password),key,synthetic_confirmed=True,expected_subject=subject)
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        audit=Audit(tmp.name);bootstrap=secrets.token_urlsafe(32)
        app=create_app(store,bootstrap,synthetic_confirmed=True,audit=audit,single_use=True)
        server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=8766,proxy_headers=False,access_log=False,log_level='warning',timeout_graceful_shutdown=3))
        thread=threading.Thread(target=server.run,daemon=True);thread.start()
        def stop():
            server.should_exit=True;thread.join(10)
            if thread.is_alive():raise RuntimeError('Lab server did not stop')
        self.addCleanup(stop)
        for _ in range(100):
            if server.started:break
            if not thread.is_alive():self.fail('Lab server failed to start')
            time.sleep(.1)
        self.assertTrue(server.started)
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True)
            try:
                context=browser.new_context()
                context.route('**/*',lambda route:route.continue_() if route.request.url.startswith('http://127.0.0.1:8766/') else route.abort())
                page=context.new_page();errors=[]
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.goto('http://127.0.0.1:8766/')
                expect(page.locator('#status')).to_have_text('Locked')
                page.locator('#bootstrap').fill(bootstrap);page.get_by_role('button',name='Sign in').click()
                expect(page.locator('#status')).to_contain_text('0 synthetic records shown')
                page.locator('#label').fill('synthetic-browser-fixture');page.get_by_role('button',name='Create fixture').click()
                row=page.locator('#records tr');expect(row).to_have_count(1)
                expect(row).to_contain_text('synthetic-browser-fixture')
                row.get_by_role('combobox').select_option('reviewed');row.get_by_role('button',name='Update').click()
                expect(row.locator('td').nth(1)).to_have_text('reviewed')
                expect(row.locator('td').nth(2)).to_have_text('2')
                self.assertEqual(store.list()[0]['value']['state'],'reviewed')
                self.assertEqual(page.evaluate('localStorage.length + sessionStorage.length'),0)
                self.assertEqual(context.cookies(),[])
                page.get_by_role('button',name='Revoke session').click()
                expect(page.locator('#status')).to_have_text('Session revoked.')
                expect(page.locator('#records tr')).to_have_count(0)
                page.reload();expect(page.locator('#status')).to_have_text('Locked')
                page.locator('#bootstrap').fill(bootstrap);page.get_by_role('button',name='Sign in').click()
                expect(page.locator('#status')).to_have_text('Sign-in rejected or unavailable.')
                self.assertEqual(errors,[])
                self.assertEqual(audit.summary()['unmatched_attempts'],0)
            finally:browser.close()
