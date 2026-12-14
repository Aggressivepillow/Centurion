"""Interactive single-process launcher for the local synthetic laboratory."""
import argparse
import getpass
import secrets
import sys
import uuid
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description='Synthetic laboratory only, localhost:8766')
    p.add_argument('--directory',required=True,type=Path,help='Existing private synthetic key and audit directory')
    p.add_argument('--subject',required=True,type=uuid.UUID)
    a=p.parse_args()
    if not sys.stdin.isatty():p.exit(2,'Interactive local terminal required.\n')
    if input('Use only the dedicated synthetic PostgreSQL database. Type SYNTHETIC: ')!='SYNTHETIC':return
    try:
        import uvicorn
        from .postgres_subjects import SubjectStore
        from .lab_audit import Audit
        from .lab_api import create_app
        from psycopg.conninfo import conninfo_to_dict
        dsn=getpass.getpass('Restricted synthetic database DSN (hidden): ')
        info=conninfo_to_dict(dsn)
        if info.get('host') not in ('127.0.0.1','localhost','::1') or info.get('dbname')!='pg_guardian_lab' or info.get('hostaddr') not in (None,'127.0.0.1','::1') or info.get('service') or info.get('options'):
            raise ValueError('Explicit loopback synthetic database required')
        secret=getpass.getpass('Synthetic subject key passphrase (hidden): ')
        store=SubjectStore.from_keyfile(dsn,a.directory,a.subject,secret,synthetic_confirmed=True)
        del secret,dsn,info
        with store.q.db() as db:store.subject(db)
        audit=Audit(a.directory)
        bootstrap=secrets.token_urlsafe(32)
        app=create_app(store,bootstrap,synthetic_confirmed=True,audit=audit,single_use=True)
        print('Open http://127.0.0.1:8766 in a trusted browser.')
        print('Single-use startup token (local terminal only): '+bootstrap,flush=True)
        del bootstrap
        print('Restart this local process to sign in after expiration or logout.')
        uvicorn.run(app,host='127.0.0.1',port=8766,workers=1,proxy_headers=False,access_log=False,log_level='warning',limit_concurrency=16,timeout_keep_alive=5)
    except Exception:p.exit(2,'Synthetic server unavailable. No connection details logged.\n')
if __name__=='__main__':main()
