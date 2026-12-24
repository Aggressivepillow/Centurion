"""Aggregate-only home view. No unlocked profiles retained."""
from tkinter import ttk, Toplevel
from .first_run import status
from .controls import present,RECOVERY
from .first_listing import count as saved_listings

def attention(manual, email):
    """Group each due item once. Never copy free text or identifiers to Home."""
    groups = [
        ("Unconfirmed delivery", "Check your sent mail and this ledger before trying again.", "delivery"),
        ("Possible return", "Review recurrence evidence.", "delivery"),
        ("Manual decision", "Review the recorded delivery event.", "delivery"),
        ("Form follow-up", "Check the due form requests.", "requests"),
        ("Email follow-up", "Check outstanding email reviews.", "delivery"),
    ]
    counts = [0, 0, 0, len(manual), 0]
    priority = {"reserved": 0, "followup_reserved": 0, "delivery_uncertain": 0,
                "recurrence": 1, "manual_review": 2}
    for row in email:
        counts[priority.get(row.get("state"), 4)] += 1
    return [(count, *group) for count, group in zip(counts, groups) if count]


def snapshot(core,manual,email,alert=None):
    blocked=core.is_paused() or present(core.root,RECOVERY)
    state=status(core)
    if state=='fresh':hint='Create your vault and first profile';action='setup'
    elif state!='existing':hint='Check storage before continuing';action='maintenance'
    elif alert:hint=alert;action='key'
    elif manual or email:
        count, label, _, _ = attention(manual, email)[0]
        hint = f"{label} ({count})"
        action = "review"
    elif saved_listings(core.root)==0:hint='Add a page you found about yourself';action='listing'
    else:hint='Choose a profile for your exposure history';action='profiles'
    return ('Paused' if blocked else 'Available',str(len(manual)),str(len(email)),hint,action)

class Overview:
    def __init__(self,app):
        self.app=app
        strip=ttk.Frame(app.profiles);strip.pack(fill='x',pady=(0,10))
        self.cards=[]
        for col,(label,command) in enumerate([('External actions',lambda:app.navigate('planning')),
                ('Form reviews due',lambda:app.navigate('requests')),('Email reviews due',lambda:app.navigate('delivery'))]):
            strip.columnconfigure(col,weight=1,uniform='home')
            card=ttk.LabelFrame(strip,text=label,padding=8)
            card.grid(row=0,column=col,sticky='nsew',padx=4)
            value=ttk.Label(card,font=('Segoe UI',17,'bold'))
            value.pack(side='left')
            ttk.Button(card,text='View',command=command).pack(side='right')
            self.cards.append(value)
        row=ttk.Frame(app.profiles);row.pack(fill='x',padx=4,pady=(0,6))
        self.hint=ttk.Label(row,font=('Segoe UI',11,'bold'));self.hint.pack(side='left')
        self.next=ttk.Button(row);self.next.pack(side='right')
        ttk.Button(row,text='Setup checklist',command=app.automatic_email_setup).pack(side='right',padx=4)
        tools=ttk.Frame(app.profiles);tools.pack(fill='x',pady=(0,12))
        for text,command in (('Search for me',app.search_for_me),('Emails',app.emails),('Next steps',app.next_steps),('Check back',app.check_back),('Records and breaches',app.records_check),
                             ('Activity',app.automation_dashboard)):
            ttk.Button(tools,text=text,command=command,style='Primary.TButton' if text=='Search for me' else 'TButton').pack(side='left',padx=4)

    def show_attention(self):
        core = self.app.core
        manual, email = core.due(), core.outbound_due()
        self.update(manual, email)
        if status(core) != 'existing':
            self.app.navigate('maintenance')
            return
        dialog = Toplevel(self.app.w)
        dialog.title("Needs attention")
        dialog.transient(self.app.w)
        frame = ttk.Frame(dialog, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Due reviews across all profiles", font=("Segoe UI", 14, "bold")).grid(
            row=0, column=0, columnspan=3, sticky="w")
        notice = "External actions paused. Local review only." if core.is_paused() else "Review only. No requests are sent."
        ttk.Label(frame, text=notice).grid(row=1, column=0, columnspan=3, sticky="w", pady=8)

        def visit(page):
            dialog.destroy()
            if status(core) != 'existing':
                self.app.navigate('maintenance')
                return
            if page == 'delivery':
                self.app.refresh_delivery()
            else:
                self.app.refresh_requests()
            self.app.navigate(page)

        for index, (count, title, detail, page) in enumerate(attention(manual, email), 2):
            ttk.Label(frame, text=f"{title} ({count})").grid(row=index, column=0, sticky="w")
            ttk.Label(frame, text=detail).grid(row=index, column=1, padx=12, pady=10, sticky="w")
            ttk.Button(frame, text="Show these", command=lambda p=page: visit(p)).grid(row=index, column=2)
        if not manual and not email:
            ttk.Label(frame, text="No reviews due.").grid(row=2, column=0, sticky="w")
        ttk.Button(frame, text="All review tasks", command=lambda: (dialog.destroy(), self.app.show_review_queue())).grid(
            row=8, column=0, pady=10, sticky="w")
        ttk.Button(frame, text="Close", command=dialog.destroy).grid(row=8, column=2)
        dialog.bind("<Escape>", lambda event: dialog.destroy())

    def renew_key(self):
        from .auto_email_setup import _renew
        _renew(self.app);self.app.refresh_due()

    def update(self,manual,email):
        from .automation_dashboard import key_alert
        try:alert=key_alert(self.app.core.root)
        except Exception:alert=None  # Unreadable status is shown in the automation dashboard.
        state,a,b,hint,action=snapshot(self.app.core,manual,email,alert)
        for card,text in zip(self.cards,(state,a,b)):
            card.configure(text=text,style='Warning.TLabel' if text=='Paused' or text.isdigit() and int(text) else 'TLabel')
        self.hint.configure(text=hint)
        label,fn={'setup':('Start setup',self.app.show_first_run),
                  'maintenance':('Check storage',lambda:self.app.navigate('maintenance')),
                  'key':('Renew key',self.renew_key),
                  'review':('Needs attention',self.show_attention),
                  'listing':('Add a listing',self.app.add_listing),
                  'profiles':('Choose profile',self.app.identify_profiles)}[action]
        self.next.configure(text=label,command=fn)
