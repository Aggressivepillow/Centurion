"""File a complaint: a ready-to-paste account of a request a company ignored or refused, for the owner to file themself.

Everything comes from Centurion's own records and what the owner said they saw. Nothing is sent: the owner copies the text, opens the
regulator's public page in their browser and decides what to file. Only the date they say they filed is kept.
"""
import tkinter as tk
from datetime import datetime,timedelta,timezone
from tkinter import messagebox,ttk
from . import by_hand,check_back,laws
from .exposure import active_self
from .removal import stamp
from .reply_sort import STATUS

TITLE='File a complaint'
FTC='https://reportfraud.ftc.gov/'
# Only what each stored step really shows. Steps without a sure meaning are left out of the timeline.
EMAIL={'smtp_accepted':'I emailed the company my request.','followup_smtp_accepted':'I emailed a follow-up asking for the status of my request.',
       'completion_claimed':'The company answered that the request was finished.'}
FORM={'record_submitted':"I sent my request on the company's own form.",'manual_email_sent':'I emailed the company my request.','record_followup':'I asked the company again.',
      'record_acknowledged':'The company confirmed it got my request.','record_completion_claim':'The company answered that the request was finished.','record_denied':'The company said no or asked for something else.'}
CASE={'submitted':'I asked the company to remove the page.','provider_claimed':'The company answered that it was finished.','request_scope_reviewed':'The company answered that it was finished.'}
# The company's own claim that it finished. A third party's claim or 'no record' is not one.
CLAIMED=(check_back.DONE,STATUS['erasure'],STATUS['suppression'])

def reason(row,limit,now):
    """Why this request is ready for a complaint, or ''. Silence counts only once the full response time has passed."""
    r=row['request']
    if r.get('failure') or r.get('unreviewed_reply') or r['status']==check_back.UNCLEAR or row['listing']==check_back.GONE or not r['asked']:return ''
    if r.get('denied'):return 'denied'
    if datetime.fromisoformat(r['asked'])+limit>now:return ''
    fresh=bool(row['seen']) and row['seen']>=r['updated']
    if r['status'] in CLAIMED:return 'still' if row['listing'] in (check_back.STILL,check_back.BACK) and fresh else ''
    return 'silent' if r['status'] in (check_back.WAITING,check_back.WORKING,check_back.LATE) else ''

def _key(row):
    r=row['request'];return r['kind']+':'+(r['case'] if r['kind']=='case' else r['key'])

def filed(delivery):
    """When the owner last said they filed about each request."""
    with delivery.connect() as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='complaints_filed'").fetchone():return {}
        return {r[0]:r[1] for r in db.execute('SELECT request,max(filed) FROM complaints_filed GROUP BY request')}

def mark(core,profile,found,*,now=None):
    """Add 'complain' and 'filed' to Check back's rows."""
    now=now or datetime.now(timezone.utc);law=core.delivery.jurisdiction(profile)
    limit=timedelta(days=laws.JURISDICTIONS[law]['deadline_days'] if law else 45);done=filed(core.delivery)
    for row in found.values():
        row['filed']=done.get(_key(row),'');row['complain']=reason(row,limit,now)
    return found

def timeline(core,v,row):
    """Dated steps of one request, oldest first, in plain words."""
    r=row['request'];steps=[]
    if r['kind']=='email':steps=[(h['occurred'],EMAIL.get(h['state'])) for h in core.delivery.history(r['key'])]
    elif r['kind']=='form':steps=[(h['at'],FORM.get(h['action'])) for h in core.operations.history() if h['procedure_id']==r['key']]
    else:
        from .service_cases import ServiceCases
        steps=[(h['at'],CASE.get(h['state'])) for h in ServiceCases(core.root,v).get(r['case'])['history']]
    if row['seen'] and row['listing'] in (check_back.STILL,check_back.BACK):steps.append((row['seen'],'I looked at the page and my information was '+('back.' if row['listing']==check_back.BACK else 'still there.')))
    out=[]
    for at,text in sorted((s for s in steps if s[1]),key=lambda s:s[0]):
        line=check_back.day(at)+': '+text
        if line not in out:out.append(line)
    return out

def route(key,today=None):
    """Where to file for the law chosen for letters, or the state attorney general finder when none is chosen."""
    return laws.complaint_route(key or 'us_other',today)

def draft(core,v,profile,row,*,now=None):
    """The complaint text. States only recorded facts, and leaves the owner's name for the regulator's own form."""
    now=now or datetime.now(timezone.utc);active_self(v,profile)
    if not row.get('complain'):raise ValueError('Not ready for a complaint')
    key=core.delivery.jurisdiction(profile);where=route(key,now.date());asked=datetime.fromisoformat(row['request']['asked']);days=(now-asked).days
    site=row['site']+(' ('+row['domain']+')' if row.get('domain') else '')
    what={'silent':f'It has been {days} days and I have no final answer.','denied':'The company refused.',
          'still':'The company answered that the request was finished, but my information is still on its site.'}[row['complain']]
    lines=['Company: '+site]
    if row['data']:lines.append('Page with my information: '+row['data']['url'])
    lines+=['',f"I asked {row['site']} to delete my personal information and stop selling or sharing it. {what}",'','What happened:']
    lines+=['- '+x for x in timeline(core,v,row)]
    lines.append('')
    if key and key!='us_other':lines.append(f"I live in {laws.JURISDICTIONS[key]['label']}. I believe the {where['law']} applies. My records use its {where['deadline_days']}-day response time.")
    else:lines.append('I understand this may not be covered by a specific privacy law where I live. Please review whether it is an unfair or deceptive practice.')
    lines+=['',f"I would like {row['site']} to delete my information, stop selling or sharing it, and confirm this in writing.",'I can provide copies of my messages and screenshots.']
    return '\n'.join(lines)

def record(core,v,profile,row,*,attested=False,now=None):
    """Keep the date the owner says they filed. Contacts nobody."""
    if attested is not True or not row.get('complain'):raise ValueError('File it first')
    active_self(v,profile)
    with core.delivery.connect() as db:
        db.execute('CREATE TABLE IF NOT EXISTS complaints_filed(id INTEGER PRIMARY KEY, request TEXT NOT NULL, filed TEXT NOT NULL)')
        db.execute('INSERT INTO complaints_filed(request,filed) VALUES (?,?)',(_key(row),stamp(now or datetime.now(timezone.utc))))

def dialog(app,v,profile,row,*,parent,after=lambda text:None):
    """Show the text for one Check back row. `after` runs once the owner says they filed."""
    core=app.core;text=draft(core,v,profile,row);where=route(core.delivery.jurisdiction(profile));copied=[None]
    d=tk.Toplevel(parent);d.title(TITLE);d.geometry('860x620');d.minsize(780,520);d.transient(parent)
    frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
    bar=ttk.Frame(frame);bar.pack(side='bottom',fill='x',pady=(8,0))
    note=tk.StringVar(d)
    ttk.Label(frame,text='Complain about '+row['site'],font=('Segoe UI',15,'bold')).pack(anchor='w')
    ttk.Label(frame,text='Check every line, and change anything that is not exactly what happened. Then copy it, click Open their page for '+where['regulator']+', and file it yourself. '
              'Centurion sends nothing. This is not legal advice.'+(' '+where['note'] if where['note'] else '')+
              (' Look for a way to appeal in their refusal first, because some states expect that.' if row['complain']=='denied' else ''),wraplength=800,justify='left').pack(anchor='w',pady=(4,8))
    box=tk.Text(frame,wrap='word',height=16,font=('Segoe UI',10),undo=True)
    box.pack(fill='both',expand=True);box.insert('1.0',text);box.edit_reset()
    ttk.Label(frame,textvariable=note,style='Warning.TLabel',wraplength=800).pack(anchor='w',pady=(6,0))
    def copy():
        try:copied[0]=by_hand.copy(d,box.get('1.0','end-1c'));note.set('Copied. Paste it into their form with Ctrl+V. It leaves the clipboard when you close this window.')
        except Exception:note.set('The text could not be copied. Select it and press Ctrl+C.')
    def visit(url):
        if core.is_paused():return note.set('External actions are paused. Resume them on Removal plan first.')
        try:v.require_external_actions();active_self(v,profile)
        except Exception:return note.set('Your profile changed or external actions are blocked. Close this window and open it again.')
        if not messagebox.askyesno(TITLE,'Open this official page in your normal browser? Nothing about you is in the address.\n\n'+url,parent=d):return
        import webbrowser
        webbrowser.open(url)
    def done():
        if not messagebox.askyesno(TITLE,'Did you file this complaint yourself, and did their site accept it?',parent=d):return
        try:record(core,v,profile,row,attested=True)
        except Exception:return note.set('Not saved. Close this window and try again.')
        d.destroy();after('Saved. Keep any confirmation number they gave you.')
    for label,command in (('Copy text',copy),('Open their page',lambda:visit(where['complaint_url'])),('Report to the FTC',lambda:visit(FTC)),('I filed it',done)):
        if label=='Report to the FTC' and core.delivery.jurisdiction(profile) in ('eu','uk','canada'):continue
        ttk.Button(bar,text=label,command=command).pack(side='left',padx=(0,6))
    ttk.Button(bar,text='Close',command=d.destroy).pack(side='right')
    d.bind('<Destroy>',lambda e:e.widget is d and by_hand.clear(d,copied[0]),add='+');d.bind('<Escape>',lambda _:d.destroy())
    d.grab_set();d.focus_set()
    return d
