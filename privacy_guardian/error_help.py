"""Plain explanations for steps that stop. Never shows the error's own text, because it may hold personal details."""
import sqlite3
import time
import traceback
from pathlib import Path

SETUP='Open Home, More tools, then Setup checklist, and connect your Gmail.'
PAUSED='External actions are paused, so nothing was opened or sent. Click Resume external actions on Removal plan, then try again.'
REASONS={
    'External operations are paused':PAUSED,
    'Choose a different passphrase':'The new passphrase is the same as the old one. Choose a different one.',
    'Use a unique passphrase of at least 12 characters':'Use at least 12 characters for the passphrase.',
    'Password range service unavailable; no automatic retry':'The password list could not be reached. Check your internet connection and try again.',
    'Release service unavailable':'GitHub could not be reached. Check your internet connection and try again.',
    'Restored backup: confirm earlier emails first':'This data came from a backup. Click Resume external actions on Removal plan and say which emails you sent after the backup first.',
    'Inspection recovery: external actions disabled':'This is a recovery copy, so it cannot open or send anything.',
    'No enrolled mailbox':'No mailbox is connected yet. '+SETUP,
    'Saved Gmail sign-in unavailable; nothing was sent':'The saved Gmail sign-in did not work, so nothing was sent. '+SETUP,
    'Exposure is not ready for an initial email request':'This listing cannot be sent by email right now. Click Next steps to see what to do for it.',
    'Selected exposure is not eligible for this operation':'This listing does not use that kind of request right now. Click Next steps to see what to do for it.',
    'No reviewed fixed guide for this service':'There is no saved guide page for this service. Open the address you saved for it in your browser instead.',
    'Valid API key required':'That does not look like a Brave Search API key. Copy the whole key and try again.',
    'Valid single ASCII email address required':'That is not one plain email address. Use the form name@example.com, with no spaces.',
    'Disconnect existing cache before enrolling':'A mailbox is already connected. To replace it, click Disconnect locally first.',
}
FILES=('registry.db','operations.db','delivery.db')

def explain(error):
    """One or two sentences for a known problem, or None."""
    text=REASONS.get(str(error)) if isinstance(error,ValueError) else None
    if text:return text
    if isinstance(error,sqlite3.OperationalError) and 'locked' in str(error):
        return 'Another Centurion window or a daily run is using your records. Wait a minute and try again.'
    kind=type(error)
    if kind.__module__.startswith('google.'):return 'Google could not be reached or did not accept the saved sign-in. Check your internet connection. If it happens again: '+SETUP
    if kind.__module__=='imaplib':return 'The mail server did not accept the request. Try again later. If it happens again: '+SETUP
    if isinstance(error,(ConnectionError,TimeoutError)) or kind.__name__ in ('gaierror','herror') or kind.__module__=='ssl':
        return 'The website or mail server could not be reached. Check your internet connection and try again.'

def because(error,text,*,passphrase=False):
    """The reason for a stopped step when it is known, otherwise the step's own text. passphrase=True only where one was just typed."""
    if passphrase and type(error).__name__=='InvalidTag':return 'That passphrase is not right, so nothing was changed. Check it and try again.'
    return explain(error) or text

def place(trace):
    """The last line of Centurion's own code, such as desktop.py:120."""
    frames=[f for f in traceback.extract_tb(trace) if Path(f.filename).parent.name=='privacy_guardian']
    return Path(frames[-1].filename).name+':'+str(frames[-1].lineno) if frames else 'outside Centurion'

CLOSED=('invalid command name','bad window path name','has been destroyed')
def report_problems(window):
    """Without this, an unexpected error in the packaged app shows nothing at all."""
    from tkinter import messagebox,TclError
    shown={}
    def report(kind,error,trace):
        if isinstance(error,TclError) and any(t in str(error) for t in CLOSED):return  # A window closed mid-step.
        where=kind.__name__+' at '+place(trace)
        if time.monotonic()-shown.get(where,-60)<10:return
        shown[where]=float('inf')
        try:messagebox.showerror('Something went wrong','This step stopped because of a problem in Centurion. '+(explain(error) or 'Check whether it worked before you try it again.')+
                '\n\nIf it keeps happening, report this code. It holds no personal details:\n'+where)
        except TclError:pass
        shown[where]=time.monotonic()
    window.report_callback_exception=report

def damaged(root):
    for name in FILES:
        path=Path(root)/name
        if not path.is_file():continue
        try:
            db=sqlite3.connect(path.absolute().as_uri()+'?mode=ro',uri=True,timeout=1)
            try:db.execute('SELECT count(*) FROM sqlite_master').fetchone()
            finally:db.close()
        except sqlite3.OperationalError:continue  # In use rather than damaged.
        except sqlite3.DatabaseError:return name

def start_message(root,error):
    if isinstance(error,sqlite3.OperationalError) and 'locked' in str(error):
        return 'Another Centurion window or a daily run is using your records. Wait a minute, then start Centurion again.'
    name=damaged(root)
    if name:
        return ('The file '+name+' in this folder is damaged, so Centurion cannot open:\n'+str(root)+
            '\n\nDo not delete anything in it.')
    return ('Centurion could not open its data folder:\n'+str(root)+'\n\nCheck that the folder exists and that you can open it, then start Centurion again.'
        '\n\nIf it keeps happening, report this code. It holds no personal details:\n'+type(error).__name__+' at '+place(error.__traceback__))
