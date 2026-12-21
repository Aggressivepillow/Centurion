"""Aggregate-only home view. No unlocked profiles retained."""
from tkinter import ttk
from .first_run import status
from .controls import present,RECOVERY

def snapshot(core,manual,email):
    blocked=core.is_paused() or present(core.root,RECOVERY)
    state=status(core)
    if state=='fresh':hint='Create your vault and first profile';action='setup'
    elif state!='existing':hint='Check storage before continuing';action='maintenance'
    elif manual or email:hint='Review requests due today or earlier';action='review'
    else:hint='Choose a profile for your exposure history';action='profiles'
    return ('Paused' if blocked else 'Available',str(len(manual)),str(len(email)),hint,action)

class Overview:
    def __init__(self,app):
        self.app=app
        strip=ttk.Frame(app.profiles);strip.pack(fill='x',pady=(0,10))
        self.cards=[]
        for col,(label,command) in enumerate([('External actions',lambda:app.navigate('maintenance')),
                ('Form reviews due',lambda:app.navigate('requests')),('Email reviews due',lambda:app.navigate('delivery'))]):
            strip.columnconfigure(col,weight=1,uniform='home')
            card=ttk.LabelFrame(strip,text=label,padding=8)
            card.grid(row=0,column=col,sticky='nsew',padx=4)
            value=ttk.Label(card,font=('Segoe UI',17,'bold'))
            value.pack(side='left')
            ttk.Button(card,text='View',command=command).pack(side='right')
            self.cards.append(value)
        row=ttk.Frame(app.profiles);row.pack(fill='x',padx=4,pady=(0,12))
        self.hint=ttk.Label(row,font=('Segoe UI',11,'bold'));self.hint.pack(side='left')
        self.next=ttk.Button(row);self.next.pack(side='right')
        ttk.Button(row,text='Activity',command=app.automation_dashboard).pack(side='right',padx=4)
        ttk.Button(row,text='Exposure report',command=app.selected_profile_report).pack(side='right',padx=4)

    def update(self,manual,email):
        state,a,b,hint,action=snapshot(self.app.core,manual,email)
        for card,text in zip(self.cards,(state,a,b)):
            card.configure(text=text,style='Warning.TLabel' if text=='Paused' or text.isdigit() and int(text) else 'TLabel')
        self.hint.configure(text=hint)
        label,fn={'setup':('Start setup',self.app.show_first_run),
                  'maintenance':('Check storage',lambda:self.app.navigate('maintenance')),
                  'review':('Review now',self.app.show_review_queue),
                  'profiles':('Choose profile',self.app.identify_profiles)}[action]
        self.next.configure(text=label,command=fn)
