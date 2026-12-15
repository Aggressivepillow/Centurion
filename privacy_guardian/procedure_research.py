"""Local operator-attested public procedure research. Never grants execution."""
import json
import re
from pathlib import Path
from datetime import date,timedelta
from urllib.parse import urlsplit
from contextlib import closing
from .local_storage import connect_local
from .controls import require_running
from .research_handoff import lead

SCOPES=('listing_suppression','sale_sharing_opt_out','deletion_request','access_request','other_or_unclear')
REQUIREMENTS=('name','email','phone','address','listing_url','residency','account','identity_document','captcha','email_confirmation','phone_confirmation')
OUTCOMES=('policy_and_form_observed','policy_only','blocked','scope_unclear')
MAX_REVISIONS=20

def public_url(domain,value):
    if not isinstance(value,str) or not 1<=len(value)<=512 or not value.isascii() or any(ord(c)<33 or ord(c)==127 for c in value):
        raise ValueError('Use a public HTTPS URL')
    p=urlsplit(value)
    # Conservative public path syntax. No query, fragment, credentials, encoded
    # parameters, numeric identifiers, userinfo or third-party hosts.
    if p.scheme!='https' or p.netloc not in (domain,'www.'+domain) or p.query or p.fragment or '?' in value or '#' in value or not re.fullmatch(r'/[A-Za-z/_-]*(?:\.[A-Za-z]{1,8})?',p.path or '/'):
        raise ValueError('Use a same-domain public policy or form URL with no identifiers')
    return value

class Research:
    def __init__(self,root,registry):
        self.root=Path(root)
        if self.root.resolve()!=registry.path.parent.resolve():raise ValueError('Registry directory mismatch')
        self.registry=registry
        self.path=self.root/'procedure-research.db'
    def broker(self,i):
        b=next((b for b in self.registry.list() if b.id==i),None)
        if b is None:raise ValueError('Unknown broker')
        return b.validate()
    def db(self):
        return connect_local(self.path)
    def history(self,i,*,today=None):
        b=self.broker(i);today=today or date.today()
        if not self.path.exists() and not self.path.is_symlink():return []
        with closing(connect_local(self.path,readonly=True)) as db:
            rows=db.execute('SELECT payload FROM research WHERE domain=? ORDER BY revision DESC',(b.domain,)).fetchall()
        return [dict(self.validate(b.domain,json.loads(row[0])),review_status='current' if 0<=(today-date.fromisoformat(json.loads(row[0])['reviewed'])).days<=90 else 'revalidation_required') for row in rows]
    @staticmethod
    def validate(domain,data):
        if not isinstance(data,dict) or set(data)!={'policy','form','scope','requirements','outcome','reviewed'}:raise ValueError('Invalid research record')
        if data['outcome'] not in OUTCOMES or data['scope'] not in SCOPES:raise ValueError('Invalid scope or outcome')
        if not isinstance(data['requirements'],list) or any(x not in REQUIREMENTS for x in data['requirements']) or len(set(data['requirements']))!=len(data['requirements']):raise ValueError('Invalid field categories')
        date.fromisoformat(data['reviewed'])
        for key in ('policy','form'):
            if data[key]:public_url(domain,data[key])
            elif data[key]!='':raise ValueError('Invalid empty URL')
        if data['outcome']=='policy_and_form_observed' and (not data['policy'] or not data['form'] or data['scope']=='other_or_unclear'):raise ValueError('Record both public URLs and clear scope')
        if data['outcome']=='policy_only' and not data['policy']:raise ValueError('Policy URL required')
        return dict(data,requirements=sorted(data['requirements']))
    def record(self,i,*,policy='',form='',scope='other_or_unclear',requirements=(),outcome='blocked',attested=False,today=None):
        if attested is not True:raise ValueError('Actual public procedure review must be attested')
        b=self.broker(i);today=today or date.today()
        data=self.validate(b.domain,dict(policy=policy,form=form,scope=scope,requirements=list(requirements),outcome=outcome,reviewed=today.isoformat()))
        with closing(self.db()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS research(domain TEXT NOT NULL,revision INTEGER NOT NULL,payload TEXT NOT NULL,PRIMARY KEY(domain,revision))')
            db.execute('BEGIN IMMEDIATE')
            prior=db.execute('SELECT revision,payload FROM research WHERE domain=? ORDER BY revision DESC LIMIT 1',(b.domain,)).fetchone()
            if prior:
                previous=self.validate(b.domain,json.loads(prior[1]))
                if today<date.fromisoformat(previous['reviewed']):raise ValueError('Stale review date')
                if previous==data:return prior[0]
            revision=prior[0]+1 if prior else 1
            db.execute('INSERT INTO research VALUES (?,?,?)',(b.domain,revision,json.dumps(data,sort_keys=True)))
            db.execute('DELETE FROM research WHERE domain=? AND revision<=?',(b.domain,revision-MAX_REVISIONS))
        return revision
    def visit(self,i,kind,*,confirmed=False,opener=None):
        if confirmed is not True:raise ValueError('Explicit research visit approval required')
        b=self.broker(i);require_running(self.root)
        if kind=='homepage':url='https://'+b.domain+'/'
        elif kind=='candidate':
            candidate=lead(b.domain)
            if not candidate or not 0<=(date.today()-date.fromisoformat(candidate['research_date'])).days<=90:raise ValueError('Current curated candidate required')
            url=public_url(b.domain,candidate['form'])
        else:raise ValueError('Unknown research visit')
        require_running(self.root)
        import webbrowser
        return bool((opener or webbrowser.open)(url))
    def export(self,i,destination,*,confirmed=False):
        if confirmed is not True:raise ValueError('Explicit public research export approval required')
        b=self.broker(i);rows=self.history(i)
        if not rows:raise ValueError('No research records')
        # Export fixed schema only, never profile data, screenshots or notes.
        result={'format':'PG-PROCEDURE-RESEARCH-1','domain':b.domain,'classification':'operator_attested_research_only','submission_enabled':False,'independently_verified':False,'revisions':rows}
        with Path(destination).open('x',encoding='utf-8') as f:json.dump(result,f,indent=2);f.write('\n')
        return result
