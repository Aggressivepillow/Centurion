"""Where Centurion keeps its data, and the one-time copy into a folder under Documents.

The default stays %USERPROFILE%\\.privacy-guardian until move() records another folder in
%LOCALAPPDATA%\\Centurion\\data-location.txt. The record lives outside both data folders, so deleting the old
copy later does not send the app back to an empty one. move() copies and compares every file before it switches,
and keeps the old folder, marked retired so an older build cannot send from a stale copy."""
import hashlib
import os
from pathlib import Path
import shutil
import sys
import uuid

from . import desktop_unlock, scheduled_discovery, service_credentials
from .controls import RECOVERY, RETIRED, migration_blocked, present
from .local_storage import checked_directory, checked_file

FOLDER = 'Centurion Data'
POINTER = 'data-location.txt'


def legacy_root():
    return Path.home() / '.privacy-guardian'


def _record():
    local = os.environ.get('LOCALAPPDATA')
    if sys.platform == 'win32' and local and Path(local).is_absolute():
        return Path(local) / 'Centurion' / POINTER


def data_root():
    record = _record()
    if record is None or not record.is_file():
        return legacy_root()
    root = Path(record.read_text(encoding='utf-8').strip())
    if not root.is_absolute() or not root.is_dir():
        # Never fall back: the old copy is stale and a new empty vault would look like lost data.
        raise ValueError('Your Centurion data folder is missing: ' + str(root) +
                         '. Put it back, or correct the path in ' + str(record) + '.')
    return root


def documents():
    import winreg
    key = r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders'
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
        return Path(os.path.expandvars(winreg.QueryValueEx(handle, 'Personal')[0]))


def synced(path):
    """True when the folder is inside OneDrive, which would upload the vault and saved sign-ins."""
    path = os.path.normcase(os.path.abspath(path))
    for name in ('OneDrive', 'OneDriveConsumer', 'OneDriveCommercial'):
        base = os.environ.get(name)
        if base and (path + os.sep).startswith(os.path.normcase(os.path.abspath(base)) + os.sep):
            return True
    return any(part.lower().startswith('onedrive') for part in Path(path).parts)


def _files(root):
    """Every file under root as {relative path: digest}. Links are refused rather than followed."""
    found = {}
    for entry in sorted(Path(root).iterdir()):
        if entry.is_dir():
            checked_directory(entry)
            found.update({entry.name + '/' + name: value for name, value in _files(entry).items()})
            found[entry.name + '/'] = ''
        else:
            checked_file(entry)
            found[entry.name] = _digest(entry)
    return found


def _digest(path):
    with open(path, 'rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _rebind(old, new, backend):
    """Credentials that Windows protects are tied to the folder path; wrap them again for the new one.

    A credential that cannot be opened (expired account, other PC) is left out, and the app asks to enroll again."""
    dropped = []
    for name, context in ((service_credentials.NAME, service_credentials.context),
                          (scheduled_discovery.NAME, scheduled_discovery.context)):
        path = new / name
        if not path.is_file():
            continue
        try:
            use = backend if backend is not None else service_credentials.select_backend()
            raw = use.unprotect(path.read_bytes(), context(old))
            path.write_bytes(use.protect(raw, context(new)))
        except Exception:
            path.unlink()
            dropped.append(name)
    return dropped


def move(target=None, *, confirmed=False, backend=None):
    """Copy the data folder to target and switch to it. The caller makes sure nothing else is running."""
    if confirmed is not True:
        raise ValueError('Explicit data move approval required')
    record = _record()
    if record is None:
        raise ValueError('Windows required')
    if record.exists():
        return {'status': 'already', 'data': str(data_root())}
    old = legacy_root()
    new = Path(target) if target else documents() / FOLDER
    if synced(new):
        return {'status': 'synced', 'data': str(old)}
    old.mkdir(mode=0o700, exist_ok=True)
    checked_directory(old)
    if migration_blocked(old) or present(old, RECOVERY) or present(old, 'identity.key.rewrap-lock'):
        raise ValueError('Finish the recovery or migration in the current data folder first')
    if new.exists():
        raise ValueError(str(new) + ' already exists. Nothing was changed; rename that folder and try again.')
    # The remembered unlock must be opened while the old folder is still the current one.
    key = desktop_unlock.restore(old)
    before = _files(old)
    staging = new.parent / ('.centurion-moving-' + uuid.uuid4().hex)
    try:
        shutil.copytree(old, staging)
        if _files(staging) != before or _files(old) != before:
            raise ValueError('The copy did not match the original. Nothing was changed.')
        staging.rename(new)
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
    try:
        dropped = _rebind(old, new, backend)
        record.parent.mkdir(exist_ok=True)
        temporary = record.with_suffix('.tmp')
        temporary.write_text(str(new), encoding='utf-8')
        temporary.replace(record)
    except BaseException:
        # Not switched over: remove our own copy, or every later try would stop at "already exists".
        shutil.rmtree(new, ignore_errors=True)
        raise
    if key is not None:
        try:
            desktop_unlock.store(new, key)
        except Exception:
            dropped.append('remembered unlock')
    if (old / 'identity.key').is_file():
        (old / RETIRED).write_text('Moved to ' + str(new) + '. This old copy is no longer used.\n', encoding='utf-8')
    return {'status': 'moved', 'data': str(new), 'old': str(old), 'dropped': dropped}
