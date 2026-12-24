"""Per-user Windows desktop unlock. Never consumed by unattended jobs."""
import hashlib
import os
from pathlib import Path
import sys
import tempfile

from . import dpapi
from .backup_set import check_db, digest
from .controls import migration_blocked, present, RECOVERY
from .local_keys import unlock
from .local_storage import checked_directory, checked_file

OFF = b"off"
WARNING = ("Remember this vault on this PC? Anyone using your unlocked Windows "
           "account and software running as you can access the vault, including saved "
           "mail credentials. Keep your passphrase for backups and recovery.")


def location(root):
    from .data_location import data_root
    local = os.environ.get("LOCALAPPDATA")
    if (sys.platform == "win32" and local and Path(local).is_absolute()
            and root.absolute() == data_root().absolute()):
        return Path(local) / "Centurion" / "desktop-unlock.bin"


def _context(root):
    checked_directory(root)
    if migration_blocked(root) or present(root, RECOVERY):
        raise ValueError("Inspection or migration in progress")
    data = os.path.normcase(str(root.resolve())) + ":" + digest(root / "identity.key")
    return hashlib.sha256(("Centurion desktop unlock v1:" + data).encode()).digest()


def _read(path):
    if not path.parent.exists():
        return None
    checked_directory(path.parent)
    info = checked_file(path, missing_ok=True)
    if info is None:
        return None
    if not 0 < info.st_size <= dpapi.MAX_DATA:
        raise ValueError("Invalid desktop credential")
    with path.open("rb") as stream:
        return stream.read(dpapi.MAX_DATA + 1)


def _write(path, data):
    checked_directory(path.parent.parent)
    path.parent.mkdir(exist_ok=True)
    checked_directory(path.parent)
    checked_file(path, missing_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        except Exception:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def state(root):
    path = location(root)
    if not path:
        return "unsupported"
    try:
        blob = _read(path)
        if blob is None:
            return "new"
        if blob == OFF:
            return "off"
        return "saved"
    except (ValueError, OSError):
        return "unavailable"


def remember(root, secret, *, confirmed=False):
    path = location(root)
    if not path or confirmed is not True:
        raise ValueError("Windows desktop confirmation required")
    context = _context(root)
    key = unlock(root / "identity.key", secret)
    check_db(root / "identity.vault", key)
    blob = dpapi.protect(key, context)
    if dpapi.unprotect(blob, context) != key or context != _context(root):
        raise ValueError("Could not verify desktop credential")
    _write(path, blob)


def store(root, key):
    """Save an already unlocked key again, for a data folder that has just moved."""
    path = location(root)
    if not path:
        raise ValueError("Windows desktop required")
    _write(path, dpapi.protect(key, _context(root)))


def forget(root):
    path = location(root)
    if not path:
        raise ValueError("Windows desktop required")
    _write(path, OFF)


def restore(root):
    path = location(root)
    if not path:
        return None
    try:
        blob = _read(path)
        if not blob or blob == OFF:
            return None
        context = _context(root)
        key = dpapi.unprotect(blob, context)
        if len(key) != 32:
            return None
        check_db(root / "identity.vault", key)
        if context == _context(root) and blob == _read(path):
            return key
    except Exception:
        # A changed key, Windows account or inaccessible file requires manual unlock.
        return None
