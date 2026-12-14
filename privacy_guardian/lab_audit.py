"""Local synthetic API audit metadata. No headers, tokens, bodies, URLs or subject IDs."""
import os
import stat
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime,timezone
from pathlib import Path

MAX_EVENTS=100000
ROUTES={'session','records','record','unknown'}
METHODS={'GET','POST','PUT','DELETE','OTHER'}

class Audit:
    def __init__(self,directory):
        root=Path(directory)
        if root.is_symlink() or not root.is_dir():raise ValueError('Existing private audit directory required')
        if os.name=='posix' and stat.S_IMODE(root.stat().st_mode)&0o077:raise ValueError('Private audit directory required')
        self.path=root/'synthetic-api-audit.db'
        try:
            fd=os.open(self.path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
        except FileExistsError:pass
        with closing(self.connect()) as db,db:
            db.execute("""CREATE TABLE IF NOT EXISTS audit (
                id INTEGER PRIMARY KEY, request_id TEXT NOT NULL, at TEXT NOT NULL,
                method TEXT NOT NULL, route TEXT NOT NULL, phase TEXT NOT NULL,
                status INTEGER, UNIQUE(request_id,phase))""")
    def connect(self):
        st=self.path.lstat()
        if not stat.S_ISREG(st.st_mode) or getattr(st,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0):
            raise ValueError('Invalid audit file')
        if os.name=='posix' and stat.S_IMODE(st.st_mode)&0o077:raise ValueError('Private audit file required')
        return sqlite3.connect(self.path,timeout=3)
    def event(self,i,method,route,phase,status=None):
        if method not in METHODS or route not in ROUTES or phase not in ('attempt','outcome') or (phase=='attempt' and status is not None) or (phase=='outcome' and (type(status) is not int or not 100<=status<=599)):
            raise ValueError('Invalid audit event')
        with closing(self.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT count(*) FROM audit').fetchone()[0]>=MAX_EVENTS:raise ValueError('Audit capacity reached; archive offline')
            db.execute('INSERT INTO audit(request_id,at,method,route,phase,status) VALUES (?,?,?,?,?,?)',
                       (str(uuid.UUID(str(i))),datetime.now(timezone.utc).isoformat(),method,route,phase,status))
    def summary(self):
        with closing(self.connect()) as db:
            return {'events':db.execute('SELECT count(*) FROM audit').fetchone()[0],
                    'unmatched_attempts':db.execute("""SELECT count(*) FROM audit a WHERE phase='attempt'
                         AND NOT EXISTS(SELECT 1 FROM audit b WHERE b.request_id=a.request_id AND b.phase='outcome')""").fetchone()[0],
                    'mode':'synthetic_metadata_only'}
