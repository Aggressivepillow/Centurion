"""Windows notification area and user-controlled sign-in shortcut."""
import os
from pathlib import Path
import subprocess
import sys
from tkinter import messagebox,ttk
from .desktop_theme import ICON
from .one_folder import updater_script
from .data_location import data_root

# The launcher follows current.txt through upgrades. Never overwrite unrelated shortcuts.
SHORTCUT=r'''
$ErrorActionPreference='Stop'
$dir=[Environment]::GetFolderPath('Startup')
if ($env:CENTURION_TEST_FOLDER) {$dir=$env:CENTURION_TEST_FOLDER}
if (-not $dir) {throw 'Startup folder unavailable'}
$path=Join-Path $dir 'Centurion.lnk'
$target=$env:CENTURION_START
$shell=New-Object -ComObject WScript.Shell
$exists=Test-Path -LiteralPath $path
if ($exists -and ((Get-Item -LiteralPath $path -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {throw 'Linked file'}
$link=$shell.CreateShortcut($path)
if ($exists -and ($link.TargetPath -ine $target -or $link.Arguments -or $link.Description -cne 'Centurion desktop at sign-in')) {throw 'Another shortcut exists'}
if ($env:CENTURION_ACTION -eq 'enable' -and -not $exists) {
  $link.TargetPath=$target
  $link.Description='Centurion desktop at sign-in'
  $link.WorkingDirectory=Split-Path -Parent $target
  $link.Save()
} elseif ($env:CENTURION_ACTION -eq 'disable' -and $exists) {
  Remove-Item -LiteralPath $path
}
if (Test-Path -LiteralPath $path) { 'enabled' } else { 'disabled' }
'''

def long_path(path):
    """The same path without 8.3 short names (AGGRES~1). Windows stores a shortcut's target in the long form."""
    import ctypes as c
    from ctypes import wintypes as w
    expand=c.WinDLL('kernel32',use_last_error=True).GetLongPathNameW
    expand.argtypes=(w.LPCWSTR,w.LPWSTR,w.DWORD);expand.restype=w.DWORD
    text=c.create_unicode_buffer(32768)
    size=expand(str(path),text,len(text))
    if not 0<size<len(text):raise ValueError('Launcher path unavailable')
    return Path(text.value)

def shortcut(launcher,action='status',*,confirmed=False,test_folder=None):
    if action not in ('status','enable','disable') or (action!='status' and confirmed is not True):
        raise ValueError('Confirm startup change')
    if sys.platform!='win32' or not launcher.is_absolute() or launcher.name!='Start Centurion.cmd' or not launcher.is_file():
        raise ValueError('Installed launcher required')
    if test_folder is not None and (not test_folder.is_absolute() or not test_folder.is_dir()):raise ValueError('Invalid test folder')
    ps=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    env=dict(os.environ,CENTURION_ACTION=action,CENTURION_START=str(long_path(launcher)),CENTURION_TEST_FOLDER=str(test_folder or ''))
    result=subprocess.run([str(ps),'-NoProfile','-NonInteractive','-Command',SHORTCUT],env=env,
                          creationflags=subprocess.CREATE_NO_WINDOW,capture_output=True,timeout=15,check=True)
    value=result.stdout.strip()
    if value not in (b'enabled',b'disabled'):raise ValueError('Unknown startup state')
    return value.decode('ascii')

def startup(app):
    script=updater_script()
    if not script or app.core.root.resolve()!=(data_root()).resolve():
        return messagebox.showinfo('Sign-in','Use the installed Windows release with its default data folder.')
    launcher=script.parents[3]/'Start Centurion.cmd'
    try:
        enabled=shortcut(launcher)=='enabled'
        prompt='Remove the Centurion sign-in shortcut?' if enabled else 'Open Centurion at Windows sign-in for this user? The window opens normally. No vault unlock or task enrollment.'
        if messagebox.askyesno('Sign-in',prompt):
            result=shortcut(launcher,'disable' if enabled else 'enable',confirmed=True)
            app.health_text.set('Windows sign-in shortcut '+result)
    except Exception:messagebox.showerror('Sign-in','Check the launcher and Startup folder. Existing unrelated shortcuts are preserved.')

def create_icon(window):
    import ctypes as c
    from ctypes import wintypes as w
    user=c.WinDLL('user32')
    shell=c.WinDLL('shell32')
    controls=c.WinDLL('comctl32')
    PTR=c.c_size_t
    callback=c.WINFUNCTYPE(c.c_ssize_t,w.HWND,w.UINT,PTR,c.c_ssize_t,PTR,PTR)
    class Icon(c.Structure):
        _fields_=[('size',w.DWORD),('hwnd',w.HWND),('id',w.UINT),('flags',w.UINT),
                  ('message',w.UINT),('icon',w.HICON),('tip',w.WCHAR*128),('state',w.DWORD),
                  ('mask',w.DWORD),('info',w.WCHAR*256),('timeout',w.UINT),('title',w.WCHAR*64),
                  ('info_flags',w.DWORD),('guid',c.c_byte*16),('balloon',w.HICON)]
    def api(fn,result,*args):
        fn.argtypes=args;fn.restype=result;return fn
    parent=api(user.GetAncestor,w.HWND,w.HWND,w.UINT)(window.winfo_id(),2)
    # The Centurion icon at the system's small size; the generic Windows one if the file cannot be read.
    size=api(user.GetSystemMetrics,c.c_int,c.c_int)
    load=api(user.LoadImageW,w.HANDLE,w.HINSTANCE,w.LPCWSTR,w.UINT,c.c_int,c.c_int,w.UINT)
    icon=load(None,str(ICON),1,size(49),size(50),0x10) or api(user.LoadIconW,w.HICON,w.HINSTANCE,PTR)(None,32512)
    restart=api(user.RegisterWindowMessageW,w.UINT,w.LPCWSTR)('TaskbarCreated')
    notify=api(shell.Shell_NotifyIconW,w.BOOL,w.DWORD,c.POINTER(Icon))
    install=api(controls.SetWindowSubclass,w.BOOL,w.HWND,callback,PTR,PTR)
    remove=api(controls.RemoveWindowSubclass,w.BOOL,w.HWND,callback,PTR)
    forward=api(controls.DefSubclassProc,c.c_ssize_t,w.HWND,w.UINT,PTR,c.c_ssize_t)
    data=Icon(c.sizeof(Icon),parent,1,7,0x8041,icon,'Centurion - click to restore')
    class Handle:
        restore=False
        active=False
        open_home=False
        def alert(self,count):
            if type(count) is not int or count<1:return False
            return self.say(f'{count} local reviews due. Click to open Home.')
        def say(self,text):
            if not self.active:return False
            data.flags=16
            data.info=text[:255]
            data.title='Centurion'
            data.info_flags=1
            try:return bool(notify(1,c.byref(data)))
            finally:data.flags=7
        def close(self):
            if self.active:
                self.active=False
                notify(2,c.byref(data))
                remove(parent,dispatch,1)
    handle=Handle()
    @callback
    def dispatch(hwnd,msg,wp,lp,ident,ref):
        if msg==data.message and wp==1 and lp==0x405:
            handle.restore=True
            handle.open_home=True
            return 0
        if msg==data.message and wp==1 and lp in (0x202,0x205,0x400):
            handle.restore=True
            return 0
        if msg==restart:handle.restore=True
        if msg==0x82:handle.close()
        return forward(hwnd,msg,wp,lp)
    if not parent or not icon or not restart or not install(parent,dispatch,1,0):raise OSError('Tray unavailable')
    handle.active=True
    if not notify(0,c.byref(data)):
        handle.close()
        raise OSError('Tray unavailable')
    return handle

def notify_due(app,count,enabled):
    icon=getattr(app,'tray_icon',None)
    if not icon or not enabled:
        app.tray_count=0
        return
    if count>getattr(app,'tray_count',0):
        icon.alert(count)
    app.tray_count=count


def hide(app,factory=create_icon):
    win=app.w
    if win.grab_current() or any(w.winfo_toplevel()==w and w.winfo_viewable() for w in win.winfo_children()):
        return messagebox.showinfo('Tray','Close open dialogs before using the tray.')
    if getattr(app,'tray_icon',None):return
    try:handle=factory(win)
    except Exception:return messagebox.showerror('Tray','Windows notification area unavailable. Centurion will stay visible.')
    app.tray_icon=handle;app.tray_count=0
    def poll():
        if handle.restore:
            win.deiconify();win.lift()
            handle.close();app.tray_icon=None;app.tray_timer=None
            if handle.open_home is True:app.navigate('profiles')
        else:app.tray_timer=win.after(250,poll)
    win.withdraw();poll()

def install(app,bar):
    if sys.platform=='win32':
        ttk.Button(bar,text='Hide to tray',command=lambda:hide(app)).pack(side='left',padx=4)
        ttk.Button(bar,text='Windows sign-in',command=lambda:startup(app)).pack(side='left',padx=4)
