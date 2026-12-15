"""Exact qualified upstream libffi identity and frozen diagnostic probe."""
import hashlib
import json
from pathlib import Path
import sys

NAME='libffi-8.dll'
VERSION='3.8.3'
DLL_SHA='8d2eb225d0daf7af3e59cfc53f57c7af0490020daf84d6770f39238ccb4d6297'
LICENSE_SHA='17b64dc60f3b6897a60f971e288b973f655c2edcdf08b25f3c3dd5549857881c'
ARCHIVE_SHA='c9a38225b1a217dc03ff553ae89c040049828740d68428bc092683e978aaf1ec'
UPSTREAM_COMMIT='0051b11c99779f8aa9ea912919c8421dea3e7a24'
LICENSE_FILE='libffi-3.8.3-LICENSE.txt'
PROOF_FILE='libffi-build-evidence.json'
def digest(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def proof(commit):
    return {'format':'PG-LIBFFI-PACKAGE-1','source_commit':commit,'version':VERSION,
            'upstream_repository':'libffi/libffi','upstream_commit':UPSTREAM_COMMIT,
            'archive_sha256':ARCHIVE_SHA,'dll_sha256':DLL_SHA,'license_sha256':LICENSE_SHA,
            'binary_qualification_run':49577929891,'source_rebuild_qualification_run':49581128275,
            'source_rebuilt_binary_packaged':False,'advisory_review_complete':False}
def verify_package(root,commit,dll):
    root=Path(root)
    if (digest(dll)!=DLL_SHA or digest(root/LICENSE_FILE)!=LICENSE_SHA or
        json.loads((root/PROOF_FILE).read_text(encoding='utf-8'))!=proof(commit)):
        raise ValueError('Qualified libffi package identity mismatch')
    return True
def measure():
    import ctypes
    from ctypes import wintypes
    import os
    if sys.platform!='win32' or not getattr(sys,'frozen',False):
        raise ValueError('Frozen Windows runtime required')
    expected=Path(sys._MEIPASS).resolve(strict=True)/NAME
    k=ctypes.WinDLL('kernel32.dll',use_last_error=True,winmode=0x800)
    get=k.GetModuleHandleW;get.argtypes=[wintypes.LPCWSTR];get.restype=wintypes.HMODULE
    filename=k.GetModuleFileNameW;filename.argtypes=[wintypes.HMODULE,wintypes.LPWSTR,wintypes.DWORD];filename.restype=wintypes.DWORD
    h=get(NAME)
    if not h:raise ValueError('libffi not loaded')
    buf=ctypes.create_unicode_buffer(32768)
    n=filename(h,buf,len(buf))
    if not 0<n<len(buf):raise ValueError('Loaded path unavailable')
    actual=Path(buf.value).resolve(strict=True)
    if actual!=expected.resolve(strict=True) or digest(actual)!=DLL_SHA:raise ValueError('Unexpected loaded libffi')
    fn=k.GetCurrentProcessId;fn.argtypes=[];fn.restype=wintypes.DWORD
    cb=ctypes.CFUNCTYPE(ctypes.c_int,ctypes.c_int,ctypes.c_int)(lambda a,b:a+b)
    if fn()!=os.getpid() or cb(19,23)!=42:raise ValueError('ABI probe failed')
    return {'name':NAME,'sha256':DLL_SHA,'app_local':True,'ctypes_probe_passed':True}
def write(path,before,after):
    if before!=after:raise ValueError('Loaded libffi identity changed')
    with Path(path).open('x',encoding='utf-8') as f:
        json.dump({'format':'PG-LIBFFI-PACKAGED-MEASURED-1','before':before,'after':after,
                   'advisory_review_complete':False,'production_approved':False},f,indent=2)
