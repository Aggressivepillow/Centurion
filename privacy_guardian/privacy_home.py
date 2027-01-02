"""Aggregate-only home view. No unlocked profiles retained."""
import os
from pathlib import Path
from tkinter import ttk, Toplevel
from . import search_memory
from .first_run import status
from .desktop_layout import More
from .desktop_theme import show_in_row
from .controls import migration_blocked,present,RECOVERY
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


# One plain sentence under the next step: what its button does.
WHY={'setup':'The checklist goes one step at a time and shows what is still missing.',
     'maintenance':'Something about the saved files needs a look first. Nothing was changed.',
     'key':'Daily runs need a key that lasts 30 days. Renewing it takes your passphrase.',
     'review':'These requests are due for a look. Nothing is sent when you open them.',
     'resume':'While paused, Centurion sends nothing and opens no websites. You still approve each request after resuming.',
     'search':'Centurion gathers pages that may be about you, and you tick the ones that are.',
     'profiles':'One list of today\'s jobs, in order: searches, replies, emails, forms and checks.'}

def installable(script,local=None):
    """True for a release folder that has not been installed for this Windows account."""
    local=local or os.environ.get('LOCALAPPDATA')
    if script is None or not local:return False
    installed=Path(local,'Programs','Centurion').resolve()
    return installed not in Path(script).resolve().parents

def searched_long_ago(root):
    try:return search_memory.due(root)
    except Exception:return False  # unreadable storage is reported by the checks above

def snapshot(core,manual,email,alert=None):
    blocked=core.is_paused() or present(core.root,RECOVERY)
    state=status(core)
    if state=='fresh':hint='Welcome. Start here: the checklist walks you through setup.';action='setup'
    elif state!='existing':hint='Check storage before continuing';action='maintenance'
    elif alert:hint=alert;action='key'
    elif manual or email:
        count, label, _, _ = attention(manual, email)[0]
        hint = f"{label} ({count})"
        action = "review"
    elif blocked and not migration_blocked(core.root):
        # A new vault starts paused, and the checklist covers resuming along with whatever else is missing.
        if saved_listings(core.root)==0:hint='Finish setting up';action='setup'
        else:hint='Centurion is paused';action='resume'
    elif saved_listings(core.root)==0:hint='Look for pages about you';action='search'
    elif searched_long_ago(core.root):hint='Do the monthly search for new listings';action='search'
    else:hint='See what needs you today';action='profiles'
    return ('Paused' if blocked else 'Available',str(len(manual)),str(len(email)),hint,action)

class Overview:
    def __init__(self,app):
        from .one_folder import updater_script
        self.app=app;script=updater_script()
        # First on the page and in its own color: the small Update at the top of the window was easy to miss.
        self.update_card=box=ttk.Frame(app.profiles,style='Card.TFrame',padding=12);box.pack(fill='x',padx=4,pady=(0,12))
        line=ttk.Frame(box,style='Card.TFrame',borderwidth=0);line.pack(fill='x')
        words=ttk.Frame(line,style='Card.TFrame',borderwidth=0);words.pack(side='left')
        self.update_title=ttk.Label(words,text='Update Centurion',style='CardTitle.TLabel');self.update_title.pack(anchor='w')
        self.update_text=ttk.Label(words,style='Card.TLabel',wraplength=560,justify='left',
            text='Get the newest version with one click.'+(' You have build '+script.parent.parent.name+'.' if script else ''));self.update_text.pack(anchor='w')
        self.update_now=ttk.Button(line,text='Update now',style='Update.TButton',command=app.check_for_updates);self.update_now.pack(side='right')
        # One card with one button. Everything else on Home is a quieter way to go somewhere by name.
        self.card=card=ttk.Frame(app.profiles,style='Card.TFrame',padding=16);card.pack(fill='x',padx=4,pady=(0,12))
        ttk.Label(card,text='YOUR NEXT STEP',style='CardNote.TLabel').pack(anchor='w')
        self.hint=ttk.Label(card,style='CardTitle.TLabel');self.hint.pack(anchor='w',pady=(4,2))
        self.why=ttk.Label(card,style='Card.TLabel',wraplength=900,justify='left');self.why.pack(anchor='w')
        self.next=ttk.Button(card,style='Primary.TButton');self.next.pack(anchor='w',pady=(12,0))
        self.paused=ttk.Label(app.profiles,style='Warning.TLabel',text='External actions are paused, so nothing is sent or opened. Resume them in Removal plan.')
        self.row=row=ttk.Frame(app.profiles);row.pack(fill='x',pady=(0,6))
        self.today=ttk.Button(row,text="Do today's work",command=app.todays_work)
        self.today.pack(side='left',padx=4)
        # Left to right in the order they are used.
        for n,(text,command) in enumerate((('Search for me',app.search_for_me),('Next steps',app.next_steps),('Emails',app.emails),('Check back',app.check_back))):
            if n:ttk.Label(row,text='→',style='Muted.TLabel').pack(side='left')
            ttk.Button(row,text=text,command=command).pack(side='left',padx=4)
        if installable(script):
            ttk.Button(row,text='Install on this PC',command=app.install_on_this_pc).pack(side='left',padx=4)
        self.more=More(row,(('Setup and automatic runs',(('Setup checklist',app.automatic_email_setup),('Automate everything',lambda:app.automate_everything()),('Options',lambda:app.run_options()),('Autopilot',lambda:app.autopilot()),('Activity',app.automation_dashboard))),
                            ('You',(('Show my details',self.toggle_details),('Records and breaches',app.records_check),('Other places',app.other_places)))))
        self.details=next(b for b in self.more.tools if b.cget('text')=='Show my details')
        self.tools_end=ttk.Label(app.profiles,text='Search for me finds pages about you. Next steps asks those sites to remove you. '
                  'Emails shows what was sent. Check back says when to look.',wraplength=930,justify='left',style='Muted.TLabel')
        self.tools_end.pack(anchor='w',padx=4,pady=(0,10))
        self.profile_tools=[];self.hidden=[]

    def footer(self):
        """Call after the profile tools are built: they stay tucked away until asked for."""
        slaves=self.app.profiles.pack_slaves()
        self.profile_tools=slaves[slaves.index(self.tools_end)+1:]
        self._hide()

    def _hide(self):
        # Everything packed from the first profile row down, including its More tools when open.
        slaves=self.app.profiles.pack_slaves()
        self.hidden=[(w,w.pack_info()) for w in slaves[slaves.index(self.profile_tools[0]):]]
        for w,_ in self.hidden:w.pack_forget()
        self.details.configure(text='Show my details')

    def update_status(self,title,text):
        self.update_title.configure(text=title);self.update_text.configure(text=text);self.app.schedule_fit()

    def toggle_details(self):
        if self.hidden:
            for w,info in self.hidden:w.pack(**{k:v for k,v in info.items() if k!='in'})
            self.hidden=[];self.details.configure(text='Hide my details')
            self.app.scroll_to(self.profile_tools[0])
        else:self._hide()
        self.app.schedule_fit()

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
                self.app.show_all_requests()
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
        state,_,_,hint,action=snapshot(self.app.core,manual,email,alert)
        self.hint.configure(text=hint);self.why.configure(text=WHY[action])
        # A pause matters to every other button, so it is said here unless the next step already is about it.
        if state=='Paused' and action not in ('setup','resume','maintenance'):self.paused.pack(anchor='w',padx=4,pady=(0,10),before=self.row)
        else:self.paused.pack_forget()
        # Offered once: in the card when it is the next step, otherwise first in the row below it.
        show_in_row(self.today,action in ('review','key') or hint.startswith('Do the monthly'))
        label,fn={'setup':('Continue setup' if status(self.app.core)=='existing' else 'Start setup',self.app.show_first_run),
                  'maintenance':('Check storage',lambda:self.app.navigate('maintenance')),
                  'key':('Renew key',self.renew_key),
                  'review':('Needs attention',self.show_attention),
                  'resume':('Resume',lambda:self.app.change_pause(False)),
                  'search':('Start searching',self.app.search_for_me),
                  'profiles':("Do today's work",self.app.todays_work)}[action]
        self.next.configure(text=label,command=fn)
