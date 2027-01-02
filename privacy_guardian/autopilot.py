"""Local coordination. A mode can restrict, never grant, an external permission."""
from datetime import datetime,timezone
from .automation_dashboard import JOBS,_status,_when,STALE,emails_standing

MODES={
    'Automatic':'Run enabled searches and checks. Send only exact emails you approved. Allow reviewed inbox confirmations.',
    'Assisted':'Run enabled searches and checks. Hold outgoing emails and confirmation links for you.',
    'Manual':'Hold scheduled searches, email, inbox and page visits. Keep local reminders and backups.'
}

class Held(ValueError):
    """A scheduled action was deliberately held."""

def permitted(mode,job):
    return mode in ('Automatic','Custom') or mode=='Assisted' and job in ('Inbox','Recheck','Discovery')

def guard(vault,job):
    if not permitted(vault.pilot(),job):raise Held('Held by Autopilot')

def rotate(items,limit,now):
    # Stable within one UTC day. Do not mark a watch reviewed on the user's behalf.
    if len(items)<=limit:return items
    start=(now.date().toordinal()*limit)%len(items)
    return (items[start:]+items[:start])[:limit]

def coverage(found,checks):
    requests=set()
    pages=set()
    enrolled=set()
    failures=set()
    for row in found.values():
        r=row['request']
        key=(r['kind'],r['key'])
        requests.add(key)
        if r.get('failure'):failures.add(key)
        if row['exposure']:
            pages.add(key)
            enrolled.add(row['exposure'])
    eligible=[c for c in checks if c['exposure_id'] in enrolled and not c['manual_only'] and not c['blocked']]
    return dict(requests=len(requests),covered=len(pages),pages=len(enrolled),eligible=len(eligible),
        verified=sum(c['url_evidence']=='url_confirmed' for c in eligible),
        checking=sum(c['verify_url'] for c in eligible),blocked=sum(bool(r.get('blocked')) for r in found.values()),
        returns=sum(bool(r.get('hint')) for r in found.values()),
        failures=len(failures))

TASKS=('AutoSend','Inbox','Recheck','Discovery','Backup','Forms')
def diagnostics(root,mode,*,now=None):
    now=now or datetime.now(timezone.utc)
    out=[]
    for (label,config,file,_),task in zip(JOBS,TASKS):
        if task=='AutoSend' and emails_standing(root):pass
        elif not (root/config).is_file():continue
        elif task=='AutoSend' and (_status(root,config) or {}).get('approvals')==[]:continue
        if task!='Backup' and not permitted(mode,task):continue
        data=_status(root,file) or {}
        at=_when(data.get('checked_at') or data.get('finished_at') or data.get('completed_at'))
        if not at or at>now or now-at>STALE:
            out.append((task,label+' has no recent run. Check the Windows schedule.'))
        elif data.get('problem') or data.get('status') not in ('ok','held') or any(data.get(k) for k in ('unreadable','failed','uncertain','expired','skipped')):
            out.append((task,label+' needs review. Check access and the last run before retrying.'))
    return out

def alerts(root,vault,show):
    """Only repeat a persistent local issue when its count/category changes."""
    from .scheduled_backup import _write_json
    from .automation_dashboard import key_alert
    from .monitoring import settings
    if vault.pilot()=='Custom' or not settings(root)['popups']:return
    issues=[task for task,_ in diagnostics(root,vault.pilot())]
    if key_alert(root):issues.append('key')
    from .desktop_core import DesktopCore
    from .check_back import rows
    core=DesktopCore(root)
    due=set()
    for profile in vault.active_self_ids():
        for r in rows(core,vault,profile).values():
            if r['now']:due.add((r['request']['kind'],r['request']['key']))
    if due:issues.append('reviews-'+str(len(due)))
    name='autopilot-alerts.json'
    if (_status(root,name) or {}).get('issues')==issues:return
    if issues:show('Centurion needs attention. Open Autopilot. '+str(len(due))+' due requests and '+str(len(issues)-bool(due))+' health alerts.')
    _write_json(root/name,{'issues':issues})

def rank_import(person,broker_id,row):
    """Provider ratings are untrusted. Show field names only and keep the inspection step."""
    from .discovery import match,Listing,Match,normalized_set
    for lead in row['leads']:
        fields=lead.get('shown',{})
        result=match(person,Listing(broker_id,'preview',lead['url'],fields))
        labels=[]
        for k,name in [('legal_name','name'),('addresses','address'),('phones','phone'),('emails','email'),('birth_date','birth date')]:
            seen=normalized_set(fields,k)
            expected=normalized_set(person['attributes'],k)
            if k=='legal_name':expected|=normalized_set(person['attributes'],'aliases')
            if seen and expected:labels.append(name+(' matches' if seen<=expected else ' differs'))
        lead['result']='likely' if result==Match.HIGH else 'possible'
        lead['why']='Local comparison • '+(', '.join(labels) or 'insufficient details')+'. Inspect the original before saving'
    if row['leads']:
        row['leads'].sort(key=lambda x:x['result']!='likely')
        row['result']=row['leads'][0]['result']

def suggestions(core,v,profile,found):
    """Offer uncovered requests first. Never add sites silently to a scheduled search."""
    from .discovery_workbench import routes
    from .planning import PLANNING_ROUTES
    from .exposure import active_self
    active_self(v,profile)
    wanted={(r['request']['kind'],r['request']['pid']) for r in found.values() if not r['exposure']}
    watched=set()
    if (core.root/'exposures.vault').exists():
        watched={r['broker_id'] for r in core.discovery_watch(v).list(profile_id=profile)}
    choices=[b for b in routes(core.registry,include_reviewed_email=True) if b.id not in watched]
    return sorted(choices,key=lambda b:PLANNING_ROUTES.get(b.domain) not in wanted)

def family_consent(v,i,expected):
    from . import provider_history,representative_cases
    if expected['authorization']!='explicit_subject_consent':raise ValueError('Adult profile required')
    provider_history.record_consent(v,i,expected=expected,adult_confirmed=True,subject_confirmed=True,local_only_confirmed=True)
    return representative_cases.grant(v,i,expected=v.get(i),adult_confirmed=True,subject_confirmed=True,scope_confirmed=True)
