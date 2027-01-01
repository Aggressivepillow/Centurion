"""The owner's own Brave Search API key, kept so Search all sites can run by itself. See docs/self-search.md.

Sealed with a key derived from the vault key, so it opens only while the vault is unlocked. It is left out of backups, and a
changed vault key makes it unreadable: then the owner pastes it again. Only a search the owner starts uses it.
"""
import os
import tempfile
from pathlib import Path
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from .local_storage import checked_file
from .vault import _open,_seal

NAME='search-key.vault'
AAD=b'pg-search-key-v1'

def valid(text):return isinstance(text,str) and 1<=len(text)<=512 and all(33<=ord(c)<=126 for c in text)

def _key(vault):return HKDF(algorithm=hashes.SHA256(),length=32,salt=None,info=AAD).derive(vault.key)

def save(root,vault,text,*,confirmed=False):
    if confirmed is not True:raise ValueError('Explicit owner consent required')
    if not valid(text):raise ValueError('Valid API key required')
    vault.list_profiles()  # only the key that opens this vault may seal it
    fd,name=tempfile.mkstemp(prefix='search-key-',suffix='.tmp',dir=root)
    try:
        with os.fdopen(fd,'wb') as f:f.write(_seal(_key(vault),text.encode('ascii'),AAD))
        os.replace(name,Path(root)/NAME)
    finally:Path(name).unlink(missing_ok=True)

def load(root,vault):
    """The saved key, or None when there is none that this vault can open."""
    path=Path(root)/NAME
    try:
        if checked_file(path,missing_ok=True) is None or path.stat().st_size>4096:return None
        text=_open(_key(vault),path.read_bytes(),AAD).decode('ascii')
    except Exception:return None
    return text if valid(text) else None

def forget(root):(Path(root)/NAME).unlink(missing_ok=True)
