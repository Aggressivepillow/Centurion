"""Runs once inside the Centurion-Tools Linux environment: trims the site lists and SpiderFoot to what Centurion allows.

Left out: checks that use a site's sign-up, sign-in, availability or password-reset address, checks that need a borrowed session,
adult sites, and every SpiderFoot module except Account Finder, so nothing here can scan hosts, domains or emails.
"""
import json
import re
import sys
from pathlib import Path

ACCOUNT_FORM=re.compile(r'sign[-_]?up|/register|/login|forg[eo]t|reset|passw|validat|/valid\b|availab|usernameexists|user_exists|/user/exist|'
                        r'check[-_]?(?:user|login|new|nick|avail)|/xhr/check|username-attempt|logininfo|/auth/|//auth\.',re.I)
NOT_ACCOUNTS=re.compile(r'hudsonrock\.com|archive\.org/wayback|//twitchtracker\.|//mcuuid\.',re.I)   # breach lookups, archives and trackers
SEARCH_PAGE=re.compile(r'/(?:advanced)?search(?:page|\.php)?\b|/filter\b|[?&](?:q|query|search|keyword)=',re.I)   # a results page is not an account
KEEP_MODULES={'sfp_accounts.py','sfp__stor_db.py','sfp__stor_stdout.py','__init__.py'}
SPIDERFOOT_OPTIONS=(('"ignorenamedict": True','"ignorenamedict": False'),('"ignoreworddict": True','"ignoreworddict": False'),
                    ('"userfromemail": True','"userfromemail": False'),('"usernamesize": 4','"usernamesize": 2'))

def allowed(page,probe=None):
    """`page` is what the owner is shown; `probe` is the address the tool requests when it differs."""
    return not any(ACCOUNT_FORM.search(a) or NOT_ACCOUNTS.search(a) for a in (page,probe) if a) and not SEARCH_PAGE.search(page or '')

def sherlock(data):
    return {n:s for n,s in data.items() if n.startswith('$') or
            (allowed(s.get('url'),s.get('urlProbe')) and not s.get('isNSFW'))}

def maigret(data):
    adult={'porn','erotic','webcam','nsfw','adult'}
    return {**data,'sites':{n:s for n,s in data['sites'].items() if allowed(s.get('url'),s.get('urlProbe'))
                            and not s.get('activation') and not s.get('similarSearch') and not adult&set(s.get('tags') or ())}}

def whatsmyname(data):
    return {**data,'sites':[s for s in data['sites'] if allowed(s.get('uri_pretty') or s['uri_check'],s['uri_check']) and not s.get('post_body') and 'nsfw' not in s.get('cat','').casefold()
                            and s.get('valid',True) is not False]}

def spiderfoot(folder):
    for f in (Path(folder)/'modules').iterdir():
        if f.is_file() and f.name not in KEEP_MODULES:f.unlink()
    module=Path(folder)/'modules'/'sfp_accounts.py';text=module.read_text(encoding='utf-8')
    for old,new in SPIDERFOOT_OPTIONS:
        if text.count(old)!=1:raise SystemExit('SpiderFoot changed; review prepare.py')
        text=text.replace(old,new)
    module.write_text(text,encoding='utf-8')

def main(sherlock_json,maigret_json,wmn_json,spiderfoot_folder,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    for name,path,trim in (('sherlock',sherlock_json,sherlock),('maigret',maigret_json,maigret),('whatsmyname',wmn_json,whatsmyname)):
        before=json.loads(Path(path).read_text(encoding='utf-8'));after=trim(before)
        size=lambda d:len(d['sites']) if 'sites' in d else len([k for k in d if not k.startswith('$')])
        (out/(name+'.json')).write_text(json.dumps(after),encoding='utf-8');print(f'{name}: {size(after)} of {size(before)} sites kept')
    spiderfoot(spiderfoot_folder)

if __name__=='__main__':main(*sys.argv[1:])
