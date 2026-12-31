"""Weekly reachability check of reviewed official opt-out routes (public pages only).

Fetches only the procedure's own public guide/form/source URLs with a generic client
name and no cookies, credentials, query data or personal information. Reports HTTP
status, whether the final URL left the reviewed site, and whether the manual review date
is older than 90 days. A passing check does NOT revalidate a procedure: terms, scope,
fields and eligibility still need human review. Results never change procedures.
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from urllib.parse import urlsplit

USER_AGENT='PrivacyGuardian-route-check/1 (public page reachability; no personal data)'
MAX_AGE_DAYS=90

def site(host):
    parts=(host or '').lower().rstrip('.').split('.')
    return '.'.join(parts[-2:]) if len(parts)>=2 else host

def routes(today=None):
    from .operations import PROCEDURES as FORMS
    from .outbound import PROCEDURES as EMAILS,NO_EMAIL
    today=today or date.today()
    out=[]
    for pid,p in sorted(FORMS.items()):
        for kind in ('guide','form'):
            if p.get(kind):out.append({'procedure_id':pid,'kind':kind,'url':p[kind],'reviewed':p['reviewed']})
    for pid,p in sorted(EMAILS.items()):
        if pid in NO_EMAIL:continue
        for kind in ('source','policy_source'):
            if p.get(kind):out.append({'procedure_id':pid,'kind':kind,'url':p[kind],'reviewed':p['reviewed']})
    for r in out:
        r['review_age_days']=(today-date.fromisoformat(r['reviewed'])).days
    return out

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def fetch(url,timeout=20,max_redirects=5):
    """Follow up to max_redirects manually, https only. Returns (status, final_url, error)."""
    opener=urllib.request.build_opener(_NoRedirect)
    current=url
    for _ in range(max_redirects+1):
        if urlsplit(current).scheme!='https':return None,current,'non_https'
        request=urllib.request.Request(current,method='GET',headers={'User-Agent':USER_AGENT,'Accept':'text/html'})
        try:
            with opener.open(request,timeout=timeout) as response:
                response.read(65536)
                return response.status,current,None
        except urllib.error.HTTPError as error:
            if error.code in (301,302,303,307,308) and error.headers.get('Location'):
                current=urllib.parse.urljoin(current,error.headers['Location']);continue
            return error.code,current,None
        except (urllib.error.URLError,TimeoutError,OSError) as error:
            return None,current,type(getattr(error,'reason',error)).__name__
    return None,current,'too_many_redirects'

def classify(route,status,final_url,error):
    left=site(urlsplit(final_url).hostname)!=site(urlsplit(route['url']).hostname)
    if error:result='unreachable'
    elif status in (404,410):result='gone'
    elif left:result='redirected_off_site'
    elif status in (401,403,429,503):result='blocked_by_site'
    elif status and 200<=status<400:result='reachable'
    else:result='error_status'
    return dict(route,status=status,final_host=urlsplit(final_url).hostname,result=result,
                revalidation_due=route['review_age_days']>MAX_AGE_DAYS,error=error)

def check(fetcher=fetch,delay=2.0,today=None,workers=4):
    """Check a few sites at once. Pages of one site are still read one at a time, `delay` seconds apart."""
    listed=routes(today);sites={}
    for i,route in enumerate(listed):sites.setdefault(site(urlsplit(route['url']).hostname),[]).append(i)
    results=[None]*len(listed)
    def visit(pages):
        for i in pages:
            results[i]=classify(listed[i],*fetcher(listed[i]['url']))
            if delay:time.sleep(delay)
    with ThreadPoolExecutor(workers) as pool:list(pool.map(visit,sites.values()))
    return results

def summary(results):
    lines=['## Official route check','','Public-page reachability only. Not a procedure revalidation.','',
           '| Procedure | Page | Result | HTTP | Review age (days) |','|---|---|---|---|---|']
    for r in results:
        flag=' (revalidate)' if r['revalidation_due'] else ''
        lines.append('| %s | %s | %s | %s | %s%s |'%(r['procedure_id'],r['kind'],r['result'],r['status'] or '-',r['review_age_days'],flag))
    return '\n'.join(lines)+'\n'

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True)
    parser.add_argument('--summary')
    a=parser.parse_args(argv)
    results=check()
    with open(a.output,'w',encoding='utf-8') as f:json.dump(results,f,indent=2)
    if a.summary:
        with open(a.summary,'a',encoding='utf-8') as f:f.write(summary(results))
    hard=[r for r in results if r['result'] in ('gone','redirected_off_site')]
    for r in hard:print('Needs review: %s %s %s -> %s (HTTP %s, now on %s)'%(r['procedure_id'],r['kind'],r['url'],r['result'],r['status'] or '-',r['final_host']))
    print(json.dumps({'checked':len(results),'hard_failures':len(hard),'revalidation_due':sum(r['revalidation_due'] for r in results)}))
    return 1 if hard else 0

if __name__=='__main__':sys.exit(main())
