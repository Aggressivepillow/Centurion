"""Pinned upstream libffi experiment; evidence only, no release payload upload."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
import zipfile

NAME='libffi-8.dll'
OLD='eff52743773eb550fcc6ce3efc37c85724502233b6b002a35496d828bd7b280a'
ZIP_SHA='c9a38225b1a217dc03ff553ae89c040049828740d68428bc092683e978aaf1ec'
SOURCE_SHA='ec4eced49619165c5a18a66b00a0a501250e74eb1b0e7b6547c8beabf95a98e2'
SOURCE_COMMIT='0051b11c99779f8aa9ea912919c8421dea3e7a24'

def digest(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def verify_input(path,size,sha):
    if not path.is_file() or path.stat().st_size!=size or digest(path)!=sha:
        raise ValueError('Upstream artifact identity mismatch')

def unique(root,name):
    rows=list(root.rglob(name))
    if len(rows)!=1 or not rows[0].is_file():raise ValueError('Unexpected native file set: '+name)
    return rows[0]

def extract_binary(archive,dest):
    verify_input(archive,80322,ZIP_SHA)
    with zipfile.ZipFile(archive) as z:
        entries=z.infolist()
        names=[r.filename for r in entries]
        if not 1<=len(entries)<=32 or len({x.casefold() for x in names})!=len(names):
            raise ValueError('Unexpected upstream archive membership')
        for r in entries:
            if (r.is_dir() or r.filename!=r.orig_filename or '/' in r.filename or '\\' in r.filename or ':' in r.filename
                or r.filename in ('.','..') or r.flag_bits&1 or stat.S_IFMT(r.external_attr>>16) not in (0,stat.S_IFREG)
                or r.file_size>2*1024*1024):
                raise ValueError('Unsafe upstream archive entry')
        if NAME not in names or 'LICENSE' not in names or z.testzip() is not None:
            raise ValueError('Incomplete upstream archive')
        # Read only the exact expected DLL; never extract other archive members.
        with dest.open('xb') as f:f.write(z.read(NAME))
        return {'members':names,'license_sha256':hashlib.sha256(z.read('LICENSE')).hexdigest(),'dll_sha256':digest(dest)}

def pe_review(candidate,baseline,extension):
    import pefile
    with pefile.PE(str(candidate)) as new, pefile.PE(str(baseline)) as old, pefile.PE(str(extension)) as ext:
        for p in (new,old,ext):
            if p.FILE_HEADER.Machine!=0x8664 or not p.FILE_HEADER.Characteristics&0x2000:
                raise ValueError('Expected Windows x64 DLL')
        required=set()
        for entry in getattr(ext,'DIRECTORY_ENTRY_IMPORT',[]):
            if entry.dll.lower()==NAME.encode():
                for item in entry.imports:
                    if item.name is None:raise ValueError('Unexpected ordinal import')
                    required.add(item.name.decode('ascii'))
        exported={s.name.decode('ascii') for s in new.DIRECTORY_ENTRY_EXPORT.symbols if s.name and not s.forwarder}
        if not required or not required<=exported:raise ValueError('Candidate missing ctypes exports')
        def imports(p):
            return sorted({e.dll.decode('ascii').lower() for kind in ('DIRECTORY_ENTRY_IMPORT','DIRECTORY_ENTRY_DELAY_IMPORT') for e in getattr(p,kind,[])})
        old_imports=imports(old);new_imports=imports(new)
        # Only known baseline imports or OS/standard CRT dependencies are accepted.
        for name in set(new_imports)-set(old_imports):
            if name not in ('kernel32.dll','ntdll.dll','ucrtbase.dll','vcruntime140.dll','vcruntime140_1.dll') and not name.startswith('api-ms-win-crt-'):
                raise ValueError('Unexpected candidate dependency: '+name)
        return {'machine':'x64','required_exports':sorted(required),'baseline_imports':old_imports,'candidate_imports':new_imports}

def run(args,env=None,timeout=900):
    subprocess.run([str(x) for x in args],check=True,env=env,timeout=timeout)

def measured(args,path,sha,result):
    env=dict(os.environ,PG_LIBFFI_EXPECTED=str(path),PG_LIBFFI_SHA256=sha,PG_LIBFFI_RESULT=str(result))
    run(args,env)
    report=json.loads(result.read_text(encoding='utf-8'))
    if report.get('passed') is not True or report['before']!=report['after'] or report['after']['sha256']!=sha:
        raise ValueError('Measured qualification failed')

def regress():
    from scripts.libffi_candidate_probe import measure,write
    before=measure()
    suite=unittest.defaultTestLoader.discover('tests')
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    passed=result.wasSuccessful() and result.testsRun>0
    write(before,measure(),passed=passed,tests_run=result.testsRun,failures=len(result.failures),errors=len(result.errors),skipped=len(result.skipped))
    if not passed:raise SystemExit(1)

def qualify(root,archive,source,evidence,*,rebuilt=None,build_proof=None):
    if sys.platform!='win32' or os.environ.get('GITHUB_ACTIONS')!='true':raise ValueError('Windows CI only')
    root=root.resolve(strict=True);evidence.mkdir()
    evidence=evidence.resolve()
    verify_input(source,1773474,SOURCE_SHA)
    original=unique(root,NAME)
    if digest(original)!=OLD:raise ValueError('Baseline libffi changed')
    from privacy_guardian.package_integrity import verify
    manifest=root/'package-manifest.json'
    manifest_sha=digest(manifest)
    commit=os.environ['GITHUB_SHA']
    verify(root,expected_commit=commit,expected_manifest_sha256=manifest_sha)
    with tempfile.TemporaryDirectory(prefix='pg-libffi-',dir=os.environ['RUNNER_TEMP']) as work:
        temp=Path(work);dll=temp/NAME
        pre=extract_binary(archive,dll)
        upstream_sha=pre['dll_sha256']
        if rebuilt is not None:
            proof=json.loads(build_proof.read_text(encoding='utf-8'))
            if proof.get('format')!='PG-LIBFFI-SOURCE-BUILD-1' or proof.get('source_archive_sha256')!=SOURCE_SHA or proof.get('upstream_tests_passed') is not True or proof.get('dll_sha256')!=digest(rebuilt):
                raise ValueError('Source build proof mismatch')
            shutil.copyfile(rebuilt,dll)
            pre['upstream_dll_sha256']=upstream_sha
            pre['dll_sha256']=digest(dll)
            pre['build_proof']=proof
        candidate_sha=pre['dll_sha256']
        pre.update(pe_review(dll,original,unique(root,'_ctypes.pyd')))
        pre.update(source_commit=SOURCE_COMMIT,archive_sha256=ZIP_SHA,source_archive_sha256=SOURCE_SHA,production_approved=False,source_rebuilt=rebuilt is not None)
        (evidence/'preflight.json').write_text(json.dumps(pre,indent=2),encoding='utf-8')
        # Baseline and candidate use the same diagnostic executable; only one DLL differs.
        staged=temp/'frozen';shutil.copytree(root,staged)
        replacement=staged/original.relative_to(root)
        try:
            measured([root/'PrivacyGuardian.exe','--smoke-test'],original,OLD,evidence/'baseline-smoke.json')
            shutil.copyfile(dll,replacement)
            measured([staged/'PrivacyGuardian.exe','--smoke-test'],replacement,candidate_sha,evidence/'candidate-smoke.json')
            measured([staged/'PrivacyGuardian.exe','--dpapi-smoke-test'],replacement,candidate_sha,evidence/'candidate-dpapi.json')
            if digest(replacement)!=candidate_sha:raise ValueError('Candidate DLL changed')
            base=Path(sys.base_prefix).resolve(strict=True)
            old=unique(base,NAME);old_sql=unique(base,'sqlite3.dll')
            if digest(old)!=OLD:raise ValueError('Interpreter baseline differs')
            old_sql_sha=digest(old_sql)
            isolated=temp/'python';shutil.copytree(base,isolated)
            source_dll=isolated/old.relative_to(base)
            shutil.copyfile(dll,source_dll)
            shutil.copyfile(unique(root,'sqlite3.dll'),isolated/old_sql.relative_to(base))
            venv=temp/'venv'
            run([isolated/'python.exe','-I','-m','venv',venv])
            py=venv/'Scripts/python.exe'
            run([py,'-m','pip','install','--no-index','--find-links','.verified-wheels','--only-binary=:all:','--upgrade','pip==26.3.1'])
            run([py,'-m','pip','install','--no-index','--find-links','.verified-wheels','--only-binary=:all:','-r','requirements-build.txt','-r','requirements-dev.txt','-r','requirements-browser.txt','-r','requirements-postgres.txt'])
            run([py,'-m','pip','check'])
            measured([py,'-m','scripts.libffi_candidate','regress'],source_dll,candidate_sha,evidence/'full-regression.json')
            if digest(old)!=OLD or digest(old_sql)!=old_sql_sha:raise ValueError('Original interpreter changed')
            (evidence/'result.json').write_text(json.dumps({'passed':True,'candidate_sha256':candidate_sha,'source_rebuilt':rebuilt is not None,'production_approved':False},indent=2),encoding='utf-8')
        finally:
            verify(root,expected_commit=commit,expected_manifest_sha256=manifest_sha)

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='action',required=True)
    q=sub.add_parser('qualify')
    for name in ('root','archive','source','evidence'):q.add_argument(name,type=Path)
    q.add_argument('--rebuilt',type=Path);q.add_argument('--build-proof',type=Path)
    sub.add_parser('regress')
    a=p.parse_args()
    if a.action=='regress':regress()
    else:
        if (a.rebuilt is None)!=(a.build_proof is None):raise ValueError('Both source-build arguments required')
        qualify(a.root,a.archive,a.source,a.evidence,rebuilt=a.rebuilt,build_proof=a.build_proof)
if __name__=='__main__':main()
