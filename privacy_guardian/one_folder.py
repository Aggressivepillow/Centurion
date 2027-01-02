"""Find the one-folder Centurion updater beside a frozen build and open it in its own window.

The updater (deploy/windows/onefolder/overwatch.ps1) does the network, verification, self-test and
switch steps and asks before installing; this module never downloads or touches vault data."""
import os
import re
import subprocess
import sys
from pathlib import Path

def updater_script(executable=None,platform=None,frozen=None):
    platform=sys.platform if platform is None else platform
    frozen=getattr(sys,'frozen',False) if frozen is None else frozen
    if platform!='win32' or not frozen:return None
    app=Path(executable or sys.executable).resolve().parent;version=app.parent
    if app.name!='app' or version.parent.name!='versions':return None
    script=version/'tools'/'overwatch.ps1'
    return script if script.is_file() and (version/'release.json').is_file() else None

DAILY_SEND=('Turn on the daily send?\n\nOnce a day, while you are signed in to Windows, Centurion SENDS REAL EMAILS from your Gmail: '
            'only the removal requests you approved, up to your daily number (3 unless you change it in Options), each one once.\n\nPause external actions stops it at any time.')

def launch_update(script,popen=subprocess.Popen,system_root=None):
    """The person has already agreed in the app."""
    shell=Path(system_root or os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'WindowsPowerShell'/'v1.0'/'powershell.exe'
    return popen([str(shell),'-NoProfile','-ExecutionPolicy','Bypass','-File',str(script),'-Action','Update','-Confirmed','-PauseAtEnd'],
                 creationflags=getattr(subprocess,'CREATE_NEW_CONSOLE',0),close_fds=True)

def launch_install(script,popen=subprocess.Popen,system_root=None):
    """Open the one-folder script in its own window to install for this user. It waits for the app to close."""
    shell=Path(system_root or os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'WindowsPowerShell'/'v1.0'/'powershell.exe'
    return popen([str(shell),'-NoProfile','-ExecutionPolicy','Bypass','-File',str(script),'-Action','Install','-Confirmed','-PauseAtEnd'],
                 creationflags=getattr(subprocess,'CREATE_NEW_CONSOLE',0),close_fds=True,cwd=os.environ.get('SystemRoot'))

JOBS=('AutoSend','Inbox','Recheck','Discovery','Backup','Forms')

# Registers the email, inbox, re-check and form jobs together in one window.
DAILY='Daily'
# Moves the daily jobs Windows already has to another time. Registers nothing new.
TIMES='Times'

def launch_job(script,action,job,popen=subprocess.Popen,system_root=None,confirmed=False,at=None):
    """Open the one-folder script in its own window to register or remove a scheduled job.

    confirmed=True only after the person agreed to the job's warning in the app."""
    if action not in ('Schedule','Unschedule') or job not in JOBS and (action,job) not in (('Schedule',DAILY),('Schedule',TIMES)):raise ValueError('Unsupported job')
    if at is not None and (action!='Schedule' or not re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d',at)):raise ValueError('Unsupported time')
    shell=Path(system_root or os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'WindowsPowerShell'/'v1.0'/'powershell.exe'
    return popen([str(shell),'-NoProfile','-ExecutionPolicy','Bypass','-File',str(script),'-Action',action,'-Job',job,*(['-At',at] if at else []),*(['-Confirmed'] if confirmed else []),'-PauseAtEnd'],
                 creationflags=getattr(subprocess,'CREATE_NEW_CONSOLE',0),close_fds=True)

