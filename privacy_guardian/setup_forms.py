"""The two first-run forms: one window each instead of a chain of pop-ups. They only collect text."""
import tkinter as tk
from tkinter import ttk
from .outbound import EMAIL_HELP,city_state,valid_email

def _window(parent,title,intro):
    d=tk.Toplevel(parent);d.title(title);d.transient(parent)
    frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text=title,font=('Segoe UI',14,'bold')).pack(anchor='w')
    ttk.Label(frame,text=intro,wraplength=480,justify='left').pack(anchor='w',pady=(2,8))
    return d,frame

def _field(frame,label,**options):
    ttk.Label(frame,text=label,wraplength=480,justify='left').pack(anchor='w',pady=(6,0))
    entry=ttk.Entry(frame,width=56,**options);entry.pack(fill='x')
    return entry

def _finish(d,frame,label,check,first):
    """Show the buttons and wait. check() returns (value, problem); a problem keeps the window open."""
    result=[];problem=tk.StringVar(d)
    ttk.Label(frame,textvariable=problem,style='Warning.TLabel',wraplength=480,justify='left').pack(anchor='w',pady=(8,0))
    def save(_event=None):
        value,wrong=check()
        if wrong:return problem.set(wrong)
        result.append(value);d.destroy()
    bar=ttk.Frame(frame);bar.pack(fill='x',pady=(8,0))
    ttk.Button(bar,text=label,style='Primary.TButton',command=save).pack(side='right')
    ttk.Button(bar,text='Cancel',command=d.destroy).pack(side='right',padx=6)
    d.bind('<Return>',save);d.bind('<Escape>',lambda e:d.destroy())
    first.focus_set();d.grab_set();parent=d.master;parent.wait_window(d)
    return result[0] if result else None

def passphrase_problem(first,second):
    if len(first)<12:return 'Use at least 12 characters. A few unrelated words are easy to remember.'
    if len(first)>1024:return 'That is too long.'
    if first!=second:return 'The two boxes do not match. Type it again.'
    return ''

def ask_new_passphrase(parent):
    d,frame=_window(parent,'Choose a passphrase','It locks your details on this PC. Use a few words you will remember, such as four random ones. Write it on paper now: nobody can reset it, and without it your saved details are lost.')
    one=_field(frame,'Passphrase (at least 12 characters)',show='*')
    two=_field(frame,'Type it again',show='*')
    seen=tk.BooleanVar(d)
    ttk.Checkbutton(frame,text='Show what I type',variable=seen,command=lambda:[e.configure(show='' if seen.get() else '*') for e in (one,two)]).pack(anchor='w',pady=(6,0))
    return _finish(d,frame,'Create',lambda:(one.get(),passphrase_problem(one.get(),two.get())),one)

def profile_attributes(name,email,address,phone,mine):
    """(attributes, '') for the form's values, or (None, what to correct)."""
    name,email,address,phone=(x.strip() for x in (name,email,address,phone))
    if not name:return None,'Type your full name.'
    if not valid_email(email):return None,'Type '+EMAIL_HELP+'.'
    if address and not city_state({'addresses':address}):return None,'Write the address like this, with commas: 123 Main St, Portland, OR 97201. Or leave it empty.'
    if not mine:return None,'Tick the box to confirm these are your own details.'
    attrs={'legal_name':name,'emails':email}
    if address:attrs['addresses']=address
    if phone:attrs['phones']=phone
    return attrs,''

def ask_about_you(parent):
    d,frame=_window(parent,'About you','Companies use these to find their records about you. They are stored locked on this PC, and nothing is sent now.')
    name=_field(frame,'Full name')
    email=_field(frame,'Your usual email address (the one companies are likely to have)')
    address=_field(frame,'Home address, like 123 Main St, Portland, OR 97201 (optional; people-search sites are told only the city and state)')
    phone=_field(frame,'Phone number (optional; not put in emails)')
    mine=tk.BooleanVar(d)
    ttk.Checkbutton(frame,text='These are my own details',variable=mine).pack(anchor='w',pady=(10,0))
    return _finish(d,frame,'Save',lambda:profile_attributes(name.get(),email.get(),address.get(),phone.get(),mine.get()),name)
