"""Run the full synthetic suite in the same process as measured native modules."""
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
import re
from pathlib import Path
import sqlite3
import sys
import unittest

def measure(base,venv,expected):
    if sys.platform!='win32' or os.environ.get('GITHUB_ACTIONS')!='true':
        raise ValueError('Windows CI only')
    if Path(sys.base_prefix).resolve()!=base or Path(sys.prefix).resolve()!=venv:
        raise ValueError('Unexpected test interpreter')
    import _wmi
    if sqlite3.sqlite_version!='3.55.0':
        raise ValueError('Unexpected SQLite version')
    with sqlite3.connect(':memory:') as db:
        options={r[0] for r in db.execute('pragma compile_options')}
    if not {'DQS=0','MAX_MMAP_SIZE=0','MAX_TRIGGER_DEPTH=100'}<=options:
        raise ValueError('SQLite restrictions not loaded')
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    get=k.GetModuleHandleW
    get.argtypes=[wintypes.LPCWSTR]
    get.restype=wintypes.HMODULE
    filename=k.GetModuleFileNameW
    filename.argtypes=[wintypes.HMODULE,wintypes.LPWSTR,wintypes.DWORD]
    filename.restype=wintypes.DWORD
    rows=[]
    for name,digest in expected.items():
        h=get(name)
        if not h:raise ValueError('Expected module not loaded: '+name)
        buf=ctypes.create_unicode_buffer(32768)
        n=filename(h,buf,len(buf))
        if not 0<n<len(buf):raise ValueError('Module path unavailable')
        path=Path(buf.value).resolve(strict=True)
        if not (path.is_relative_to(base) or path.is_relative_to(venv)):
            raise ValueError('Module loaded outside isolated environment: '+name)
        with path.open('rb') as stream: actual=hashlib.file_digest(stream,'sha256').hexdigest()
        if actual!=digest:raise ValueError('Loaded module digest differs: '+name)
        rows.append({'name':name,'sha256':actual,'isolated':True})
    return rows

def expected_modules(rows):
    names={'vcruntime140.dll','vcruntime140_1.dll','sqlite3.dll'}
    if not isinstance(rows,list) or len(rows)!=len(names):
        raise ValueError('Incomplete expected native set')
    expected={}
    for row in rows:
        if not isinstance(row,dict) or set(row)!={'name','sha256'}:
            raise ValueError('Invalid expected native row')
        name,digest=row['name'],row['sha256']
        if not isinstance(name,str) or name not in names or name in expected:
            raise ValueError('Invalid or duplicate module name')
        if not isinstance(digest,str) or not re.fullmatch('[a-f0-9]{64}',digest):
            raise ValueError('Invalid module digest')
        expected[name]=digest
    if set(expected)!=names:raise ValueError('Incomplete expected native set')
    return expected

def main():
    p=argparse.ArgumentParser()
    for name in ('base','venv','evidence'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args()
    base=a.base.resolve(strict=True);venv=a.venv.resolve(strict=True)
    expected=expected_modules(json.loads((a.evidence/'regression-expected.json').read_text(encoding='utf-8-sig')))
    def write(name,data):
        with (a.evidence/name).open('x',encoding='utf-8') as out:json.dump(data,out,indent=2)
    before=measure(base,venv,expected)
    write('regression-loaded-before.json',before)
    suite=unittest.defaultTestLoader.discover('tests')
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    after=measure(base,venv,expected)
    if before!=after:raise ValueError('Native evidence changed')
    write('regression-result.json',{'format':'PG-VC-FULL-REGRESSION-1','tests_run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'skipped':len(result.skipped),'passed':result.wasSuccessful() and result.testsRun>0,'loaded_modules':after,'production_approved':False})
    if not result.wasSuccessful() or result.testsRun<=0:raise SystemExit(1)

if __name__=='__main__':main()
