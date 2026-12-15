"""Windows frozen synthetic runtime probe; no user databases or network."""
import hashlib
import json
import sys
from pathlib import Path

NAMES=('vcruntime140.dll','vcruntime140_1.dll','sqlite3.dll')

def collect():
    if sys.platform!='win32' or not getattr(sys,'frozen',False):
        raise ValueError('Windows frozen runtime required')
    import ctypes
    from ctypes import wintypes
    import _wmi  # exercise the extension that imports VCRUNTIME140_1
    from .runtime_evidence import collect as runtime
    runtime()
    root=Path(sys._MEIPASS).resolve(strict=True)
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    handle=kernel.GetModuleHandleW
    handle.argtypes=[wintypes.LPCWSTR]
    handle.restype=wintypes.HMODULE
    filename=kernel.GetModuleFileNameW
    filename.argtypes=[wintypes.HMODULE,wintypes.LPWSTR,wintypes.DWORD]
    filename.restype=wintypes.DWORD
    rows=[]
    for name in NAMES:
        h=handle(name)
        if not h:
            rows.append({'name':name,'loaded':False,'app_local':False,'sha256':None})
            continue
        buf=ctypes.create_unicode_buffer(32768)
        n=filename(h,buf,len(buf))
        if not 0<n<len(buf):raise ValueError('Loaded module path unavailable')
        path=Path(buf.value).resolve(strict=True)
        expected=root/name
        local=path==expected.resolve()
        with path.open('rb') as stream: digest=hashlib.file_digest(stream,'sha256').hexdigest()
        rows.append({'name':name,'loaded':True,'app_local':local,'sha256':digest})
    return {'format':'PG-LOADED-NATIVE-1','components':rows,'scope':'Current process loaded module paths compared to frozen runtime directory; on-disk hashes, not in-memory attestation.','advisory_review_complete':False}

def write(destination):
    report=collect()
    with Path(destination).open('x',encoding='utf-8') as out:
        json.dump(report,out,indent=2,sort_keys=True);out.write('\n')
    return report

def verify(report,expected):
    if report.get('format')!='PG-LOADED-NATIVE-1' or report.get('advisory_review_complete') is not False:
        raise ValueError('Unexpected loaded module evidence')
    rows=report['components']
    if len(rows)!=len(NAMES) or set(expected)!=set(NAMES) or {r['name'] for r in rows}!=set(NAMES):
        raise ValueError('Unexpected loaded module set')
    for row in rows:
        if row['loaded'] is not True or row['app_local'] is not True or row['sha256']!=expected[row['name']]:
            raise ValueError('Unexpected loaded module: '+row['name'])
    return True
