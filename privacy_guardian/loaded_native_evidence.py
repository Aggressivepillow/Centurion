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
    get_system=kernel.GetSystemDirectoryW
    get_system.argtypes=[wintypes.LPWSTR,wintypes.UINT]
    get_system.restype=wintypes.UINT
    system_buf=ctypes.create_unicode_buffer(32768)
    system_n=get_system(system_buf,len(system_buf))
    if not 0<system_n<len(system_buf):raise ValueError('System directory unavailable')
    system_root=Path(system_buf.value).resolve(strict=True)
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
            rows.append({'name':name,'loaded':False,'app_local':False,'system_local':False,'sha256':None})
            continue
        buf=ctypes.create_unicode_buffer(32768)
        n=filename(h,buf,len(buf))
        if not 0<n<len(buf):raise ValueError('Loaded module path unavailable')
        path=Path(buf.value).resolve(strict=True)
        expected=root/name
        local=path==expected.resolve()
        with path.open('rb') as stream: digest=hashlib.file_digest(stream,'sha256').hexdigest()
        rows.append({'name':name,'loaded':True,'app_local':local,'system_local':path==system_root/name,'sha256':digest})
    return {'format':'PG-LOADED-NATIVE-1','components':rows,'scope':'Current process loaded module paths compared to frozen runtime directory; on-disk hashes, not in-memory attestation.','advisory_review_complete':False}

def write(destination):
    report=collect()
    with Path(destination).open('x',encoding='utf-8') as out:
        json.dump(report,out,indent=2,sort_keys=True);out.write('\n')
    return report

def verify(report,expected,*,system_crt=False):
    if type(system_crt) is not bool:raise ValueError('Explicit runtime mode required')
    if report.get('format')!='PG-LOADED-NATIVE-1' or report.get('advisory_review_complete') is not False:
        raise ValueError('Unexpected loaded module evidence')
    rows=report['components']
    if len(rows)!=len(NAMES) or set(expected)!=set(NAMES) or {r['name'] for r in rows}!=set(NAMES):
        raise ValueError('Unexpected loaded module set')
    for row in rows:
        local=(row.get('system_local') is True and row['app_local'] is False) if system_crt and row['name']!='sqlite3.dll' else row['app_local'] is True
        if row['loaded'] is not True or not local or row['sha256']!=expected[row['name']]:
            raise ValueError('Unexpected loaded module: '+row['name'])
    return True
