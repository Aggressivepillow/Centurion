"""Runtime dependency evidence from the executing interpreter, never user databases."""
import argparse
import json
import platform
import sqlite3
import ssl
import sys
import zlib
from contextlib import closing
from pathlib import Path

def parser_versions():
    import pyexpat
    expat=list(pyexpat.version_info)
    zstd=None
    if sys.version_info >= (3,14):
        from compression.zstd import zstd_version_info
        zstd=list(zstd_version_info)
    return {'expat':expat,'zstd':zstd}

def require_windows_parsers(versions):
    # Enforce the explicitly reviewed 3.14.11 Windows build baseline.
    if versions!={'expat':[2,11,0],'zstd':[1,6,0]}:
        raise ValueError('Unreviewed Windows Expat or Zstandard runtime')

def collect():
    from cryptography import __version__ as crypto_version
    from cryptography.hazmat.backends.openssl.backend import backend
    import tkinter
    parsers=parser_versions()
    if sys.platform=='win32' and platform.python_version()=='3.14.11':
        require_windows_parsers(parsers)
    with closing(sqlite3.connect(':memory:')) as db:
        version,source=db.execute('SELECT sqlite_version(), sqlite_source_id()').fetchone()
        options=sorted(row[0] for row in db.execute('PRAGMA compile_options'))
        db.execute('PRAGMA trusted_schema=OFF')
        trusted=db.execute('PRAGMA trusted_schema').fetchone()
        db.execute('PRAGMA secure_delete=ON')
        secure=db.execute('PRAGMA secure_delete').fetchone()
        if version!=sqlite3.sqlite_version or not source or not options or trusted!=(0,) or secure!=(1,):
            raise ValueError('SQLite runtime evidence or required controls unavailable')
    tcl=tkinter.Tcl()
    tk_patchlevel=None
    # Windows build qualification runs in an interactive runner session.
    # Keep the Linux source regression headless.
    if sys.platform=='win32':
        window=tkinter.Tk()
        try:
            window.withdraw()
            tk_patchlevel=str(window.tk.call('package','provide','Tk'))
            if not tk_patchlevel:raise ValueError('Tk runtime version unavailable')
        finally:window.destroy()
    return {'format':'PG-RUNTIME-EVIDENCE-1','frozen':bool(getattr(sys,'frozen',False)),
            'python':platform.python_version(),'machine':platform.machine(),
            'parser_versions':parsers,
            'sqlite':{'version':version,'source_id':source,'compile_options':options,
                      'trusted_schema_off_supported':True,'secure_delete_on_supported':True},
            'stdlib_openssl':ssl.OPENSSL_VERSION,'cryptography_version':crypto_version,
            'cryptography_openssl':backend.openssl_version_text(),
            'zlib_runtime':zlib.ZLIB_RUNTIME_VERSION,'zlib_compile':zlib.ZLIB_VERSION,
            'tcl_runtime':str(tcl.call('info','patchlevel')),'tk_compile_version':str(tkinter.TkVersion),
            'tk_runtime_patchlevel':tk_patchlevel,
            'advisory_review_complete':False}

def write(destination):
    data=collect()
    with Path(destination).open('x',encoding='utf-8') as out:
        json.dump(data,out,indent=2,sort_keys=True);out.write('\n')
    return data

def compare(source,frozen):
    # Compare measured versions and SQLite features, not paths or host identifiers.
    if source.get('format')!='PG-RUNTIME-EVIDENCE-1' or frozen.get('format')!='PG-RUNTIME-EVIDENCE-1' or source.get('frozen') is not False or frozen.get('frozen') is not True:
        raise ValueError('Expected source and frozen runtime evidence')
    if source.keys()!=frozen.keys() or any(source[k]!=frozen[k] for k in source if k!='frozen'):
        raise ValueError('Packaged runtime differs from build interpreter')
    if source.get('advisory_review_complete') is not False:raise ValueError('Evidence is not advisory clearance')
    return True

def main():
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest='action',required=True)
    p=sub.add_parser('write');p.add_argument('path',type=Path)
    p=sub.add_parser('compare');p.add_argument('source',type=Path);p.add_argument('frozen',type=Path)
    a=parser.parse_args()
    if a.action=='write':write(a.path)
    else:
        compare(json.loads(a.source.read_text(encoding='utf-8')),json.loads(a.frozen.read_text(encoding='utf-8')))

if __name__=='__main__':main()
