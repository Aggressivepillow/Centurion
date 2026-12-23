#!/usr/bin/python3 -I
"""Runs Sherlock, Maigret and SpiderFoot (with the WhatsMyName list) for usernames and a name given by Centurion on standard input.

Input: one JSON line {"usernames": [...], "name": "First Last" or null}. SpiderFoot turns the name into the usernames firstlast and
first.last; its other name modules need paid keys or Tor, or look up network owners, so they are not installed. Closing the input stops the run. Output: one JSON object per line. Results go only to that
output. Work files live in memory (/dev/shm) and are removed, and only names of unreliable sites are kept between runs.
"""
import csv
import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

OPT=Path('/opt/centurion')
KEEP=Path('/var/lib/centurion')
USERNAME=re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.-]{1,63}')
NAME=re.compile(r'[A-Za-z]{1,40} [A-Za-z]{1,40}')
LIMIT=900
CONTROL_HOURS=72
SPIDERFOOT_LIST='sfaccountsv2'
running=set()

speak=threading.Lock()
def say(**event):
    with speak:print(json.dumps(event),flush=True)

def stop(*_):
    for p in list(running):
        try:os.killpg(p.pid,signal.SIGKILL)
        except OSError:pass

def clear():
    for folder in Path('/dev/shm').glob('centurion-*'):shutil.rmtree(folder,ignore_errors=True)

def run(command,folder,**extra):
    env={'PATH':'/usr/bin:/bin','HOME':str(folder),'LANG':'C.UTF-8','PYTHONUNBUFFERED':'1',**extra}
    with (folder/'out').open('wb') as out:
        p=subprocess.Popen([str(x) for x in command],stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.DEVNULL,cwd=extra.get('CWD',folder),env=env,start_new_session=True)
        running.add(p)
        try:p.wait(LIMIT)
        finally:
            try:os.killpg(p.pid,signal.SIGKILL)
            except OSError:pass
            p.wait();running.discard(p)
    if p.returncode:raise RuntimeError('stopped with an error')
    return folder/'out'

def table(folder):
    files=[f for f in folder.rglob('*.csv')]
    if len(files)!=1:raise RuntimeError('wrote no results')
    with files[0].open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f))

def sherlock(name,folder):
    run([OPT/'names/bin/sherlock','--json',OPT/'lists/sherlock.json','--csv','--timeout',20,'--no-color','--print-found','--folderoutput',folder,name],folder)
    return [(r['name'],r['url_user'],()) for r in table(folder) if r['exists']=='Claimed']

def maigret(name,folder):
    run([OPT/'names/bin/maigret','--db',OPT/'lists/maigret.json','--no-autoupdate','--no-recursion','--no-color','--no-progressbar',
         '--timeout',20,'-J','ndjson','--folderoutput',folder,name],folder)
    files=[f for f in folder.rglob('*ndjson*') if f.is_file()]
    if len(files)!=1:raise RuntimeError('wrote no results')
    rows=[json.loads(line) for line in files[0].read_text(encoding='utf-8').splitlines() if line]
    return [(r['sitename'],r['url_user'],shown((r.get('status') or {}).get('ids') or {},name)) for r in rows]

def shown(ids,name):
    """The person's name printed on the page Maigret already read, unless it only repeats the username."""
    plain=lambda s:re.sub(r'[\W_]','',s.casefold())
    both=' '.join(str(ids.get(k) or '') for k in ('first_name','last_name')).strip()
    names=[str(ids[k]).strip()[:80] for k in ('fullname','name') if ids.get(k)]+([both[:80]] if both else [])
    return tuple(dict.fromkeys(n for n in names if plain(n) and plain(n)!=plain(name)))[:3]

def spiderfoot(name,folder):
    cache=KEEP/'spiderfoot';cache.mkdir(exist_ok=True)
    import hashlib
    shutil.copyfile(OPT/'lists/whatsmyname.json',cache/hashlib.sha224(SPIDERFOOT_LIST.encode()).hexdigest())
    for sub in ('data','logs'):(folder/sub).mkdir()
    out=run([OPT/'spiderfoot-env/bin/python',OPT/'spiderfoot/sf.py','-m','sfp_accounts','-s','"'+name+'"','-o','json','-q'],folder,CWD=str(OPT/'spiderfoot'),
            SPIDERFOOT_DATA=str(folder/'data'),SPIDERFOOT_LOGS=str(folder/'logs'),SPIDERFOOT_CACHE=str(cache))
    text=out.read_text(encoding='utf-8');found=[]
    for row in json.loads(text[text.index('['):text.rindex(']')+1]):
        if row.get('type')!='Account on External Site':continue
        site,_,url=str(row['data']).partition(' (Category:')
        url=re.search(r'https?://[^\s<]+',url)
        if url:found.append((site,url[0],()))
    return found

TOOLS=(('Sherlock',sherlock),('Maigret',maigret),('SpiderFoot',spiderfoot),('Name search',spiderfoot))

def once(tool,name):
    with tempfile.TemporaryDirectory(dir='/dev/shm',prefix='centurion-') as t:return tool(name,Path(t))

def shape(name):return next((c for c in '._-' if c in name),'')

def unreliable(label,tool,mark=''):
    """Sites that report an account for a random name nobody has, written like the real one: plain, or with the same . _ or - in it.
    SpiderFoot makes this check itself."""
    if tool is spiderfoot:return set()
    path=KEEP/(label.lower()+'-unreliable-'+{'':'plain','.':'dot','_':'underscore','-':'hyphen'}[mark]+'.json')
    try:
        if time.time()-path.stat().st_mtime<CONTROL_HOURS*3600:return set(json.loads(path.read_text(encoding='utf-8')))
    except (OSError,ValueError):pass
    sites=sorted({site for site,*_ in once(tool,mark.join(''.join(secrets.choice('bcdfghjklmnpqrstvwxz') for _ in range(7)) for _ in range(2)))})
    path.write_text(json.dumps(sites),encoding='utf-8');return set(sites)

def watching():
    def watch():
        while sys.stdin.read(1):pass
        stop();clear();os._exit(3)
    threading.Thread(target=watch,daemon=True).start()

def main():
    os.umask(0o077)
    if hasattr(os,'geteuid') and os.geteuid()==0:say(event='refused');return 2   # run.sh drops root first
    try:asked=json.loads(sys.stdin.readline());names,person=asked['usernames'],asked.get('name')
    except (ValueError,KeyError,TypeError,AttributeError):names=person=None
    if (not isinstance(names,list) or len(names)>8 or not all(isinstance(n,str) and USERNAME.fullmatch(n) for n in names)
            or not (person is None or isinstance(person,str) and NAME.fullmatch(person)) or not (names or person)):
        say(event='refused');return 2
    watching()
    clear();found={};lock=threading.Lock()
    def lane(tools):
        for label,tool in tools:
            targets=names if label!='Name search' else [person] if person else []
            if not targets:continue
            say(event='tool',tool=label);count=0
            try:
                for n,name in enumerate(targets):
                    skip=unreliable(label,tool)|unreliable(label,tool,shape(name))
                    for site,url,people in once(tool,name):
                        if site in skip:continue
                        with lock:
                            row=found.setdefault((url,n if label!='Name search' else -1),(set(),[]));row[0].add(label);row[1].extend(x for x in people if x not in row[1])
                        count+=1
                say(event='finished',tool=label,found=count)
            except (OSError,ValueError,KeyError,TypeError,AttributeError,RuntimeError,subprocess.SubprocessError) as e:say(event='failed',tool=label,reason=type(e).__name__)
    # One lane per tool; both SpiderFoot searches share a lane because they share a cache.
    lanes=[threading.Thread(target=lane,args=(t,)) for t in (TOOLS[:1],TOOLS[1:2],TOOLS[2:])]
    for t in lanes:t.start()
    for t in lanes:t.join()
    say(event='result',accounts=[{'url':u,'for':n,'tools':sorted(t),'shown':p[:3]} for (u,n),(t,p) in sorted(found.items())])
    sys.stdout.flush();os._exit(0)

if __name__=='__main__':sys.exit(main())
