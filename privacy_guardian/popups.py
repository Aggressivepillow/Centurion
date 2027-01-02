"""Windows pop-ups for the daily runs. Counts only, never names or sites. Off until the owner turns them on.

Without the setting, or if Windows refuses, the small reminder window from review_notify is shown instead.
"""
import sys
from datetime import timedelta
from .monitoring import settings

def notify(text,*,seconds=30,factory=None):
    """One notification from a short-lived hidden window."""
    import tkinter as tk
    from .windows_tray import create_icon
    root=tk.Tk();root.withdraw()
    try:
        root.update_idletasks()
        icon=(factory or create_icon)(root)
        try:
            if not icon.say(text):raise OSError('Notification refused')
            def poll():
                if icon.restore:root.quit()  # Clicked: close early. Nothing opens or unlocks.
                else:root.after(250,poll)
            poll();root.after(seconds*1000,root.quit);root.mainloop()
        finally:icon.close()
    finally:root.destroy()

def show(root,text,short=None):
    if sys.platform=='win32' and settings(root)['popups']:
        try:return notify(short or text)
        except Exception:pass
    from . import review_notify
    review_notify.show_window(text)

REMIND=timedelta(days=7)

def trouble(root,name,status,now,show=None):
    """Say so when a daily run has failed for a second day, then once a week. All jobs share one message. Never raises."""
    from .automation_dashboard import JOBS,_status,_when
    from .controls import RECOVERY,paused,present
    try:
        if status['status']!='unavailable' or paused(root) or present(root,RECOVERY):return
        prior=_status(root,name) or {};since=_when(prior.get('failing_since')) or now;told=_when(prior.get('told'))
        status['failing_since']=since.isoformat()
        if told:status['told']=told.isoformat()
        if now-since<timedelta(hours=20) or not settings(root)['popups']:return
        others=[_when((_status(root,f) or {}).get('told')) for _,_,f,_ in JOBS if f!=name]
        if any(t and now-t<REMIND for t in (told,*others)):return
        status['told']=now.isoformat()
        (show or (lambda text:globals()['show'](root,text)))('A daily Centurion run has not worked since '+since.astimezone().date().isoformat()+'. Open Autopilot in Centurion.')
    except Exception:pass

def extras(root,vault):
    """Extra sentences for a daily run: what needs the owner, and a new monthly report. Never raises."""
    out=[];prefs=settings(root)
    try:
        from .desktop_core import DesktopCore
        core=DesktopCore(root)
        if prefs['popups']:
            n=len(core.due())+len(core.outbound_due())
            if n:out.append(str(n)+(' request needs you.' if n==1 else ' requests need you.'))
        if prefs['monthly']:
            from . import monthly_summary
            ids=sorted(vault.active_self_ids())
            if ids and monthly_summary.ready(core,vault,ids[0]):out.append('Your monthly report is ready in Centurion Reports.')
    except Exception:pass
    return ' '.join(out)
