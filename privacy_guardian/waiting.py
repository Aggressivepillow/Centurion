"""Keep the window alive while one slow internet step runs. See docs/speed-and-stability.md.

The step runs in a worker thread and must not touch the window; on_screen() lets it ask a question there. The result or
error comes back to the caller, so ledgers finish as if the call had been direct.
"""
import gc
import threading
import time
import tkinter as tk
from tkinter import ttk

SHORT=0.25  # Steps faster than this show no window.
_worker=threading.local()

class Cancelled(Exception):
    """The owner stopped waiting."""

def on_screen(ask,*args):
    """Called by a running step: ask on the window's own thread and wait for the answer."""
    job=getattr(_worker,'job',None)
    if job is None:return ask(*args)
    reply={'done':threading.Event()}
    job['asks'].append((ask,args,reply));reply['done'].wait()
    if 'error' in reply:raise reply['error']
    return reply['value']

def _answer(job):
    ask,args,reply=job['asks'].pop(0)
    try:reply['value']=ask(*args)
    except BaseException as e:reply['error']=e
    finally:reply['done'].set()

def _toplevels(window):
    root=window._root()
    return [root]+[w for w in root.winfo_children() if isinstance(w,tk.Toplevel)]

def _grab(window):
    try:window.grab_set()
    except tk.TclError:pass  # Not visible, or already closed.

def run(window,text,work,*,quiet=False,stopped=None):
    """Return work(). stopped is an Event for steps that may be cancelled; they must check it before saving anything.
    quiet leaves the caller's own window in charge."""
    job={'asks':[]}
    def body():
        _worker.job=job
        try:job['value']=work()
        except BaseException as e:job['error']=e
    # Automatic cleanup could otherwise run in the worker and touch variables of windows that were closed earlier.
    cleanup=gc.isenabled();gc.disable()
    try:
        thread=threading.Thread(target=body,daemon=True);thread.start();thread.join(SHORT)
        if thread.is_alive() or job['asks']:_wait(window,text,thread,job,quiet,stopped)
    finally:
        if cleanup:gc.enable()
    if thread.is_alive():raise Cancelled()
    if 'error' in job:raise job['error']
    return job['value']

def _wait(window,text,thread,job,quiet,stopped):
    held=[];box=before=None
    try:before=window.grab_current()
    except (KeyError,tk.TclError):pass
    try:
        for w in _toplevels(window):
            # A window closed halfway would leave the step without a place to report its result.
            if not (quiet and w is window):held.append((w,w.protocol('WM_DELETE_WINDOW')));w.protocol('WM_DELETE_WINDOW',lambda:None)
        if not quiet:
            box=tk.Toplevel(window);box.title('Please wait');box.resizable(False,False)
            if window.winfo_viewable():box.transient(window)
            frame=ttk.Frame(box,padding=16);frame.pack(fill='both',expand=True)
            ttk.Label(frame,text=text,wraplength=420,justify='left').pack(anchor='w')
            bar=ttk.Progressbar(frame,mode='indeterminate',length=420);bar.pack(fill='x',pady=(12,0));bar.start(20)
            box.protocol('WM_DELETE_WINDOW',stopped.set if stopped else lambda:None)
            if stopped:ttk.Button(frame,text='Cancel',command=stopped.set).pack(anchor='e',pady=(12,0))
            box.update();_grab(box);box.focus_set()
        while thread.is_alive() and not (stopped and stopped.is_set()):
            if job['asks']:
                if box:box.withdraw();box.grab_release()
                _answer(job)
                if box:box.deiconify();box.update();_grab(box)
            window.update();time.sleep(0.02)
    except tk.TclError:pass  # The app was closed anyway; still let the step finish below.
    finally:
        while thread.is_alive() and not (stopped and stopped.is_set()):
            if job['asks']:_answer(job)
            thread.join(0.05)
        for w,command in held:
            try:w.protocol('WM_DELETE_WINDOW',command)
            except tk.TclError:pass
        try:
            if box:box.destroy()
            if before:_grab(before)
        except tk.TclError:pass

def sign_in(window,work):
    """work(stopped) opens the provider's page in the browser. Raises Cancelled if the owner stops waiting."""
    stopped=threading.Event()
    return run(window,'Finish signing in on the page that opened in your browser. If you closed that page or changed your mind, click Cancel.',lambda:work(stopped),stopped=stopped)

def smtp(window):
    """transport= for one approved email."""
    def send(*args):
        from . import outbound
        return run(window,'Sending the approved email. This can take up to a minute.',lambda:outbound.smtp_send(*args))
    return send

def google(window):
    """refresh_google= for the saved Gmail sign-in."""
    def refresh(data):
        from . import oauth_sessions
        return run(window,'Checking the saved Gmail sign-in.',lambda:oauth_sessions.google_refresh(data))
    return refresh
