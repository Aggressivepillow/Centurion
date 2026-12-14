"""Nonblocking process-lifetime locks for local review modes.

Lock files contain no identity data and are deliberately retained: deleting
a held lock path could allow a second process to lock a different inode.
"""
import errno
import os
import stat
from contextlib import contextmanager
from pathlib import Path
from .local_storage import checked_directory,checked_file,reparse

class ReviewBusy(ValueError):pass

@contextmanager
def exclusive(root,mode):
    if mode not in ('locked','interactive'):raise ValueError('Invalid review lock mode')
    root=Path(root);checked_directory(root)
    path=root/('.review-'+mode+'.lock')
    checked_file(path,missing_ok=True)
    fd=os.open(path,os.O_CREAT|os.O_RDWR|getattr(os,'O_NOFOLLOW',0)|getattr(os,'O_BINARY',0),0o600)
    try:
        actual=os.fstat(fd);expected=checked_file(path)
        if not stat.S_ISREG(actual.st_mode) or reparse(actual) or actual.st_nlink!=1 or (actual.st_dev,actual.st_ino)!=(expected.st_dev,expected.st_ino) or actual.st_size>1:
            raise ValueError('Invalid review lock')
        # Windows byte-range locks can extend beyond end of file.
        os.lseek(fd,0,os.SEEK_SET)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(fd,msvcrt.LK_NBLCK,1)
            elif os.name=='posix':
                import fcntl
                fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            else:raise ValueError('Unsupported review lock platform')
        except OSError as exc:
            if exc.errno in (errno.EACCES,errno.EAGAIN,errno.EDEADLK):raise ReviewBusy('Review already running') from None
            raise
        try:yield
        finally:
            if os.name=='nt':
                os.lseek(fd,0,os.SEEK_SET);msvcrt.locking(fd,msvcrt.LK_UNLCK,1)
            else:fcntl.flock(fd,fcntl.LOCK_UN)
    finally:os.close(fd)
