"""The app password window: the warning, Google's page and two fields. Nothing is emailed from here."""
import tkinter as tk
import webbrowser
from tkinter import ttk,messagebox

PAGE='https://myaccount.google.com/apppasswords'
WARNING=('An app password opens your WHOLE mailbox: anyone who has it can read, send and delete every email. '
         'Use it only with a separate Gmail address that you made just for opt-outs, never your everyday email.')
STEPS=('1. Make a new Gmail address for opt-outs, if you do not have one.\n'
       '2. Turn on 2-Step Verification for it.\n'
       '3. Click Open app password page, sign in as that address, and create one named Centurion.\n'
       '4. Paste the 16 letters below. Never type your normal Google password here.\n\n'
       'Centurion locks it with your passphrase, like the Google sign-in. It still sends only emails you approve. '
       'To end its access, delete the app password on the same Google page. If Google does not offer app passwords '
       'for your account, use the Google file instead.')

def ask(parent,address=''):
    """(address, app password) once the separate-mailbox box is ticked, or None. address is fixed when given."""
    d=tk.Toplevel(parent);d.title('Use a Gmail app password');d.transient(parent)
    frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True);frame.columnconfigure(1,weight=1)
    ttk.Label(frame,text=WARNING,style='Warning.TLabel',wraplength=520,justify='left').grid(row=0,column=0,columnspan=2,sticky='w')
    ttk.Label(frame,text=STEPS,wraplength=520,justify='left').grid(row=1,column=0,columnspan=2,sticky='w',pady=10)
    links=ttk.Frame(frame);links.grid(row=2,column=0,columnspan=2,sticky='w')
    for label,url in [('Create Gmail','https://accounts.google.com/signup'),
                      ('2-Step Verification','https://myaccount.google.com/signinoptions/two-step-verification'),
                      ('Open app password page',PAGE)]:
        ttk.Button(links,text=label,command=lambda u=url:webbrowser.open(u)).pack(side='left',padx=3)
    mailbox=tk.StringVar(d,value=address);password=tk.StringVar(d);separate=tk.BooleanVar(d,value=False);result=[]
    ttk.Label(frame,text='Opt-out Gmail address').grid(row=3,column=0,sticky='w',pady=(10,0))
    ttk.Entry(frame,textvariable=mailbox,state='readonly' if address else 'normal').grid(row=3,column=1,sticky='ew',padx=(8,0),pady=(10,0))
    ttk.Label(frame,text='App password').grid(row=4,column=0,sticky='w',pady=(6,0))
    entry=ttk.Entry(frame,textvariable=password,show='*');entry.grid(row=4,column=1,sticky='ew',padx=(8,0),pady=(6,0))
    def connect():
        if not mailbox.get().strip() or not password.get().strip():
            return messagebox.showinfo('Use a Gmail app password','Enter the address and the app password.',parent=d)
        from .mail_transport import app_password
        try:app_password(password.get())
        except ValueError:
            password.set('')
            return messagebox.showinfo('Check the app password','Use the 16 letters from the app password page. Spaces are fine.',parent=d)
        result.append((mailbox.get().strip(),password.get()));password.set('');d.destroy()
    bar=ttk.Frame(frame);bar.grid(row=6,column=0,columnspan=2,sticky='ew',pady=(12,0))
    button=ttk.Button(bar,text='Connect',command=connect,state='disabled');button.pack(side='right')
    ttk.Button(bar,text='Cancel',command=d.destroy).pack(side='right',padx=6)
    ttk.Checkbutton(frame,text='This address is used only for opt-out email',variable=separate,
                    command=lambda:button.configure(state='normal' if separate.get() else 'disabled')).grid(row=5,column=0,columnspan=2,sticky='w',pady=(10,0))
    d.bind('<Escape>',lambda e:d.destroy())
    d.grab_set();parent.wait_window(d)
    return result[0] if result else None

def connect_mailbox(app,vault,*,replacing=None,address=''):
    """Ask, prove the password works and save it. Returns True when saved."""
    from . import waiting
    from .oauth_sessions import EnrollmentError,enroll_app_password
    from .oauth_store import OAuthStore
    parent=app.w
    answer=ask(parent,address)
    if answer is None:return False
    try:
        waiting.run(parent,'Checking the app password with Gmail.',
                    lambda:enroll_app_password(OAuthStore(app.core.root,vault),*answer,confirmed=True,separate_mailbox=True,replacing=replacing))
    except (EnrollmentError,ValueError) as e:
        messagebox.showerror('Use a Gmail app password',str(e),parent=parent);return False
    messagebox.showinfo('Use a Gmail app password','Gmail is connected. No email was sent.',parent=parent)
    return True
