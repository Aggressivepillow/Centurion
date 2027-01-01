"""Local profile progress with explicit evidence sources. No unassigned form history."""
from datetime import datetime,timezone,timedelta,date
from urllib.parse import urlsplit
from .local_storage import reading
from .desktop_layout import words
from . import consent_overview,representative_cases
from .provider_history import consent_state,history
from .outbound import PROCEDURES
from .exposure_timeline import snapshot

SERIES=('Observed present','Submitted or accepted','Claimed complete','Observed absent')
GROUPS=({'observed_present','present','excerpt_corroborated_presence','identity_corroborated'},
        {'submitted','smtp_accepted','subject_reported_submitted'},
        {'completion_claimed','provider_claimed','subject_reported_completed','reported_removed'},
        {'explicit_absence','observed_listing_absent'})

def exposure_score(rows):
    """Share present among current conclusive checks. Never extrapolate to untracked sites."""
    present=absent=returns=0
    for r in rows:
        if r['confidence']!='high_confidence' or r['due']:continue
        if r['state'] in ('observed_present','observed_recurrence'):
            present+=1
            returns+=int(r['state']=='observed_recurrence')
        elif r['state']=='operator_observed_absent':absent+=1
    total=present+absent
    score=str(round(100*present/total))+'/100' if total else 'Unknown'
    return (f'Tracked exposure   {score}     {present} present of {total} current checks     '
            f'{returns} returns     {len(rows)-total} overdue or uncertain')

def privacy_trend(events, today, omitted=0):
    if omitted:
        return "Privacy trend unavailable (partial history)"
    samples = [[0, 0], [0, 0]]
    for at, _, kind, outcome in events:
        age = (today - date.fromisoformat(at[:10])).days
        if kind != "listing_observation" or not 0 <= age < 60:
            continue
        if outcome in GROUPS[0] or outcome == "explicit_absence":
            sample = samples[age // 30]
            sample[1] += 1
            sample[0] += int(outcome == "explicit_absence")
    def label(pair):
        absent, total = pair
        return f"{round(100*absent/total)}/100 ({absent}/{total})" if total else "Unknown"
    return f"Privacy score by absent checks   Last 30 days {label(samples[0])}   Prior 30 days {label(samples[1])}"


@reading()
def progress(core,vault,profile_id,*,now=None):
    now=now or datetime.now(timezone.utc)
    if now.tzinfo is None or core.root.resolve()!=vault.path.parent.resolve():raise ValueError('Invalid scope')
    now=now.astimezone(timezone.utc);today=now.date()
    initial=vault.get(profile_id)
    mode=consent_state(initial,today=today)
    if mode not in ('self','local_only'):raise ValueError('Current permission required')
    brokers=[];events=[];omitted=0;listings=[]
    def add(domain,kind,state,due):
        brokers.append((due or '',domain,kind,words(state)))
    if mode=='self':
        timeline=snapshot(core.root,vault,core.registry,core.delivery,profile_id,days=90,now=now)
        omitted=timeline['display_omitted']
        for event in timeline['rows']:
            provider=event['provider']
            if event['kind']=='email_request':provider=PROCEDURES.get(provider,{}).get('sender_domain','Unknown')
            events.append((event['at'],provider,event['kind'],event['outcome']))
        for r in core.delivery.list():
            if r['profile_id']==profile_id:
                add(PROCEDURES.get(r['procedure_id'],{}).get('sender_domain','Unknown'),'Email',r['state'],r['next_review'])
        if (core.root/'exposures.vault').is_file():
            from .service_cases import ServiceCases
            domains={b.id:b.domain for b in core.registry.list()}
            for r in core.exposure_ledger(vault).list(vault,now,profile_id=profile_id):
                listings.append(r)
                add(domains.get(r['broker_id'],'Unknown'),'Listing',r['state'],r['next_review'])
            ledger=ServiceCases(core.root,vault)
            for r in ledger.list(now,profile_id=profile_id):
                if r['service_id']!='broker-form':continue
                data=ledger.get(r['id'])
                if data['profile_id']!=profile_id:raise ValueError('Case changed')
                add(urlsplit(data['target']).hostname or 'Unknown','Linked form',r['state'],r['next_review'])
        scope='Self profile. Unassigned forms excluded. Absence refers only to the checked listing.'
    else:
        permissions=consent_overview.status(vault,profile_id,today=today)
        scope='Local reports only. History expires '+permissions['history_expires']+'. '
        if permissions['cases']=='current':
            scope+='Case permission expires '+permissions['cases_expires']+'. Latest subject reports only.'
            for r in representative_cases.cases(vault,profile_id,today=today):
                check=r.get('listing_check')
                add(r['domain'],'Adult report',check['outcome'] if check else r['state'],representative_cases.case_due(r).isoformat())
                events.append((r['updated'],r['domain'],'adult_report',r['state']))
                if check:events.append((check['at'],r['domain'],'adult_check',check['outcome']))
        else:scope+='Case details unavailable without current separate permission.'
    for r in history(vault,profile_id,today=today):
        events.append((r['reported_date'],r['broker_domain'],'provider_report',r['status']))
    start=today-timedelta(days=89)
    events=sorted((r for r in events if start<=date.fromisoformat(r[0][:10])<=today),reverse=True)
    buckets=[[0]*len(SERIES) for _ in range(6)]
    for at,_,_,state in events:
        for index,group in enumerate(GROUPS):
            if state in group:buckets[(date.fromisoformat(at[:10])-start).days//15][index]+=1
    if vault.get(profile_id)!=initial:raise ValueError('Refresh permissions')
    return dict(score=exposure_score(listings)+"\n"+privacy_trend(events,today,omitted) if mode=="self" else "Local reports only. Exposure score unavailable.",scope=scope,mode=mode,brokers=sorted(brokers,key=lambda x:(not x[0],x)),events=events,
                buckets=buckets,labels=[(start+timedelta(days=15*i)).isoformat()[5:] for i in range(6)],
                omitted=omitted,today=today.isoformat())

def draw(canvas,data):
    from .desktop_layout import factor
    canvas.delete('all')
    if not data:return
    f=factor(canvas);width=max(660,canvas.winfo_width()/f);step=(width-70)/6
    colors=('#f4a39c','#9ccafd','#cbb0ff','#91d9bd')
    peak=max(1,max(max(b) for b in data['buckets']))
    for j,label in enumerate(SERIES):
        x=14+j*width/4
        canvas.create_rectangle(x,14,x+10,24,fill=colors[j],outline='')
        canvas.create_text(x+16,19,anchor='w',text=label,fill='#f5f5fa',font=('Segoe UI',9))
    for y in (56,115,174):
        canvas.create_line(30,y,width-20,y,fill='#454654')
    for i,values in enumerate(data['buckets']):
        center=36+(i+.5)*step
        for j,n in enumerate(values):
            x=center+(j-1.5)*step*.17
            y=174-111*n/peak
            if n:canvas.create_rectangle(x-step*.07,y,x+step*.07,174,fill=colors[j],outline='')
            canvas.create_text(x,y-10,text=str(n),fill=colors[j],font=('Segoe UI',9,'bold'))
        canvas.create_text(center,191,text=data['labels'][i],fill='#dedee8',font=('Segoe UI',9))
    canvas.scale('all',0,0,f,min(f,max(.5*f,canvas.winfo_height()/208)))
