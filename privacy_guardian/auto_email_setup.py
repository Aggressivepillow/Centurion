"""Guided setup for automatic emails: what is done, what is missing and a button for each next step.

steps() only reads local state. Each button opens the existing screen for that step, so every existing
confirmation, typed approval and passphrase prompt still applies. Nothing here connects a mailbox, registers
a task, approves a message or sends anything by itself.
"""
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime,timezone,timedelta
from pathlib import Path

TASK='PrivacyGuardian-AutoSend'
RENEW=timedelta(days=7)
LABELS={'done':'Done','todo':'To do','blocked':'Waiting','check':'Check'}
GOOGLE_PAGE='https://console.cloud.google.com/auth/overview/personal'
GOOGLE_FOUND='Your Google file is in Downloads. Click Connect Gmail and Centurion will offer it.'
GOOGLE_HELP=('Google needs a small file before Centurion can send from your Gmail. It is free, and you only do this once.\n\n'
             '1. Click Open Google\'s page below. Sign in with the Gmail address you will send from.\n'
             '2. Create a new project, and choose Desktop app. Leave the audience on Personal and the AI agent box unticked. Accept the terms if you agree, then click Continue.\n'
             '3. Click Download JSON. Do this before closing that window, because you cannot get it again.\n'
             '4. Come back here, click Close, then Connect Gmail. Centurion finds the file in your Downloads folder.\n\n'
             'Keep the file private. Only the Gmail address that made it can use it.\n'
             'If Google ends your sign-in after 7 days, you used an older project in Testing. Make a new one as above.')

def _query(name):
    exe=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'schtasks.exe'
    r=subprocess.run([str(exe),'/Query','/TN','\\'+name,'/XML'],capture_output=True,timeout=10,
                     creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    return r.returncode,r.stdout

def task_state(name=TASK,*,platform=None,query=_query):
    """'on', 'off' (registered but disabled), 'missing' or 'unknown'. Only asks Windows; never changes a task."""
    if (platform or sys.platform)!='win32':return 'unknown'
    try:code,raw=query(name)
    except (OSError,subprocess.SubprocessError):return 'unknown'
    if code:return 'missing'
    # schtasks declares UTF-16 but may write console bytes, so drop the declaration before parsing.
    text=raw.decode('utf-16' if raw[:2] in (b'\xff\xfe',b'\xfe\xff') else 'utf-8','replace').strip()
    if text.startswith('<?xml'):text=text.partition('?>')[2]
    try:tree=ET.fromstring(text.strip())
    except ET.ParseError:return 'unknown'
    ns={'t':'http://schemas.microsoft.com/windows/2004/02/mit/task'}
    enabled=tree.find('t:Settings/t:Enabled',ns)
    return 'off' if enabled is not None and (enabled.text or '').strip().casefold()=='false' else 'on'

def daily_limit(vault):
    from . import options
    try:return options.load(vault)['emails']
    except ValueError:return 0

def _sign_in_ended(root):
    """The last run could not sign in and no newer sign-in has been saved since."""
    from . import auto_send
    from .automation_dashboard import _status,_when
    last=_status(root,auto_send.STATUS)
    when=_when(last.get('checked_at')) if last and last.get('problem')=='sign_in' else None
    try:return bool(when) and (Path(root)/'oauth.vault').stat().st_mtime<=when.timestamp()
    except OSError:return False

def _count(n,word):return str(n)+' '+word+('' if n==1 else 's')

def profile_issue(vault,ids):
    """(first profile to correct, what to change), or (None,'') when at least one own profile can be used."""
    from .outbound import ProfileIssue,subject
    first=(None,'')
    for i in sorted(ids):
        try:subject(vault.get(i)['attributes']);return None,''
        except ProfileIssue as e:first=first if first[0] else (i,str(e))
    return first

TITLES=(('passphrase','Choose a passphrase'),('profile','About you'),('running','Allow Centurion to send'),('gmail','Connect your Gmail'),
        ('key','Let it send without your passphrase'),('approve','Read and approve your emails'),('daily','Send a few each day'))

def first_steps():
    """The checklist before there is a passphrase: only step 1 can be done."""
    return [{'key':k,'title':t,'state':'todo' if k=='passphrase' else 'blocked','button':'Create passphrase' if k=='passphrase' else '',
             'detail':'It locks your details on this PC. Start here.' if k=='passphrase' else ''} for k,t in TITLES]

def steps(root,vault,core,*,now=None,backend=None,task=None):
    """Ordered setup steps as {'key','title','state','detail','button'}. Read-only."""
    from . import auto_send
    from .automation_dashboard import _status,_when
    from .controls import migration_blocked,paused,present,RECOVERY
    from .oauth_store import OAuthStore
    from .service_credentials import status as key_status
    now=(now or datetime.now(timezone.utc)).astimezone(timezone.utc);rows=[]
    def add(key,state,detail,button):
        rows.append({'key':key,'title':dict(TITLES)[key],'state':state,'detail':detail,'button':button})
    add('passphrase','done','Your details are locked with your passphrase.','')
    ids=vault.active_self_ids();issue=profile_issue(vault,ids)[1]
    if issue:add('profile','todo',issue,'Fix profile')
    else:add('profile','done' if ids else 'todo','Your details are saved.' if ids else 'Your name, email and city. They stay locked on this PC.','' if ids else 'Add profile')
    try:pending=auto_send.pending(root,vault,now=now)
    except (ValueError,TypeError,KeyError,OSError):pending=None
    recovery=migration_blocked(root) or present(root,RECOVERY)
    running=not recovery and not paused(root)
    if recovery:add('running','check','This copy is for recovery or migration, so it cannot send anything.','Open Maintenance')
    elif running:add('running','done','On. Pausing on Removal plan stops every automatic email.','')
    else:add('running','todo','Paused, so nothing can be connected or sent.'+
             (' Resuming lets the daily run send the '+_count(len(pending),'email')+' you already approved.' if pending else ' Resuming sends nothing by itself.'),'Resume')
    store=saved=None;readable=running
    if running:
        try:store=OAuthStore(root,vault);saved=store.read('gmail')
        except Exception:readable=False
    if not running:add('gmail','blocked','Can be checked after external actions are resumed.','Connect Gmail')
    elif not readable:add('gmail','check','The saved sign-in could not be read. Check it in Mailbox authorization.','Open mailbox page')
    elif saved is None:add('gmail','todo','Use a dedicated Gmail address. The guided app password option needs no developer account. A Google sign-in file is optional.','Connect Gmail')
    elif _sign_in_ended(root):add('gmail','todo','The last daily run could not sign in to Gmail, so nothing was sent. Google may have ended the sign-in, or this PC was offline. Reconnect to be sure. Approved emails are kept.','Reconnect')
    elif 'app_password' in saved[1]:add('gmail','done','A Gmail app password is saved. It opens the whole mailbox, so keep that address for opt-outs only.','Reconnect')
    else:add('gmail','done','A Gmail sign-in is saved. Centurion cannot tell here whether Google has ended it.','Reconnect')
    try:k=key_status(root,now=now,backend=backend)
    except Exception:k={'enrolled':False,'valid':False,'expires':None}
    expires=_when(k['expires']) if k['expires'] else None
    if not k['enrolled']:
        add('key','todo' if running else 'blocked','Lets the daily send run for 30 days without asking for your passphrase.','Set up key')
    elif not running and expires and expires>now:add('key','blocked','Saved until '+expires.date().isoformat()+'. Can be checked after external actions are resumed.','Renew')
    elif not k['valid']:add('key','todo' if running else 'blocked','Expired or no longer working. Renew it so the daily run can open your vault.','Renew')
    else:add('key','done','Works until '+expires.date().isoformat()+'.'+(' Renew it soon.' if expires-now<RENEW else ''),'Renew')
    ready=None
    if ids and not issue and saved is not None:
        try:
            approved={(a['profile_id'],a['procedure_id']) for a in pending or []}
            ready=sum((i,r['procedure_id']) not in approved for i in ids if not profile_issue(vault,[i])[1] for r in auto_send.initial_candidates(root,vault,core.delivery,store,i))
        except Exception:ready=None
    if pending is None:add('approve','check','The saved approvals could not be verified, so none will be sent. Clear them, then approve again.','Clear approvals')
    elif pending:
        first=min(_when(a['expires']) for a in pending).date().isoformat()
        proven=running and saved is not None and auto_send.proven(core.delivery)
        add('approve','done',_count(len(pending),'email')+' approved. '+('Send all now sends them one after another. ' if proven else 'After a first email has been sent, you can send the rest together here. ')+'Unsent approvals start to expire on '+first+'.'+(' '+str(ready)+' more can be approved.' if ready else ''),'Review emails')
        rows[-1]['send_all']=proven
    elif not ids or issue or saved is None:add('approve','blocked','You read every exact email before approving. Finish the steps above first.','Review emails')
    elif ready is None:add('approve','check','The emails could not be prepared. Check your profile details.','Review emails')
    elif ready:add('approve','todo',_count(ready,'email')+' ready to read. Include or skip each one.','Review emails')
    else:add('approve','done','Nothing left to approve. Every available email already has a request.','')
    task=task or task_state();last=_status(root,auto_send.STATUS);note=''
    if last and last.get('status') in ('ok','unavailable'):
        when=_when(last.get('checked_at'));day=when.date().isoformat() if when else 'unknown date'
        if last['status']=='unavailable':note=' The last run ('+day+') could not start: check Allow Centurion to send and the passphrase step below it.'
        else:
            skipped=last.get('skipped');sent=last.get('sent')
            note=' Last run '+day+': '+str(sent if type(sent) is int else 0)+' sent.'
            if last.get('problem')=='sign_in':note+=' Gmail sign-in failed: reconnect Gmail above. Unsent emails stay approved.'
            elif last.get('problem')=='prepare':note+=' The first emails could not be prepared: check your profile and Gmail above.'
            elif last.get('problem'):note+=' The mail server could not be reached or refused the sign-in. Unsent emails stay approved for the next run.'
            if type(last.get('uncertain')) is int and last['uncertain']:note+=' '+str(last['uncertain'])+' may or may not have been sent: check Email requests and do not resend.'
            if type(skipped) is int and skipped:note+=' '+str(skipped)+' skipped because the email or request had changed: check your approved emails.'
    ok=all(r['state']=='done' for r in rows)
    if vault.pilot() in ('Manual','Assisted'):
        add('daily','done','Scheduled sending is held. Use Send approved in Autopilot to send yourself.','')
        rows[-1]['held']=True
    elif task=='on':add('daily','done','Turned on in Windows. Sends at most '+str(daily_limit(vault))+' approved emails a day while you are signed in.'+note,'Turn off')
    elif task=='unknown':add('daily','check','Centurion could not ask Windows whether the daily run is on. Look for '+TASK+' in Task Scheduler.'+note,'Turn on')
    else:add('daily','todo' if ok else 'blocked',('Registered but disabled in Windows.' if task=='off' else 'Not turned on yet.')+' Without it, approved emails are not sent automatically.'+note,'Turn on')
    return rows

def headline(rows):
    """One plain sentence about where setup stands."""
    n=next((i for i,r in enumerate(rows,1) if r['state'] in ('todo','check')),None)
    if n is None:
        if rows[-1].get('held'):return 'Scheduled sending is held by Autopilot.'
        return 'Setup is complete. Approved emails go out with the daily run.' if all(r['state']=='done' for r in rows) else 'Finish the waiting steps in order.'
    done=sum(r['state']=='done' for r in rows)
    return str(done)+' of '+str(len(rows))+' done. Next: step '+str(n)+', '+rows[n-1]['title'][0].lower()+rows[n-1]['title'][1:]+'.'

def _reconnect(app,vault=None):
    from tkinter import messagebox
    from .oauth_sessions import EnrollmentError,reconnect_google
    from .oauth_store import OAuthStore
    from . import waiting
    app.oauth_provider.set('gmail')
    try:saved=OAuthStore(app.core.root,vault).read('gmail') if vault is not None else None
    except Exception:saved=None
    if saved and 'app_password' in saved[1]:
        from .app_password_ui import connect_mailbox
        if connect_mailbox(app,vault,replacing=saved[0],address=saved[1]['mailbox']):app.show_oauth_status(vault)
        return
    if not messagebox.askyesno('Reconnect Gmail','Your browser will open Google sign-in. Sign in with the same Gmail address within 3 minutes.\n\nYou do not need the Google file again. The saved sign-in is kept unless the new one works. Continue?',parent=app.w):return
    def run(v):
        try:waiting.sign_in(app.w,lambda stopped:reconnect_google(OAuthStore(app.core.root,v),confirmed=True,stopped=stopped))
        except waiting.Cancelled:return messagebox.showinfo('Reconnect Gmail','Sign-in cancelled. The saved sign-in was not changed.',parent=app.w)
        except (EnrollmentError,ValueError) as e:
            return messagebox.showerror('Reconnect Gmail',(str(e) if isinstance(e,EnrollmentError) else 'The saved sign-in could not be reused.')+
                '\n\nNothing was replaced. To use another Gmail address or Google file, click Disconnect locally on the Mailbox authorization page, then Connect Gmail here.',parent=app.w)
        app.show_oauth_status(v);messagebox.showinfo('Reconnect Gmail','Gmail is connected again. No email was sent.',parent=app.w)
    app.with_vault(run)

def _renew(app):
    from .service_credentials import available
    if available(app.core.root):app.revoke_service_key()
    if not available(app.core.root):app.enroll_service_key()

def _schedule(app,action):
    from tkinter import messagebox
    from .one_folder import updater_script,launch_job,DAILY_SEND
    script=updater_script()
    if script is None:
        messagebox.showinfo('Daily run','This copy cannot change the daily run by itself. Use the installed Centurion app, or see docs/auto-send.md.',parent=app.w);return ''
    turning_on=action=='Schedule'
    if turning_on and not messagebox.askyesno('Daily run',DAILY_SEND,parent=app.w):return ''
    try:launch_job(script,action,'AutoSend',confirmed=turning_on)
    except Exception:
        messagebox.showerror('Daily run','Could not open the scheduler window.',parent=app.w);return ''
    return 'When the window that opened says Turned on or Turned off, click Refresh.'

def act(app,row,vault=None):
    """Open the existing screen for one step. Returns a note to show when the setup window reopens."""
    key,button=row['key'],row['button']
    if key=='profile':
        if button=='Fix profile':app.fix_profile()
        else:app.about_you(vault)
    elif key=='running':
        if button!='Resume':return app.navigate('maintenance') or 'leave'
        app.change_pause(False)
    elif key=='gmail':
        if button=='Open mailbox page':return app.navigate('mailauth') or 'leave'
        if button=='Reconnect':_reconnect(app,vault)
        elif button=='App password' and vault is not None:
            from .app_password_ui import connect_mailbox
            app.oauth_provider.set('gmail')
            if connect_mailbox(app,vault):app.show_oauth_status(vault)
        elif button=='App password':app.enroll_app_password()
        else:app.oauth_provider.set('gmail');app.enroll_mailbox()
    elif key=='key':
        if button=='Renew':_renew(app)
        else:app.enroll_service_key()
    elif key=='approve' and button=='Send all now':app.with_vault(lambda v:send_all(app,v))
    elif key=='approve':(app.revoke_standing_approvals if button=='Clear approvals' else app.automatic_email_requests)()
    elif key=='backup':app.backup_set()
    elif key=='daily':return _schedule(app,'Unschedule' if button=='Turn off' else 'Schedule')
    return ''

def send_all(app,vault):
    """Send every approved email now, one at a time with a pause, stopping at the first problem. Started only by its button."""
    import tkinter as tk
    from tkinter import ttk,messagebox
    from . import auto_send,waiting
    root=app.core.root;total=len(auto_send.pending(root,vault))
    if not total:return messagebox.showinfo('Send all now','No approved emails are waiting.',parent=app.w)
    minutes=max(1,round(total*(auto_send.MANUAL_PAUSE+3)/60))
    if not messagebox.askyesno('Send all now','Send the '+_count(total,'approved email')+' now, one after another? This takes about '+_count(minutes,'minute')+
            ' and sends at most '+str(auto_send.MANUAL_PER_DAY)+' in 24 hours.\n\nFirst check that the earlier email looks right in your Gmail Sent folder. Sent emails cannot be taken back.',parent=app.w):return
    d=tk.Toplevel(app.w);d.title('Send all now');d.transient(app.w)
    frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
    text=tk.StringVar(d);ttk.Label(frame,textvariable=text,wraplength=460,justify='left').pack(anchor='w')
    done={'sent':0,'skipped':0,'timer':None,'over':False,'sending':False,'stop':False}
    button=ttk.Button(frame,text='Stop');button.pack(anchor='e',pady=(12,0))
    def finish(note):
        if done['timer']:d.after_cancel(done['timer']);done['timer']=None
        if done['over']:return
        done['over']=True
        text.set(str(done['sent'])+' sent. '+(str(done['skipped'])+' skipped because the email, the request or the company list had changed. ' if done['skipped'] else '')+note)
        button.configure(text='Close',command=d.destroy)
    def step():
        done['timer']=None
        if done['over']:return
        text.set('Sending '+str(min(total,done['sent']+done['skipped']+1))+' of '+str(total)+'. Keep this window open.');d.update_idletasks()
        done['sending']=True
        try:
            before=len(auto_send.pending(root,vault))
            r=waiting.run(d,'',lambda:auto_send.send_next(root,vault,confirmed=True),quiet=True);left=len(auto_send.pending(root,vault))
        except Exception:return finish('Stopped before the next email. Check that external actions are not paused, then try again. Unsent emails stay approved.')
        finally:done['sending']=False
        done['sent']+=r['sent'];done['skipped']+=r['skipped']
        if r['uncertain']:return finish('Stopped: one email may or may not have been sent. Check your Gmail Sent folder and Email requests, and do not resend it. The others stay approved.')
        if r.get('problem'):return finish('Stopped: '+('Gmail sign-in failed. Reconnect Gmail in the checklist.' if r['problem']=='sign_in' else 'the mail server could not be reached or refused the sign-in. With an app password, check it still exists, then click Reconnect.')+' Unsent emails stay approved.')
        if not left:return finish('All approved emails have been handled. Accepted by Gmail does not mean removed, so watch for replies.')
        if done['stop']:return stop()
        if left==before:return finish('Stopped at the limit of '+str(auto_send.MANUAL_PER_DAY)+' in 24 hours. The other '+str(left)+' stay approved.')
        text.set(str(done['sent'])+' sent, '+str(left)+' left. The next one goes in '+str(auto_send.MANUAL_PAUSE)+' seconds. Keep this window open.')
        done['timer']=d.after(auto_send.MANUAL_PAUSE*1000 if r['sent'] else 100,step)
    def stop():
        done['stop']=True
        if done['sending']:text.set('Stopping after the email that is being sent now.')
        else:finish('Stopped. Unsent emails stay approved, and the daily run still sends them if it is on.')
    button.configure(command=stop)
    d.protocol('WM_DELETE_WINDOW',lambda:(stop(),None if done['sending'] else d.destroy()))
    done['timer']=d.after(100,step)
    d.grab_set();app.w.wait_window(d);app.refresh_mode()

def google_help(parent):
    """The steps beside a button that opens Google's page, so nothing has to be typed."""
    import tkinter as tk
    import webbrowser
    from tkinter import ttk
    d=tk.Toplevel(parent);d.title('Get the Google file');d.transient(parent)
    frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text=GOOGLE_HELP,wraplength=560,justify='left').pack(anchor='w')
    bar=ttk.Frame(frame);bar.pack(fill='x',pady=(12,0))
    ttk.Button(bar,text="Open Google's page",style='Primary.TButton',command=lambda:webbrowser.open(GOOGLE_PAGE)).pack(side='left')
    ttk.Button(bar,text='Close',command=d.destroy).pack(side='right')
    d.bind('<Escape>',lambda e:d.destroy())
    d.grab_set();parent.wait_window(d)
    if parent.winfo_exists():parent.grab_set()

def open_setup(app):
    from .first_run import status
    state=status(app.core)
    if state=='fresh':return show(app,None)
    if state!='existing':return app.navigate('maintenance')
    app.with_vault(lambda v:show(app,v))

def show(app,vault,note=''):
    """One checklist from the first run to the daily send. vault is None until a passphrase exists."""
    import tkinter as tk
    from tkinter import ttk,messagebox
    d=tk.Toplevel(app.w);d.title('Setup checklist');d.transient(app.w)
    frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
    head=tk.StringVar(d);ttk.Label(frame,textvariable=head,font=('Segoe UI',14,'bold')).pack(anchor='w')
    ttk.Label(frame,text='Click the highlighted button. Nothing is emailed until you approve it or agree to Automate everything. You can close this and come back.',wraplength=640,justify='left',style='Muted.TLabel').pack(anchor='w',pady=(2,10))
    body=ttk.Frame(frame);body.pack(fill='both',expand=True);body.columnconfigure(1,weight=1)
    hint=tk.StringVar(d,value=note);ttk.Label(frame,textvariable=hint,style='Warning.TLabel',wraplength=640).pack(anchor='w',pady=(8,0))
    def go(row):
        nonlocal vault
        d.grab_release();d.withdraw();result=''
        try:
            if row['key']=='passphrase':vault=app.create_vault() or vault
            else:result=act(app,row,vault)
        finally:
            if d.winfo_exists():
                if result=='leave':d.destroy()
                else:d.deiconify();d.grab_set();hint.set(result);refresh()
    def refresh():
        for w in body.winfo_children():w.destroy()
        try:rows=first_steps() if vault is None else steps(app.core.root,vault,app.core)
        except Exception:
            head.set('Setup status unavailable');hint.set('Local records changed or are locked. Close this window and open it again.');return
        head.set(headline(rows))
        from .google_oauth import downloaded_client
        have_file=any(r['key']=='gmail' and r['state']=='todo' and r['button']=='Connect Gmail' for r in rows) and downloaded_client() is not None
        first=next((r['key'] for r in rows if r['state'] in ('todo','check')),None)
        states={r['key']:r['state'] for r in rows}
        quick=all(states.get(k)=='done' for k in ('profile','running','gmail')) and (states.get('key')!='done' or states.get('daily')!='done')
        # One agreement covers the steps that are left, so that is the highlighted way on.
        if quick:first=None
        for i,r in enumerate(rows):
            style={'done':'Success.TLabel','blocked':'Muted.TLabel'}.get(r['state'],'Warning.TLabel')
            ttk.Label(body,text=LABELS[r['state']],style=style,width=8).grid(row=i,column=0,sticky='nw',pady=5)
            text=ttk.Frame(body);text.grid(row=i,column=1,sticky='ew',pady=5)
            ttk.Label(text,text=str(i+1)+'. '+r['title'],font=('Segoe UI',11,'bold')).pack(anchor='w')
            detail=GOOGLE_FOUND if have_file and r['key']=='gmail' else r['detail']
            if detail:ttk.Label(text,text=detail,wraplength=440,justify='left').pack(anchor='w')
            side=ttk.Frame(body);side.grid(row=i,column=2,sticky='ne',padx=(12,0),pady=5)
            if r['button']:
                b=ttk.Button(side,text=r['button'],command=lambda row=r:go(row),state='disabled' if r['state']=='blocked' else 'normal')
                need_file=r['key']=='gmail' and r['button']=='Connect Gmail' and not have_file
                if r['key']==first and not need_file:b.configure(style='Primary.TButton')
                b.pack(fill='x')
            if r.get('send_all'):
                ttk.Button(side,text='Send all now',command=lambda row=r:go(dict(row,button='Send all now'))).pack(fill='x',pady=(4 if r['button'] else 0,0))
            if r['key']=='gmail' and r['state'] not in ('done','blocked'):
                if r['button']!='Connect Gmail':continue
                guided=ttk.Button(side,text='Use app password',command=lambda row=r:go(dict(row,button='App password')))
                if r['key']==first and not have_file:guided.configure(style='Primary.TButton')
                guided.pack(fill='x',pady=(4,0))
                extra=ttk.Button(side,text='Get the Google file',command=lambda:(google_help(d),refresh()))
                extra.pack(fill='x',pady=(4,0))
        if quick:
            ttk.Label(body,text='Gmail is connected. One agreement can turn on everything that is left.',wraplength=440,justify='left').grid(row=len(rows),column=1,sticky='w',pady=(10,5))
            ttk.Button(body,text='Do the rest for me',style='Primary.TButton',command=lambda:(d.destroy(),app.automate_everything())).grid(row=len(rows),column=2,sticky='ne',padx=(12,0),pady=(10,5))
    bar=ttk.Frame(frame);bar.pack(fill='x',pady=(12,0))
    ttk.Button(bar,text='Refresh',command=lambda:(hint.set(''),refresh())).pack(side='left')
    def choose_mode():
        if vault is None or not vault.active_self_ids():return hint.set('Create your passphrase and add your details first.')
        d.destroy()
        from .autopilot_ui import show as pilot
        pilot(app,vault)
    ttk.Button(bar,text='Autopilot',command=choose_mode).pack(side='left',padx=6)
    if vault is None:ttk.Button(bar,text='Restore a backup',command=lambda:(d.destroy(),app.restore_backup())).pack(side='left',padx=6)
    ttk.Button(bar,text='Back up my details',command=lambda:go({'key':'backup','button':''})).pack(side='left',padx=6)
    ttk.Button(bar,text='Close',command=d.destroy).pack(side='right')
    d.bind('<Escape>',lambda e:d.destroy())
    refresh();d.grab_set();app.w.wait_window(d)
