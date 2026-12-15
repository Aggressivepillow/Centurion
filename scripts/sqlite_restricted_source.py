"""CI-only verified SQLite amalgamation staging and compile-option checks."""
import argparse
import hashlib
import json
import shutil
import zipfile
from pathlib import Path
from privacy_guardian.sqlite_candidate import ci, VERSION, SOURCE_ID

ARCHIVE_SHA3='d1ae05ff834bde94ce8d795034d3727ea12fae09711b96703539ba580b824214'
C_SHA3='0ec0baba5c3f7d2a1b50193495f90d4336bf218d7d10ee29af0c7dedf16d3156'
REQUIRED={'ENABLE_FTS4','ENABLE_FTS5','ENABLE_RTREE','ENABLE_MATH_FUNCTIONS','THREADSAFE=1','DQS=0','MAX_MMAP_SIZE=0','MAX_TRIGGER_DEPTH=100'}
FORBIDDEN={'ENABLE_BYTECODE_VTAB','ENABLE_CARRAY','ENABLE_COLUMN_METADATA','ENABLE_DBPAGE_VTAB','ENABLE_DBSTAT_VTAB','ENABLE_GEOPOLY','ENABLE_PERCENTILE','ENABLE_PREUPDATE_HOOK','ENABLE_RBU','ENABLE_SESSION','ENABLE_STMTVTAB'}

def extract(archive,destination):
    ci()
    archive=Path(archive);destination=Path(destination)
    if archive.stat().st_size>5*1024*1024 or hashlib.sha3_256(archive.read_bytes()).hexdigest()!=ARCHIVE_SHA3:
        raise ValueError('Upstream source archive digest mismatch')
    with zipfile.ZipFile(archive) as z:
        contents={}
        for name in ('sqlite3.c','sqlite3.h'):
            matches=[i for i in z.infolist() if i.filename=='sqlite-amalgamation-3550000/'+name]
            if len(matches)!=1 or not 0<matches[0].file_size<20*1024*1024:
                raise ValueError('Unexpected source member')
            contents[name]=z.read(matches[0])
    if hashlib.sha3_256(contents['sqlite3.c']).hexdigest()!=C_SHA3:
        raise ValueError('Amalgamation digest mismatch')
    destination.mkdir()
    for name,data in contents.items():
        with (destination/name).open('xb') as out:out.write(data)

def stage(dll,baseline,candidate):
    ci()
    dll=Path(dll);baseline=Path(baseline);candidate=Path(candidate)
    if candidate.exists() or not (baseline/'PrivacyGuardian.exe').is_file() or not 0<dll.stat().st_size<10*1024*1024:
        raise ValueError('Expected fresh candidate and valid baseline')
    raw=dll.read_bytes()
    if raw[:2]!=b'MZ':raise ValueError('Expected PE binary')
    matches=list(baseline.rglob('sqlite3.dll'))
    if len(matches)!=1:raise ValueError('Expected unique baseline DLL')
    shutil.copytree(baseline,candidate)
    (candidate/matches[0].relative_to(baseline)).write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()

def check(path):
    ci()
    evidence=json.loads(Path(path).read_text(encoding='utf-8'))
    sqlite=evidence['sqlite'];opts=set(sqlite['compile_options'])
    if evidence.get('frozen') is not True or sqlite['version']!=VERSION or sqlite['source_id']!=SOURCE_ID:
        raise ValueError('Unexpected candidate runtime')
    if not REQUIRED<=opts or FORBIDDEN&opts:
        raise ValueError('Restricted compile policy mismatch: '+str(sorted(REQUIRED-opts))+' / '+str(sorted(FORBIDDEN&opts)))
    print('Restricted compile policy passed; no production approval.')

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='action',required=True)
    e=sub.add_parser('extract');e.add_argument('archive');e.add_argument('destination')
    s=sub.add_parser('stage');s.add_argument('dll');s.add_argument('baseline');s.add_argument('candidate')
    c=sub.add_parser('check');c.add_argument('evidence')
    a=p.parse_args()
    if a.action=='extract':extract(a.archive,a.destination)
    elif a.action=='stage':print(stage(a.dll,a.baseline,a.candidate))
    else:check(a.evidence)
if __name__=='__main__':main()
