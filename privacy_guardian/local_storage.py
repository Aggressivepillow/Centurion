"""Local database path checks and conservative SQLite connection defaults.

Not a sandbox or an atomic defense against a hostile same-account process.
"""
import os
import sqlite3
import stat
import threading
from contextlib import contextmanager
from pathlib import Path

def reparse(info):
    return bool(getattr(info,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0))

def checked_directory(path):
    try:info=Path(path).lstat()
    except OSError as exc:raise ValueError('Invalid storage directory') from exc
    if not stat.S_ISDIR(info.st_mode) or reparse(info):
        raise ValueError('Storage directory must not be a link or reparse point')
    return info

def checked_file(path,*,missing_ok=False):
    path=Path(path)
    try:info=path.lstat()
    except FileNotFoundError:
        if missing_ok:return None
        raise ValueError('Storage file unavailable') from None
    except OSError as exc:raise ValueError('Invalid storage file') from exc
    if not stat.S_ISREG(info.st_mode) or reparse(info) or info.st_nlink!=1:
        raise ValueError('Storage file must be a regular single-link file')
    return info

def connect_local(path,*,readonly=False):
    path=Path(path)
    checked_directory(path.parent)
    existing=checked_file(path,missing_ok=not readonly)
    # SQLite may read or write these associated files; never accept a redirected one.
    for suffix in ('-journal','-wal','-shm'):
        checked_file(path.with_name(path.name+suffix),missing_ok=True)
    if existing is None:
        try:
            fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        except FileExistsError:
            checked_file(path)
        else:os.close(fd)
    checked_file(path)
    mode='ro' if readonly else 'rw'
    db=sqlite3.connect(path.absolute().as_uri()+'?mode='+mode,uri=True,timeout=10)
    try:
        db.execute('PRAGMA trusted_schema=OFF')
        if readonly:db.execute('PRAGMA query_only=ON')
        else:db.execute('PRAGMA secure_delete=ON')
        return db
    except Exception:
        db.close()
        raise

_shared=threading.local()

@contextmanager
def reading():
    """Reuse one connection per file for the calls inside this block, on this thread only.

    For local summaries that look at every saved row: opening and re-checking a file for each row made them take
    seconds. No transaction is kept open, so every statement still sees changes made elsewhere. Use it around a
    calculation, never around a dialog or a network call. Also works as a decorator.
    """
    if getattr(_shared,'open',None) is not None:
        yield;return
    held=_shared.open={}
    try:yield
    finally:
        _shared.open=None
        for db in held.values():db.close()

@contextmanager
def session(path,prepare=None):
    """One committed or rolled back unit of work on a checked local database."""
    held=getattr(_shared,'open',None);key=str(Path(path).absolute())
    db=held.get(key) if held is not None else None
    if db is None:
        db=connect_local(path)
        try:
            if prepare is not None:prepare(db)
        except Exception:
            db.close();raise
        if held is not None:held[key]=db
    try:
        with db:yield db
    finally:
        if held is None:db.close()
