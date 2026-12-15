"""CI-only measured libffi path and benign ctypes ABI exercises."""
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import sys

NAME='libffi-8.dll'
def measure():
    if sys.platform!='win32' or os.environ.get('GITHUB_ACTIONS')!='true':
        raise ValueError('Windows CI only')
    expected=Path(os.environ['PG_LIBFFI_EXPECTED']).resolve(strict=True)
    digest=os.environ['PG_LIBFFI_SHA256']
    k=ctypes.WinDLL('kernel32.dll',use_last_error=True,winmode=0x800)
    get=k.GetModuleHandleW;get.argtypes=[wintypes.LPCWSTR];get.restype=wintypes.HMODULE
    filename=k.GetModuleFileNameW;filename.argtypes=[wintypes.HMODULE,wintypes.LPWSTR,wintypes.DWORD];filename.restype=wintypes.DWORD
    h=get(NAME)
    if not h:raise ValueError('libffi not loaded by ctypes')
    buf=ctypes.create_unicode_buffer(32768);n=filename(h,buf,len(buf))
    if not 0<n<len(buf):raise ValueError('Module path unavailable')
    path=Path(buf.value).resolve(strict=True)
    actual=hashlib.sha256(path.read_bytes()).hexdigest()
    if path!=expected or actual!=digest:raise ValueError('Unexpected loaded libffi path or digest')
    fn=k.GetCurrentProcessId;fn.argtypes=[];fn.restype=wintypes.DWORD
    if fn()!=os.getpid():raise ValueError('Win32 ABI probe failed')
    cb=ctypes.CFUNCTYPE(ctypes.c_int,ctypes.c_int,ctypes.c_int)(lambda a,b:a+b)
    if cb(19,23)!=42:raise ValueError('Closure ABI probe failed')
    cmp=ctypes.CFUNCTYPE(ctypes.c_int,ctypes.c_double,ctypes.c_double)(lambda a,b:(a>b)-(a<b))
    if cmp(1.5,2.5)!=-1:raise ValueError('Floating-point ABI probe failed')
    return {'name':NAME,'sha256':actual,'exact_path_matched':True,'ctypes_probe_passed':True,'frozen':bool(getattr(sys,'frozen',False))}

def write(before,after,**extra):
    if before!=after:raise ValueError('Loaded libffi evidence changed')
    with Path(os.environ['PG_LIBFFI_RESULT']).open('x',encoding='utf-8') as out:
        json.dump({'format':'PG-LIBFFI-MEASURED-1','before':before,'after':after,'production_approved':False,**extra},out,indent=2)
