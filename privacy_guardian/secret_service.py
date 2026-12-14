"""Optional Linux Secret Service backend through the system libsecret tool.

Only opaque references go in the data directory. Never fall back to a file keyring.
"""
import base64
import re
import secrets
import subprocess
import sys
from pathlib import Path

TOOL='/usr/bin/secret-tool'
PREFIX=b'PGSS1:'

def attributes(blob,entropy):
    if not isinstance(blob,bytes) or not re.fullmatch(rb'PGSS1:[0-9a-f]{32}',blob) or not isinstance(entropy,bytes) or len(entropy)!=32:
        raise ValueError('Invalid Secret Service reference')
    return ['application','privacy-guardian','directory',entropy.hex(),'credential',blob[len(PREFIX):].decode('ascii')]

def invoke(args,*,data=None):
    if sys.platform!='linux' or not Path(TOOL).is_file():raise ValueError('Linux libsecret-tools required')
    try:
        r=subprocess.run([TOOL,*args],input=data if data is not None else b'',stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL,timeout=15,check=False,shell=False)
    except (OSError,subprocess.TimeoutExpired):raise ValueError('Secret Service unavailable') from None
    if r.returncode or len(r.stdout)>32768:raise ValueError('Secret Service unavailable or locked')
    return r.stdout

def protect(data,entropy):
    if not isinstance(data,bytes) or not 1<=len(data)<=16384:raise ValueError('Invalid credential payload')
    ref=PREFIX+secrets.token_hex(16).encode('ascii')
    attrs=attributes(ref,entropy)
    try:
        invoke(['store','--label=Privacy Guardian local review',*attrs],data=base64.b64encode(data))
        return ref
    except Exception:
        # A timed-out store may have completed; attempt cleanup without exposing data.
        try:invoke(['clear',*attrs])
        except Exception:pass
        raise

def unprotect(blob,entropy):
    raw=invoke(['lookup',*attributes(blob,entropy)]).strip()
    try:data=base64.b64decode(raw,validate=True)
    except (ValueError,TypeError):raise ValueError('Invalid keyring value') from None
    if not 1<=len(data)<=16384:raise ValueError('Invalid keyring value')
    return data

def delete(blob,entropy):
    # libsecret can skip locked items; this is a cleanup request, not proof of erasure.
    invoke(['clear',*attributes(blob,entropy)])
