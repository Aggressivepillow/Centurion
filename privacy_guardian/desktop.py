"""Native local desktop development pilot. All actual requests remain user-assisted."""
import argparse
import sys
from . import __version__, desktop_unlock
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from .desktop_core import DesktopCore,filter_brokers
from .desktop_layout import Choice,Table,readable,when,words
from .operations_web import LABELS
from .outbound import PROCEDURES
from .monitor import write_status,read_status
from .review_queue import queue as review_queue

class App:
    def __init__(self,window,core):
        self.w=window;self.core=core;self.due_signature=()
        self._poll_id=self._fit_id=None
        window.bind('<Destroy>',self._cancel_callbacks,add='+')
        self.monitor_thread=None;self.monitor_stop=None;self.monitor_events=None
        window.title(f'Centurion {__version__} — local development pilot')
        from .desktop_theme import apply
        from .desktop_layout import enlarge,factor,install,main_window,scrollbars_first,wrap_labels
        main_window(window);apply(window);install(window)
        outer=ttk.Frame(window,padding=12);outer.pack(fill='both',expand=True)
        header=ttk.Frame(outer);header.pack(fill='x')
        ttk.Label(header,text='Centurion',font=('Segoe UI',22,'bold')).pack(side='left')
        from .monitoring import configure
        ttk.Button(header,text='Notifications',command=lambda:configure(self)).pack(side='right')
        self.mode=tk.StringVar();self.refresh_mode()
        ttk.Label(outer,textvariable=self.mode).pack(anchor='w',pady=(0,12))
        self.notice=tk.StringVar(value='Loading...')
        ttk.Label(outer,textvariable=self.notice).pack(anchor='w',pady=(0,8))
        nav=ttk.Frame(outer);nav.pack(fill='x',pady=(0,8))
        self.nav_buttons={};self.pages={};self.active_page=None
        self.nav_history=[]
        from .quick_navigation import picker
        ttk.Button(header,text='Jump to   Ctrl+K',command=lambda:picker(self)).pack(side='right',padx=4)
        self.back_button=ttk.Button(header,text='Back',command=self.go_back,state='disabled')
        self.back_button.pack(side='right')
        window.bind('<Control-k>',lambda event:picker(self))
        window.bind('<Alt-Left>',lambda event:self.go_back())
        self.page_title=tk.StringVar()
        content=ttk.Frame(outer);content.pack(fill='both',expand=True)
        ttk.Label(content,textvariable=self.page_title,font=('Segoe UI',16,'bold')).pack(anchor='w',pady=(2,4))
        # Pages scroll vertically when the window is smaller than their content, so no control is squeezed out of view.
        from .desktop_theme import PALETTE
        host=ttk.Frame(content);host.pack(fill='both',expand=True)
        self.page_canvas=tk.Canvas(host,highlightthickness=0,borderwidth=0,background=PALETTE['bg'])
        self.page_scroll=ttk.Scrollbar(host,orient='vertical',command=self.page_canvas.yview)
        self.page_canvas.configure(yscrollcommand=self.page_scroll.set)
        self.page_scroll.pack(side='right',fill='y');self.page_canvas.pack(side='left',fill='both',expand=True)
        self.page_host=ttk.Frame(self.page_canvas)
        self.page_window=self.page_canvas.create_window(0,0,window=self.page_host,anchor='nw')
        self.page_canvas.bind('<Configure>',self.fit_page,add='+');self.page_host.bind('<Configure>',self.fit_page,add='+')
        window.bind_all('<MouseWheel>',self.wheel_page,add='+')
        window.bind_all('<FocusIn>',self.reveal_focus,add='+')
        entries=[('profiles','Home / Identity vault'),('brokers','Broker directory'),('exposures','Exposure review'),('planning','Removal plan'),('requests','Removal tracker'),('delivery','Email requests'),('mailauth','Mailbox authorization'),('privacy_services','Privacy services'),('reports','Reports'),('maintenance','Maintenance')]
        for i,(key,label) in enumerate(entries):
            button=ttk.Button(nav,text=label,style='Nav.TButton',command=lambda k=key:self.navigate(k))
            page=ttk.Frame(self.page_host,padding=8)
            setattr(self,key,page);self.pages[key]=(page,label);self.nav_buttons[key]=button
        nav.bind('<Configure>',lambda event:self.arrange_nav(nav,event.width));self.arrange_nav(nav,0)
        self.navigate('profiles')
        self.build_brokers();self.build_requests();self.build_profiles();self.build_delivery();self.build_exposures();self.build_mailauth();self.build_maintenance();self.build_planning();self.build_reports();self.build_privacy_services()
        from .desktop_theme import flow_rows
        enlarge(window,factor(window));scrollbars_first(outer);wrap_labels(outer)
        for page,_ in self.pages.values():flow_rows(page,self.schedule_fit)
        self.refresh_requests();self.poll()

    def arrange_nav(self,nav,width):
        """Five equal page buttons per row, or fewer when larger text would not fit."""
        buttons=list(self.nav_buttons.values());widest=max(b.winfo_reqwidth() for b in buttons)+4
        per_row=5 if width<=1 else max(2,min(5,width//widest))
        if per_row==getattr(self,'nav_per_row',None):return
        self.nav_per_row=per_row
        for n in range(5):nav.columnconfigure(n,weight=1 if n<per_row else 0,uniform='navigation' if n<per_row else '')
        for n,button in enumerate(buttons):button.grid(row=n//per_row,column=n%per_row,sticky='ew',padx=2,pady=2)

    def _cancel_callbacks(self,event):
        if event.widget is not self.w:return
        if getattr(self,'tray_icon',None):self.tray_icon.close()
        for token in (self._poll_id,self._fit_id,getattr(self,'tray_timer',None)):
            if token is not None:self.w.after_cancel(token)
        self._poll_id=self._fit_id=None

    def go_back(self):
        if self.nav_history and not self.w.grab_current():
            key,position=self.nav_history.pop()
            self.navigate(key,remember=False)
            self.page_canvas.yview_moveto(position)
            self.nav_buttons[key].focus_set()
        return 'break'

    def navigate(self,key,remember=True):
        if key not in self.pages:return
        if remember and self.active_page and self.active_page!=key:
            self.nav_history.append((self.active_page,self.page_canvas.yview()[0]))
            self.nav_history=self.nav_history[-20:]
        self.back_button.configure(state='normal' if self.nav_history else 'disabled')
        if self.active_page:
            self.pages[self.active_page][0].pack_forget()
            self.nav_buttons[self.active_page].configure(style='Nav.TButton')
        page,label=self.pages[key]
        page.pack(fill='both',expand=True)
        self.nav_buttons[key].configure(style='ActiveNav.TButton')
        self.page_title.set(label)
        self.active_page=key
        if hasattr(self,'page_canvas'):self.page_canvas.yview_moveto(0);self.page_host.update_idletasks();self.fit_page()

    def schedule_fit(self):
        if self._fit_id is None:
            def run():
                self._fit_id=None
                if self.page_canvas.winfo_exists():self.fit_page()
            self._fit_id=self.w.after_idle(run)
    def fit_page(self,_event=None):
        canvas=self.page_canvas;need=self.page_host.winfo_reqheight();height=max(need,canvas.winfo_height())
        canvas.itemconfigure(self.page_window,width=canvas.winfo_width(),height=height)
        canvas.configure(scrollregion=(0,0,canvas.winfo_width(),height))
        # Wrapped rows can change the requested height after this pass; settle again if so.
        self.page_host.update_idletasks()
        if self.page_host.winfo_reqheight()!=need:self.schedule_fit()
    def wheel_page(self,event):
        # Scroll the page only when it overflows and the pointer is not over a scrollable table or text box.
        try:
            widget=self.w.winfo_containing(event.x_root,event.y_root)
        except (tk.TclError,KeyError):return
        if widget is None or widget.winfo_toplevel() is not self.w or isinstance(widget,(ttk.Treeview,tk.Text,tk.Listbox)):return
        if self.page_host.winfo_reqheight()<=self.page_canvas.winfo_height():return
        self.page_canvas.yview_scroll(-1 if event.delta>0 else 1,'units')
    def reveal_focus(self,event):
        # Keep the keyboard-focused control visible inside a scrolled page.
        widget=event.widget
        try:
            if not isinstance(widget,tk.Misc) or not str(widget).startswith(str(self.page_host)):return
            top=widget.winfo_rooty()-self.page_host.winfo_rooty();bottom=top+widget.winfo_height()
            view_top=self.page_canvas.canvasy(0);view_bottom=view_top+self.page_canvas.winfo_height()
            total=max(self.page_host.winfo_height(),1)
            if top<view_top:self.page_canvas.yview_moveto(top/total)
            elif bottom>view_bottom:self.page_canvas.yview_moveto(max(0,bottom-self.page_canvas.winfo_height())/total)
        except (tk.TclError,AttributeError):return

    def build_privacy_services(self):
        from .services import CATALOG
        ttk.Label(self.privacy_services,text='Additional privacy workflows',font=('Segoe UI',16,'bold')).pack(anchor='w')
        ttk.Label(self.privacy_services,text='Track search deindexing, website requests, account closure, marketing preferences and breach reviews separately. No automated closure or submission. Select an active self profile to add a case.',wraplength=930).pack(anchor='w',pady=8)
        self.service_choice=tk.StringVar(value='google')
        bar=ttk.Frame(self.privacy_services);bar.pack(fill='x',pady=5)
        Choice(bar,self.service_choice,[s.id for s in CATALOG],{s.id:s.name for s in CATALOG},width=44).pack(side='left',padx=4)
        ttk.Button(bar,text='Add case',command=self.add_service_case).pack(side='left',padx=4)
        ttk.Button(bar,text='List cases',command=lambda:self.with_vault(self.render_service_cases)).pack(side='left',padx=4)
        ttk.Button(bar,text='Review selected',command=self.review_service_case).pack(side='left',padx=4)
        ttk.Button(bar,text='Open official guide',command=self.open_service_guide).pack(side='left',padx=4)
        breachbar=ttk.Frame(self.privacy_services);breachbar.pack(fill='x',pady=5)
        ttk.Button(breachbar,text='Records and breaches',command=self.records_check).pack(side='left',padx=4)
        ttk.Button(breachbar,text='Free email breach check',command=lambda:self.open_breach_guide('email_check')).pack(side='left',padx=4)
        ttk.Button(breachbar,text='Free breach notifications',command=lambda:self.open_breach_guide('notifications')).pack(side='left',padx=4)
        ttk.Button(breachbar,text='Check one password',command=self.check_password_breach).pack(side='left',padx=4)
        ttk.Button(breachbar,text='Breach remediation',command=self.breach_remediation).pack(side='left',padx=4)
        phonebar=ttk.Frame(self.privacy_services);phonebar.pack(fill='x',pady=5)
        ttk.Button(phonebar,text='Phone privacy / Do Not Call',command=self.phone_privacy).pack(side='left',padx=4)
        ttk.Button(phonebar,text='Account cleanup',command=self.account_cleanup).pack(side='left',padx=4)
        ttk.Button(phonebar,text='Photo check',command=self.photo_check).pack(side='left',padx=4)
        ttk.Button(phonebar,text='Prevention checklist',command=self.prevention_checklist).pack(side='left',padx=4)
        self.st=self.tree(self.privacy_services,[('Service',340),('State',260),('Next review UTC',160),('Due',80)])
    def prevention_checklist(self):
        profile=self.selected(self.pt)
        if not profile:return messagebox.showinfo('Prevention checklist','Select your active self profile first.')
        def show(v):
            from . import prevention_checklist as prevention
            from .services import service
            dialog=tk.Toplevel(self.w);dialog.title('Privacy prevention checklist');dialog.geometry('1100x660')
            ttk.Label(dialog,text='Choose applicable items for yourself. Not tracked does not mean unprotected; recorded review does not establish safety. These are local reminders, not automatic settings changes. Phone privacy, account cleanup and eligibility-limited services have separate workbenches.',wraplength=1040).pack(anchor='w',padx=10,pady=8)
            summary=tk.StringVar();ttk.Label(dialog,textvariable=summary).pack(anchor='w',padx=10)
            tree=self.tree(dialog,[('Category',170),('Review item',320),('Status',170),('Next review UTC',160),('Guide',110)])
            indexed={};detail=tk.StringVar(value='Select a review item.')
            ttk.Label(dialog,textvariable=detail,wraplength=1040).pack(anchor='w',padx=10,pady=8)
            def refresh():
                current=self.selected(tree);indexed.clear();tree.delete(*tree.get_children());summary.set('Unavailable');detail.set('Select a review item.')
                try:
                    result=prevention.snapshot(self.core.root,v,profile)
                    for r in result['rows']:
                        k=r['service_id'];indexed[k]=r
                        tree.insert('','end',iid=k,values=(r['group'],r['name'],r['status'].replace('_',' '),r['next_review'] or '—','Current' if r['guide_current'] else 'Revalidate'))
                    if current in indexed:tree.selection_set(current);select()
                    summary.set(' | '.join(words(k)+': '+str(n) for k,n in result['counts'].items()))
                except Exception:messagebox.showerror('Prevention checklist','Local records or authorization unavailable.',parent=dialog)
            def select(event=None):
                r=indexed.get(self.selected(tree))
                if not r:return
                item=service(r['service_id']);detail.set(item.instruction+'\n'+item.verification)
            tree.bind('<<TreeviewSelect>>',select)
            def act(kind):
                r=indexed.get(self.chosen(tree,'an item'))
                if not r:return
                item=service(r['service_id'])
                try:
                    if kind=='enroll':
                        if not messagebox.askyesno('Track review',item.instruction+'\n\nConfirm this concerns your own information and you reviewed applicable consequences?',parent=dialog):return
                        prevention.enroll(self.core.root,v,profile,r,confirmed=True,consequences_reviewed=True)
                    elif kind=='guide':
                        if not messagebox.askyesno('Official guide','Open the fixed reviewed public guide? No personal profile fields included.',parent=dialog):return
                        prevention.guide(self.core.root,v,profile,r,confirmed=True)
                    else:
                        if not messagebox.askyesno('Record actual review',item.verification+'\n\n'+('Confirm you actually observed the described outcome?' if kind=='observed' else 'Confirm this item needs further review?'),parent=dialog):return
                        prevention.record(self.core.root,v,profile,r,observed=kind=='observed',attested=True)
                    refresh()
                except Exception:messagebox.showerror('Prevention checklist','Action unavailable or case changed; refresh.',parent=dialog)
            bar=ttk.Frame(dialog);bar.pack(fill='x',pady=5)
            for label,kind in [('Track item','enroll'),('Official guide','guide'),('Record actual review','observed'),('Needs review','required')]:
                ttk.Button(bar,text=label,command=lambda k=kind:act(k)).pack(side='left',padx=4)
            ttk.Button(bar,text='Refresh',command=refresh).pack(side='left',padx=4)
            ttk.Button(bar,text='Close',command=dialog.destroy).pack(side='right',padx=4)
            refresh();dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
        self.with_vault(show)
    def breach_remediation(self):
        profile=self.selected(self.pt)
        if not profile:return messagebox.showinfo('Breach remediation','Select your active self profile first.')
        def show(v):
            from . import breach_remediation as remediation
            dialog=tk.Toplevel(self.w);dialog.title('Breach remediation — selected profile');dialog.geometry('1100x660')
            ttk.Label(dialog,text='Track reported exposure and remediation on your own accounts. Enter only a provider hostname; never paste a password, message, breach dataset, account ID or recovery link. Verify notices through independently trusted channels, not links in an unsolicited message. No provider contact or breach verification is performed here.',wraplength=1040).pack(anchor='w',padx=10,pady=8)
            summary=tk.StringVar()
            ttk.Label(dialog,textvariable=summary).pack(anchor='w',padx=10)
            tree=self.tree(dialog,[('Provider host',240),('Case state',200),('Pending steps',120),('Review UTC',230),('Due',70)])
            indexed={}
            checklist=tk.StringVar(value='Select a case to review steps.')
            ttk.Label(dialog,textvariable=checklist,wraplength=1040).pack(anchor='w',padx=10,pady=8)
            def refresh():
                indexed.clear();tree.delete(*tree.get_children());summary.set('Unavailable');checklist.set('Select a case to review steps.')
                try:
                    report=remediation.snapshot(self.core.root,v,profile)
                    for n,row in enumerate(report['rows']):
                        k=str(n);indexed[k]=row
                        tree.insert('','end',iid=k,values=(row['host'],row['state'].replace('_',' '),row['pending'],row['next_review'] or '—','Yes' if row['due'] else 'No'))
                    summary.set(f"{report['tracked']} reported cases | {report['pending_cases']} with pending steps | {report['due_cases']} due case reviews")
                except Exception:messagebox.showerror('Breach remediation','Local records or authorization unavailable.',parent=dialog)
            def select(event=None):
                row=indexed.get(self.selected(tree))
                checklist.set('\n'.join(remediation.STEPS[k]+': '+words(val['status']) for k,val in row['steps'].items()) if row else 'Select a case to review steps.')
            tree.bind('<<TreeviewSelect>>',select)
            def add():
                host=simpledialog.askstring('Affected provider','Provider hostname only, e.g. example.com. Do not enter personal data.',parent=dialog)
                if not host:return
                if not messagebox.askyesno('Reported exposure','Confirm this is your own reported or suspected exposure. Create or locate a local case? This does not verify a breach.',parent=dialog):return
                try:
                    r=remediation.add(self.core.root,v,profile,host,confirmed=True)
                    refresh();messagebox.showinfo('Breach remediation',words(r['status']),parent=dialog)
                except Exception:messagebox.showerror('Breach remediation','Intake rejected.',parent=dialog)
            step=tk.StringVar(value='notice_review');status=tk.StringVar(value='pending')
            bar=ttk.Frame(dialog);bar.pack(fill='x',pady=6)
            Choice(bar,step,remediation.STEPS,remediation.STEPS,width=60).pack(side='left',padx=4)
            Choice(bar,status,remediation.STATUSES,width=16).pack(side='left',padx=4)
            def record():
                row=indexed.get(self.chosen(tree,'a case'))
                if not row:return
                if not messagebox.askyesno('Attest step',remediation.STEPS[step.get()]+'\n\nConfirm the selected status reflects your actual review. Not applicable requires your own assessment. Pending reopens the step.',parent=dialog):return
                try:
                    remediation.record(self.core.root,v,profile,row,step.get(),status.get(),attested=True)
                    refresh();select()
                except Exception:messagebox.showerror('Breach remediation','Step rejected or record changed; refresh.',parent=dialog)
            ttk.Button(bar,text='Record step',command=record).pack(side='left',padx=4)
            ttk.Button(bar,text='Add provider',command=add).pack(side='left',padx=4)
            ttk.Button(bar,text='Refresh',command=refresh).pack(side='left',padx=4)
            ttk.Button(bar,text='Close',command=dialog.destroy).pack(side='right',padx=4)
            refresh();dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
        self.with_vault(show)
    def account_cleanup(self):
        def show(v):
            from . import account_cleanup as cleanup
            from .first_listing import own_profile
            profile=own_profile(self,v,'Account cleanup')
            if profile is None:return
            dialog=tk.Toplevel(self.w);dialog.title('Account cleanup — selected profile');dialog.geometry('1040x680')
            ttk.Label(dialog,text='Track accounts you no longer need. Review your saved logins, account settings or your own registration emails manually. Enter only a provider hostname, not usernames, passwords, account IDs, recovery links or message contents. Find my accounts searches for your usernames after you approve it. Nothing is closed for you.',wraplength=980).pack(anchor='w',padx=10,pady=8)
            checklist='\n'.join('• '+x for x in cleanup.CHECKLIST)
            ttk.Label(dialog,text=checklist,wraplength=980).pack(anchor='w',padx=10,pady=5)
            status=tk.StringVar()
            ttk.Label(dialog,textvariable=status).pack(anchor='w',padx=10,pady=5)
            tree=self.tree(dialog,[('Provider host',330),('State',245),('Review UTC',160),('Due',60),('Same-host cases',130)])
            indexed={}
            def refresh():
                indexed.clear();tree.delete(*tree.get_children());status.set('Unavailable')
                try:
                    data=cleanup.snapshot(self.core.root,v,profile)
                    for n,row in enumerate(data['rows']):
                        key=str(n);indexed[key]=row
                        tree.insert('','end',iid=key,values=(row['host'],row['state'].replace('_',' '),row['next_review'] or '—','Yes' if row['due'] else 'No',row['same_host_cases']))
                    status.set(f"{len(data['rows'])} tracked account cases / {data['due_rows']} due. Closure claims are not proof of deletion.")
                except Exception:messagebox.showerror('Account cleanup','Local authorization or case data unavailable.',parent=dialog)
            def add():
                host=simpledialog.askstring('Provider hostname','Public hostname only, such as example.com. No account identifier or link.',parent=dialog)
                if not host:return
                if not messagebox.askyesno('Ownership and consequences','Confirm this is your own account and you reviewed each applicable checklist item. Create or locate a planned local case?',parent=dialog):return
                try:
                    result=cleanup.add(self.core.root,v,profile,host,confirmed=True,consequences_reviewed=True)
                    refresh();messagebox.showinfo('Account cleanup',words(result['status'])+'. No account action performed.',parent=dialog)
                except Exception:messagebox.showerror('Account cleanup','Intake rejected; check hostname and authorization.',parent=dialog)
            def add_many():
                raw=simpledialog.askstring('Bulk provider intake','Enter up to 50 comma-separated provider hostnames only. No usernames, passwords, URLs or account identifiers.',parent=dialog)
                if not raw:return
                hosts=[h.strip() for h in raw.split(',')]
                try:
                    preview=cleanup.preview_batch(self.core.root,v,profile,hosts)
                    lines='\n'.join(r['host']+' — '+words(r['status']) for r in preview['rows'])
                    if not preview['new_count']:
                        messagebox.showinfo('Bulk preview','No new providers. Existing cases unchanged.\n\n'+lines,parent=dialog);return
                    if not messagebox.askyesno('Approve bulk intake',lines+'\n\nCreate '+str(preview['new_count'])+' planned local cases? Confirm each provider concerns your own account and you reviewed the closure consequences. No account action occurs.',parent=dialog):return
                    result=cleanup.add_batch(self.core.root,v,profile,hosts,preview,confirmed=True,consequences_reviewed=True)
                    refresh();messagebox.showinfo('Bulk intake',str(result['created'])+' planned cases created; existing cases unchanged.',parent=dialog)
                except Exception:messagebox.showerror('Bulk intake','Batch rejected. Check hostnames and current authorization; refresh the preview.',parent=dialog)
            choice=tk.StringVar(value='')
            bar=ttk.Frame(dialog);bar.pack(fill='x',pady=8)
            box=Choice(bar,choice,width=28);box.pack(side='left',padx=5)
            def selected(event=None):
                row=indexed.get(self.selected(tree))
                box.set_values(row['actions'] if row else ())
                choice.set('')
            tree.bind('<<TreeviewSelect>>',selected)
            def record():
                row=indexed.get(self.chosen(tree,'an account'));state=choice.get()
                if not row:return
                if not state:return messagebox.showinfo('Account cleanup','Choose the actual outcome in the list first.',parent=dialog)
                if not messagebox.askyesno('Actual outcome','Confirm this outcome actually occurred for the selected account case and you reviewed the applicable consequences. A provider claim is not proof of backend deletion.',parent=dialog):return
                try:
                    cleanup.record(self.core.root,v,profile,row,state,attested=True,consequences_reviewed=True)
                    refresh();selected()
                except Exception:messagebox.showerror('Account cleanup','Outcome rejected or record changed; refresh.',parent=dialog)
            ttk.Button(bar,text='Record actual outcome',command=record).pack(side='left',padx=5)
            ttk.Button(bar,text='Add provider',command=add).pack(side='left',padx=5)
            ttk.Button(bar,text='Bulk add',command=add_many).pack(side='left',padx=5)
            from .account_import import dialog as import_accounts
            from .account_links import open_page
            from .account_tools import dialog as find_accounts
            def delete_page():
                row=indexed.get(self.chosen(tree,'an account'))
                if row:
                    text=open_page(self,row['host'],dialog)
                    if text:messagebox.showinfo('Account cleanup',text,parent=dialog)
            more=ttk.Frame(dialog);more.pack(fill='x',pady=(0,8))
            ttk.Button(more,text='Find my accounts',command=lambda:find_accounts(self,v,profile,dialog,refresh)).pack(side='left',padx=5)
            ttk.Button(more,text='Open deletion page',command=delete_page).pack(side='left',padx=5)
            ttk.Button(bar,text='Import list',command=lambda:import_accounts(self,v,profile,dialog,refresh)).pack(side='left',padx=5)
            ttk.Button(bar,text='Refresh',command=refresh).pack(side='left',padx=5)
            ttk.Button(bar,text='Close',command=dialog.destroy).pack(side='right',padx=5)
            dialog.transient(self.w);dialog.grab_set();refresh();self.w.wait_window(dialog)
        self.with_vault(show)
    def phone_privacy(self):
        from . import phone_privacy as phone
        profile=self.selected(self.pt)
        def show(v):
            dialog=tk.Toplevel(self.w);dialog.title('Phone privacy — Do Not Call');dialog.geometry('1050x660')
            ttk.Label(dialog,text='Free federal registration: use DoNotCall.gov or call 1-888-382-1222 from the number to enroll. Confirm the online email link within 72 hours. Federal enrollment does not normally expire. Allow up to 31 days for sales-call lists to update. Pennsylvania has a separate quarterly list; call 1-888-777-3406 from the number or use the state website. Registries do not block illegal calls.',wraplength=990).pack(anchor='w',padx=10,pady=8)
            def visit(kind):
                if messagebox.askyesno('Official site','Open the fixed public page? No phone number or other profile data is included in the URL. Enter your own details only if needed.',parent=dialog):
                    try:phone.open_guide(self.core.root,kind,confirmed=True)
                    except Exception:messagebox.showerror('Phone privacy','Visit rejected or unavailable.',parent=dialog)
            for buttons in ((('Federal register / verify / report','federal'),('PA register','pennsylvania'),('PA verify','pa_verify'),('PA complaint','pa_complaint')),(('FCC unwanted calls / texts','fcc'),('FTC fraud report','fraud'),('FTC blocking guide','filter')),(('Spam texts / 7726','texts'),('iPhone call screening','iphone'),('Verizon Call Filter','verizon'))):
                bar=ttk.Frame(dialog);bar.pack(fill='x',pady=3)
                for label,kind in buttons:ttk.Button(bar,text=label,command=lambda k=kind:visit(k)).pack(side='left',padx=4)
            ttk.Label(dialog,text='Optional encrypted checklist for the selected self profile. Only the last four digits are displayed. Recheck dates are local reminders, not official expiration dates. No registration, report, call or text is sent by this app.',wraplength=990).pack(anchor='w',padx=10,pady=8)
            tree=self.tree(dialog,[('Phone ending',130),('Registry',160),('Reported status',240),('Next check UTC',250),('Due',70)])
            displayed={}
            def refresh():
                tree.delete(*tree.get_children());displayed.clear()
                if not profile:return
                try:
                    for n,row in enumerate(phone.rows(v,profile)):
                        key=str(n);displayed[key]=row
                        tree.insert('','end',iid=key,values=('•••'+row['phone'][-4:],row['registry'],row['state'],row['next_check'] or '—','Yes' if row['due'] else 'No'))
                except (ValueError,KeyError):messagebox.showinfo('Phone privacy','Local tracking needs an active self profile. Guides remain available.',parent=dialog)
            state=tk.StringVar(value='review_required')
            def record():
                key=self.chosen(tree,'a phone number')
                if key not in displayed:return
                row=displayed[key]
                if not messagebox.askyesno('Record actual status','Confirm the selected number and registry status accurately reflect your own completed check or action. Confirmation is not independently verified.',parent=dialog):return
                try:phone.record(v,profile,row['phone'],row['registry'],state.get(),attested=True);refresh()
                except Exception:messagebox.showerror('Phone privacy','Status rejected.',parent=dialog)
            def clear():
                if profile and messagebox.askyesno('Clear local checklist','Delete the selected profile’s local phone privacy records? Existing backups may retain them. This does not unregister any number.',parent=dialog):
                    try:phone.clear(v,profile,confirmed=True);refresh()
                    except Exception:messagebox.showerror('Phone privacy','Clear rejected.',parent=dialog)
            bar=ttk.Frame(dialog);bar.pack(fill='x',pady=6)
            Choice(bar,state,phone.STATES,width=24).pack(side='left',padx=4)
            ttk.Button(bar,text='Record actual status',command=record).pack(side='left',padx=4)
            ttk.Button(bar,text='Clear local checklist',command=clear).pack(side='left',padx=4)
            ttk.Button(bar,text='Close',command=dialog.destroy).pack(side='right',padx=4)
            refresh();dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
        if profile:self.with_vault(show)
        else:show(None)
    def open_breach_guide(self,kind):
        if not messagebox.askyesno('Have I Been Pwned','Open the official provider website? Enter only your own email address there. Notification enrollment requires email verification and the provider stores the address. No profile data is sent by Centurion.'):return
        try:
            from .breach import open_guide
            open_guide(self.core.root,kind,confirmed=True)
        except Exception:messagebox.showerror('Breach assistance','Official site handoff rejected or unavailable.')
    def check_password_breach(self):
        if not messagebox.askyesno('Optional password exposure check','Check one of your own passwords using Have I Been Pwned? The application sends only the first five SHA-1 hash characters over TLS, not the password or complete hash. No password, hash or result is saved. Use a trusted computer. A negative result does not mean a password is safe.'):return
        secret=self.ask_secret('Password to check (not your vault passphrase)')
        if not secret:return
        try:
            from .breach import assess
            r=assess(self.core.root,secret,confirmed=True)
            if r['status']=='known_exposed_password':
                messagebox.showwarning('Known exposed password','This password appears in the HIBP corpus. Replace it wherever used with a unique generated password, and enable MFA. This does not identify a breached account.')
            else:messagebox.showinfo('Password check','No match in the returned range. This does not prove the password is safe or an account is uncompromised.')
        except Exception:messagebox.showerror('Password check','Check rejected or unavailable. No password details logged.')
        finally:del secret
    def service_name(self,service_id):
        from .services import service
        try:return service(service_id).name
        except (ValueError,KeyError):return service_id or 'Unavailable'
    def render_service_cases(self,v):
        from .service_cases import ServiceCases
        self.st.delete(*self.st.get_children())
        for r in ServiceCases(self.core.root,v).list():
            self.st.insert('','end',iid=r['id'],values=(self.service_name(r['service_id']),r['state'],r['next_review'] or '—','Yes' if r['due'] else 'No'))
    def add_service_case(self):
        from .services import service
        profile=self.selected(self.pt)
        if not profile:return messagebox.showinfo('Privacy service','Select an active self profile first.')
        item=service(self.service_choice.get())
        if not messagebox.askyesno('Privacy service',item.instruction+'\n\nConfirm this concerns your own information/account and you reviewed the consequences?'):return
        if item.id=='california-drop' and not messagebox.askyesno('California eligibility','Confirm you are currently an eligible California resident and will complete verification only on the official state site. If unsure, cancel and review CalPrivacy guidance separately.'):return
        from .service_cases import FIXED_TARGETS
        url=FIXED_TARGETS.get(item.id) or self.ask_secret('Provider or source HTTPS URL (no query, fragment, credentials or secret links)')
        if not url:return
        def add(v):
            from .service_cases import ServiceCases
            ServiceCases(self.core.root,v).add(profile,item.id,url,confirmed=True,consequences_reviewed=True)
            self.render_service_cases(v)
        self.with_vault(add)
    def review_service_case(self):
        i=self.chosen(self.st,'a case')
        if not i:return
        def run(v):
            from .service_cases import ServiceCases,OUTCOMES
            from .services import service
            ledger=ServiceCases(self.core.root,v);data=ledger.get(i);item=service(data['service_id'])
            state=self.choose_code('Review actual outcome',item.name+'\n\n'+item.verification+'\n\nCurrent state: '+words(data['state'])+'. Choose what actually happened:',('submitted','provider_claimed',OUTCOMES[item.scope],'review_required','recurrence'))
            if state and messagebox.askyesno('Attest outcome','Confirm this specific outcome actually occurred: '+words(state)+'. It does not establish backend deletion.'):
                ledger.record(i,state,attested=True);self.render_service_cases(v)
        self.with_vault(run)
    def open_service_guide(self):
        i=self.chosen(self.st,'a case')
        if not i:return
        if not messagebox.askyesno('Official guide','Open the reviewed fixed official guidance page? No saved target or profile data is sent by the app.'):return
        def run(v):
            from .service_cases import ServiceCases
            ServiceCases(self.core.root,v).guide(i,confirmed=True)
        self.with_vault(run)
    def monthly_report(self):
        from .monthly_summary import export
        profile=self.selected(self.pt)
        if not profile:return messagebox.showinfo('Monthly report','Select a self profile in Identity vault.')
        if not messagebox.askyesno('Monthly report','Save local activity counts outside the vault and repository? Keep this report private.'):return
        path=filedialog.asksaveasfilename(parent=self.w,defaultextension='.html',filetypes=[('Monthly report','*.html')])
        if path:
            def save(v):
                try:export(self.core,v,profile,path,confirmed=True)
                except Exception:return messagebox.showerror('Monthly report','Use a current self profile and a new file outside the vault.')
                messagebox.showinfo('Monthly report','Saved a printable HTML report.')
            self.with_vault(save)

    def build_reports(self):
        ttk.Label(self.reports,text='Local operational report',font=('Segoe UI',16,'bold')).pack(anchor='w')
        ttk.Label(self.reports,text='Actual tracked records, not synthetic demo data. Operator observations and broker claims are not verified deletion. Unlock to view aggregate counts.',wraplength=930).pack(anchor='w',pady=8)
        bar=ttk.Frame(self.reports);bar.pack(fill='x',pady=6)
        ttk.Button(bar,text='Automation dashboard',command=self.automation_dashboard).pack(side='left',padx=4)
        from .action_inbox import panel
        ttk.Button(bar,text='Action inbox',command=lambda:self.with_vault(lambda v:panel(self,v))).pack(side='left',padx=4)
        ttk.Button(bar,text='Refresh report',command=self.refresh_report).pack(side='left',padx=4)
        ttk.Button(bar,text='Profile dashboard',command=self.selected_profile_report).pack(side='left',padx=4)
        ttk.Button(bar,text='Privacy priorities',command=self.show_privacy_priorities).pack(side='left',padx=4)
        ttk.Button(bar,text='Exposure timeline',command=self.exposure_timeline).pack(side='left',padx=4)
        ttk.Button(bar,text='Export aggregate JSON',command=self.export_report).pack(side='left',padx=4)
        ttk.Button(bar,text='Export monthly progress',command=self.monthly_report).pack(side='left',padx=4)
        ttk.Button(bar,text='Clear report',command=self.clear_report).pack(side='left',padx=4)
        self.report_summary=tk.StringVar(value='Locked — report not loaded.')
        ttk.Label(self.reports,textvariable=self.report_summary,wraplength=930).pack(anchor='w',pady=8)
        self.report_tree=self.tree(self.reports,[('Category',220),('Metric',510),('Count',100)])
    def automatic_email_setup(self):
        from .auto_email_setup import open_setup
        open_setup(self)
    def automation_dashboard(self):
        """Phase 5: one screen with what ran, what waits on you, and what is due next."""
        def show(v):
            from .automation_dashboard import summary
            d=tk.Toplevel(self.w);d.title('Automation dashboard');d.geometry('1000x760');d.transient(self.w)
            note=tk.StringVar(value='Loading...')
            ttk.Label(d,textvariable=note,wraplength=950).pack(anchor='w',padx=10,pady=6)
            frames=[]
            for title,cols in (('What ran',[('Job',190),('On',50),('Last run (UTC)',150),('Result',540)]),
                               ('Waiting on you',[('What',330),('Why',380),('Where',220)]),
                               ('Due in the next 14 days',[('When (UTC)',200),('Who',200),('What',330),('Where',200)])):
                f=ttk.LabelFrame(d,text=title,padding=6);f.pack(fill='both',expand=True,padx=10,pady=4)
                frames.append(self.tree(f,cols))
            ran,wait,due=frames
            def refresh():
                for t in frames:t.delete(*t.get_children())
                try:data=summary(self.core.root,v,self.core)
                except Exception:
                    note.set('Dashboard unavailable: local records changed or are locked.');return
                note.set(data['note'])
                for r in data['ran']:
                    ran.insert('','end',values=(r['job'],'Yes' if r['on'] else 'No',(r['last_run'] or '—')[:16].replace('T',' '),r['result']+(' (late)' if r['late'] else '')))
                for r in data['waiting']:wait.insert('','end',values=(r['what'],r['why'],r['where']))
                if not data['waiting']:wait.insert('','end',values=('Nothing right now','',''))
                for r in data['due']:due.insert('','end',values=(r['when'][:16].replace('T',' ')+(' overdue' if r['overdue'] else ''),r['who'],r['what'],r['where']))
                if not data['due']:due.insert('','end',values=('Nothing due','','',''))
            bar=ttk.Frame(d);bar.pack(fill='x',padx=10,pady=6)
            ttk.Button(bar,text='Refresh',command=refresh).pack(side='left',padx=4)
            def go(action):
                d.destroy()
                action()
            for title,action in [('Automatic email setup',self.automatic_email_setup),('Inbox queue',self.automatic_inbox_handling),('Returning listings',self.monthly_rechecks),('Due follow-ups',self.show_review_queue)]:
                ttk.Button(bar,text=title,command=lambda fn=action:go(fn)).pack(side='left',padx=4)
            ttk.Button(bar,text='Close',command=d.destroy).pack(side='left',padx=4)
            refresh();d.grab_set();self.w.wait_window(d)
        self.with_vault(show)
    def exposure_timeline(self):
        profile=self.selected(self.pt)
        if not profile:return messagebox.showinfo('Exposure timeline','Select your active self profile first.')
        def show(v):
            from .exposure_timeline import snapshot
            dialog=tk.Toplevel(self.w);dialog.title('Personal exposure timeline');dialog.geometry('1080x620')
            ttk.Label(dialog,text='Retained local evidence only. No results is not absence, and a provider completion claim is not verified deletion. Email history is local metadata, not independently authenticated evidence. No URLs, contact details or record IDs are displayed.',wraplength=1020).pack(anchor='w',padx=10,pady=8)
            bar=ttk.Frame(dialog);bar.pack(fill='x',pady=5)
            days=tk.StringVar(value='90')
            ttk.Combobox(bar,textvariable=days,values=('30','90','365'),state='readonly',width=8).pack(side='left',padx=5)
            ttk.Label(bar,text='Days of retained history').pack(side='left')
            summary=tk.StringVar()
            ttk.Label(dialog,textvariable=summary,wraplength=1020).pack(anchor='w',padx=10,pady=6)
            tree=self.tree(dialog,[('UTC',255),('Event type',160),('Provider',225),('Outcome',240),('Source',180)])
            def refresh():
                tree.delete(*tree.get_children());summary.set('Unavailable')
                try:
                    data=snapshot(self.core.root,v,self.core.registry,self.core.delivery,profile,days=int(days.get()))
                    for row in data['rows']:
                        tree.insert('','end',values=(row['at'],row['kind'].replace('_',' '),row['provider'],row['outcome'].replace('_',' '),row['source']))
                    summary.set(f"{data['total_events']} retained events in window; {data['display_omitted']} beyond display limit; {data['legacy_unbound_omitted']} legacy unbound omitted; {data['older_watch_events_dropped']} older watch events dropped; {data['future_events_omitted']} future events omitted. Coverage unknown.")
                except Exception:messagebox.showerror('Exposure timeline','History unavailable or authorization changed.',parent=dialog)
            ttk.Button(bar,text='Refresh',command=refresh).pack(side='left',padx=5)
            ttk.Button(bar,text='Close',command=dialog.destroy).pack(side='right',padx=5)
            refresh();dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
        self.with_vault(show)
    def show_privacy_priorities(self):
        i=self.selected(self.pt)
        if not i:return messagebox.showinfo('Privacy priorities','Select your profile in Identity vault first.')
        def show(v):
            from .profile_report import report
            from .risk_triage import prioritize
            data=prioritize(report(self.core.root,v,i,self.core.delivery))
            dialog=tk.Toplevel(self.w);dialog.title('Privacy priorities');dialog.geometry('1060x550')
            ttk.Label(dialog,text=data['headline'],font=('Segoe UI',14,'bold'),wraplength=940).pack(anchor='w',padx=10,pady=8)
            ttk.Label(dialog,text='Local triage only. Priority points rank tracked work, not probability of identity theft or percentage of data removed. Unknown coverage remains unknown. Counts may overlap.',wraplength=940).pack(anchor='w',padx=10,pady=5)
            tree=self.tree(dialog,[('Priority',90),('Issue',240),('Count',80),('Points',80),('Suggested next action',490)])
            for row in data['items']:
                tree.insert('','end',values=(row['priority'],row['label'],row['count'],row['points'],row['action']))
            ttk.Button(dialog,text='Close',command=dialog.destroy).pack(pady=6)
            dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
        self.with_vault(show)
    def selected_profile_report(self):
        profile=self.selected(self.pt)
        if not profile:return messagebox.showinfo('Profile dashboard','Select a profile in Identity vault first.')
        def show(v):
            from .profile_dashboard import snapshot
            dialog=tk.Toplevel(self.w);dialog.title('Privacy dashboard — selected profile');dialog.geometry('1100x690')
            header=tk.StringVar(value='Loading local dashboard...')
            ttk.Label(dialog,textvariable=header,font=('Segoe UI',13,'bold'),wraplength=1040).pack(anchor='w',padx=10,pady=8)
            ttk.Label(dialog,text='Tracked records only. Counts may overlap. No independent backend deletion proof, overall privacy score or guarantee of coverage. Legacy unattributed requests are excluded.',wraplength=1040).pack(anchor='w',padx=10,pady=4)
            cards=ttk.Frame(dialog);cards.pack(fill='x',padx=10,pady=6)
            metrics=[]
            for n in range(4):
                cards.columnconfigure(n,weight=1)
                panel=ttk.LabelFrame(cards,text='Not loaded',padding=10);panel.grid(row=0,column=n,sticky='nsew',padx=3)
                value=tk.StringVar(value='—')
                ttk.Label(panel,textvariable=value,font=('Segoe UI',22,'bold')).pack()
                metrics.append((panel,value))
            notebook=ttk.Notebook(dialog);notebook.pack(fill='both',expand=True,padx=10,pady=6)
            overview=ttk.Frame(notebook);actions=ttk.Frame(notebook);counts=ttk.Frame(notebook)
            notebook.add(overview,text='Progress overview');notebook.add(actions,text='What needs attention');notebook.add(counts,text='Detailed statistics')
            score=tk.StringVar()
            ttk.Label(overview,textvariable=score,font=('Segoe UI',13,'bold'),wraplength=970).pack(anchor='w',padx=8,pady=6)
            links=ttk.Frame(overview);links.pack(fill='x',padx=6)
            def jump(index):notebook.select(index)
            for label,index in [('Review actions',1),('90-day trend',3),('Upcoming checks',4)]:
                ttk.Button(links,text=label,command=lambda i=index:jump(i)).pack(side='left',padx=3)
            ttk.Label(overview,text='Each count has its own local denominator. Rows overlap across trackers; do not sum them or interpret them as a removal percentage.',wraplength=1010).pack(anchor='w',padx=6,pady=5)
            progress=self.tree(overview,[('Area',155),('Tracked metric',260),('Count',70),('Local total',90),('Interpretation',460)])
            tree=self.tree(actions,[('Priority',100),('Issue',330),('Count',70),('Suggested next action',530)])
            detail=self.tree(counts,[('Category',280),('Metric',580),('Count',100)])
            from .profile_progress import progress as build_progress,draw
            activity=ttk.Frame(notebook);by_broker=ttk.Frame(notebook);timeline=ttk.Frame(notebook)
            notebook.add(activity,text='90-day activity');notebook.add(by_broker,text='Brokers and deadlines');notebook.add(timeline,text='Timeline')
            scope=tk.StringVar()
            ttk.Label(activity,textvariable=scope,wraplength=930).pack(anchor='w',padx=10,pady=4)
            chart=tk.Canvas(activity,height=208,bg='#24252d',highlightthickness=0)
            chart.pack(fill='both',expand=True,padx=10)
            ttk.Label(activity,text='Events per 15 days, grouped by start date (UTC). Zero means no matching retained events. Claims include provider and adult reports.',wraplength=950).pack(side='bottom',before=chart,anchor='w',padx=10,pady=5)
            chart_data=[None]
            chart.bind('<Configure>',lambda e:draw(chart,chart_data[0]))
            ttk.Label(by_broker,text='Next local review, earliest first. A completion claim is separate from a listing observation.').pack(anchor='w',padx=6,pady=4)
            broker_rows=self.tree(by_broker,[('Review date',155),('Broker',260),('Source',155),('Current status',365)])
            outcomes_tab=ttk.Frame(notebook);notebook.add(outcomes_tab,text='Outcomes')
            ttk.Label(outcomes_tab,text='Linked claims for this self profile. Ranked by repeated observed absence, adjusted for small samples. Rate = repeated / claimed listings. Pending includes overdue checks. No proof of backend deletion.',wraplength=940).pack(anchor='w',padx=8,pady=6)
            ranked=self.tree(outcomes_tab,[('Broker',245),('Claimed listings',120),('Repeated',100),('Single',90),('Present',95),('Pending',95),('Rate',75)])
            events=self.tree(timeline,[('UTC',160),('Broker',250),('Source',175),('Activity',360)])
            def clear():
                chart_data[0]=None;draw(chart,None);scope.set('');score.set('')
                broker_rows.delete(*broker_rows.get_children());events.delete(*events.get_children())
                ranked.delete(*ranked.get_children())
                for panel,value in metrics:panel.configure(text='Unavailable');value.set('—')
                for t in (tree,detail,progress):t.delete(*t.get_children())
            from .consent_overview import status as consent_status
            permission=[None]
            def refresh():
                clear()
                try:
                    permission[0]=consent_status(v,profile)
                    data=snapshot(self.core.root,v,self.core.registry,self.core.delivery,profile)
                    report=build_progress(self.core,v,profile)
                    chart_data[0]=report;draw(chart,report);score.set(report['score'])
                    scope.set(report['scope']+(' Earlier events omitted: '+str(report['omitted']) if report['omitted'] else ''))
                    for review,domain,kind,state in report['brokers']:
                        due=review[:10] if review else 'Unscheduled'
                        if review and review[:10]<=report['today']:due+=' (due)'
                        broker_rows.insert('','end',values=(due,domain,kind,state))
                    if report['mode']=='self':
                        from .broker_outcomes import outcomes
                        for row in outcomes(self.core,v,profile):ranked.insert('','end',values=row)
                    if not ranked.get_children():ranked.insert('','end',values=('No eligible linked claims',))
                    for at,domain,kind,state in report['events']:
                        events.insert('','end',values=(at[:16].replace('T',' '),domain,kind.replace('_',' '),state.replace('_',' ')))
                    if not report['events']:events.insert('','end',values=('','','','No activity recorded in this period'))
                    if not report['brokers']:broker_rows.insert('','end',values=('','','','No current cases available'))
                    header.set(data['headline']+' • '+when(data['as_of'])+' UTC')
                    for (panel,value),item in zip(metrics,data['metrics']):
                        panel.configure(text=item['label']);value.set(str(item['value']))
                    for row in data['overview']:
                        progress.insert('','end',values=(row['area'],row['metric'],row['value'] if row['value'] is not None else 'Unknown',row['total'] if row['total'] is not None else '—',row['meaning']))
                    for row in data['priorities']:
                        tree.insert('','end',values=(row['priority'],row['label'],row['count'],row['action']))
                    for group,values in data['details'].items():
                        if isinstance(values,dict):
                            for key,value in values.items():
                                if type(value) is int:detail.insert('','end',values=(words(group),words(key),value))
                except Exception:
                    clear();header.set('Dashboard unavailable — authorization or local records changed.')
                    messagebox.showerror('Profile dashboard','Unable to refresh. No previous statistics retained.',parent=dialog)
            bar=ttk.Frame(dialog);bar.pack(fill='x',padx=10,pady=6)
            ttk.Button(bar,text='Refresh',command=refresh).pack(side='left',padx=4)
            ttk.Button(bar,text='Close',command=dialog.destroy).pack(side='right',padx=4)
            def check_permission():
                nonlocal timer
                timer=None
                try:current=consent_status(v,profile)
                except Exception:current=None
                if current is None or current!=permission[0]:
                    clear();header.set('Permissions changed. Refresh to check access.')
                timer=dialog.after(30000,check_permission)
            def cancel(event):
                if event.widget is dialog and timer is not None:dialog.after_cancel(timer)
            timer=dialog.after(30000,check_permission)
            dialog.bind('<Destroy>',cancel,add='+')
            dialog.transient(self.w);dialog.grab_set();refresh();self.w.wait_window(dialog)
        self.with_vault(show)
    def clear_report(self):
        self.report_tree.delete(*self.report_tree.get_children())
        self.report_summary.set('Report cleared — unlock to refresh.')
    def refresh_report(self):
        def show(v):
            r=self.core.operational_report(v)
            self.report_tree.delete(*self.report_tree.get_children())
            self.report_summary.set('As of '+when(r['generated_at'])+' UTC • '+str(r['exposures']['observed_present_or_recurring'])+' observed present/recurring • '+str(r['exposures']['operator_observed_absent_not_backend_deletion'])+' operator-observed absent • '+str(sum(r['due_reviews'].values()))+' due reviews')
            def add(section,data,prefix=''):
                for key,value in data.items():
                    label=prefix+key.replace('_',' ')
                    if isinstance(value,dict):add(section,value,label+' / ')
                    elif type(value) is int:self.report_tree.insert('','end',values=(section,label,value))
            for key in ('coverage','exposures','email_requests','manual_tracker','discovery_watches','privacy_services','due_reviews'):
                add(key.replace('_',' ').title(),r[key])
            self.report_tree.insert('','end',values=('Verification','Independently verified backend deletions',r['independently_verified_backend_deletions']))
        self.with_vault(show)
    def export_report(self):
        if not messagebox.askyesno('Export report','Export aggregate counts only? The report still reveals local privacy activity. Save outside the repository and active data directory. Existing files will not be overwritten.'):return
        path=filedialog.asksaveasfilename(parent=self.w,defaultextension='.json',filetypes=[('JSON report','*.json')])
        if path:
            self.with_vault(lambda v:(self.core.export_operational_report(v,path,confirmed=True),messagebox.showinfo('Report','Aggregate report saved.')))
    def tree(self,parent,columns):
        frame=ttk.Frame(parent);frame.pack(fill='both',expand=True)
        # A modest requested height lets controls below the table keep their space on smaller screens; the table still expands.
        tree=Table(frame,columns=[x[0] for x in columns],show='headings',selectmode='browse',height=6)
        for name,width in columns:
            tree.heading(name,text=name);tree.column(name,width=width,minwidth=80)
        bar=ttk.Scrollbar(frame,orient='vertical',command=tree.yview)
        tree.configure(yscrollcommand=bar.set);tree.pack(side='left',fill='both',expand=True);bar.pack(side='right',fill='y')
        return tree
    def build_brokers(self):
        row=ttk.Frame(self.brokers);row.pack(fill='x',pady=(0,8))
        self.query=tk.StringVar();self.category=tk.StringVar(value='All');self.priority=tk.StringVar(value='All')
        ttk.Label(row,text='Search').pack(side='left')
        search=ttk.Entry(row,textvariable=self.query,width=32);search.pack(side='left',padx=6)
        self.records=self.core.registry.list()
        for var,values in [(self.category,['All']+sorted({x.category for x in self.records})),(self.priority,['All','high','normal','low'])]:
            box=Choice(row,var,values,width=20 if var is self.priority else 34);box.pack(side='left',padx=4);box.bind('<<ComboboxSelected>>',lambda _:self.refresh_brokers())
        ttk.Button(row,text='Search',command=self.refresh_brokers).pack(side='left',padx=4)
        ttk.Button(row,text='Validate procedure',command=self.validate_broker_procedure).pack(side='left',padx=4)
        ttk.Button(row,text='Research queue',command=self.show_procedure_research_queue).pack(side='left',padx=4)
        search.bind('<Return>',lambda _:self.refresh_brokers())
        self.broker_count=tk.StringVar();ttk.Label(self.brokers,textvariable=self.broker_count).pack(anchor='w')
        self.bt=self.tree(self.brokers,[('Broker',230),('Domain',210),('Category',300),('Priority',90),('Readiness',130)])
        self.refresh_brokers()
    def show_procedure_research_queue(self):
        try:
            from .procedure_queue_ui import show
            show(self.w,self.core.root,self.core.registry)
        except Exception:messagebox.showerror('Research queue','Research queue unavailable.')
    def validate_broker_procedure(self):
        i=self.selected(self.bt)
        if not i:return messagebox.showinfo('Procedure research','Select a broker first.')
        try:
            from .procedure_research_ui import show
            show(self.w,self.core.root,self.core.registry,i)
        except Exception:messagebox.showerror('Procedure research','Research workbench unavailable.')
    def refresh_brokers(self):
        try: rows=filter_brokers(self.records,self.query.get(),self.category.get(),self.priority.get())
        except ValueError: return
        self.bt.delete(*self.bt.get_children())
        for b in rows:self.bt.insert('','end',iid=b.id,values=(b.name,b.domain,b.category,b.priority,b.readiness()))
        self.broker_count.set(f'{len(rows)} of {len(self.records)} research candidates • No live integrations')
    def build_requests(self):
        ttk.Label(self.requests,text='Select a reviewed procedure. Submit on the official site; record only actual outcomes.').pack(anchor='w')
        self.rt=self.tree(self.requests,[('Organization',200),('Scope',230),('State',170),('Due (UTC)',210),('Review',130)])
        self.rt.bind('<<TreeviewSelect>>',lambda _:self.update_actions())
        bar=ttk.Frame(self.requests);bar.pack(fill='x',pady=8)
        ttk.Button(bar,text='Open official form',command=self.launch).pack(side='left',padx=4)
        self.action=tk.StringVar()
        self.action_box=ttk.Combobox(bar,textvariable=self.action,state='readonly',width=36);self.action_box.pack(side='left',padx=4)
        ttk.Button(bar,text='Record actual action',command=self.record).pack(side='left',padx=4)
        ttk.Button(bar,text='Refresh',command=self.refresh_requests).pack(side='left',padx=4)
        browserbar=ttk.Frame(self.requests);browserbar.pack(fill='x',pady=4)
        ttk.Button(browserbar,text='Supervised form prefill',command=self.prefill_selected_form).pack(side='left',padx=4)
        ttk.Button(browserbar,text='One-click opt-out',command=self.one_click_selected_form).pack(side='left',padx=4)
        ttk.Button(browserbar,text='Local form worksheet',command=self.show_form_worksheet).pack(side='left',padx=4)
        self.detail=tk.StringVar();ttk.Label(self.requests,textvariable=self.detail,wraplength=950).pack(anchor='w')
    def selected(self,tree):
        selection=tree.selection()
        return selection[0] if selection else None
    def chosen(self,tree,what='a row'):
        """The selected row, or a hint about what to select first instead of a button that does nothing."""
        item=self.selected(tree)
        if item is None:messagebox.showinfo('Nothing selected','Select '+what+' in the table first.',parent=tree.winfo_toplevel())
        return item
    def choose_code(self,title,text,codes):
        """Pick one fixed value from a list; returns its stored code or None."""
        dialog=tk.Toplevel(self.w);dialog.title(title);result=[]
        ttk.Label(dialog,text=text,wraplength=560,justify='left').pack(anchor='w',padx=12,pady=10)
        code=tk.StringVar(value=codes[0])
        Choice(dialog,code,codes,width=44).pack(anchor='w',padx=12)
        bar=ttk.Frame(dialog);bar.pack(fill='x',padx=8,pady=12)
        ttk.Button(bar,text='Continue',command=lambda:(result.append(code.get()),dialog.destroy())).pack(side='left',padx=4)
        ttk.Button(bar,text='Cancel',command=dialog.destroy).pack(side='right',padx=4)
        dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
        return result[0] if result else None
    def refresh_requests(self):
        selected=self.selected(self.rt)
        self.rt.delete(*self.rt.get_children())
        self.procedure_rows={x['id']:x for x in self.core.procedures()}
        for i,p in self.procedure_rows.items():
            self.rt.insert('','end',iid=i,values=(p['broker'],p['scope'],p['state'],p['due'] or '—',p['review_status']))
        if selected in self.procedure_rows:self.rt.selection_set(selected)
        self.update_actions()
    def update_actions(self):
        i=self.selected(self.rt)
        actions=self.core.actions(i) if i else []
        self.label_actions={LABELS.get(a,'Start tracking' if a=='start' else a):a for a in actions}
        self.action_box['values']=list(self.label_actions)
        self.action.set(next(iter(self.label_actions),''))
        self.detail.set(self.procedure_rows[i]['note'] if i else 'Select a procedure to see instructions.')
    def launch(self):
        i=self.chosen(self.rt,'a procedure')
        if i and messagebox.askyesno('Open official form','Open the reviewed website in your browser? No information will be filled or submitted.'):
            try:
                if not self.core.launch(i,confirmed=True):raise ValueError('Browser unavailable')
            except Exception:messagebox.showerror('Unable to open','Procedure is stale or browser unavailable. Review the official procedure manually.')
    def show_form_worksheet(self):
        from .form_worksheet import FIELDS,prepare
        from .playwright_assist import select_email
        i=self.selected(self.rt);profile=self.selected(self.pt)
        if i not in FIELDS or not profile:
            return messagebox.showinfo('Local worksheet','Select an active self profile and a supported email-prefill procedure.')
        if not messagebox.askyesno('Local worksheet','Display only the documented fields from your encrypted profile? No browser, clipboard or network action is performed by the app. Copy values manually only if required by the official form.'):return
        def run(v):
            data=v.get(profile)
            values=data['attributes'].get('emails',[])
            if isinstance(values,str):values=[values]
            index=0
            if isinstance(values,list) and len(values)>1:
                choices='\n'.join(str(n+1)+'. '+select_email(data,n) for n in range(len(values)))
                picked=simpledialog.askinteger('Select email','Choose the email for this worksheet:\n'+choices,parent=self.w,minvalue=1,maxvalue=len(values))
                if picked is None:return
                index=picked-1
            row=prepare(self.core.root,v,profile,i,confirmed=True,email_index=index)
            dialog=tk.Toplevel(self.w);dialog.title('Local form worksheet');dialog.geometry('780x440')
            ttk.Label(dialog,text=row['broker']+' — '+row['scope'],wraplength=740).pack(anchor='w',padx=10,pady=8)
            ttk.Label(dialog,text=row['form'],wraplength=740).pack(anchor='w',padx=10)
            ttk.Label(dialog,text=row['note']+'\n'+row['manual_steps'],wraplength=740).pack(anchor='w',padx=10,pady=8)
            for field in row['fields']:
                ttk.Label(dialog,text=field['label']).pack(anchor='w',padx=10)
                entry=ttk.Entry(dialog,width=80);entry.insert(0,field['value']);entry.configure(state='readonly');entry.pack(fill='x',padx=10,pady=4)
            ttk.Label(dialog,text='Local display only. No submission recorded. Manual copying may leave data in clipboard history; clear it when finished.',wraplength=740).pack(anchor='w',padx=10,pady=8)
            ttk.Button(dialog,text='Close',command=dialog.destroy).pack(pady=8)
            dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
        self.with_vault(run)
    def prefill_selected_form(self):
        from .playwright_assist import PREFILL as SUPPORTED,available
        i=self.selected(self.rt);profile=self.selected(self.pt)
        if i not in SUPPORTED or not profile:
            return messagebox.showinfo('Browser assistance','Select an active self profile and one of the supported supervised procedures: '+', '.join(SUPPORTED.values()))
        if not available():
            return messagebox.showinfo('Optional browser support','Use the separate browser-enabled Windows package, or install requirements-browser.txt and Chromium in the source environment. The ordinary official-form button remains available.')
        if not messagebox.askyesno('Supervised browser','Confirm that current provider terms permit this assistance. Open the reviewed '+SUPPORTED[i]+' form in a temporary browser? No data is entered yet.'):return
        def run(v):
            from .playwright_assist import select_email
            values=v.get(profile)['attributes'].get('emails',[])
            if isinstance(values,str):values=[values]
            email_index=0
            if len(values)>1:
                choices='\n'.join(str(n+1)+'. '+select_email(v.get(profile),n) for n in range(len(values)))
                picked=simpledialog.askinteger('Select email','Select the email for this request:\n'+choices,parent=self.w,minvalue=1,maxvalue=len(values))
                if picked is None:return
                email_index=picked-1
            def confirm(email):
                return messagebox.askyesno('Approve email disclosure','Inspect the '+SUPPORTED[i]+' privacy form in the browser. Confirm the field is for your privacy request and not a subscription or search. Enter this email: '+email+'? Site scripts may receive it before submission. No submission will be performed by the app.')
            def confirm_name(name):
                return messagebox.askyesno('Approve separate name disclosure','A unique full-name field was found. Inspect it in the browser. Enter this legal name: '+name+'? Site scripts may receive it before submission. If the form uses separate names, complete manually instead.')
            def finish():
                messagebox.showinfo('Review in browser','Approved fields prefilled. Complete any remaining fields yourself. Click OK only when finished; this closes the temporary browser. No submission or removal is recorded.')
            result=self.core.browser_prefill(v,profile,i,email_index=email_index,approved=True,confirm=confirm,confirm_name=confirm_name if i=='pdl-sale-optout' else None,finish=finish,channel='msedge' if sys.platform=='win32' else None)
            messagebox.showinfo('Browser assistance',result+' — no automatic submission recorded.')
        self.with_vault(run)
    def one_click_selected_form(self):
        """Roadmap Phase 3: one approval, then the app fills and submits the reviewed form. Any challenge hands over."""
        from .playwright_assist import SUPPORTED,SUBMITTED,available,select_email
        i=self.selected(self.rt);profile=self.selected(self.pt)
        if i not in SUPPORTED or not profile:
            return messagebox.showinfo('One-click opt-out','Select your own profile and one of: '+', '.join(SUPPORTED.values()))
        if not available():
            return messagebox.showinfo('One-click opt-out','This needs the browser edition of Centurion (included in the one-folder release).')
        def run(v):
            values=v.get(profile)['attributes'].get('emails',[])
            if isinstance(values,str):values=[values]
            email_index=0
            if isinstance(values,list) and len(values)>1:
                choices='\n'.join(str(n+1)+'. '+select_email(v.get(profile),n) for n in range(len(values)))
                picked=simpledialog.askinteger('Select email','Select the email for this request:\n'+choices,parent=self.w,minvalue=1,maxvalue=len(values))
                if picked is None:return
                email_index=picked-1
            email=select_email(v.get(profile),email_index)
            name_note=' and your legal name (only if the form has a single full-name field)' if i=='pdl-sale-optout' else ''
            if not messagebox.askyesno('One-click opt-out','Open the reviewed '+SUPPORTED[i]+' form, enter '+email+name_note+' and SUBMIT it for you?\n\n'
                    'Confirm that the current terms of this site allow it. If the page changed, needs other fields or choices, shows a CAPTCHA, '
                    'a login or an identity check, nothing is submitted and the browser is handed to you. Pause external actions stops it.'):return
            def handover(outcome):
                if outcome=='handed_over_unconfirmed':
                    messagebox.showinfo('Check the result before retrying','The app tried to submit the form once but could not confirm receipt. '
                                        'Check the open page and your email before trying again. Nothing was recorded. '
                                        'If you verify submission, use Record actual action. Click OK to close the browser.')
                    return
                reasons={'handed_over_challenge':'The page shows a CAPTCHA or sign-in check.','handed_over_challenge_after_click':'The site asked for a CAPTCHA or check after submitting.',
                         'handed_over_incomplete':'The form needs more fields or choices from you.','handed_over_no_single_submit':'The submit button could not be identified safely.',
                         'handed_over_changed_page':'The page differs from the reviewed form.'}
                messagebox.showinfo('Your turn in the browser',reasons.get(outcome,'The app stopped.')+' Finish it yourself in the open browser if you want to, then click OK to close it. '
                                    'If you submitted it, record that in the tracker with Record actual action.')
            try:result=self.core.one_click_form(v,profile,i,email_index=email_index,approved=True,confirm=lambda _:True,
                                                 confirm_name=(lambda _:True) if i=='pdl-sale-optout' else None,handover=handover,
                                                 channel='msedge' if sys.platform=='win32' else None)
            except ValueError as e:return messagebox.showinfo('One-click opt-out',str(e))
            if result in SUBMITTED:
                messagebox.showinfo('One-click opt-out','Submitted and recorded in the tracker.'+(' The site says to check your email: confirm it there.' if result=='submitted_check_email' else '')+
                                    ' A submission is not proof of removal.')
            self.refresh_requests()
        self.with_vault(run)
    def record(self):
        i=self.chosen(self.rt,'a procedure');action=self.label_actions.get(self.action.get())
        if i and action and messagebox.askyesno('Attestation','Confirm that this tracking action or recorded event is accurate. This does not send a request.'):
            try:self.core.record(i,action,confirmed=True);self.refresh_requests();self.refresh_due()
            except Exception:messagebox.showerror('Not recorded','This action does not follow from the current state, is already recorded, or is too early. Refresh and check the state and due date.')
    def build_delivery(self):
        ttk.Label(self.delivery,text='Outbound ledger: SMTP acceptance is not delivery or deletion. Record only reviewed actual events.').pack(anchor='w',pady=(0,8))
        self.dt=self.tree(self.delivery,[('Procedure',190),('State',170),('Updated UTC',220),('Review due UTC',220)])
        bar=ttk.Frame(self.delivery);bar.pack(fill='x',pady=8)
        self.delivery_event=tk.StringVar(value='acknowledged')
        Choice(bar,self.delivery_event,('smtp_accepted','acknowledged','completion_claimed','manual_review','recurrence'),width=26).pack(side='left',padx=4)
        ttk.Button(bar,text='Record reviewed event',command=self.record_delivery).pack(side='left',padx=4)
        ttk.Button(bar,text='Refresh',command=self.refresh_delivery).pack(side='left',padx=4)
        ttk.Button(bar,text='View event history',command=self.delivery_history).pack(side='left',padx=4)
        ttk.Button(bar,text='Send reviewed email',command=self.send_email).pack(side='left',padx=4)
        ttk.Button(bar,text='Review inbox',command=self.review_replies).pack(side='left',padx=4)
        followbar=ttk.Frame(self.delivery);followbar.pack(fill='x',pady=4)
        ttk.Button(followbar,text='Review due follow-up',command=self.send_followup_email).pack(side='left',padx=4)
        ttk.Button(followbar,text='Review recurrence request',command=self.send_renewal_email).pack(side='left',padx=4)
        ttk.Button(followbar,text='Renewal readiness',command=self.show_renewal_readiness).pack(side='left',padx=4)
        ttk.Button(followbar,text='Saved Gmail follow-up',command=lambda:self.saved_gmail_action('followup')).pack(side='left',padx=4)
        ttk.Button(followbar,text='Saved Gmail renewal',command=lambda:self.saved_gmail_action('renewal')).pack(side='left',padx=4)
        ttk.Label(self.delivery,text='Dedicated mailbox only. One approved status follow-up per due linked request. No automatic resends.',wraplength=950).pack(anchor='w')
        ttk.Button(self.delivery,text='Send new request with saved Gmail',command=lambda:self.saved_gmail_action('initial')).pack(anchor='w',pady=4)
        self.refresh_delivery()
    def saved_gmail_action(self,action):
        proc=None
        if action=='initial':
            i=self.selected(self.pt)
            if not i:return messagebox.showinfo('Saved Gmail','Select a self profile first.')
            proc=self.choose_email_route()
            if proc not in PROCEDURES:return
        elif action=='exposure':i=self.selected(self.plan_tree)
        else:i=self.selected(self.dt)
        if not i:return
        if not messagebox.askyesno('Authorize saved Gmail','Use the encrypted saved dedicated Gmail mailbox for this one request? '+('Confirm you reviewed the prior request and mailbox; no unresolved request remains. ' if action in ('followup','renewal') else '')+'You must separately approve the exact message. No unattended sends.'):return
        def run(v):
            if action=='renewal' and not self.check_renewal_ready(v,i):return
            def approve(msg):
                return messagebox.askyesno('Approve exact message','From: '+str(msg['From'])+'\nTo: '+str(msg['To'])+'\nSubject: '+str(msg['Subject'])+'\n\n'+msg.get_content()+'\nSend this exact message?')
            result=self.core.send_saved_gmail(v,action,i,procedure_id=proc,approve=approve,confirmed=True,mailbox_reviewed=action in ('followup','renewal'))
            self.refresh_delivery();self.refresh_due()
            if action=='exposure':self.render_plan(v)
            messagebox.showinfo('Saved Gmail',result['state']+' — not verified removal.')
        self.with_vault(run)
    def refresh_delivery(self):
        self.dt.delete(*self.dt.get_children())
        for r in self.core.outbound_rows():
            self.dt.insert('','end',iid=r['id'],values=(r['procedure_id'],r['state'],r['updated'],r['next_review'] or '—'))
    def record_delivery(self):
        i=self.chosen(self.dt,'a request')
        if i and messagebox.askyesno('Review attestation','Confirm this event actually occurred: '+words(self.delivery_event.get())+'. This is not independent removal verification.'):
            try:
                self.core.outbound_review(i,self.delivery_event.get(),confirmed=True)
                self.refresh_delivery();self.refresh_due()
            except Exception:messagebox.showerror('Not recorded','This event does not follow from the current state of the request. Nothing was changed. View event history shows what is already recorded.')
    def delivery_history(self):
        i=self.chosen(self.dt,'a request')
        if i:
            events=self.core.delivery.history(i)
            messagebox.showinfo('Event history','\n'.join(when(x['occurred'])+' UTC — '+words(x['state']) for x in events[-20:]) or 'No history for older records.')
    def mailbox_inputs(self):
        if not messagebox.askyesno('Dedicated mailbox','Confirm that this is a dedicated mailbox you are authorized to access. OAuth permissions may be broader than this operation.'):return None
        provider=simpledialog.askstring('Provider','Type gmail or outlook',parent=self.w)
        if provider not in ('gmail','outlook'):return None
        sender=self.ask_secret('Dedicated mailbox email')
        if not sender:return None
        token=self.ask_secret('Current OAuth access token (not password)')
        if not token:return None
        return provider,sender,token
    def choose_email_route(self):
        from .outbound import procedure
        ids=sorted(PROCEDURES,key=lambda k:PROCEDURES[k]['sender_domain'])
        d=tk.Toplevel(self.w);d.title('Choose one email destination');d.transient(self.w)
        ttk.Label(d,text='Review the recipient, scope and source. Only continue if this request applies to you.').pack(padx=12,pady=8)
        choice=ttk.Combobox(d,state='readonly',width=75,values=[PROCEDURES[k]['recipient'] for k in ids])
        choice.pack(fill='x',padx=12)
        info=tk.StringVar();result=[]
        ttk.Label(d,textvariable=info,wraplength=590,justify='left').pack(anchor='w',padx=12,pady=10)
        def show(event):
            p=PROCEDURES[ids[choice.current()]]
            info.set(p['scope']+'\nReviewed '+p['reviewed']+'\n'+p['source'])
        def select():
            if choice.current()<0:return
            pid=ids[choice.current()]
            try:procedure(pid)
            except ValueError:return messagebox.showerror('Unavailable','This destination requires revalidation.',parent=d)
            result.append(pid);d.destroy()
        choice.bind('<<ComboboxSelected>>',show)
        ttk.Button(d,text='Continue to exact message review',command=select).pack(side='left',padx=12,pady=8)
        ttk.Button(d,text='Cancel',command=d.destroy).pack(side='right',padx=12,pady=8)
        d.grab_set();self.w.wait_window(d)
        return result[0] if result else None

    def send_email(self):
        profile=self.selected(self.pt)
        if not profile:
            return messagebox.showinfo('Select profile','Open Identity Vault, list IDs and select an active self profile first.')
        proc=self.choose_email_route()
        if proc not in PROCEDURES:return
        inputs=self.mailbox_inputs()
        if not inputs:return
        provider,sender,token=inputs
        def execute(v):
            def approve(msg):
                return messagebox.askyesno('Review exact email','From: '+str(msg['From'])+'\nTo: '+str(msg['To'])+'\nSubject: '+str(msg['Subject'])+'\n\n'+msg.get_content()+'\nSend this exact request?')
            result=self.core.send_email(v,profile,proc,provider,sender,token,approved=approve,dedicated_confirmed=True)
            self.refresh_delivery();self.refresh_due()
            messagebox.showinfo('Delivery state',result['state']+' — not verified removal. Inspect the ledger before any further attempt.')
        self.with_vault(execute)
    def send_followup_email(self):
        i=self.selected(self.dt)
        if not i:return
        if not messagebox.askyesno('Follow-up','Confirm that you reviewed the original mailbox and a status follow-up is appropriate. Only a due, linked request with unused follow-up allowance can proceed.'):return
        inputs=self.mailbox_inputs()
        if not inputs:return
        def execute(v):
            def approve(msg):
                return messagebox.askyesno('Review exact follow-up','To: '+str(msg['To'])+'\nSubject: '+str(msg['Subject'])+'\n\n'+msg.get_content()+'\nSend this one follow-up?')
            r=self.core.followup_email(v,i,*inputs,approve=approve,dedicated_confirmed=True)
            self.refresh_delivery();self.refresh_due()
            messagebox.showinfo('Follow-up delivery',r['state']+' — not verified removal.')
        self.with_vault(execute)
    def check_renewal_ready(self,v,i,*,show_success=False):
        from .renewal import readiness
        result=readiness(self.core.root,v,self.core.registry,self.core.delivery,self.core.operations,i)
        if result['status']=='ready_for_review':
            if show_success:
                messagebox.showinfo('Renewal readiness','Eligible for supervised review now. Evidence freshness ends '+str(when(result['evidence_expires']))+' UTC (procedure or authorization may expire sooner). No send authorized; exact message and mailbox review still required.')
            return True
        messagebox.showinfo('Renewal readiness','Not ready. Check the directly linked completed request, unused renewal allowance, active authorization, current procedure, unresolved follow-ups, 30-day minimum age and fresh high-confidence recurrence after a post-claim absence. Nothing sent.')
        return False
    def show_renewal_readiness(self):
        i=self.chosen(self.dt,'a request')
        if i:self.with_vault(lambda v:self.check_renewal_ready(v,i,show_success=True))
    def send_renewal_email(self):
        i=self.selected(self.dt)
        if not i:return
        def execute(v):
            if not self.check_renewal_ready(v,i):return
            if not messagebox.askyesno('Repeat request','Confirm the original mailbox and completion claim were reviewed, no unresolved request is pending, and a fresh independent recurrence was recorded after a later absence. One repeat request per original request; no automatic retry.'):return
            inputs=self.mailbox_inputs()
            if not inputs:return
            def approve(msg):
                return messagebox.askyesno('Review exact repeat request','To: '+str(msg['To'])+'\nSubject: '+str(msg['Subject'])+'\n\n'+msg.get_content()+'\nSend this one renewed request?')
            r=self.core.renew_email(v,i,*inputs,approve=approve,dedicated_confirmed=True,mailbox_reviewed=True)
            self.refresh_delivery();self.refresh_due()
            messagebox.showinfo('Renewal delivery',r['state']+' — not verified removal.')
        self.with_vault(execute)
    def review_replies(self):
        inputs=self.mailbox_inputs()
        if not inputs:return
        try:
            rows=self.core.review_mail(*inputs,confirmed=True)
            detail='\n'.join(str(r.get('procedure_id','Ambiguous'))+' • '+str(r.get('request_id','review required'))+' • UID '+r['uid'] for r in rows)
            messagebox.showinfo('Unverified reply candidates',detail or 'No matching recent headers. This does not prove that there are no replies.')
        except Exception:messagebox.showerror('Mailbox','Review failed. Check token, scope and provider settings. No case changes made.')
    def build_exposures(self):
        ttk.Label(self.exposures,text='Search for me gathers pages that may be about you and saves them together. Already found one? Click Add a listing and paste its address. The searches and watches below use the broker and self profile selected on the other pages.',wraplength=900).pack(anchor='w')
        bar=ttk.Frame(self.exposures);bar.pack(fill='x',pady=8)
        for name,fn in [('Search for me',self.search_for_me),('Search Google',lambda:self.search_exposure('google')),('Search Bing',lambda:self.search_exposure('bing')),('Add a listing',self.add_listing),('List / due',self.list_exposures),('All due reviews',self.show_review_queue),('Open listing',self.open_exposure),('History',self.exposure_history)]:
            ttk.Button(bar,text=name,command=fn).pack(side='left',padx=3)
        self.xt=self.tree(self.exposures,[('Broker ID',230),('State',220),('Confidence',160),('Next review UTC',230),('Due',80)])
        row=ttk.Frame(self.exposures);row.pack(fill='x',pady=8)
        self.observation=tk.StringVar(value='uncertain')
        Choice(row,self.observation,('present','explicit_absence','blocked','uncertain')).pack(side='left',padx=4)
        ttk.Button(row,text='Record actual observation',command=self.record_exposure).pack(side='left')
        ttk.Button(row,text='Optional Brave API search',command=self.api_search_exposure).pack(side='left',padx=4)
        ttk.Button(row,text='Clear display',command=lambda:self.xt.delete(*self.xt.get_children())).pack(side='left',padx=4)
        watchbar=ttk.Frame(self.exposures);watchbar.pack(fill='x',pady=4)
        ttk.Button(watchbar,text='Watch selected broker',command=self.add_watch).pack(side='left',padx=4)
        ttk.Button(watchbar,text='Bulk watches',command=self.add_watch_batch).pack(side='left',padx=4)
        ttk.Button(watchbar,text='Recurring discovery watchlist',command=self.show_watchlist).pack(side='left',padx=4)
        ttk.Button(watchbar,text='Assess listing excerpt',command=self.assess_listing_excerpt).pack(side='left',padx=4)
        ttk.Button(watchbar,text='Free discovery workbench',command=self.discovery_workbench).pack(side='left',padx=4)
        ttk.Button(watchbar,text='Due API searches',command=self.due_api_searches).pack(side='left',padx=4)
        extra=ttk.Frame(self.exposures);extra.pack(fill='x',pady=4)
        ttk.Button(extra,text='Direct broker discovery',command=self.direct_discovery).pack(side='left',padx=4)
        ttk.Button(extra,text='Guided review session',command=self.guided_review_session).pack(side='left',padx=4)
        ttk.Button(extra,text='Discovery coverage',command=self.discovery_coverage).pack(side='left',padx=4)
        ttk.Button(extra,text='Custom URL removal',command=self.custom_url_removal).pack(side='left',padx=4)
        ttk.Button(extra,text='Scheduled discovery (opt-in)',command=self.configure_scheduled_discovery).pack(side='left',padx=4)
        ttk.Label(self.exposures,text='Search candidates are not proof of exposure or deletion. Optional API results are transient. Record only independently inspected listings.',wraplength=920).pack(anchor='w')
    def custom_url_removal(self):
        profile=self.selected(self.pt)
        if not profile:return messagebox.showinfo('Custom URL removal','Select an active self profile first.')
        def show(v):
            from .custom_removal import snapshot,intake
            dialog=tk.Toplevel(self.w);dialog.title('Custom URL removal — selected profile');dialog.geometry('1120x600')
            ttk.Label(dialog,text='Record a specific public page concerning your own information. New URLs create planned website cases, not confirmed exposures. Nothing is fetched, visited or submitted here. Only hosts are shown; review official scope and reconcile existing requests before acting.',wraplength=1060).pack(anchor='w',padx=10,pady=8)
            summary=tk.StringVar()
            ttk.Label(dialog,textvariable=summary).pack(anchor='w',padx=10,pady=5)
            tree=self.tree(dialog,[('Host',250),('Tracker',125),('State',180),('Route review',260),('Review UTC',160),('Overlap',85)])
            indexed={}
            def refresh():
                indexed.clear();tree.delete(*tree.get_children());summary.set('Unavailable')
                try:
                    report=snapshot(self.core.root,v,self.core.registry,profile)
                    for n,row in enumerate(report['rows']):
                        key=str(n);indexed[key]=row
                        tree.insert('','end',iid=key,values=(row['host'],row['kind'].replace('_',' '),row['state'].replace('_',' '),row['route'].replace('_',' '),row['next_review'] or '—','Yes' if row['overlap'] else 'No'))
                    summary.set(f"{len(report['rows'])} tracked rows / {report['due_rows']} due; rows may overlap. No verified deletion inferred.")
                except Exception:messagebox.showerror('Custom URL removal','Local records or authorization unavailable.',parent=dialog)
            def add():
                url=simpledialog.askstring('Custom URL','Exact HTTPS public page for your own information (no query, fragment or secret link). Stored encrypted; no visit.',show='*',parent=dialog)
                if not url:return
                if not messagebox.askyesno('Local intake','Confirm this concerns only your own information. Create or locate a planned local record? No request will be submitted.',parent=dialog):return
                try:
                    result=intake(self.core.root,v,self.core.registry,profile,url,confirmed=True)
                    refresh()
                    messagebox.showinfo('Custom URL removal',words(result['status'])+' — '+words(result['route'])+'. No external action.',parent=dialog)
                except Exception:messagebox.showerror('Custom URL removal','Intake rejected. Check exact public page syntax and profile authorization.',parent=dialog)
            def select_tracker():
                row=indexed.get(self.chosen(tree,'a page'))
                if not row:return
                try:
                    if row not in snapshot(self.core.root,v,self.core.registry,profile)['rows']:raise ValueError('Record changed')
                    if row['kind']=='exposure':
                        self.navigate('exposures')
                        self.xt.delete(*self.xt.get_children())
                        for item in self.core.exposure_ledger(v).list(v,profile_id=profile):
                            self.xt.insert('','end',iid=item['id'],values=(item['broker_id'],item['state'],item['confidence'],item['next_review'] or '—','Yes' if item['due'] else 'No'))
                        target=self.xt
                    else:
                        from .service_cases import ServiceCases
                        self.navigate('privacy_services')
                        self.st.delete(*self.st.get_children())
                        for item in ServiceCases(self.core.root,v).list(profile_id=profile):
                            self.st.insert('','end',iid=item['id'],values=(self.service_name(item['service_id']),item['state'],item['next_review'] or '—','Yes' if item['due'] else 'No'))
                        target=self.st
                    if not target.exists(row['id']):raise ValueError('Record unavailable')
                    target.selection_set(row['id']);target.see(row['id'])
                    dialog.destroy()
                except Exception:messagebox.showerror('Custom URL removal','Tracker unavailable or changed; refresh.',parent=dialog)
            bar=ttk.Frame(dialog);bar.pack(fill='x',pady=6)
            ttk.Button(bar,text='Add specific URL',command=add).pack(side='left',padx=6)
            ttk.Button(bar,text='Refresh',command=refresh).pack(side='left',padx=6)
            ttk.Button(bar,text='Select original tracker',command=select_tracker).pack(side='left',padx=6)
            ttk.Button(bar,text='Close',command=dialog.destroy).pack(side='right',padx=6)
            dialog.transient(self.w);dialog.grab_set();refresh();self.w.wait_window(dialog)
        self.with_vault(show)
    def discovery_coverage(self):
        profile=self.selected(self.pt)
        if not profile:return messagebox.showinfo('Discovery coverage','Select your active self profile first.')
        def show(v):
            from .discovery_coverage import report
            data=report(self.core.root,v,self.core.registry,profile)
            dialog=tk.Toplevel(self.w);dialog.title('Discovery coverage — selected profile');dialog.geometry('1100x600')
            counts=data['counts']
            ttk.Label(dialog,text=str(counts['eligible_domains'])+' current search domains / '+str(counts['directory_domains'])+' directory domains; '+str(counts['reviewed_domains'])+' with a recorded review outcome; '+str(counts['due_domains'])+' due domains.',wraplength=1040).pack(anchor='w',padx=10,pady=8)
            maturity=data['maturity'];fresh=data['freshness']
            ttk.Label(dialog,text=f"Directory routes: {maturity['current_documented_route']} currently documented | {maturity['stale_documented_route']} stale | {maturity['missing_mapped_procedure']} missing procedure | {maturity['current_research_only']} research only | {maturity['directory_only']} directory only",wraplength=1040).pack(anchor='w',padx=10,pady=4)
            ttk.Label(dialog,text=f"Eligible reviews: {fresh['current_recorded_review']} within reminder interval | {fresh['due_recorded_review']} due after review | {fresh['inconclusive_or_deferred']} inconclusive/deferred | {fresh['invalid_or_future_review']} invalid/future | {fresh['enrolled_no_outcome']} no outcome | {fresh['not_enrolled']} not enrolled | {fresh['alias_conflict']} conflicts",wraplength=1040).pack(anchor='w',padx=10,pady=4)
            ttk.Label(dialog,text='Directory presence is not search eligibility. Recorded outcomes include deferred and inconclusive reviews. No results does not establish absence. Old or duplicate watches require review; this screen does not enroll or launch anything.',wraplength=1040).pack(anchor='w',padx=10,pady=6)
            tree=self.tree(dialog,[('Domain',200),('Route',185),('Watch state',125),('Last outcome',130),('Pattern',225),('Events',75),('Next review UTC',150)])
            indexed={}
            for n,row in enumerate(data['rows']):
                k=str(n);indexed[k]=row
                tree.insert('','end',iid=k,values=(row['domain'],row['route'],row['watch'],row['outcome'] or '—',(row['pattern'] or '—').replace('_',' '),row['retained_events'],row['next_review'] or '—'))
            def history():
                row=indexed.get(self.selected(tree))
                if not row or not row['watch_id']:return messagebox.showinfo('Discovery history','Choose a single enrolled watch without alias conflicts.',parent=dialog)
                try:
                    from .discovery_watch import DiscoveryWatch
                    result=DiscoveryWatch(self.core.root,v).history(row['watch_id'],profile)
                    detail=tk.Toplevel(dialog);detail.title('Discovery history — '+row['domain']);detail.geometry('850x460')
                    ttk.Label(detail,text='Retained outcomes: '+str(len(result['events']))+'; older events dropped by retention limit: '+str(result['dropped'])+'. Legacy entries may represent only the last outcome. None proves presence, absence or removal.',wraplength=790).pack(anchor='w',padx=10,pady=8)
                    historytree=self.tree(detail,[('Review UTC',270),('Outcome',240),('Source',240)])
                    for event in reversed(result['events']):historytree.insert('','end',values=(event['at'],event['outcome'],event['source']))
                    ttk.Button(detail,text='Close',command=detail.destroy).pack(pady=6)
                    detail.transient(dialog);detail.grab_set();dialog.wait_window(detail);dialog.grab_set()
                except Exception:messagebox.showerror('Discovery history','History unavailable or authorization changed.',parent=dialog)
            bar=ttk.Frame(dialog);bar.pack(fill='x',pady=6)
            ttk.Button(bar,text='Selected watch history',command=history).pack(side='left',padx=6)
            ttk.Button(bar,text='Close',command=dialog.destroy).pack(side='right',padx=6)
            dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
        self.with_vault(show)
    def guided_review_session(self):
        profile=self.selected(self.pt)
        if not profile:return messagebox.showinfo('Guided discovery','Select your active self profile first.')
        if not messagebox.askyesno('Guided review','Prepare up to five permitted brokers, due watches first, then new brokers? Each visit and outcome requires separate approval. Recording an outcome enrolls a recurring local reminder if necessary.'):return
        def show(v):
            from .guided_review import Session
            from .direct_discovery import OUTCOMES
            session=Session(self.core.root,v,self.core.registry,profile,confirmed=True)
            dialog=tk.Toplevel(self.w);dialog.title('Guided broker review');dialog.geometry('1050x550')
            ttk.Label(dialog,text='Review one broker at a time. Open an approved search or homepage, inspect your own results, then record the actual outcome. No results is not proof of absence. Potential matches require separate evidence review.',wraplength=990).pack(anchor='w',padx=10,pady=8)
            tree=self.tree(dialog,[('Broker',160),('Domain',170),('Due / new',140),('Priority reason',290),('Visit opened',105),('Outcome',130)])
            summary=tk.StringVar()
            ttk.Label(dialog,textvariable=summary).pack(anchor='w',padx=10)
            def refresh():
                current=self.selected(tree)
                tree.delete(*tree.get_children());items=session.items()
                for x in items:
                    tree.insert('','end',iid=x['id'],values=(x['name'],x['domain'],x['due'] or 'New',x['reason'],'Yes' if x['launched'] else 'No',x['outcome'] or 'Pending'))
                pending=[x['id'] for x in items if x['outcome'] is None]
                if pending:
                    selected=current if current in pending else pending[0]
                    tree.selection_set(selected);tree.focus(selected);tree.see(selected)
                summary.set(str(len(items)-len(pending))+' of '+str(len(items))+' reviewed in this session.')
            def launch(engine):
                bid=self.chosen(tree,'a broker')
                if not bid:return
                try:
                    if engine=='homepage':
                        if not messagebox.askyesno('Open homepage','Open the selected known homepage without including profile data in its URL? Only type your own details after reviewing the site.',parent=dialog):return
                        session.launch(bid,engine,confirmed=True)
                    else:
                        chosen=self.choose_search_names(v,profile,engine,dialog)
                        if not chosen:return
                        names,addresses=chosen
                        session.launch(bid,engine,confirmed=True,approved_names=names,approved_addresses=addresses,address_confirmed=addresses is not None)
                    refresh()
                except Exception:messagebox.showerror('Guided review','Visit unavailable, not supported for this broker, or watch changed. Reopen if needed.',parent=dialog)
            def contact(kind):
                bid=self.chosen(tree,'a broker')
                if not bid:return
                from .direct_discovery import identifiers
                from .exposure import active_self
                try:options=identifiers(active_self(v,profile),kind)
                except Exception:return messagebox.showerror('Contact search','Active self profile required.',parent=dialog)
                if not options:return messagebox.showinfo('Contact search','No supported contact saved.',parent=dialog)
                pick=tk.Toplevel(dialog);pick.title('Approve contact disclosure');pick.geometry('640x420')
                ttk.Label(pick,text='Select one of your own identifiers to disclose to the search engine for this broker only. Search providers may retain queries. No name, address or other saved identifier is included. A username match is not proof of identity.',wraplength=590).pack(anchor='w',padx=10,pady=8)
                choice=tk.StringVar(value='');engine=tk.StringVar(value='google')
                for value in options:ttk.Radiobutton(pick,text=value,value=value,variable=choice).pack(anchor='w',padx=12,pady=3)
                Choice(pick,engine,('google','bing')).pack(pady=6)
                def approve():
                    if not choice.get():return
                    if not messagebox.askyesno('Disclose contact','Send selected contact to '+words(engine.get())+' for the selected broker only?',parent=pick):return
                    try:
                        session.launch_contact(bid,kind,choice.get(),engine.get(),confirmed=True,contact_confirmed=True)
                        pick.destroy();refresh()
                    except Exception:messagebox.showerror('Contact search','Search rejected or watch changed.',parent=pick)
                ttk.Button(pick,text='Open approved search',command=approve).pack(pady=5)
                ttk.Button(pick,text='Cancel',command=pick.destroy).pack()
                pick.transient(dialog);pick.grab_set();dialog.wait_window(pick);dialog.grab_set()
            outcome=tk.StringVar(value='deferred')
            def record():
                bid=self.chosen(tree,'a broker')
                if not bid:return
                if not messagebox.askyesno('Record actual outcome','Confirm this outcome for the selected broker only: '+words(outcome.get())+'. This is not proof of removal or absence. Save a recurring local review?',parent=dialog):return
                try:session.record(bid,outcome.get(),attested=True);outcome.set('deferred');refresh()
                except Exception:messagebox.showerror('Guided review','Outcome rejected. Open a review first (except defer), or reopen if the watch changed.',parent=dialog)
            bar=ttk.Frame(dialog);bar.pack(fill='x',pady=8)
            for name,engine in [('Google','google'),('Bing','bing'),('Homepage','homepage')]:
                ttk.Button(bar,text=name,command=lambda e=engine:launch(e)).pack(side='left',padx=4)
            Choice(bar,outcome,OUTCOMES,width=18).pack(side='left',padx=4)
            ttk.Button(bar,text='Record outcome / next',command=record).pack(side='left',padx=4)
            contactbar=ttk.Frame(dialog);contactbar.pack(fill='x',pady=4)
            ttk.Button(contactbar,text='Search own phone',command=lambda:contact('phones')).pack(side='left',padx=4)
            ttk.Button(contactbar,text='Search own email',command=lambda:contact('emails')).pack(side='left',padx=4)
            ttk.Button(contactbar,text='Search own username',command=lambda:contact('usernames')).pack(side='left',padx=4)
            ttk.Button(bar,text='Close',command=dialog.destroy).pack(side='right',padx=4)
            refresh();dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
        self.with_vault(show)
    def direct_discovery(self):
        profile=self.selected(self.pt)
        if not profile:return messagebox.showinfo('Direct discovery','Identify and select your real self profile first.')
        def show(v):
            from . import direct_discovery as direct
            from . import discovery_workbench as work
            from .exposure import active_self
            active_self(v,profile)
            dialog=tk.Toplevel(self.w);dialog.title('Direct broker discovery');dialog.geometry('1050x570')
            ttk.Label(dialog,text='Open known broker homepages and manually search only for yourself. Homepage availability and search forms are not verified. No automatic field entry, charges, CAPTCHA bypass or record submission. Search outcomes never establish removal.',wraplength=990).pack(anchor='w',padx=10,pady=8)
            brokers=[b for b in work.routes(self.core.registry,include_research=True) if b.domain in direct.HOMES]
            tree=self.tree(dialog,[('Broker',240),('Domain',240),('Last search outcome',230),('Next review UTC',250)])
            def refresh():
                watch=self.core.discovery_watch(v)
                states={}
                for row in watch.list():
                    data=watch.get(row['id'])
                    if data['profile_id']==profile:states[data['broker_id']]=row
                current=self.selected(tree)
                tree.delete(*tree.get_children())
                for b in brokers:
                    state=states.get(b.id,{})
                    tree.insert('','end',iid=b.id,values=(b.name,b.domain,state.get('last_outcome') or 'Not reviewed',state.get('next_review') or '—'))
                if current and tree.exists(current):tree.selection_set(current)
            def chosen():
                i=self.selected(tree)
                if not i:messagebox.showinfo('Discovery','Select one broker first.',parent=dialog)
                return i
            def visit():
                i=chosen()
                if i and messagebox.askyesno('Visit broker','Open the known homepage? No identity data is included in the link. Review the site and its terms before typing your own details.',parent=dialog):
                    try:direct.open_home(self.core.root,v,self.core.registry,profile,i,confirmed=True)
                    except Exception:messagebox.showerror('Discovery','Visit rejected or unavailable.',parent=dialog)
            def contact(kind):
                i=chosen()
                if not i:return
                try:
                    options=direct.identifiers(active_self(v,profile),kind)
                    if not options:return messagebox.showinfo('Contact search','No supported contact of this type saved.',parent=dialog)
                    pick=tk.Toplevel(dialog);pick.title('Approve contact disclosure');pick.geometry('660x420')
                    ttk.Label(pick,text='Choose one of your own saved identifiers. Search provider and browser may retain it. No name, address or other saved identifier is sent. A username match is not proof of identity. Cancel to send nothing.',wraplength=610).pack(anchor='w',padx=12,pady=10)
                    selected=tk.StringVar(value='')
                    for value in options:ttk.Radiobutton(pick,text=value,value=value,variable=selected).pack(anchor='w',padx=16,pady=4)
                    engine=tk.StringVar(value='google')
                    Choice(pick,engine,('google','bing'),width=15).pack(pady=8)
                    def approve():
                        if not selected.get():return
                        if not messagebox.askyesno('Disclose contact','Send the selected contact to '+words(engine.get())+' for a broker-domain search?',parent=pick):return
                        try:
                            direct.contact_search(self.core.root,v,self.core.registry,profile,[i],kind,selected.get(),engine.get(),confirmed=True,contact_confirmed=True)
                            pick.destroy()
                        except Exception:messagebox.showerror('Contact search','Search rejected or unavailable.',parent=pick)
                    ttk.Button(pick,text='Open approved contact search',command=approve).pack(pady=6)
                    ttk.Button(pick,text='Cancel',command=pick.destroy).pack()
                    pick.transient(dialog);pick.grab_set();dialog.wait_window(pick);dialog.grab_set()
                except Exception:messagebox.showerror('Contact search','Search unavailable.',parent=dialog)
            def record():
                i=chosen()
                if not i:return
                if not messagebox.askyesno('Record search outcome','Confirm you performed this review yourself. No results means only this search found none, not absence or deletion. Potential match requires separate listing corroboration.',parent=dialog):return
                try:
                    direct.record_outcome(self.core.root,v,self.core.registry,profile,i,outcome.get(),attested=True)
                    refresh()
                except Exception:messagebox.showerror('Discovery','Outcome rejected or unavailable.',parent=dialog)
            bar=ttk.Frame(dialog);bar.pack(fill='x',pady=8)
            ttk.Button(bar,text='Open broker homepage',command=visit).pack(side='left',padx=4)
            ttk.Button(bar,text='Search own phone',command=lambda:contact('phones')).pack(side='left',padx=4)
            ttk.Button(bar,text='Search own email',command=lambda:contact('emails')).pack(side='left',padx=4)
            ttk.Button(bar,text='Search own username',command=lambda:contact('usernames')).pack(side='left',padx=4)
            outcome=tk.StringVar(value='no_results')
            Choice(bar,outcome,direct.OUTCOMES,width=17).pack(side='left',padx=4)
            ttk.Button(bar,text='Record outcome',command=record).pack(side='left',padx=4)
            ttk.Button(bar,text='Close',command=dialog.destroy).pack(side='right',padx=4)
            ttk.Label(dialog,text='For a potential match, inspect your own listing, then use Free discovery workbench or Add a listing to save it.',wraplength=990).pack(anchor='w',padx=10,pady=6)
            refresh();dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
        self.with_vault(show)
    def due_api_searches(self):
        profile=self.selected(self.pt)
        if not profile:return messagebox.showinfo('Discovery','Select an active self profile in Identity Vault first.')
        def show(v):
            from .discovery_session import Session
            if not messagebox.askyesno('Bounded discovery','Start a local session for up to five due broker searches? Each requires separate approval. Brave API key and provider billing limit required. Free browser search remains available.'):return
            session=Session(self.core.root,v,self.core.registry,profile,confirmed=True)
            dialog=tk.Toplevel(self.w);dialog.title('Due API discovery');dialog.geometry('880x500')
            ttk.Label(dialog,text='Choose a due watch. One API query per approval; minimum 60 seconds between attempts. No result establishes absence. No watch is automatically completed.',wraplength=830).pack(anchor='w',padx=10,pady=8)
            tree=self.tree(dialog,[('Broker',230),('Domain',220),('Due UTC',230),('Attempted',90)])
            results=tk.Listbox(dialog,height=8,exportselection=False);results.pack(fill='both',expand=True,padx=10,pady=8)
            def refresh():
                tree.delete(*tree.get_children())
                for row in session.items():tree.insert('','end',iid=row['id'],values=(row['broker'],row['domain'],row['due'],'Yes' if row['attempted'] else 'No'))
            def run_one():
                i=self.chosen(tree,'a search')
                if not i:return
                if not messagebox.askyesno('Search disclosure','Send your name and selected broker domain to Brave? Confirm current provider terms and a provider-side billing limit that prevents charges. Local cap is not a billing guarantee.',parent=dialog):return
                key=simpledialog.askstring('API key','Brave Search API key (not saved)',show='*',parent=dialog)
                if not key:return
                results.delete(0,'end')
                try:
                    r=session.run_one(i,key,confirmed=True,billing_confirmed=True)
                    for c in r['candidates']:results.insert('end',c['classification']+' | '+('No text' if c['signals'] is None else str(c['signals'])+'/3 matching signals')+' | '+c['url'])
                    messagebox.showinfo('Discovery','Candidates: '+str(len(r['candidates']))+'. Remaining session attempts: '+str(r['remaining_session_attempts'])+'. Review actual listings in your normal workflow. Watch remains due.',parent=dialog)
                except Exception:messagebox.showerror('Discovery','Search rejected or unavailable. No retry; session attempt may be consumed.',parent=dialog)
                finally:refresh()
            bar=ttk.Frame(dialog);bar.pack(fill='x',padx=6,pady=6)
            ttk.Button(bar,text='Search selected once',command=run_one).pack(side='left',padx=4)
            ttk.Button(bar,text='Close',command=dialog.destroy).pack(side='right',padx=4)
            refresh();dialog.transient(self.w);dialog.grab_set()
            try:self.w.wait_window(dialog)
            finally:session.close()
        self.with_vault(show)
    def discovery_workbench(self):
        profile=self.selected(self.pt)
        if not profile:return messagebox.showinfo('Discovery','List profiles and select an active self profile first.')
        def show(v):
            from . import discovery_workbench as work
            from .exposure import active_self
            active_self(v,profile)
            dialog=tk.Toplevel(self.w);dialog.title('Free discovery workbench');dialog.geometry('950x620')
            ttk.Label(dialog,text='Select up to five mapped or research-only broker domains. Research-only entries cannot submit removal requests. Search opens your normal browser and discloses your name. Paste only specific HTTPS listing URLs, one per line. No search result is saved or considered a verified exposure.',wraplength=900).pack(anchor='w',padx=8,pady=6)
            from .planning import ROUTES
            brokers=work.routes(self.core.registry,include_research=True)
            choices=tk.Listbox(dialog,selectmode='extended',exportselection=False,height=7)
            choices.pack(fill='x',padx=8)
            for b in brokers:choices.insert('end',b.name+' — '+b.domain+(' [search only; no removal route]' if b.domain in work.SEARCH_ONLY else ' [research only]' if b.domain not in ROUTES else ' [mapped]'))
            def ids():return [brokers[i].id for i in choices.curselection()]
            def act(kind):
                try:
                    selected=ids()
                    if kind=='watch':
                        if messagebox.askyesno('Enroll watches','Create recurring local reminders for these selected brokers? No search is sent.',parent=dialog):
                            r=work.enroll_watches(self.core.root,v,self.core.registry,profile,selected,confirmed=True,include_research=True)
                            messagebox.showinfo('Discovery',str(len(r['watch_ids']))+' watches enrolled or already present.',parent=dialog)
                    else:
                        selection=self.choose_search_names(v,profile,kind,dialog)
                        if selection:
                            names,addresses=selection
                            work.group_search(self.core.root,v,self.core.registry,profile,selected,kind,confirmed=True,include_research=True,approved_names=names,approved_addresses=addresses,address_confirmed=addresses is not None)
                except Exception:messagebox.showerror('Discovery','Select one to five current mapped or research-only brokers; operation rejected or unavailable.',parent=dialog)
            bar=ttk.Frame(dialog);bar.pack(fill='x',pady=4)
            for label,kind in [('Search Google','google'),('Search Bing','bing'),('Enroll watches','watch')]:
                ttk.Button(bar,text=label,command=lambda k=kind:act(k)).pack(side='left',padx=4)
            def select_due():
                try:
                    due=set(work.due_group(self.core.root,v,self.core.registry,profile,include_research=True))
                    choices.selection_clear(0,'end')
                    for n,b in enumerate(brokers):
                        if b.id in due:choices.selection_set(n)
                    if not due:messagebox.showinfo('Discovery','No current due mapped or research watches.',parent=dialog)
                except Exception:messagebox.showerror('Discovery','Due selection unavailable.',parent=dialog)
            ttk.Button(bar,text='Select next due group',command=select_due).pack(side='left',padx=4)
            entry=tk.Text(dialog,height=5,wrap='none');entry.pack(fill='x',padx=8)
            found=[]
            results=tk.Listbox(dialog,exportselection=False,height=6);results.pack(fill='both',expand=True,padx=8,pady=5)
            def triage():
                try:
                    data=work.candidates(self.core.root,v,self.core.registry,profile,ids(),entry.get('1.0','end-1c'),include_research=True)
                    found[:]=data['candidates'];results.delete(0,'end')
                    for r in found:results.insert('end',r['broker_id']+' — '+r['url'])
                    entry.delete('1.0','end')
                    messagebox.showinfo('Candidates',str(len(found))+' unverified candidates; '+str(data['rejected_count'])+' invalid/out-of-scope lines rejected.',parent=dialog)
                except Exception:messagebox.showerror('Candidates','Invalid or oversized input; select up to five mapped or research-only brokers.',parent=dialog)
            def open_one():
                selection=results.curselection()
                if not selection:return
                r=found[selection[0]]
                if r['broker_id'] not in ids():return messagebox.showinfo('Candidate','Select the original broker again.',parent=dialog)
                if messagebox.askyesno('Open candidate','Visit this unverified broker URL in your normal browser? The site may log the visit. Inspect your own listing before recording it separately.',parent=dialog):
                    try:work.open_candidate(self.core.root,v,self.core.registry,profile,r['broker_id'],r['url'],confirmed=True,include_research=True)
                    except Exception:messagebox.showerror('Candidate','Visit rejected or unavailable.',parent=dialog)
            def record_one():
                selection=results.curselection()
                if not selection:return
                r=found[selection[0]]
                if r['broker_id'] not in ids():return messagebox.showinfo('Candidate','Select the original broker again.',parent=dialog)
                if not messagebox.askyesno('Actual listing inspection','Confirm you just inspected this exact URL and will paste only your own single-record text, not a search snippet or other people’s details. No raw text is saved.',parent=dialog):return
                detail=tk.Toplevel(dialog);detail.title('Corroborate candidate');detail.geometry('760x420')
                ttk.Label(detail,text='Paste actual listing text. Name, email and phone must match without conflicting contact details. Inconclusive results are not saved.',wraplength=720).pack(anchor='w',padx=8,pady=6)
                excerpt=tk.Text(detail,wrap='word',height=12);excerpt.pack(fill='both',expand=True,padx=8,pady=6)
                def save():
                    value=excerpt.get('1.0','end-1c')
                    try:
                        data=work.record_candidate(self.core.root,v,self.core.registry,profile,r['broker_id'],r['url'],value,confirmed=True,include_research=True)
                        excerpt.delete('1.0','end');detail.destroy()
                        dialog.grab_set()
                        self.render_exposures(v)
                        messagebox.showinfo('Candidate evidence',words(data['state'])+' — source not authenticated; not verified deletion.',parent=dialog)
                    except Exception:messagebox.showerror('Candidate evidence','Review rejected or unavailable. No raw excerpt saved.',parent=detail if detail.winfo_exists() else dialog)
                buttons=ttk.Frame(detail);buttons.pack(fill='x',padx=4,pady=8)
                ttk.Button(buttons,text='Assess and record',command=save).pack(side='left',padx=4)
                ttk.Button(buttons,text='Cancel',command=detail.destroy).pack(side='right',padx=4)
                detail.transient(dialog);detail.grab_set();dialog.wait_window(detail)
                if dialog.winfo_exists():dialog.grab_set()
            bar2=ttk.Frame(dialog);bar2.pack(fill='x',pady=4)
            ttk.Button(bar2,text='Triage pasted URLs',command=triage).pack(side='left',padx=4)
            ttk.Button(bar2,text='Open selected candidate',command=open_one).pack(side='left',padx=4)
            ttk.Button(bar2,text='Corroborate selected',command=record_one).pack(side='left',padx=4)
            ttk.Button(bar2,text='Close and discard',command=dialog.destroy).pack(side='right',padx=4)
            dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
        self.with_vault(show)
    def show_watchlist(self):
        profile=self.selected(self.pt)
        if not profile:return messagebox.showinfo('Watchlist','Select an active self profile in Identity vault first.')
        def show(v):
            from .exposure import active_self
            active_self(v,profile)
            watch=self.core.discovery_watch(v)
            dialog=tk.Toplevel(self.w);dialog.title('Recurring discovery — selected profile');dialog.geometry('1180x600')
            ttk.Label(dialog,text='Local review reminders for the selected self profile. Search outcomes are operator observations, not verified exposure, absence or deletion.',wraplength=1040).pack(anchor='w',padx=8,pady=8)
            filters=ttk.Frame(dialog);filters.pack(fill='x',padx=8)
            due_only=tk.BooleanVar(value=False)
            summary=tk.StringVar()
            ttk.Label(filters,textvariable=summary).pack(side='right')
            tree=self.tree(dialog,[('Broker',200),('Next review UTC',230),('Outcome',160),('Review pattern',300),('Due',75)])
            snapshots={}
            def refresh():
                active_self(v,profile)
                rows=watch.list(profile_id=profile)
                due=sum(r['due'] for r in rows)
                tree.delete(*tree.get_children());snapshots.clear()
                for r in sorted(rows,key=lambda r:(not r['due'],r['review_priority'] if r['review_priority'] is not None else 4,r['next_review'] or '',r['id'])):
                    if due_only.get() and not r['due']:continue
                    data=watch.get(r['id'])
                    if data['profile_id']!=profile:raise ValueError('Watch changed')
                    snapshots[r['id']]=data
                    tree.insert('','end',iid=r['id'],values=(r['broker_id'],r['next_review'] or '—',r['last_outcome'] or 'Not reviewed',(r['pattern'] or 'unavailable').replace('_',' '),'Yes' if r['due'] else 'No'))
                summary.set(f'{due} due / {len(rows)} total')
            def action(kind):
                i=self.chosen(tree,'a broker')
                if not i or i not in snapshots:return
                try:
                    active_self(v,profile)
                    data=watch.get(i)
                    if data['profile_id']!=profile or data!=snapshots[i]:raise ValueError('Watch changed; refresh')
                    if kind in ('google','bing'):
                        selection=self.choose_search_names(v,profile,kind,dialog)
                        if selection:
                            if watch.get(i)!=data:raise ValueError('Watch changed')
                            names,addresses=selection
                            watch.launch(i,self.core.registry,kind,confirmed=True,approved_names=names,approved_addresses=addresses,address_confirmed=addresses is not None)
                    elif kind=='history':
                        history=watch.history(i,profile)
                        text='\n'.join(when(row['at'])+' UTC — '+words(row['outcome'])+' ('+words(row['source'])+')' for row in history['events'])
                        detail=tk.Toplevel(dialog);detail.title('Local review history');detail.geometry('820x400')
                        ttk.Label(detail,text=f"{len(history['events'])} retained events; {history['dropped']} older events omitted. No verified removal.",wraplength=760).pack(anchor='w',padx=8,pady=8)
                        body=tk.Text(detail,wrap='word');body.pack(fill='both',expand=True,padx=8,pady=4);body.insert('1.0',text or 'No reviews recorded.');body.configure(state='disabled')
                        ttk.Button(detail,text='Close',command=detail.destroy).pack(pady=6)
                        detail.transient(dialog);dialog.wait_window(detail)
                    elif kind=='remove':
                        if messagebox.askyesno('Remove watch','Remove only this recurring review schedule and its local history?',parent=dialog):
                            if watch.get(i)!=data:raise ValueError('Watch changed')
                            active_self(v,profile);watch.remove(i,confirmed=True,expected=data,profile_id=profile)
                    elif messagebox.askyesno('Record review','Confirm this is the actual search review outcome: '+words(kind)+'. This does not establish verified presence or absence.',parent=dialog):
                        watch.record(i,kind,attested=True,expected=data)
                    refresh()
                except Exception:messagebox.showerror('Watchlist','Operation rejected or unavailable. Refresh before retry.',parent=dialog)
            ttk.Checkbutton(filters,text='Due only',variable=due_only,command=refresh).pack(side='left')
            ttk.Button(filters,text='Refresh',command=refresh).pack(side='left',padx=4)
            bar=ttk.Frame(dialog);bar.pack(fill='x',pady=8)
            for label,kind in [('Google','google'),('Bing','bing'),('Reviewed','reviewed'),('No results','no_results'),('Potential match','potential_match'),('Blocked','blocked'),('Paywalled','paywalled'),('Defer','deferred'),('History','history'),('Remove','remove')]:
                ttk.Button(bar,text=label,command=lambda k=kind:action(k)).pack(side='left',padx=2)
            ttk.Button(bar,text='Close',command=dialog.destroy).pack(side='right',padx=2)
            refresh()
            dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
        self.with_vault(show)
    def add_watch_batch(self):
        profile=self.selected(self.pt)
        if not profile:return messagebox.showinfo('Bulk watches','Select an active self profile in Identity vault first.')
        def show(v):
            from .exposure import active_self
            from .discovery_workbench import enrollment_preview
            active_self(v,profile)
            watch=self.core.discovery_watch(v)
            dialog=tk.Toplevel(self.w);dialog.title('Bulk local discovery reminders');dialog.geometry('1050x620')
            ttk.Label(dialog,text='Select up to 25 current curated search domains. Each selection creates a local reminder due now, not an automatic search or removal. Existing reminders and review history are preserved.',wraplength=980).pack(anchor='w',padx=10,pady=8)
            tree=self.tree(dialog,[('Broker',230),('Domain',260),('Category',170),('Interval days',100),('Enrollment',180)])
            tree.configure(selectmode='extended')
            indexed={}
            def refresh():
                # Disable enrollment until the entire fresh preview is available.
                indexed.clear();tree.delete(*tree.get_children())
                try:
                    rows=enrollment_preview(v,self.core.registry,watch,profile)
                    labels={'not_enrolled':'Not enrolled','already_enrolled':'Already enrolled','alias_conflict':'Resolve alias manually'}
                    for b,state in rows:
                        tree.insert('','end',iid=b.id,values=(b.name,b.domain,b.category,b.interval_days,labels[state]))
                    indexed.update({b.id:(b.id,b.domain,b.interval_days) for b,state in rows if state=='not_enrolled'})
                    return True
                except Exception:
                    indexed.clear();tree.delete(*tree.get_children())
                    messagebox.showerror('Bulk watches','Preview unavailable. No new enrollment can be selected until refresh succeeds.',parent=dialog)
                    return False
            def enroll():
                selection=tree.selection()
                if not 1<=len(selection)<=25 or any(i not in indexed for i in selection):
                    return messagebox.showinfo('Bulk watches','Select one to 25 not-enrolled rows only.',parent=dialog)
                preview=[indexed[i] for i in selection]
                if not messagebox.askyesno('Confirm local reminders',f'Create {len(preview)} recurring local reminders for the selected profile? No external requests will be made.',parent=dialog):return
                try:
                    result=watch.add_batch(profile,self.core.registry,preview,confirmed=True)
                except Exception:
                    indexed.clear();tree.delete(*tree.get_children())
                    messagebox.showerror('Bulk watches','Enrollment could not be confirmed. Refresh to verify the saved state before retrying.',parent=dialog)
                    return
                indexed.clear()
                summary=f"{result['added']} added; {result['existing']} already enrolled. No external requests."
                if refresh():
                    messagebox.showinfo('Bulk watches',summary,parent=dialog)
                else:
                    messagebox.showwarning('Bulk watches',summary+' Enrollment was saved, but the preview could not be refreshed.',parent=dialog)
            bar=ttk.Frame(dialog);bar.pack(fill='x',pady=8)
            ttk.Button(bar,text='Select first 25 available',command=lambda:tree.selection_set(tuple(indexed)[:25])).pack(side='left',padx=4)
            ttk.Button(bar,text='Enroll selected',command=enroll).pack(side='left',padx=4)
            ttk.Button(bar,text='Refresh',command=refresh).pack(side='left',padx=4)
            ttk.Button(bar,text='Close',command=dialog.destroy).pack(side='right',padx=4)
            refresh()
            dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
        self.with_vault(show)
    def add_watch(self):
        selected=self.exposure_selection()
        if not selected:return
        if not messagebox.askyesno('Recurring review','Create a local recurring search reminder for the selected self profile and broker? No request is sent now.'):return
        def run(v):
            self.core.discovery_watch(v).add(selected[0],self.core.broker(selected[1]),confirmed=True)
            messagebox.showinfo('Watchlist','Recurring search review added. No external request made.')
        self.with_vault(run)
    def show_review_queue(self):
        def show(v):
            from .review_desk import Desk
            desk=Desk(self.core.root,v,self.core.registry,self.core.delivery,self.core.operations)
            dialog=tk.Toplevel(self.w);dialog.title('Due review workbench');dialog.geometry('960x560')
            ttk.Label(dialog,text='Review due items from all local trackers. Opening a page does not complete a task. No automatic sends, submissions or removal claims.',wraplength=900).pack(anchor='w',padx=10,pady=8)
            tree=self.tree(dialog,[('Review type',200),('State',220),('Due UTC',150),('Record ID',290)])
            rows={};selected=[None]
            info=tk.StringVar(value='Select a due task.')
            ttk.Label(dialog,textvariable=info,wraplength=900).pack(anchor='w',padx=10,pady=6)
            bar=ttk.Frame(dialog);bar.pack(fill='x',padx=10,pady=4)
            action=tk.StringVar();actionbox=Choice(bar,action,width=30);actionbox.pack(side='left',padx=4)
            visit=tk.StringVar();visitbox=Choice(bar,visit,width=15);visitbox.pack(side='left',padx=4)
            def choose(event=None):
                selected[0]=None;actionbox.set_values(());visitbox.set_values(());action.set('');visit.set('')
                key=self.selected(tree)
                if not key or key not in rows:return
                try:
                    item=rows[key];r=desk.snapshot(item['kind'],item['id'])
                    if r['item']!=item:raise ValueError('Refresh')
                    selected[0]=r;info.set(r['label']+' — '+words(item['state'])+'; no removal verified.')
                    actionbox.set_values(r['actions']);visitbox.set_values(r['visit'])
                    if r['actions']:action.set(r['actions'][0])
                    if r['visit']:visit.set(r['visit'][0])
                except Exception:info.set('Task changed or unavailable. Refresh.')
            def clear():
                rows.clear();selected[0]=None;actionbox.set_values(());visitbox.set_values(())
                action.set('');visit.set('');tree.delete(*tree.get_children())
            def refresh():
                clear()
                try:
                    for n,item in enumerate(desk.items()):
                        k=str(n);rows[k]=item;tree.insert('','end',iid=k,values=(item['kind'],item['state'],item['due'] or 'Needs review',item['id']))
                    info.set(str(len(rows))+' due reviews; select a task.');choose()
                    return True
                except Exception:
                    clear();info.set('Due reviews unavailable. Refresh before taking action.')
                    return False
            def record():
                r=selected[0]
                if not r:return messagebox.showinfo('Due review','Select a due task first.',parent=dialog)
                if not action.get():return messagebox.showinfo('Due review','This task has no outcome to record here. Use its original tracker.',parent=dialog)
                if not messagebox.askyesno('Actual event','Confirm this exact outcome actually occurred: '+words(action.get())+'. This is not verified deletion.',parent=dialog):return
                try:
                    desk.record(r,action.get(),attested=True)
                except Exception:
                    clear();info.set('Outcome not confirmed. Refresh and inspect saved state before retrying.')
                    messagebox.showerror('Due review','Outcome could not be confirmed. Refresh before retrying.',parent=dialog)
                    return
                clear()
                try:
                    refreshed=refresh()
                    self.refresh_due();self.refresh_delivery();self.render_exposures(v)
                    if not refreshed:raise ValueError('Refresh unavailable')
                except Exception:
                    messagebox.showwarning('Due review','Outcome saved, but a display could not be refreshed. Refresh before any further action.',parent=dialog)
            def launch():
                r=selected[0]
                if not r:return messagebox.showinfo('Due review','Select a due task first.',parent=dialog)
                if not visit.get():return messagebox.showinfo('Due review','This task has no page to open here. Use its original tracker.',parent=dialog)
                if not messagebox.askyesno('Browser handoff','Open the selected listing or guide, or disclose your name and broker domain to the selected search engine? No request submitted or task completed.',parent=dialog):return
                try:desk.visit(r,visit.get(),confirmed=True)
                except Exception:messagebox.showerror('Due review','Visit rejected or unavailable.',parent=dialog)
            ttk.Button(bar,text='Record actual outcome',command=record).pack(side='left',padx=4)
            ttk.Button(bar,text='Open selected',command=launch).pack(side='left',padx=4)
            ttk.Button(bar,text='Refresh',command=refresh).pack(side='left',padx=4)
            ttk.Button(bar,text='Close',command=dialog.destroy).pack(side='right',padx=4)
            ttk.Label(dialog,text='For presence/absence evidence, uncertain deliveries, and other specialized outcomes, use the original tracker. Legacy manual requests are not attributed to a profile.',wraplength=900).pack(anchor='w',padx=10,pady=6)
            tree.bind('<<TreeviewSelect>>',choose);refresh()
            dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
        self.with_vault(show)
    def exposure_selection(self):
        broker=self.selected(self.bt);profile=self.selected(self.pt)
        if not broker or not profile:
            messagebox.showinfo('Selection','Select a broker in Broker Directory and an active self profile in Identity Vault first.')
            return None
        return profile,broker
    def search_exposure(self,engine):
        selected=self.exposure_selection()
        if not selected:return
        def run(v):
            selection=self.choose_search_names(v,selected[0],engine,self.w)
            if selection:
                names,addresses=selection
                self.core.search_listing(v,*selected,engine,confirmed=True,approved_names=names,approved_addresses=addresses,address_confirmed=addresses is not None)
        self.with_vault(run)
    def api_search_exposure(self):
        selected=self.exposure_selection()
        if not selected:return
        if not messagebox.askyesno('Optional Brave Search API','Use your own Brave Search API key? This discloses your name and the selected broker domain to Brave. Confirm that you reviewed the provider terms and set a provider-side billing limit that prevents charges. The local limit is 100 attempts per UTC month, not a billing guarantee. No search results are saved.'):return
        key=self.ask_secret('Brave Search API key (not saved)')
        if not key:return
        def run(v):
            result=self.core.search_candidates(v,*selected,key,confirmed=True,billing_confirmed=True)
            messagebox.showinfo('Unverified candidates — Brave Search API',
                '\n'.join(result['urls']) or 'No matching-domain candidates returned. This does not establish absence.')
        self.with_vault(run)
    def show_info(self,title,text):messagebox.showinfo(title,text,parent=self.w)
    def search_for_me(self):
        from .self_search import dialog
        dialog(self)
    def next_steps(self):
        from .search_flow import show
        show(self)
    def photo_check(self):
        from .photo_details import dialog
        dialog(self)
    def records_check(self):
        from .records_check import dialog
        dialog(self)
    def add_listing(self):
        from .first_listing import dialog
        dialog(self)
    def render_exposures(self,v):
        self.xt.delete(*self.xt.get_children())
        for r in self.core.exposure_ledger(v).list(v):
            self.xt.insert('','end',iid=r['id'],values=(r['broker_id'],r['state'],r['confidence'],r['next_review'] or '—','Yes' if r['due'] else 'No'))
    def list_exposures(self):self.with_vault(self.render_exposures)
    def open_exposure(self):
        i=self.chosen(self.xt,'a listing')
        if i and messagebox.askyesno('Open listing','Open the saved listing in your normal browser? The website may record your visit.'):
            import webbrowser
            self.with_vault(lambda v:webbrowser.open(self.core.exposure_ledger(v).target(v,i)))
    def record_exposure(self):
        i=self.chosen(self.xt,'a listing')
        if not i:return
        outcome=self.observation.get()
        if not messagebox.askyesno('Actual observation','Confirm this outcome was observed at the exact listing: '+words(outcome)+'. A blocked page or omitted search result is not absence.'):return
        def record(v):
            self.core.exposure_ledger(v).record(v,i,outcome,attested=True)
            self.render_exposures(v)
        self.with_vault(record)
    def assess_listing_excerpt(self):
        i=self.chosen(self.xt,'a listing')
        if not i:return
        if not messagebox.askyesno('Local evidence review','Confirm you just inspected the exact saved broker listing and will enter only text from your own single record, not a search snippet, cached page or other people’s details. No text is sent or saved.'):return
        url=self.ask_secret('Exact HTTPS listing URL (no query or fragment)')
        if not url:return
        dialog=tk.Toplevel(self.w);dialog.title('Local listing evidence');dialog.geometry('780x440')
        ttk.Label(dialog,text='Paste the relevant plain text from your own single listing. Name, email and phone must corroborate. Missing details are inconclusive, never evidence of deletion.',wraplength=740).pack(anchor='w',padx=10,pady=8)
        entry=tk.Text(dialog,wrap='word',height=12);entry.pack(fill='both',expand=True,padx=10,pady=8)
        def submit():
            text=entry.get('1.0','end-1c')
            if len(text.encode('utf-8'))>65536:
                return messagebox.showerror('Evidence','Excerpt exceeds 64 KiB.',parent=dialog)
            entry.delete('1.0','end');dialog.destroy()
            def run(v):
                r=self.core.record_listing_excerpt(v,i,url,text,confirmed=True)
                self.render_exposures(v)
                messagebox.showinfo('Local evidence assessment',words(r['classification'])+' — '+words(r['state'])+'; source not authenticated. Not verified deletion.')
            self.with_vault(run)
        bar=ttk.Frame(dialog);bar.pack(fill='x',padx=6,pady=8)
        ttk.Button(bar,text='Assess and record',command=submit).pack(side='left',padx=4)
        ttk.Button(bar,text='Cancel',command=dialog.destroy).pack(side='right',padx=4)
        dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
    def exposure_history(self):
        i=self.chosen(self.xt,'a listing')
        if i:
            def show(v):
                rows=self.core.exposure_ledger(v).history(v,i)
                messagebox.showinfo('Observation history','\n'.join(when(r['at'])+' UTC — '+words(r['outcome']) for r in rows[-20:]))
            self.with_vault(show)
    def build_mailauth(self):
        ttk.Label(self.mailauth,text='Optional encrypted mailbox authorization',font=('Segoe UI',16,'bold')).pack(anchor='w',pady=(0,8))
        ttk.Label(self.mailauth,text='Use a dedicated mailbox and your own OAuth desktop client registration. Provider permissions can be broader than the read-only review performed here. Automatic emails use the saved Gmail sign-in only for exact messages you approved. Automatic email setup on Home shows what is still missing.',wraplength=900).pack(anchor='w',pady=(0,12))
        self.oauth_provider=tk.StringVar(value='gmail')
        bar=ttk.Frame(self.mailauth);bar.pack(fill='x')
        Choice(bar,self.oauth_provider,('gmail','outlook'),width=18).pack(side='left',padx=4)
        for label,fn in [('Enroll mailbox',self.enroll_mailbox),('Review saved inbox',self.review_saved_inbox),('Inspect reply',self.inspect_saved_reply),('Show status',self.refresh_mailauth),('Disconnect locally',self.disconnect_mailbox)]:
            ttk.Button(bar,text=label,command=fn).pack(side='left',padx=4)
        self.auth_status=tk.StringVar(value='Locked — unlock vault to view connection status.')
        ttk.Label(self.mailauth,textvariable=self.auth_status,wraplength=900).pack(anchor='w',pady=16)
        ttk.Label(self.mailauth,text='Enrollment requires a Google Desktop OAuth client JSON or Microsoft public-client application ID. See docs/oauth-cache.md in the repository. Store client configuration outside GitHub. Sign-in opens the official provider browser; enrollment checks access to the nominated mailbox before storing credentials. The window may be temporarily unresponsive during sign-in or review.',wraplength=900).pack(anchor='w')
        ttk.Label(self.mailauth,text='Disconnect removes the local cache, not provider consent. Revoke the application separately in your provider account settings when needed. Optional monitoring runs only during an explicitly started, time-limited local session.',wraplength=900).pack(anchor='w',pady=12)
        watchbar=ttk.Frame(self.mailauth);watchbar.pack(fill='x',pady=8)
        ttk.Button(watchbar,text='Start local monitor',command=lambda:self.start_monitor(False)).pack(side='left',padx=4)
        ttk.Button(watchbar,text='Start with mailbox',command=lambda:self.start_monitor(True)).pack(side='left',padx=4)
        ttk.Button(watchbar,text='Stop monitor',command=self.stop_monitor).pack(side='left',padx=4)
        ttk.Button(watchbar,text='Review possible breach notices',command=self.review_breach_notices).pack(side='left',padx=4)
        self.monitor_status=tk.StringVar(value='Monitor stopped.')
        ttk.Label(self.mailauth,textvariable=self.monitor_status,wraplength=900).pack(anchor='w',pady=4)
    def review_breach_notices(self):
        provider=self.oauth_provider.get()
        if not messagebox.askyesno('Breach notice review','Read up to 30 recent headers in your authorized dedicated inbox? Possible notices are untrusted hints only. No links, message bodies, or state changes.'):return
        def run(v):
            from .oauth_store import OAuthStore
            from .breach_mail import review_saved
            rows=review_saved(OAuthStore(self.core.root,v),provider,confirmed=True)
            messagebox.showinfo('Possible breach notices',str(len(rows))+' potential notices in recent headers. Sender not authenticated. Open your normal mailbox and independently verify the notice through the official provider website. No account breach established or records changed.')
        self.with_vault(run)
    def start_monitor(self,with_mail):
        if self.monitor_thread is not None and self.monitor_thread.is_alive():
            return messagebox.showinfo('Monitoring','A session is already running.')
        provider=self.oauth_provider.get() if with_mail else None
        if not messagebox.askyesno('Authorize monitoring','Start a local four-hour review session (every 15 minutes)? '+('Also review recent headers in the saved dedicated mailbox. ' if provider else 'No mailbox access. ')+'The unlocked key remains in memory during the session. No unattended submissions, browser searches or message content storage. Closing the application ends monitoring.'):return
        def start(v):
            from threading import Thread,Event
            from queue import SimpleQueue
            from .monitor_session import run
            self.monitor_stop=Event();self.monitor_events=SimpleQueue()
            self.monitor_thread=Thread(target=run,args=(self.core.root,v),kwargs={'confirmed':True,'provider':provider,'polls':16,'interval':900,'stop':self.monitor_stop,'emit':self.monitor_events.put},daemon=True)
            self.monitor_status.set('Monitoring session starting.')
            self.monitor_thread.start()
            self.w.after(250,self.read_monitor_events)
        self.with_vault(start)
    def read_monitor_events(self):
        from queue import Empty
        while True:
            try:r=self.monitor_events.get_nowait()
            except Empty:break
            if r['status']=='reviewed':
                count=sum(r['due_counts'].values())
                replies=r['possible_reply_requests']
                delta='' if r['newly_due_reviews'] is None else f" • +{r['newly_due_reviews']} newly due, {r['no_longer_due_reviews']} no longer due, {r['changed_due_reviews']} changed"
                mail='mail not checked' if replies is None else f'{replies} requests with possible replies'
                if r['newly_correlated_requests'] is not None:mail+=f" ({r['newly_correlated_requests']} newly correlated)"
                self.monitor_status.set(f"Poll {r['completed_polls']}/16 • {count} due reviews • "+mail+delta)
            else:self.monitor_status.set('Monitoring: '+words(r['status'])+f" • {r['completed_polls']} completed polls")
        if self.monitor_thread is not None and self.monitor_thread.is_alive():self.w.after(500,self.read_monitor_events)
    def stop_monitor(self):
        if self.monitor_stop is not None:
            self.monitor_stop.set()
            self.monitor_status.set('Stop requested; any active mailbox read may finish.')
    def show_oauth_status(self,v):
        info=self.core.oauth_status(v)
        self.auth_status.set(' • '.join(words(p)+': '+('saved authorization' if active else 'not enrolled') for p,active in info.items()))
    def refresh_mailauth(self):self.with_vault(self.show_oauth_status)
    def enroll_mailbox(self):
        provider=self.oauth_provider.get()
        if not messagebox.askyesno('Authorize persistent mailbox access','Retain encrypted renewable credentials for a dedicated mailbox you are authorized to access? Provider scopes may be broader than this application’s read-only review.'):return
        mailbox=self.ask_secret('Dedicated mailbox address')
        if not mailbox:return
        if provider=='gmail':
            client=filedialog.askopenfilename(parent=self.w,title='Google Desktop client JSON',filetypes=[('JSON configuration','*.json')])
        else:
            client=simpledialog.askstring('Microsoft public client','Application (client) ID',parent=self.w)
        if not client:return
        def run(v):
            from .oauth_sessions import EnrollmentError
            try:
                self.core.oauth_enroll(v,provider,mailbox,client,confirmed=True)
            except EnrollmentError as exc:
                return messagebox.showerror('Mailbox enrollment',str(exc))
            self.show_oauth_status(v)
            messagebox.showinfo('Mailbox','Encrypted authorization saved. No message sent.')
        self.with_vault(run)
    def review_saved_inbox(self):
        provider=self.oauth_provider.get()
        if not messagebox.askyesno('Review inbox','Authorize an on-demand read-only review of the saved dedicated mailbox?'):return
        def run(v):
            rows=self.core.oauth_review(v,provider,confirmed=True)
            detail='\n'.join(str(r.get('procedure_id','Ambiguous'))+' • '+str(r.get('request_id','review required'))+' • UID '+r['uid'] for r in rows)
            messagebox.showinfo('Unverified reply candidates',detail or 'No matching recent headers. This does not prove there are no replies.')
            self.show_oauth_status(v)
        self.with_vault(run)
    def inspect_saved_reply(self):
        provider=self.oauth_provider.get()
        if not messagebox.askyesno('Read-only review','Review correlated reply headers and optionally retrieve one selected message for local plain-text inspection? No content is saved.'):return
        def run(v):
            def choose(rows):
                summary='\n'.join(str(n+1)+'. '+r['procedure_id']+' / '+r['request_id'] for n,r in enumerate(rows))
                value=simpledialog.askinteger('Select reply','Unverified candidates:\n'+summary+'\n\nSelect a number to retrieve its plain-text preview.',minvalue=1,maxvalue=len(rows),parent=self.w)
                return None if value is None else value-1
            result=self.core.oauth_reply_detail(v,provider,confirmed=True,choose=choose)
            if result is None:
                return messagebox.showinfo('Reply review','No correlated message selected or available.')
            dialog=tk.Toplevel(self.w);dialog.title('Unverified broker reply');dialog.geometry('850x560')
            ttk.Label(dialog,text='Untrusted email. Sender is not authenticated; no state change. Verify in the provider mailbox before recording any outcome.',wraplength=810).pack(anchor='w',padx=10,pady=8)
            ttk.Label(dialog,text='Request: '+result['request_id']+' • Hint: '+words(result['category_hint']),wraplength=810).pack(anchor='w',padx=10)
            ttk.Label(dialog,text=result['suggested_review'],wraplength=810).pack(anchor='w',padx=10,pady=6)
            content=tk.Text(dialog,wrap='word',height=20)
            content.pack(fill='both',expand=True,padx=10,pady=8)
            content.insert('1.0',result['subject']+'\n\n'+(result['plain_text'] or 'No suitable plain-text body. Use the original mailbox.'))
            content.configure(state='disabled')
            from .reply_review import prepare,record
            prepared=prepare(v,self.core.delivery,result)
            bar=ttk.Frame(dialog);bar.pack(pady=8)
            event=tk.StringVar(value='')
            Choice(bar,event,prepared['actions'],width=26).pack(side='left',padx=4)
            def save():
                if not event.get():return
                if not messagebox.askyesno('Independent review','Confirm you independently verified the actual reply and its request association in your trusted mailbox/provider account. Record '+words(event.get())+' as an operator-attested outcome, not verified deletion?',parent=dialog):return
                try:
                    record(v,self.core.delivery,prepared,event.get(),attested=True,independently_reviewed=True)
                    dialog.destroy();self.refresh_delivery();self.refresh_due()
                except Exception:messagebox.showerror('Reply review','Request changed or outcome unavailable. Reopen and review.',parent=dialog)
            ttk.Button(bar,text='Record independently reviewed outcome',command=save,state='normal' if prepared['actions'] else 'disabled').pack(side='left',padx=4)
            ttk.Button(bar,text='Close preview',command=dialog.destroy).pack(side='left',padx=4)
            dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
        self.with_vault(run)
    def disconnect_mailbox(self):
        provider=self.oauth_provider.get()
        if not messagebox.askyesno('Disconnect','Delete this local credential cache? This does not revoke provider consent or stop already active requests.'):return
        def run(v):
            self.core.oauth_disconnect(v,provider,confirmed=True)
            self.show_oauth_status(v)
        self.with_vault(run)
    def build_planning(self):
        ttk.Label(self.planning,text='Select a planned exposure to review a linked email request or open an official form. Forms are never submitted for you. Emails send automatically only after you approve them in Automatic email requests or Standing approval.',wraplength=900).pack(anchor='w')
        bar=ttk.Frame(self.planning);bar.pack(fill='x',pady=8)
        ttk.Button(bar,text='Refresh plan',command=self.refresh_plan).pack(side='left',padx=4)
        ttk.Button(bar,text='Add a listing',command=self.add_listing).pack(side='left',padx=4)
        ttk.Button(bar,text='Batch review queue',command=self.batch_review_queue).pack(side='left',padx=4)
        ttk.Button(bar,text='Pause new external actions',command=lambda:self.change_pause(True)).pack(side='left',padx=4)
        ttk.Button(bar,text='Resume external actions',command=lambda:self.change_pause(False)).pack(side='left',padx=4)
        self.pause_status=tk.StringVar()
        ttk.Label(self.planning,textvariable=self.pause_status).pack(anchor='w',pady=4)
        self.plan_hint=tk.StringVar(value='Click Refresh plan to show your saved listings, or Add a listing to save your first one.')
        ttk.Label(self.planning,textvariable=self.plan_hint,wraplength=900).pack(anchor='w',pady=4)
        self.plan_tree=self.tree(self.planning,[('Broker ID',230),('Procedure',220),('Recommended review',260),('Exposure state',210)])
        actions=ttk.Frame(self.planning);actions.pack(fill='x',pady=8)
        ttk.Button(actions,text='Review selected email',command=self.send_selected_plan).pack(side='left',padx=4)
        ttk.Button(actions,text='Use saved Gmail',command=lambda:self.saved_gmail_action('exposure')).pack(side='left',padx=4)
        ttk.Button(actions,text='Open selected form',command=self.open_selected_plan).pack(side='left',padx=4)
        ttk.Button(actions,text='Standing approval (auto-send)',command=self.grant_standing_approval).pack(side='left',padx=4)
        ttk.Button(actions,text='Revoke standing approvals',command=self.revoke_standing_approvals).pack(side='left',padx=4)
        ttk.Button(actions,text='Request details',command=self.inspect_selected_plan).pack(side='left',padx=4)
        ttk.Button(actions,text='Track listing request',command=self.track_listing_request).pack(side='left',padx=4)
        ttk.Button(actions,text='Research lead',command=self.show_research_lead).pack(side='left',padx=4)
        checks=ttk.Frame(self.planning);checks.pack(fill='x',pady=4)
        ttk.Button(checks,text='Verify original listing',command=self.verify_original_listing).pack(side='left',padx=4)
        ttk.Button(checks,text='Automation dashboard',command=self.automation_dashboard).pack(side='left',padx=4)
        ttk.Button(checks,text='Automatic email setup',command=self.automatic_email_setup).pack(side='left',padx=4)
        ttk.Button(checks,text='Automatic email requests',command=self.automatic_email_requests).pack(side='left',padx=4)
        ttk.Button(checks,text='Automatic inbox handling',command=self.automatic_inbox_handling).pack(side='left',padx=4)
        ttk.Button(checks,text='Monthly re-checks',command=self.monthly_rechecks).pack(side='left',padx=4)
        ttk.Button(checks,text='Post-claim follow-ups',command=self.show_post_claim_followups).pack(side='left',padx=4)
        ttk.Button(checks,text='Profile follow-ups',command=self.show_profile_followups).pack(side='left',padx=4)
        ttk.Button(checks,text='Scheduled verification enrollment',command=self.manage_verification_enrollment).pack(side='left',padx=4)
        self.refresh_pause_status()
    def manage_verification_enrollment(self):
        i=self.selected(self.plan_tree)
        if not i:return messagebox.showinfo('Verification enrollment','Select an existing listing in the Removal Plan first.')
        def run(v):
            from . import verification_enrollment as enrollment
            from .listing_verification import context
            args=(self.core.root,v,self.core.registry,self.core.delivery,i)
            _,data,broker=context(*args)
            profile_id=data['profile_id']
            dialog=tk.Toplevel(self.w);dialog.title('Scheduled verification enrollment');dialog.geometry('690x345')
            ttk.Label(dialog,text='Broker: '+broker.name,wraplength=640).pack(anchor='w',padx=12,pady=8)
            ttk.Label(dialog,text='Local enrollment only. No automatic external requests are enabled in this version. The enrollment covers only this saved listing, expires after 30 days and can be withdrawn at any time.',wraplength=640).pack(anchor='w',padx=12,pady=8)
            status=tk.StringVar()
            ttk.Label(dialog,textvariable=status,wraplength=640).pack(anchor='w',padx=12,pady=8)
            def refresh():
                r=enrollment.status(*args)
                status.set(('Current enrollment until '+str(when(r['expires']))+' UTC' if r['current'] else 'No current enrollment')+' | '+('External actions paused' if r['paused'] else 'Scheduled network checks disabled'))
            def grant():
                if not messagebox.askyesno('Record local enrollment','Confirm this is your own corroborated listing and that the broker permits scheduled HTTPS HEAD status checks. Record or renew a 30-day local enrollment? This does not enable any network requests.',parent=dialog):return
                try:
                    _,latest,current_broker=context(*args)
                    if latest!=data or current_broker!=broker:raise ValueError('Listing changed')
                    enrollment.grant(*args,confirmed=True,terms_permit=True)
                    refresh()
                except Exception:messagebox.showerror('Verification enrollment','Enrollment rejected or unavailable. Review the listing and pause status.',parent=dialog)
            def withdraw():
                if not messagebox.askyesno('Withdraw enrollment','Remove the stored enrollment for this listing? Existing observations are retained.',parent=dialog):return
                try:
                    enrollment.withdraw(v,profile_id,i,confirmed=True)
                    refresh()
                except Exception:messagebox.showerror('Verification enrollment','Withdrawal or status refresh unavailable.',parent=dialog)
            bar=ttk.Frame(dialog);bar.pack(fill='x',padx=8,pady=10)
            ttk.Button(bar,text='Enroll or renew',command=grant).pack(side='left',padx=4)
            ttk.Button(bar,text='Withdraw',command=withdraw).pack(side='left',padx=4)
            ttk.Button(bar,text='Close',command=dialog.destroy).pack(side='right',padx=4)
            refresh();dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
        self.with_vault(run)
    def show_profile_followups(self):
        profile=self.selected(self.pt)
        if not profile:return messagebox.showinfo('Profile follow-ups','Select an active self profile first.')
        def show(v):
            from .removal_workbench import snapshot
            dialog=tk.Toplevel(self.w);dialog.title('Profile removal follow-ups');dialog.geometry('1160x610')
            ttk.Label(dialog,text='Email requests, tracked broker forms and exact-listing checks for the selected self profile. Related rows can overlap. Local review dates are not legal deadlines or proof of removal. No sending or external visits from this screen.',wraplength=1100).pack(anchor='w',padx=10,pady=8)
            bar=ttk.Frame(dialog);bar.pack(fill='x',padx=10,pady=4)
            due=tk.BooleanVar(value=True)
            info=tk.StringVar()
            ttk.Label(bar,textvariable=info).pack(side='right')
            tree=self.tree(dialog,[('Type',160),('Target / procedure',220),('State',215),('Review UTC',220),('Suggested next action',330)])
            indexed={}
            def refresh():
                indexed.clear();tree.delete(*tree.get_children());info.set('Unavailable')
                try:
                    data=snapshot(self.core.root,v,self.core.registry,self.core.delivery,profile)
                    for n,row in enumerate(data['rows']):
                        if due.get() and not row['due']:continue
                        key=str(n);indexed[key]=row
                        tree.insert('','end',iid=key,values=(row['kind'].replace('_',' '),row['label'],row['state'].replace('_',' '),row['review_at'] or ('Needs review' if row['due'] else '—'),row['next_action']))
                    info.set(f"{data['due_rows']} due / {len(data['rows'])} tracked review rows")
                except Exception:messagebox.showerror('Profile follow-ups','Local records or authorization unavailable.',parent=dialog)
            ttk.Checkbutton(bar,text='Due only',variable=due,command=refresh).pack(side='left')
            ttk.Button(bar,text='Refresh',command=refresh).pack(side='left',padx=4)
            def open_tracker():
                row=indexed.get(self.chosen(tree,'a follow-up'))
                if not row:return
                try:
                    fresh=snapshot(self.core.root,v,self.core.registry,self.core.delivery,profile)
                    if row not in fresh['rows']:raise ValueError('Task changed')
                    if row['kind']=='email_request':
                        self.navigate('delivery');self.refresh_delivery()
                        if not self.dt.exists(row['id']):raise ValueError('Request unavailable')
                        self.dt.selection_set(row['id']);self.dt.see(row['id'])
                    elif row['kind']=='exact_listing':
                        # No implicit visit or verification: only select the original tracker.
                        self.navigate('planning');self.render_plan(v)
                        if not self.plan_tree.exists(row['id']):raise ValueError('Listing unavailable')
                        self.plan_tree.selection_set(row['id']);self.plan_tree.see(row['id'])
                    else:
                        self.navigate('privacy_services');self.render_service_cases(v)
                        if not self.st.exists(row['id']):raise ValueError('Case unavailable')
                        self.st.selection_set(row['id']);self.st.see(row['id'])
                    dialog.destroy()
                except Exception:
                    messagebox.showerror('Profile follow-ups','Task changed or is unavailable. Refresh first.',parent=dialog)
            footer=ttk.Frame(dialog);footer.pack(fill='x',pady=8)
            ttk.Button(footer,text='Select in original tracker',command=open_tracker).pack(side='left',padx=8)
            ttk.Button(footer,text='Close',command=dialog.destroy).pack(side='right',padx=8)
            dialog.transient(self.w);dialog.grab_set();refresh();self.w.wait_window(dialog)
        self.with_vault(show)
    def show_post_claim_followups(self):
        profile=self.selected(self.pt)
        if not profile:return messagebox.showinfo('Follow-ups','Select your active self profile in Identity vault first.')
        chosen=[None]
        def show(v):
            from .listing_verification import followup_rows
            rows=followup_rows(self.core.root,v,self.core.registry,self.core.delivery,profile)
            dialog=tk.Toplevel(self.w);dialog.title('Post-claim listing follow-ups');dialog.geometry('1060x520')
            ttk.Label(dialog,text='Derived local schedule for current directly linked claims. No external checks are automatic. Open an exact listing review to record actual observations.',wraplength=1000).pack(anchor='w',padx=10,pady=8)
            tree=self.tree(dialog,[('Broker',190),('Status',270),('Follow-up',260),('Due UTC',230),('Due?',75)])
            indexed={row['id']:row for row in rows}
            for row in rows:tree.insert('','end',iid=row['id'],values=(row['broker'],row['status'].replace('_',' '),row['reason'].replace('_',' '),row['due'],'Yes' if row['is_due'] else 'No'))
            def select():
                i=self.chosen(tree,'a listing')
                if not i:return
                try:
                    fresh={r['id']:r for r in followup_rows(self.core.root,v,self.core.registry,self.core.delivery,profile)}
                    if fresh.get(i)!=indexed.get(i):raise ValueError('Task changed')
                    if fresh[i]['status']=='correlation_unavailable':
                        return messagebox.showinfo('Follow-ups','Resolve the current broker mapping and original request locally before reviewing this listing. No external visit is available.',parent=dialog)
                    chosen[0]=i;dialog.destroy()
                except Exception:
                    messagebox.showerror('Follow-ups','Task changed or unavailable. Close and refresh.',parent=dialog)
            bar=ttk.Frame(dialog);bar.pack(fill='x',pady=6)
            ttk.Button(bar,text='Review selected listing',command=select).pack(side='left',padx=6)
            ttk.Button(bar,text='Close',command=dialog.destroy).pack(side='right',padx=6)
            dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
        self.with_vault(show)
        if chosen[0]:self.verify_original_listing(chosen[0])
    def verify_original_listing(self,exposure_id=None):
        i=exposure_id or self.chosen(self.plan_tree,'a listing')
        if not i:return
        def run(v):
            from . import listing_verification as verify
            args=(self.core.root,v,self.core.registry,self.core.delivery,i)
            _,expected,_=verify.context(*args)
            dialog=tk.Toplevel(self.w);dialog.title('Original listing verification');dialog.geometry('760x540')
            ttk.Label(dialog,text='Review the original URL, not the search results or provider email. Explicit absence means only that the listing was not found at the inspected URL. Login walls, CAPTCHA, redirects and network errors are inconclusive.',wraplength=710).pack(anchor='w',padx=10,pady=8)
            info=tk.StringVar()
            def refresh():
                r=verify.review(*args)
                info.set(words(r['status'])+' • '+str(r['guided_absence_checks'])+' guided checks after current claim. Follow-up: '+(when(r['followup_due']) or 'Not scheduled')+' ('+words(r['followup_reason'])+')')
            ttk.Label(dialog,textvariable=info,wraplength=710).pack(anchor='w',padx=10,pady=8)
            def visit():
                if messagebox.askyesno('Visit listing','Open the exact saved listing in your browser? The site may log the visit.',parent=dialog):
                    try:verify.open_original(*args,confirmed=True)
                    except Exception:messagebox.showerror('Verification','Visit unavailable or rejected.',parent=dialog)
            ttk.Button(dialog,text='Open original listing',command=visit).pack(anchor='w',padx=10,pady=4)
            def probe_status():
                if not messagebox.askyesno('One status check','Send one HTTPS HEAD request to the exact saved listing on a currently mapped broker? The provider may log the visit. Confirm its terms permit this check. No page body, redirects, retry or automatic state changes.',parent=dialog):return
                try:
                    from .listing_probe import probe
                    result=probe(*args,confirmed=True)
                    messagebox.showinfo('HTTP status hint',str(result['http_status'] or 'Unavailable')+' — '+words(result['classification'])+'. Inspect the actual listing manually. No observation recorded.',parent=dialog)
                except Exception:messagebox.showerror('HTTP status hint','Check rejected or unavailable. Use normal browser inspection.',parent=dialog)
            ttk.Button(dialog,text='Check HTTP status once',command=probe_status).pack(anchor='w',padx=10,pady=4)
            def assess_content():
                if not messagebox.askyesno('One content assessment','Confirm this saved URL is your own single-record public listing and that the provider permits automated GET retrieval. Send one request without credentials, redirects or scripts? Only transient text match flags are shown. No observation is saved.',parent=dialog):return
                try:
                    from .content_probe import inspect
                    r=inspect(*args,confirmed=True,terms_permit=True,single_record=True)
                    messagebox.showinfo('Content assessment',words(r['classification'])+' — manual inspection required. No listing state changed; no absence or deletion established.',parent=dialog)
                except Exception:messagebox.showerror('Content assessment','Check rejected or unavailable. Inspect manually.',parent=dialog)
            ttk.Button(dialog,text='Assess permitted listing content once',command=assess_content).pack(anchor='w',padx=10,pady=4)
            def capture_selection():
                from .playwright_assist import available
                if not available():return messagebox.showinfo('Optional browser','Install the optional browser build or use the manual excerpt review.',parent=dialog)
                if not messagebox.askyesno('Selected-text review','Open the exact saved listing in an isolated browser with site JavaScript disabled? Confirm the site permits this visit. Redirects may still issue requests; no login, CAPTCHA interaction or form submission. Select only your own single listing text.',parent=dialog):return
                try:
                    from .browser_evidence import session
                    def choose():
                        return messagebox.askokcancel('Select listing text','In the separate browser highlight only your own listing text. Then return here and press OK. If the page is blocked or incomplete, cancel.',parent=dialog)
                    def approve(result):
                        return messagebox.askyesno('Save corroboration','Name, email and phone matched without conflicting contacts. Confirm the selection is your own single listing, not a cached result. Save encrypted flags and digest only?',parent=dialog)
                    r=session(*args,confirmed=True,select=choose,approve=approve,channel='msedge' if sys.platform=='win32' else None)
                    if r.get('state_changed'):
                        dialog.destroy();self.render_plan(v)
                        messagebox.showinfo('Listing evidence',words(r['state'])+' — not verified deletion.')
                    else:messagebox.showinfo('Listing evidence',words(r['state'])+' — no observation saved.',parent=dialog)
                except Exception:messagebox.showerror('Listing evidence','Browser selection unavailable or rejected. Use manual inspection.',parent=dialog if dialog.winfo_exists() else self.w)
            ttk.Button(dialog,text='Capture selected browser text',command=capture_selection).pack(anchor='w',padx=10,pady=4)
            choice=tk.StringVar(value='inconclusive')
            Choice(dialog,choice,verify.MARKERS,{'explicit_listing_not_found':'Page says the listing was not found','http_404_or_410':'Page not found (HTTP 404 or 410)'},width=35).pack(anchor='w',padx=10,pady=5)
            ttk.Label(dialog,text='Exact inspected HTTPS URL (no query or fragment; use the saved URL for a blocked or inconclusive attempt):',wraplength=710).pack(anchor='w',padx=10)
            url=ttk.Entry(dialog,width=85,show='*');url.pack(fill='x',padx=10,pady=5)
            def save():
                if not messagebox.askyesno('Attest observation','Confirm this was an actual fresh inspection of the saved listing. An HTTP error or explicit not-found notice is not proof of backend deletion.',parent=dialog):return
                try:
                    verify.record(*args,url.get(),choice.get(),expected=expected,attested=True)
                    url.delete(0,'end');dialog.destroy()
                    self.render_plan(v)
                    messagebox.showinfo('Verification',words(verify.review(*args)['status'])+' — not verified backend deletion.')
                except Exception:messagebox.showerror('Verification','Review rejected or unavailable. Reopen if the listing changed.',parent=dialog if dialog.winfo_exists() else self.w)
            bar=ttk.Frame(dialog);bar.pack(fill='x',padx=6,pady=8)
            ttk.Button(bar,text='Record observation',command=save).pack(side='left',padx=4)
            ttk.Button(bar,text='Close',command=dialog.destroy).pack(side='right',padx=4)
            refresh();dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
        self.with_vault(run)
    def track_listing_request(self):
        i=self.chosen(self.plan_tree,'a listing')
        if not i:return
        if not messagebox.askyesno('Track selected listing','Create an encrypted reminder for this specific listing? This does not submit a request. Review previous procedure-wide and email records before sending anything.'):return
        def run(v):
            from .listing_requests import start
            ident=start(self.core.root,v,self.core.registry,i,confirmed=True)
            messagebox.showinfo('Listing request','Reminder created or already present. Review the Broker privacy request in Privacy services. No request submitted.\nCase: '+ident)
        self.with_vault(run)
    def show_research_lead(self):
        i=self.chosen(self.plan_tree,'a listing')
        if not i:return
        def run(v):
            from .research_handoff import selected,open_lead
            try:r=selected(self.core.root,v,self.core.registry,i)
            except ValueError:return messagebox.showinfo('Research lead','No current research lead for this listing. '+('External actions are paused; resume them in Removal plan first.' if self.core.is_paused() else 'Use Open selected form or Review selected email if its broker has a documented route.'))
            dialog=tk.Toplevel(self.w);dialog.title('Unverified research lead');dialog.geometry('760x300')
            ttk.Label(dialog,text=r['domain']+' — research only; not a verified adapter',font=('Segoe UI',14,'bold')).pack(anchor='w',padx=10,pady=10)
            ttk.Label(dialog,text=r['note']+' No profile or listing data is sent by this app. Verify the official instructions and check previous requests before any manual submission.',wraplength=700).pack(anchor='w',padx=10,pady=8)
            def visit(kind):
                if messagebox.askyesno('Research handoff','Open this fixed research link in your normal browser? No automatic submission.\n'+r[kind],parent=dialog):
                    try:open_lead(self.core.root,v,self.core.registry,i,kind,confirmed=True)
                    except Exception:messagebox.showerror('Research','Visit rejected or unavailable.',parent=dialog)
            for label,kind in [('Primary research source','source'),('Supporting research','secondary'),('Investigate possible form','form')]:
                ttk.Button(dialog,text=label,command=lambda k=kind:visit(k)).pack(anchor='w',padx=10,pady=4)
            ttk.Button(dialog,text='Close',command=dialog.destroy).pack(anchor='e',padx=10,pady=8)
            dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
        self.with_vault(run)
    def inspect_selected_plan(self):
        i=self.chosen(self.plan_tree,'a listing')
        if not i:return
        def show(v):
            messagebox.showinfo('Request details',readable(self.core.inspect_plan_item(v,i)))
        self.with_vault(show)
    def open_selected_plan(self):
        i=self.chosen(self.plan_tree,'a listing')
        if not i:return
        if not messagebox.askyesno('Official form','Open the reviewed form for this selected exposure? No form data will be submitted.'):return
        self.with_vault(lambda v:self.core.open_plan_form(v,i,confirmed=True))
    def send_selected_plan(self):
        i=self.selected(self.plan_tree)
        if not i:return
        inputs=self.mailbox_inputs()
        if not inputs:return
        def run(v):
            def approve(msg):
                return messagebox.askyesno('Review exact request','To: '+str(msg['To'])+'\nSubject: '+str(msg['Subject'])+'\n\n'+msg.get_content()+'\nSend this exact email for the selected exposure?')
            result=self.core.send_plan_item(v,i,*inputs,approve=approve,dedicated_confirmed=True)
            self.refresh_delivery();self.refresh_due()
            self.render_plan(v)
            messagebox.showinfo('Delivery state',result['state']+' — not verified removal.')
        self.with_vault(run)
    def refresh_mode(self):
        from .auto_send import summary
        self.mode.set(summary(self.core.root,self.core.is_paused()))
    def refresh_pause_status(self):
        self.refresh_mode()
        from .controls import migration_blocked,present,RECOVERY
        if migration_blocked(self.core.root) or present(self.core.root,RECOVERY):self.pause_status.set('Inspection-only or retired/pending migration — resume blocked')
        else:self.pause_status.set('Paused' if self.core.is_paused() else 'New external actions allowed; individual consent still required')
    def change_pause(self,value):
        if not messagebox.askyesno('External actions','Pause new managed operations?' if value else 'Resume new managed operations? Individual approval remains required.'):return
        try:
            self.core.set_paused(value,confirmed=True)
            self.refresh_pause_status()
            self.plan_tree.delete(*self.plan_tree.get_children())
        except Exception:messagebox.showerror('External actions','The pause setting could not be changed. Check that the data folder is available and try again.')
    def render_plan(self,v):
        rows=self.core.removal_plan(v)
        self.plan_tree.delete(*self.plan_tree.get_children())
        for r in rows:
            self.plan_tree.insert('','end',iid=r['exposure_id'],values=(r['broker_id'],r['procedure_id'] or '—',r['recommended_action'],r['state']))
        self.plan_hint.set(str(len(rows))+' saved listing'+('' if len(rows)==1 else 's')+'. Batch review queue gathers the ones that are ready.' if rows else 'No listings are saved yet. Click Add a listing to save a page you found about yourself.')
        self.refresh_pause_status()
    def batch_review_queue(self):
        """Prepare all ready items for one sitting; every item is still approved individually."""
        def run(v):
            from .batch_review import prepare,still_current
            args=(self.core.root,v,self.core.registry,self.core.delivery,self.core.operations)
            dialog=tk.Toplevel(self.w);dialog.title('Batch review queue — local only');dialog.geometry('1080x620');dialog.transient(self.w)
            ttk.Label(dialog,text='Prepared locally from the Removal plan. Nothing is sent or opened until you approve each item. Email items show the exact message before sending; forms open the official page for you to fill in manually.',wraplength=1020).pack(anchor='w',padx=12,pady=8)
            summary=tk.StringVar();ttk.Label(dialog,textvariable=summary,wraplength=1020).pack(anchor='w',padx=12)
            from .first_listing import next_step
            guide=ttk.Frame(dialog);guide.pack(fill='x',padx=12);guide.fixed_row=True
            advice=tk.StringVar();ttk.Label(guide,textvariable=advice,wraplength=800,font=('Segoe UI',11,'bold')).pack(side='left')
            advance=ttk.Button(guide)
            body=ttk.Frame(dialog);body.pack(fill='both',expand=True,padx=12,pady=6)
            t=ttk.Treeview(body,columns=('Broker','Route','Procedure'),show='headings',height=12,selectmode='browse')
            for name,width in (('Broker',300),('Route',140),('Procedure',260)):t.heading(name,text=name);t.column(name,width=width,anchor='w')
            t.pack(side='left',fill='both',expand=True)
            preview=tk.Text(body,width=46,height=14,wrap='word');preview.pack(side='left',fill='both',padx=(8,0))
            preview.configure(state='disabled')
            state={'items':{},'skipped':set(),'mailbox':None}
            def show_preview(_event=None):
                sel=t.selection();preview.configure(state='normal');preview.delete('1.0','end')
                if sel and sel[0] in state['items']:
                    p=state['items'][sel[0]]['preview']
                    lines=[words(k)+': '+(', '.join(v) if isinstance(v,list) else str(when(v))) for k,v in p.items() if v]
                    preview.insert('1.0','\n\n'.join(lines))
                preview.configure(state='disabled')
            def refresh():
                result=prepare(*args)
                state['items']={i['exposure_id']:i for i in result['items'] if i['exposure_id'] not in state['skipped']}
                t.delete(*t.get_children())
                for i in state['items'].values():
                    t.insert('','end',iid=i['exposure_id'],values=(i['priority']+' | '+i['broker'],'Email' if i['method']=='email' else 'Official form',i['procedure_id']))
                held={}
                for h in result['held']:held[h['reason']]=held.get(h['reason'],0)+1
                summary.set('Status: '+words(result['status'])+' | '+str(len(state['items']))+' ready | held: '+(', '.join(k.replace('_',' ')+' '+str(n) for k,n in sorted(held.items())) or 'none')+(' | skipped this session: '+str(len(state['skipped'])) if state['skipped'] else ''))
                text,label,action=next_step(result['status'],result['held'])
                advice.set(text);advance.pack_forget()
                if action:
                    advance.configure(text=label,command=lambda:(close(),self.add_listing() if action=='listing' else self.navigate(action)))
                    advance.pack(side='right',padx=4)
                children=t.get_children()
                if children:t.selection_set(children[0]);t.focus(children[0])
                show_preview()
            def approve():
                sel=t.selection()
                if not sel:return
                item=state['items'][sel[0]]
                try:
                    if not still_current(*args,item):
                        messagebox.showinfo('Batch review','This item changed since it was prepared. The list will refresh; review it again.',parent=dialog);return refresh()
                    if item['method']=='email':
                        if state['mailbox'] is None:state['mailbox']=self.mailbox_inputs()
                        if state['mailbox'] is None:return
                        def exact(msg):
                            return messagebox.askyesno('Review exact request','To: '+str(msg['To'])+'\nSubject: '+str(msg['Subject'])+'\n\n'+msg.get_content()+'\nSend this exact email for the selected exposure?',parent=dialog)
                        result=self.core.send_plan_item(v,item['exposure_id'],*state['mailbox'],approve=exact,dedicated_confirmed=True)
                        if result['state']=='cancelled':return
                        messagebox.showinfo('Delivery state',result['state']+' — not verified removal.',parent=dialog)
                    else:
                        if not messagebox.askyesno('Official form','Open the reviewed official form for '+item['broker']+'? Nothing is filled in or submitted automatically. Record the outcome with Track listing request after you submit.',parent=dialog):return
                        self.core.open_plan_form(v,item['exposure_id'],confirmed=True)
                        state['skipped'].add(item['exposure_id'])
                except Exception:
                    messagebox.showerror('Batch review','Operation rejected. Nothing further was sent. No details logged.',parent=dialog)
                finally:
                    if dialog.winfo_exists():
                        self.refresh_delivery();self.refresh_due();self.render_plan(v);refresh()
            def skip():
                sel=t.selection()
                if sel:state['skipped'].add(sel[0]);refresh()
            def close():
                state['mailbox']=None;dialog.destroy()
            t.bind('<<TreeviewSelect>>',show_preview)
            buttons=ttk.Frame(dialog);buttons.pack(fill='x',padx=12,pady=8)
            ttk.Button(buttons,text='Review and approve selected',command=approve).pack(side='left',padx=4)
            ttk.Button(buttons,text='Skip selected',command=skip).pack(side='left',padx=4)
            ttk.Button(buttons,text='Refresh queue',command=refresh).pack(side='left',padx=4)
            ttk.Button(buttons,text='Close',command=close).pack(side='right',padx=4)
            dialog.protocol('WM_DELETE_WINDOW',close)
            refresh()
        self.with_vault(run)
    def configure_scheduled_backup(self):
        from . import scheduled_backup as sb
        try:current=sb.config(self.core.root)
        except Exception:current=None
        if current:
            if messagebox.askyesno('Scheduled backups','Scheduled backups are ON to '+current['destination']+' (keep '+str(current['keep'])+'). Turn them off? Existing backups are kept.'):
                sb.disable(self.core.root,confirmed=True);messagebox.showinfo('Scheduled backups','Turned off. Unregister the PrivacyGuardian-ScheduledBackup task too.')
            return
        if not messagebox.askyesno('Scheduled backups — opt in','This uses the optional Windows local review key (enroll it first), which lets software running as your Windows account unlock the vault. Each scheduled run writes an encrypted, authenticated backup to a folder you choose outside the data directory and keeps the newest copies. Restoring still needs your passphrase. Choose a folder on encrypted storage. Continue?'):return
        folder=filedialog.askdirectory(parent=self.w,title='Choose an existing backup folder outside the data directory')
        if not folder:return
        keep=simpledialog.askinteger('Scheduled backups','How many scheduled backups to keep (1-60)?',initialvalue=7,minvalue=1,maxvalue=60,parent=self.w)
        if keep is None:return
        ops=messagebox.askyesno('Scheduled backups','Also include operational request ledgers (sensitive plaintext metadata)?')
        try:
            sb.enable(self.core.root,folder,keep=keep,include_operations=ops,confirmed=True)
            messagebox.showinfo('Scheduled backups','Turned on. Register the daily task with deploy/windows/register-scheduled-backup.ps1. Status is written to scheduled-backup-status.json.')
        except Exception:messagebox.showerror('Scheduled backups','Folder rejected. Choose an existing folder outside the data directory.')
    def discovery_task(self,action):
        from .one_folder import updater_script,launch_job
        script=updater_script()
        if script is None:
            return messagebox.showinfo('Discovery','Manage PrivacyGuardian-ScheduledDiscovery in the Windows release or use the registration script.')
        if messagebox.askyesno('Daily discovery',action+' the Windows daily discovery task? Registration requires separate confirmation.'):
            try:launch_job(script,action,'Discovery')
            except Exception:messagebox.showerror('Discovery','Task launcher unavailable. Check Task Scheduler.')

    def configure_scheduled_discovery(self):
        from . import scheduled_discovery as sd
        if (self.core.root/sd.NAME).exists():
            if messagebox.askyesno('Scheduled discovery','Scheduled discovery is enrolled. Revoke it now? The stored API key is deleted. Also unregister the PrivacyGuardian-ScheduledDiscovery task.'):
                sd.revoke(self.core.root,confirmed=True);self.discovery_task('Unschedule')
            else:self.discovery_task('Schedule')
            return
        profile=self.selected(self.pt)
        if not profile:return messagebox.showinfo('Scheduled discovery','Select your own active self profile in Identity vault first.')
        if not messagebox.askyesno('Scheduled discovery — opt in','Unattended daily searches will send this profile\'s legal name and due broker domains to Brave Search, using an API key stored with Windows protection for 30 days. It needs the optional local review key. Results are only counted and shown as a reminder; nothing is recorded, contacted or submitted. Confirm you have a provider-side billing limit that prevents charges. Continue?'):return
        limit=simpledialog.askinteger('Scheduled discovery','Searches per daily run (1-5)?',initialvalue=3,minvalue=1,maxvalue=5,parent=self.w)
        if limit is None:return
        key=simpledialog.askstring('API key','Brave Search API key (stored protected for 30 days)',show='*',parent=self.w)
        if not key:return
        def run(v):
            sd.enroll(self.core.root,v,profile,key,limit=limit,confirmed=True,billing_confirmed=True)
            self.discovery_task('Schedule')
        self.with_vault(run)
    def grant_standing_approval(self):
        i=self.selected(self.plan_tree)
        if not i:return messagebox.showinfo('Standing approval','Select a planned exposure whose recommended review is an email request.')
        def run(v):
            from . import auto_send
            from .oauth_store import OAuthStore
            store=OAuthStore(self.core.root,v)
            msg,digest=auto_send.preview(self.core.root,v,self.core.registry,self.core.delivery,self.core.operations,store,i)
            if not messagebox.askyesno('Standing approval — exact message','To: '+str(msg['To'])+'\nFrom: '+str(msg['From'])+'\nSubject: '+str(msg['Subject'])+'\n\n'+msg.get_content()+'\nAllow the scheduled task to send THIS exact email once, without asking again, within 30 days? Any change to the message cancels the approval.'):return
            typed=simpledialog.askstring('Standing approval','Type SEND AUTOMATICALLY to confirm',parent=self.w)
            if typed!='SEND AUTOMATICALLY':return messagebox.showinfo('Standing approval','Not approved.')
            r=auto_send.grant(self.core.root,v,self.core.registry,self.core.delivery,self.core.operations,store,i,digest,confirmed=True)
            self.refresh_mode();messagebox.showinfo('Standing approval','Approved until '+r['expires']+'. Register the daily task with deploy/windows/register-auto-send.ps1. Revoke any time from Removal plan.')
        self.with_vault(run)
    def automatic_email_requests(self):
        """Phase 1: review every not-yet-used reviewed email request for one self profile and pre-approve them."""
        def run(v):
            from . import auto_send
            from .oauth_store import OAuthStore
            from .outbound import BY_EMAIL,ProfileIssue
            ids=sorted(v.active_self_ids())
            if not ids:return messagebox.showinfo('Automatic email requests','Add your own profile in Identity vault first.')
            pid=ids[0]
            if len(ids)>1:
                n=simpledialog.askinteger('Automatic email requests','Which of your '+str(len(ids))+' self profiles (1-'+str(len(ids))+')?',parent=self.w,minvalue=1,maxvalue=len(ids))
                if n is None:return
                pid=ids[n-1]
            store=OAuthStore(self.core.root,v)
            try:rows=auto_send.initial_candidates(self.core.root,v,self.core.delivery,store,pid)
            except ProfileIssue as e:
                if messagebox.askyesno('Check your profile',str(e)+'\n\nOpen your profile there now?'):self.view_profile(pid,'emails')
                return
            except ValueError as e:return messagebox.showinfo('Automatic email requests',str(e)+'. Enroll Gmail in Mailbox authorization and resume external actions, then try again.')
            if not rows:return messagebox.showinfo('Automatic email requests','Every reviewed email route already has a request for this profile.')
            d=tk.Toplevel(self.w);d.title('Automatic email requests — exact messages');d.transient(self.w)
            ttk.Label(d,text='Read each email, then choose Include or Skip. Included emails are sent from your saved Gmail by the scheduled task, at most '+str(auto_send.MAX_PER_RUN)+' per run. Each is sent once, exactly as shown, within 30 days. Each email gives that company your name and email (people-search sites also get your city and state), even if it has no record of you. All of them are on California\'s 2026 data broker registry, meaning they told the state they sell personal data. Any change to your profile or mailbox cancels it. Pause external actions to stop everything.',wraplength=760,justify='left').pack(anchor='w',padx=10,pady=6)
            chosen={};count=tk.StringVar(value='0 of '+str(len(rows))+' included')
            tree=ttk.Treeview(d,columns=('to','by','choice'),show='headings',height=8,selectmode='browse')
            for k,t,w in (('to','Email to',330),('by','Finds you by',190),('choice','Your choice',160)):tree.heading(k,text=t);tree.column(k,width=w)
            for r in rows:tree.insert('','end',iid=r['procedure_id'],values=(r['message']['To'],'Email address' if r['procedure_id'] in BY_EMAIL else 'Name, city and state','Not included'))
            tree.pack(fill='x',padx=10)
            if not v.get(pid)['attributes'].get('records_email') and any(r['procedure_id'] in BY_EMAIL for r in rows):
                ttk.Label(d,text='Sending from a new address? Companies that find you by email cannot match it. First add your usual address under Email companies may know in View / Edit Profile.',wraplength=760,justify='left').pack(anchor='w',padx=10,pady=(4,0))
            box=tk.Text(d,width=100,height=16,wrap='word');box.pack(fill='both',expand=True,padx=10,pady=6)
            def show(_event=None):
                m=next(r['message'] for r in rows if r['procedure_id']==tree.selection()[0]) if tree.selection() else None
                box.configure(state='normal');box.delete('1.0','end')
                if m:box.insert('end','To: '+str(m['To'])+'\nFrom: '+str(m['From'])+'\nSubject: '+str(m['Subject'])+'\n\n'+m.get_content())
                box.configure(state='disabled')
            def choose(include):
                if not tree.selection():return
                k=tree.selection()[0]
                if include:chosen[k]=next(r['digest'] for r in rows if r['procedure_id']==k)
                else:chosen.pop(k,None)
                tree.set(k,'choice','Included' if include else 'Skipped');count.set(str(len(chosen))+' of '+str(len(rows))+' included')
                following=tree.next(k)
                if following:tree.selection_set(following);tree.focus(following);tree.see(following);show()
            tree.bind('<<TreeviewSelect>>',show)
            first=rows[0]['procedure_id'];tree.selection_set(first);tree.focus(first);show()
            pick=ttk.Frame(d);pick.pack(fill='x',padx=10)
            ttk.Button(pick,text='Include this email',command=lambda:choose(True)).pack(side='left')
            ttk.Button(pick,text='Skip this email',command=lambda:choose(False)).pack(side='left',padx=4)
            ttk.Label(pick,textvariable=count).pack(side='left',padx=8)
            typed=tk.StringVar()
            row=ttk.Frame(d);row.pack(fill='x',padx=10,pady=8)
            ttk.Label(row,text='Type SEND AUTOMATICALLY to approve the included emails:').pack(side='left')
            ttk.Entry(row,textvariable=typed,width=24).pack(side='left',padx=6)
            def approve():
                if not chosen:return messagebox.showinfo('Automatic email requests','Include at least one email first.',parent=d)
                if typed.get()!='SEND AUTOMATICALLY':return messagebox.showinfo('Automatic email requests','Not approved.',parent=d)
                try:result=auto_send.grant_initial(self.core.root,v,self.core.delivery,store,pid,dict(chosen),confirmed=True)
                except ValueError as e:return messagebox.showerror('Automatic email requests',str(e),parent=d)
                d.destroy();self.refresh_mode()
                from .one_folder import updater_script,launch_job
                script=updater_script()
                if script and messagebox.askyesno('Automatic email requests',str(result['approved'])+' requests approved until '+result['expires'][:10]+'. Turn on the daily automatic run now? A window opens to register it; the optional local review key must be enrolled (Maintenance).'):
                    try:launch_job(script,'Schedule','AutoSend')
                    except Exception:messagebox.showerror('Automatic email requests','Could not open the scheduler window.')
                elif not script:messagebox.showinfo('Automatic email requests','Approved. Register the daily task with deploy/windows/register-auto-send.ps1.')
            ttk.Button(row,text='Approve included',command=approve).pack(side='left',padx=4)
            ttk.Button(row,text='Cancel',command=d.destroy).pack(side='left')
            d.grab_set();self.w.wait_window(d)
        self.with_vault(run)
    def automatic_inbox_handling(self):
        """Phase 2: turn read-only automatic handling of broker replies on or off and show what it did."""
        def run(v):
            from . import inbox_auto
            from .outbound import PROCEDURES
            on=inbox_auto.enabled(self.core.root,v)
            d=tk.Toplevel(self.w);d.title('Automatic inbox handling');d.transient(self.w)
            ttk.Label(d,text=('On. ' if on else 'Off. ')+'When on, a daily task reads replies to your sent removal emails in your saved Gmail (read-only, at most '+
                      str(inbox_auto.MAX_MESSAGES)+' per run). Replies Gmail confirms came from the broker are recorded in the tracker when they clearly say received, done, '
                      'or need something. Confirmation links are opened only on a reviewed broker address. Everything unclear is left for you. A broker saying done is not proof of removal. '
                      'Pause external actions to stop it.',wraplength=720,justify='left').pack(anchor='w',padx=10,pady=6)
            ttk.Label(d,text='Waiting for your review',font=('Segoe UI',12,'bold')).pack(anchor='w',padx=10)
            queue=self.tree(d,[('Received UTC',155),('Broker',240),('Review needed',420)])
            pending={}
            def refresh_queue():
                pending.clear();queue.delete(*queue.get_children())
                for item in inbox_auto.pending_reviews(self.core.delivery,v):
                    label=PROCEDURES.get(item['procedure_id'],{}).get('sender_domain','Unknown')
                    key=queue.insert('','end',values=(item['seen'][:16],label,inbox_auto.LABELS.get(item['action'],'Review reply')))
                    pending[key]=item
            def reviewed():
                item=pending.get(self.selected(queue))
                if not item:return
                if not messagebox.askyesno('Finish local review','Have you reviewed this reply in the original mailbox? This clears only the reminder. It does not follow a link, send email or change a removal claim.',parent=d):return
                try:inbox_auto.mark_reviewed(self.core.delivery,v,item,confirmed=True)
                except ValueError:messagebox.showinfo('Review changed','Refresh and check this reply again.',parent=d)
                refresh_queue()
            refresh_queue()
            ttk.Button(d,text='Mark selected reply reviewed',command=reviewed).pack(anchor='w',padx=10)
            ttk.Label(d,text='Recent inbox activity').pack(anchor='w',padx=10)
            box=tk.Text(d,width=90,height=6,wrap='word');box.pack(fill='both',expand=True,padx=10)
            rows=inbox_auto.findings(self.core.delivery,vault=v)
            for r in rows:
                box.insert('end',r['seen'][:16].replace('T',' ')+'  '+PROCEDURES.get(r['procedure_id'],{}).get('target',r['procedure_id'])+': '+('Reviewed' if r['action'].startswith('reviewed_') else inbox_auto.LABELS.get(r['action'],'Check reply'))+'\n')
            if not rows:box.insert('end','Nothing handled yet.\n')
            box.configure(state='disabled')
            row=ttk.Frame(d);row.pack(fill='x',padx=10,pady=8)
            from .one_folder import updater_script,launch_job
            def turn_on():
                if simpledialog.askstring('Automatic inbox handling','Type HANDLE INBOX to turn it on:',parent=d)!='HANDLE INBOX':
                    return messagebox.showinfo('Automatic inbox handling','Not turned on.',parent=d)
                inbox_auto.enable(self.core.root,v,confirmed=True);d.destroy()
                script=updater_script()
                if script and messagebox.askyesno('Automatic inbox handling','Turned on. Register the daily run now? A window opens to register it; the optional local review key must be enrolled (Maintenance).'):
                    try:launch_job(script,'Schedule','Inbox')
                    except Exception:messagebox.showerror('Automatic inbox handling','Could not open the scheduler window.')
                elif not script:messagebox.showinfo('Automatic inbox handling','Turned on. Run PrivacyGuardian.exe --inbox-auto-once from a scheduled task.')
            def turn_off():
                inbox_auto.disable(self.core.root);d.destroy()
                script=updater_script()
                if script and messagebox.askyesno('Automatic inbox handling','Turned off. Also remove the daily task?'):
                    try:launch_job(script,'Unschedule','Inbox')
                    except Exception:messagebox.showerror('Automatic inbox handling','Could not open the scheduler window.')
            ttk.Button(row,text='Turn off' if on else 'Turn on',command=turn_off if on else turn_on).pack(side='left',padx=4)
            ttk.Button(row,text='Close',command=d.destroy).pack(side='left')
            d.grab_set();self.w.wait_window(d)
        self.with_vault(run)
    def monthly_rechecks(self):
        """Phase 4: turn monthly listing re-checks on or off, see the hints, and confirm a listing that came back."""
        def run(v):
            from . import recheck
            on=recheck.enabled(self.core.root,v)
            rows=recheck.listings(self.core.root,v,self.core.registry,self.core.delivery,self.core.operations)
            d=tk.Toplevel(self.w);d.title('Monthly re-checks');d.transient(self.w)
            ttk.Label(d,text=('On. ' if on else 'Off. ')+'When on, a daily task checks each listing you asked a broker to remove, once every 30 days and at most '+
                      str(recheck.MAX_PER_RUN)+' per day, with one status request to the exact page. It only notifies you: a status code is not proof. '
                      'If a listing may be back, open it, and click "It\'s back" only if you really see yourself there; that reopens the request.',wraplength=720,justify='left').pack(anchor='w',padx=10,pady=6)
            tree=ttk.Treeview(d,columns=('broker','request','checked','result','evidence'),show='headings',height=10)
            for c,t,w in (('broker','Broker',180),('request','Request',150),('checked','Last check',150),('result','Result',205),('evidence','Guided verification',300)):
                tree.heading(c,text=t);tree.column(c,width=w)
            for r in rows:
                tree.insert('','end',iid=r['exposure_id'],values=(r['broker'],r['request_state'].replace('_',' '),(r['last_checked'] or 'not yet')[:16].replace('T',' '),
                            recheck.LABELS.get(r['last_result'],'Due' if r['due'] else 'Not due yet'),('Due - ' if r['verify_due'] else '')+r['verification']))
            tree.pack(fill='both',expand=True,padx=10)
            if not rows:ttk.Label(d,text='No listings qualify yet: record where you were found (Exposure review) and send or submit the request first.').pack(anchor='w',padx=10)
            bar=ttk.Frame(d);bar.pack(fill='x',padx=10,pady=8)
            from .one_folder import updater_script,launch_job
            def open_listing():
                sel=tree.selection()
                if not sel:return
                from .listing_verification import open_original
                if messagebox.askyesno('Open listing','Open the recorded listing page in your browser?',parent=d):
                    try:open_original(self.core.root,v,self.core.registry,self.core.delivery,sel[0],confirmed=True)
                    except Exception:messagebox.showerror('Monthly re-checks','Listing unavailable or external actions paused.',parent=d)
            def verify():
                sel=tree.selection()
                if sel:
                    d.destroy()
                    self.verify_original_listing(sel[0])
            ttk.Button(bar,text='Verify selected',command=verify).pack(side='left',padx=4)
            def back():
                sel=tree.selection()
                if not sel or not messagebox.askyesno("It's back",'Confirm that you looked at the page yourself and it shows you again. This reopens the request.',parent=d):return
                try:r=recheck.confirm_back(self.core.root,v,self.core,sel[0],confirmed=True)
                except (ValueError,KeyError) as e:return messagebox.showerror('Monthly re-checks',str(e),parent=d)
                if r['request_reopened']:tree.delete(sel[0])
                else:tree.set(sel[0],'result',recheck.LABELS['reviewed'])
                messagebox.showinfo('Monthly re-checks','Recorded. '+('The request is reopened: use One-click opt-out or the email renewal again.' if r['request_reopened'] else 'The request was not marked complete yet, so it stays open as it is.'),parent=d)
            def turn_on():
                if simpledialog.askstring('Monthly re-checks','Type RECHECK MONTHLY to turn it on:',parent=d)!='RECHECK MONTHLY':
                    return messagebox.showinfo('Monthly re-checks','Not turned on.',parent=d)
                recheck.enable(self.core.root,v,confirmed=True);d.destroy()
                script=updater_script()
                if script and messagebox.askyesno('Monthly re-checks','Turned on. Register the daily task now? A window opens to register it; the optional local review key must be enrolled (Maintenance).'):
                    try:launch_job(script,'Schedule','Recheck')
                    except Exception:messagebox.showerror('Monthly re-checks','Could not open the scheduler window.')
            def turn_off():
                recheck.disable(self.core.root);d.destroy()
                script=updater_script()
                if script and messagebox.askyesno('Monthly re-checks','Turned off. Also remove the daily task?'):
                    try:launch_job(script,'Unschedule','Recheck')
                    except Exception:messagebox.showerror('Monthly re-checks','Could not open the scheduler window.')
            ttk.Button(bar,text='Open listing',command=open_listing).pack(side='left',padx=4)
            ttk.Button(bar,text="It's back",command=back).pack(side='left',padx=4)
            ttk.Button(bar,text='Turn off' if on else 'Turn on',command=turn_off if on else turn_on).pack(side='left',padx=4)
            ttk.Button(bar,text='Close',command=d.destroy).pack(side='left')
            d.grab_set();self.w.wait_window(d)
        self.with_vault(run)
    def revoke_standing_approvals(self):
        if not messagebox.askyesno('Standing approvals','Revoke all standing approvals for automatic sending?'):return
        def run(v):
            from . import auto_send
            auto_send.revoke(self.core.root,v,confirmed=True);self.refresh_mode();messagebox.showinfo('Standing approvals','All standing approvals revoked.')
        self.with_vault(run)
    def refresh_plan(self):
        self.with_vault(self.render_plan)
    def build_maintenance(self):
        ttk.Label(self.maintenance,text='Local application health and key maintenance',font=('Segoe UI',16,'bold')).pack(anchor='w')
        bar=ttk.Frame(self.maintenance);bar.pack(fill='x',pady=10)
        from .health_check import panel
        ttk.Button(bar,text='Health check',command=lambda:panel(self)).pack(side='left',padx=4)
        ttk.Button(bar,text='Run local diagnostics',command=self.refresh_health).pack(side='left',padx=4)
        ttk.Button(bar,text='Change vault passphrase',command=self.change_passphrase).pack(side='left',padx=4)
        ttk.Button(bar,text='Stage migration copy',command=self.stage_rotation).pack(side='left',padx=4)
        ttk.Button(bar,text='Scheduled monitor status',command=self.show_scheduled_status).pack(side='left',padx=4)
        ttk.Button(bar,text='Run locked check now',command=self.run_locked_check).pack(side='left',padx=4)
        servicebar=ttk.Frame(self.maintenance);servicebar.pack(fill='x',pady=4)
        ttk.Button(servicebar,text='Enroll OS local review key',command=self.enroll_service_key).pack(side='left',padx=4)
        ttk.Button(servicebar,text='Revoke local review key',command=self.revoke_service_key).pack(side='left',padx=4)
        ttk.Button(servicebar,text='Run authorized review',command=self.run_service_review).pack(side='left',padx=4)
        ttk.Button(servicebar,text='Scheduled backups',command=self.configure_scheduled_backup).pack(side='left',padx=4)
        ttk.Button(servicebar,text='Check for updates',command=self.check_for_updates).pack(side='left',padx=4)
        from .update_watch import Watch
        self.update_watch=Watch(self.core.root)
        self.update_note=tk.StringVar(value='Automatic release checks off')
        ttk.Button(servicebar,text='Find recovery backup',command=self.find_backup).pack(side='left',padx=4)
        ttk.Button(servicebar,text='Toggle daily update checks',command=self.toggle_updates).pack(side='left',padx=4)
        ttk.Label(self.maintenance,textvariable=self.update_note).pack(anchor='w')
        auditbar=ttk.Frame(self.maintenance);auditbar.pack(fill='x',pady=4)
        from .windows_tray import install
        install(self,auditbar)
        ttk.Button(auditbar,text='Authenticate local databases',command=self.authenticate_databases).pack(side='left',padx=4)
        ttk.Button(auditbar,text='Scheduled run history',command=self.show_run_history).pack(side='left',padx=4)
        ttk.Button(auditbar,text='Compare recovery copy',command=self.compare_recovery_copy).pack(side='left',padx=4)
        ttk.Button(auditbar,text='Compare operational backup',command=self.compare_operational_backup).pack(side='left',padx=4)
        self.health_text=tk.StringVar(value='Run diagnostics to inspect local database integrity and procedure freshness.')
        ttk.Label(self.maintenance,textvariable=self.health_text,wraplength=930,justify='left').pack(anchor='w',pady=8)
        ttk.Label(self.maintenance,text='Diagnostics do not verify live broker integrations or provider credentials. Passphrase change keeps the same data encryption key, and old backups retain their previous passphrase. Close other instances and make a verified backup first.',wraplength=930).pack(anchor='w',pady=12)
    def compare_recovery_copy(self):
        if not self.core.is_paused():return messagebox.showinfo('Recovery comparison','Pause external actions first. Close other instances and stop scheduled reviews.')
        if not messagebox.askyesno('Offline recovery comparison','Confirm all other instances and scheduled reviews are stopped. Compare a staged rotated inspection copy to the paused source? Neither directory will be activated or modified.'):return
        destination=filedialog.askdirectory(parent=self.w,title='Choose existing rotated inspection copy')
        if not destination:return
        old=self.ask_secret('Current source vault passphrase')
        if old is None:return
        new=self.ask_secret('Rotated inspection copy passphrase')
        if new is None:return
        try:
            from .recovery_rehearsal import compare
            self.health_text.set(readable(compare(self.core.root,Path(destination),old,new,confirmed=True)))
        except Exception:messagebox.showerror('Recovery comparison','Comparison rejected or data differs. Do not activate this copy.')
    def compare_operational_backup(self):
        if not self.core.is_paused():
            return messagebox.showinfo('Backup comparison','Pause external actions in Removal plan first. Close other instances and stop scheduled reviews.',parent=self.w)
        if not messagebox.askyesno('Offline backup comparison','Confirm all other instances and scheduled reviews are stopped. Compare an authenticated operational backup with this paused data directory? Neither directory will be modified or activated.',parent=self.w):return
        source=filedialog.askdirectory(parent=self.w,title='Choose authenticated PG-BACKUP-3 backup folder')
        if not source:return
        old=self.ask_secret('Backup vault passphrase')
        if old is None:return
        current=self.ask_secret('Current vault passphrase')
        if current is None:return
        self.health_text.set('Backup comparison not completed. No activation authorized.')
        try:
            report=self.core.compare_operational_backup(Path(source),old,current,confirmed=True)
            labels={'unchanged':'Unchanged','different':'Different','backup_only':'Only in backup','current_only':'Only in current data'}
            rows=['Operational backup comparison — inspection only']
            rows.extend(f"{name}: {labels[state]}" for name,state in report['members'].items())
            counts=report['consent']['counts']
            rows.append('Consent comparison (aggregate; categories can overlap):')
            rows.append(f"Matched profiles: {counts['matched']} | Backup only: {counts['backup_only']} | Current only: {counts['current_only']}")
            rows.append(f"Authorization changed: {counts['authorization_changed']} | Currently revoked: {counts['currently_revoked']}")
            rows.append(f"History consent changed: {counts['history_consent_changed']} | Case consent changed: {counts['case_consent_changed']}")
            rows.append(f"History permission lost: {counts['history_permission_lost']} | Case permission lost: {counts['case_permission_lost']}")
            rows.append(f"Current history expired: {counts['current_history_expired']} | Current case permission not current: {counts['current_case_not_current']}")
            manual=report['requests']['manual'];delivery=report['requests']['delivery']
            rows.append('Removal request comparison (aggregate):')
            rows.append(f"Manual: matched {manual['matched']} | Backup only {manual['backup_only']} | Current only {manual['current_only']} | Changed {manual['changed']}")
            rows.append(f"Manual state changed: {manual['state_changed']} | History changed: {manual['history_changed']}")
            rows.append(f"Email: matched {delivery['matched']} | Backup only {delivery['backup_only']} | Current only {delivery['current_only']} | Changed {delivery['changed']}")
            rows.append(f"Email request ID changed: {delivery['request_id_changed']} | State changed: {delivery['state_changed']}")
            rows.append(f"Email history changed: {delivery['history_changed']} | Follow-up changed: {delivery['followup_changed']}")
            rows.append(f"Uncertain email states: backup {delivery['backup_uncertain']} | Current {delivery['current_uncertain']} | Current review required {delivery['current_review_required']}")
            rows.extend(['','Current consent and request reconciliation are required even if every member is unchanged.','No activation, merge or external action authorized.'])
            self.health_text.set('\n'.join(rows))
        except Exception:
            messagebox.showerror('Backup comparison','Comparison rejected. Check the passphrases, authenticated backup format and offline data state. Do not activate the backup.',parent=self.w)
    def authenticate_databases(self):
        def run(v):
            from .maintenance import authenticated_diagnostics
            self.health_text.set(readable(authenticated_diagnostics(self.core.root,v.key)))
        self.with_vault(run)
    def show_run_history(self):
        try:
            from .service_runs import Runs,publication_status
            path=self.core.root/'service-runs.db'
            if not path.exists():return messagebox.showinfo('Review runs','No scheduled execution history.')
            self.health_text.set('Local run history (30-day retention):\n'+readable({'runs':Runs(self.core.root).summary(),'latest_snapshot':publication_status(self.core.root)})+'\nNo indication of successful external removal.')
        except Exception:messagebox.showerror('Review runs','Run history unavailable.')
    def find_backup(self):
        from .scheduled_backup import recovery_candidate
        limit=simpledialog.askinteger('Recovery','Recent scheduled copies to verify, newest first (1-12)',initialvalue=3,minvalue=1,maxvalue=12,parent=self.w)
        if limit is None:return
        secret=self.ask_secret('Backup passphrase for local verification')
        if secret is None:return
        try:r=recovery_candidate(self.core.root,secret,limit=limit)
        except Exception:return messagebox.showerror('Recovery','No authenticated copy found. Check your backup folder and passphrase.')
        self.health_text.set('Verified '+r['folder']+' ('+str(r['files'])+' files). Newer copies that did not verify: '+str(r['skipped'])+'. No restore performed.')
    def toggle_updates(self):
        watch=self.update_watch
        if not watch.enabled and not messagebox.askyesno('Release checks','Check GitHub now and every 24 hours while this app is open? GitHub receives network metadata. No vault information, downloads or installation.'):return
        watch.toggle(confirmed=True)
        self.update_note.set('Daily checks enabled for this session' if watch.enabled else 'Automatic release checks off')
        self.poll_updates()
    def poll_updates(self):
        status=self.update_watch.poll()
        if status:self.update_note.set('Daily checks on - '+status)
    def check_for_updates(self):
        from .one_folder import updater_script,launch_update
        script=updater_script()
        if script is None:return self.check_release_version()
        if not messagebox.askyesno('Check for updates','Open the Centurion updater in a new window? It checks the public GitHub Releases, verifies and self-tests any new build on fictional data and asks before switching. Your vault is not read or changed.'):return
        try:launch_update(script);self.health_text.set('Updater opened in a separate window. When it finishes, close Centurion and start it again.')
        except Exception:messagebox.showerror('Check for updates','Could not open the updater. Run "Update Centurion.cmd" in the Centurion folder instead.')
    def check_release_version(self):
        if not messagebox.askyesno('Release check','Check the public GitHub release version? GitHub will receive your network metadata, but no vault data. Nothing will be downloaded or installed.'):return
        try:
            from .release_check import check
            r=check(self.core.root,confirmed=True)
            self.health_text.set('Installed: '+r['installed']+' • '+words(r['status'])+(' • published: '+r['latest'] if 'latest' in r else '')+'\nNo publisher signature verification or automatic installation.')
            if messagebox.askyesno('Release check','Open the official repository release page in your browser? Verify release provenance before installing.'):
                from .controls import require_running
                require_running(self.core.root)
                import webbrowser
                webbrowser.open(r['release_page'])
        except Exception:messagebox.showerror('Release check','Version check unavailable.')
    def enroll_service_key(self):
        if sys.platform not in ('win32','linux'):return messagebox.showinfo('Local review','No supported OS credential provider. Continue using locked or manually unlocked monitoring.')
        if not messagebox.askyesno('Optional OS key enrollment','Allow this OS account to decrypt the full vault key without a passphrase for up to 30 days? Linux requires an available unlocked Secret Service keyring. Other software running as this account may be able to recover the key, including access to saved OAuth credentials. The scheduled review itself is local-only, but automatic emails and the other daily runs you turn on also use this key. Use only on a trusted computer. This does not install a task.'):return
        secret=self.ask_secret('Vault passphrase')
        if secret is None:return
        try:
            from .service_credentials import enroll
            r=enroll(self.core.root,secret,confirmed=True)
            messagebox.showinfo('Local review','Credential enrolled until '+str(when(r['expires']))+' UTC. Register the optional scheduled task separately.')
        except Exception:messagebox.showerror('Local review','Enrollment rejected. Revoke any existing enrollment before retrying.')
    def revoke_service_key(self):
        if not messagebox.askyesno('Revoke local review','Delete the local protected credential and its last status? Stop any running scheduled review first. Copies and previously unlocked processes are unaffected.'):return
        try:
            from .service_credentials import revoke
            r=revoke(self.core.root,confirmed=True)
            messagebox.showinfo('Local review','Local credential disabled. Remove the optional scheduled task separately. '+('Verify or remove the keyring entry manually; deletion is not guaranteed.' if r['keyring_cleanup']!='not_applicable' else ''))
        except Exception:messagebox.showerror('Local review','Revocation failed.')
    def run_service_review(self):
        if not messagebox.askyesno('Local review','Run one local aggregate check using the optional OS protected key? No mailbox or broker contact.'):return
        try:
            from .service_runs import scheduled as run
            self.health_text.set(readable(run(self.core.root)))
        except Exception:messagebox.showerror('Local review','Review unavailable.')
    def stage_rotation(self):
        if self.monitor_thread is not None and self.monitor_thread.is_alive():
            return messagebox.showinfo('Rotation','Stop the monitoring session first.')
        if not messagebox.askyesno('Stage rotation','Close all other instances and make a verified backup first. Create a separate inspection-only copy under a new data key? The active source is not replaced. Operational history and duplicate protection are copied; mailbox credentials are excluded.'):return
        parent=filedialog.askdirectory(parent=self.w,title='Choose parent for a new rotated inspection directory')
        if not parent:return
        name=simpledialog.askstring('Directory','New folder name (must not already exist)',parent=self.w)
        if not name or name in ('.','..') or Path(name).name!=name or '/' in name or chr(92) in name or ':' in name:return
        old=self.ask_secret('Current vault passphrase')
        if old is None:return
        new=self.ask_secret('New unique passphrase')
        if new is None:return
        if new!=self.ask_secret('Repeat new passphrase'):
            return messagebox.showerror('Rotation','Passphrases differ.')
        try:
            result=self.core.stage_rotation(Path(parent)/name,old,new,confirmed=True,include_operations=True)
            messagebox.showinfo('Rotation','Authenticated migration inspection copy created, including operational ledgers. Original vault unchanged. Do not activate this copy; reconcile current authorization and request ledgers first.')
        except Exception:messagebox.showerror('Rotation','Staging rejected or unavailable. Original vault not replaced.')
    def show_scheduled_status(self):
        r=read_status(self.core.root)
        change=r.get('change')
        delta='' if change is None else f" • net change since previous check: {change['total']:+d}"
        self.health_text.set('Locked monitor: '+words(r['freshness'])+(' • '+words(r['status'])+' • '+str(when(r['checked_at']))+' UTC • due count: '+str(r['total'])+delta if 'status' in r else '')+'\nEncrypted discovery and exposure schedules and current subject authorization are not checked. A recent snapshot does not prove a timer is installed or running.')
    def run_locked_check(self):
        try:
            write_status(self.core.root)
            self.show_scheduled_status()
        except Exception:messagebox.showerror('Monitor','Local snapshot unavailable.')
    def refresh_health(self):
        try:
            self.health_text.set(readable(self.core.health()))
        except Exception:messagebox.showerror('Diagnostics','Local health check failed.')
    def change_passphrase(self):
        if not messagebox.askyesno('Passphrase maintenance','Confirm other instances are closed and you have a verified backup. Change the wrapping passphrase, not the underlying data key?'):return
        old=self.ask_secret('Current passphrase')
        if old is None:return
        new=self.ask_secret('New passphrase')
        if new is None:return
        if new!=self.ask_secret('Repeat new passphrase'):return messagebox.showerror('Passphrase','Passphrases differ.')
        try:
            self.core.change_passphrase(old,new,confirmed=True)
            if desktop_unlock.state(self.core.root)=='saved':
                try:desktop_unlock.remember(self.core.root,new,confirmed=True)
                except Exception:messagebox.showwarning('Vault','Unlock needs your new passphrase next time.',parent=self.w)
            messagebox.showinfo('Passphrase','Passphrase changed. Older backups still require their original passphrase.')
            self.refresh_health()
        except Exception:messagebox.showerror('Passphrase','Change rejected or failed. Check the current passphrase and backup. Do not remove a stale lock until all instances are closed.')
    def build_profiles(self):
        from .privacy_home import Overview
        self.overview=Overview(self)
        row=ttk.Frame(self.profiles);row.pack(fill='x')
        ttk.Label(row,text='Profiles are encrypted locally.').pack(side='left')
        if desktop_unlock.location(self.core.root):
            self.unlock_button=ttk.Button(row,command=self.configure_unlock)
            self.unlock_button.pack(side='left',padx=12)
            self.refresh_unlock()
        bar=ttk.Frame(self.profiles);bar.pack(fill='x',pady=10)
        for name,cmd in [('Initialize',self.init_vault),('List IDs',self.list_profiles),('Identify profiles',self.identify_profiles),('Add profile',self.add_profile),('Edit aliases',self.edit_aliases),('Edit addresses',self.edit_addresses),('Revoke',lambda:self.change_profile('revoke')),('Delete',lambda:self.change_profile('delete')),('Backup',self.backup),('Backup set',self.backup_set)]:
            ttk.Button(bar,text=name,command=cmd).pack(side='left',padx=3)
        extra=ttk.Frame(self.profiles);extra.pack(fill='x',pady=4)
        ttk.Button(extra,text='View / Edit Profile',command=self.view_profile).pack(side='left',padx=4)
        ttk.Button(extra,text='Edit usernames',command=self.edit_usernames).pack(side='left',padx=4)
        ttk.Button(extra,text='Letter law',command=self.letter_law).pack(side='left',padx=4)
        ttk.Button(extra,text='First-run setup',command=self.show_first_run).pack(side='left',padx=4)
        ttk.Button(extra,text='Consent overview',command=self.show_consent_overview).pack(side='left',padx=4)
        ttk.Button(extra,text='Adult consent / status',command=self.local_consent).pack(side='left',padx=4)
        ttk.Button(extra,text='Adult subject cases',command=self.adult_subject_cases).pack(side='left',padx=4)
        ttk.Button(extra,text='Previous removal history',command=self.provider_history).pack(side='left',padx=4)
        self.pt=self.tree(self.profiles,[('Profile ID',460),('Authorization',250)])
        ttk.Label(self.profiles,text='Use fictional data during the pilot. Preserve the wrapped key and encrypted backup separately.').pack(anchor='w',pady=8)
    def show_first_run(self):
        from .first_run import status,initialize,add_owner,setup_step
        dialog=tk.Toplevel(self.w);dialog.title('Private setup wizard');dialog.geometry('850x535')
        ttk.Label(dialog,text='Local setup — synthetic rehearsal first',font=('Segoe UI',16,'bold')).pack(anchor='w',padx=12,pady=10)
        ttk.Label(dialog,text='Use a disposable Windows account and fictional identity until local acceptance testing is complete. Setup makes no network requests, installs no scheduled task and saves no mailbox credential.',wraplength=790).pack(anchor='w',padx=12,pady=8)
        info=tk.StringVar();unlocked=False;backed_up=False
        meter=ttk.Progressbar(dialog,maximum=4)
        meter.pack(fill='x',padx=12,pady=8)
        ttk.Label(dialog,textvariable=info,wraplength=780,font=('Segoe UI',12,'bold')).pack(anchor='w',padx=12,pady=8)
        def refresh():
            state=status(self.core)
            step,hint=setup_step(state,unlocked,backed_up)
            info.set((f'Step {step} of 4  •  ' if step else '')+hint)
            meter.configure(value=step)
            for index,button in enumerate((create_button,profile_button,backup_button,watch_button),1):
                button.configure(state='normal' if index==step else 'disabled')
        def backup():
            nonlocal backed_up
            dialog.grab_release()
            try:backed_up=self.backup_set() is True
            finally:dialog.grab_set();refresh()
        def choose():
            dialog.destroy();self.navigate('profiles')
            if self.selected(self.pt):self.add_watch_batch()
            else:messagebox.showinfo('Local watches','Choose a self profile, then open Exposure review and Bulk watches.')
        def create_vault():
            if not messagebox.askyesno('Create local vault','Create a new encrypted vault and pause external actions? Do not lose the unique passphrase.',parent=dialog):return
            password=simpledialog.askstring('New passphrase','Use a unique passphrase of at least 12 characters.',show='*',parent=dialog)
            if password is None:return
            repeat=simpledialog.askstring('Confirm passphrase','Repeat the passphrase.',show='*',parent=dialog)
            if password!=repeat:return messagebox.showerror('Setup','Passphrases do not match.',parent=dialog)
            try:initialize(self.core,password,confirmed=True);refresh();self.refresh_pause_status()
            except Exception:refresh();messagebox.showerror('Setup','Initialization rejected or incomplete. Do not overwrite existing files.',parent=dialog)
        def profile():
            nonlocal unlocked
            try:
                v=self.open_desktop_vault(dialog)
                if v is None:return
                if v.list_profiles():
                    self.render_profiles(v);unlocked=True;refresh()
                    messagebox.showinfo('Setup','Existing profiles preserved. Select the appropriate profile in Identity vault.',parent=dialog)
                    return
                name=simpledialog.askstring('Initial self profile','Enter a fictional name for this synthetic rehearsal.',parent=dialog)
                if not name:return
                if not messagebox.askyesno('Confirm local profile','Confirm this is a synthetic self-profile for local testing. Create it now? No search is opened.',parent=dialog):return
                i=add_owner(self.core,v,name,confirmed=True)
                self.render_profiles(v);self.pt.selection_set(i);self.pt.see(i)
                unlocked=True;refresh()
                messagebox.showinfo('Setup','Initial profile created. External actions remain paused. Next make a backup and enroll local discovery reminders.',parent=dialog)
            except Exception:messagebox.showerror('Setup','Profile creation or unlock rejected.',parent=dialog)
        bar=ttk.Frame(dialog);bar.pack(fill='x',padx=12,pady=8)
        create_button=ttk.Button(bar,text='1. Initialize encrypted vault',command=create_vault);create_button.pack(side='left',padx=4)
        profile_button=ttk.Button(bar,text='2. Unlock / initial profile',command=profile);profile_button.pack(side='left',padx=4)
        row=ttk.Frame(dialog);row.pack(fill='x',padx=12,pady=8)
        backup_button=ttk.Button(row,text='3. Create backup set',command=backup);backup_button.pack(side='left',padx=4)
        watch_button=ttk.Button(row,text='4. Choose local watches',command=choose);watch_button.pack(side='left',padx=4)
        ttk.Button(row,text='Maintenance',command=lambda:(dialog.destroy(),self.navigate('maintenance'))).pack(side='right')
        ttk.Label(dialog,text='Only completed actions advance this session. You can close setup at any time. Your passphrase is never saved by the wizard.',wraplength=770).pack(anchor='w',padx=12,pady=8)
        ttk.Button(dialog,text='Close',command=dialog.destroy).pack(pady=8)
        dialog.transient(self.w);dialog.grab_set();refresh();self.w.wait_window(dialog)
    def show_consent_overview(self):
        def show(v):
            from . import consent_overview as consent
            dialog=tk.Toplevel(self.w);dialog.title('Friends and family — local consent');dialog.geometry('1160x570')
            ttk.Label(dialog,text='Profile IDs only. Adult permissions are operator-recorded local attestations, not independently verified legal authority. History and case permissions are separate; no representative external action is enabled.',wraplength=1100).pack(anchor='w',padx=10,pady=8)
            tree=self.tree(dialog,[('Profile ID',300),('Authorization',190),('History permission',155),('History expiry',120),('Case permission',185),('Case expiry',120)])
            indexed={}
            info=tk.StringVar()
            ttk.Label(dialog,textvariable=info,wraplength=1100).pack(anchor='w',padx=10,pady=6)
            def refresh():
                indexed.clear();tree.delete(*tree.get_children());info.set('Consent status unavailable')
                try:
                    rows=consent.overview(v)
                    for row in rows:
                        i=row['id'];indexed[i]={k:val for k,val in row.items() if k!='id'}
                        tree.insert('','end',iid=i,values=(i,row['authorization'],row['history'],row['history_expires'] or '—',row['cases'],row['cases_expires'] or '—'))
                    info.set(f"{len(rows)} profiles. Expiring and incomplete adult permissions are shown first. Select an ID to manage it.")
                except Exception:messagebox.showerror('Consent overview','Unable to load current consent.',parent=dialog)
            def withdraw(scope):
                i=self.chosen(tree,'a profile')
                if i not in indexed:return
                if not messagebox.askyesno('Withdraw local permission','Withdraw '+('both history and case permissions' if scope=='history_and_cases' else 'case permission only')+' for this selected adult? Stored encrypted records remain, but the withdrawn scopes cannot be read or updated until new consent is recorded. No provider records change.',parent=dialog):return
                try:consent.withdraw(v,i,scope,expected=indexed[i],confirmed=True);refresh()
                except Exception:messagebox.showerror('Consent overview','Withdrawal rejected; refresh and verify the selected profile.',parent=dialog)
            def select_profile(open_dashboard=False):
                i=self.chosen(tree,'a profile')
                if not i:return
                try:
                    if consent.status(v,i)!=indexed[i]:raise ValueError('Changed')
                    self.render_profiles(v)
                    if not self.pt.exists(i):raise ValueError('Unavailable')
                    self.pt.selection_set(i);self.pt.see(i)
                    dialog.destroy()
                    if open_dashboard:self.selected_profile_report()
                except Exception:messagebox.showerror('Consent overview','Profile changed; refresh.',parent=dialog)
            bar=ttk.Frame(dialog);bar.pack(fill='x',pady=8)
            ttk.Button(bar,text='Selected person report',command=lambda:select_profile(True)).pack(side='left',padx=4)
            ttk.Button(bar,text='Select in identity vault',command=select_profile).pack(side='left',padx=4)
            ttk.Button(bar,text='Withdraw history + cases',command=lambda:withdraw('history_and_cases')).pack(side='left',padx=4)
            ttk.Button(bar,text='Withdraw cases only',command=lambda:withdraw('cases_only')).pack(side='left',padx=4)
            ttk.Button(bar,text='Refresh',command=refresh).pack(side='left',padx=4)
            ttk.Button(bar,text='Close',command=dialog.destroy).pack(side='right',padx=4)
            dialog.transient(self.w);dialog.grab_set();refresh();self.w.wait_window(dialog)
        self.with_vault(show)
    def adult_subject_cases(self):
        i=self.selected(self.pt)
        if not i:return messagebox.showinfo('Adult cases','Identify and select the adult subject profile first.')
        def show(v):
            from . import representative_cases as cases
            dialog=tk.Toplevel(self.w);dialog.title('Adult subject cases — local only');dialog.geometry('1180x640')
            ttk.Label(dialog,text='Separate adult consent is required to keep subject-reported case records. The subject performs their own requests and reports the actual outcome. This screen cannot send searches, messages, forms or representative requests.',wraplength=990).pack(anchor='w',padx=10,pady=8)
            status=tk.StringVar()
            ttk.Label(dialog,textvariable=status).pack(anchor='w',padx=10)
            tree=self.tree(dialog,[('Broker domain',220),('Reported state',260),('Updated',110),('Reported listing check',300),('Next review',120)])
            domain=tk.StringVar();state=tk.StringVar(value='planned');check=tk.StringVar(value=cases.CHECK_OUTCOMES[-1])
            displayed={}
            def refresh():
                displayed['profile']=v.get(i)
                current=cases.status(v,i)
                status.set('Case consent: '+('current until '+current['expires'] if current['current'] else 'not current')+' | history consent: '+words(current['history_consent'])+' | external actions disabled')
                tree.delete(*tree.get_children())
                if current['current']:
                    for row in cases.cases(v,i):
                        observed=row.get('listing_check',{})
                        tree.insert('','end',iid=row['domain'],values=(row['domain'],row['state'],row['updated'],observed.get('outcome','Not reported'),cases.case_due(row).isoformat()))
            def grant():
                if not messagebox.askyesno('Separate case permission','Confirm the adult subject explicitly agrees to local tracking of their own reported privacy requests, distinct from historical reports. Permission lasts at most 90 days and never beyond current history consent. No external authorization is granted.',parent=dialog):return
                try:cases.grant(v,i,adult_confirmed=True,subject_confirmed=True,scope_confirmed=True,expected=displayed['profile']);refresh()
                except Exception:messagebox.showerror('Adult cases','Current adult local history consent is required first.',parent=dialog)
            def withdraw():
                if messagebox.askyesno('Withdraw case permission','Stop viewing and updating these case records? This does not withdraw history consent or delete stored records.',parent=dialog):
                    try:cases.withdraw(v,i,confirmed=True,expected=displayed['profile']);refresh()
                    except Exception:messagebox.showerror('Adult cases','Withdrawal rejected.',parent=dialog)
            def clear():
                if messagebox.askyesno('Clear local cases','Delete these case records from the active vault? Backups may retain them. No provider records change.',parent=dialog):
                    try:cases.clear(v,i,confirmed=True);refresh()
                    except Exception:messagebox.showerror('Adult cases','Clear rejected.',parent=dialog)
            def select(event=None):
                chosen=self.selected(tree)
                if chosen:domain.set(chosen)
            def record():
                if not messagebox.askyesno('Record subject report','Confirm the selected adult subject authorized local tracking and personally reported this actual status, or agreed to the local plan. No verified deletion is inferred.',parent=dialog):return
                try:cases.record(v,i,domain.get(),state.get(),attested=True,expected=displayed['profile']);refresh()
                except Exception:
                    tree.delete(*tree.get_children());status.set('Review unavailable; close and reopen after checking consent.')
                    messagebox.showerror('Adult cases','Record rejected: check current consent, domain and valid status transition.',parent=dialog)
            bar=ttk.Frame(dialog);bar.pack(fill='x',pady=5)
            ttk.Button(bar,text='Grant / renew case consent',command=grant).pack(side='left',padx=4)
            ttk.Button(bar,text='Withdraw case consent',command=withdraw).pack(side='left',padx=4)
            ttk.Button(bar,text='Clear local cases',command=clear).pack(side='left',padx=4)
            def requirements():
                from .agent_requirements import lookup
                chosen=domain.get()
                if not chosen:return messagebox.showinfo('Agent requirements','Select a broker domain first.',parent=dialog)
                info=lookup(chosen)
                messagebox.showinfo('Agent requirements — reference only',words(info['status'])+'\n\n'+info['requirements']+'\n\nSource: '+(info['source'] or 'Not yet reviewed')+'\n\nNo representative submission is enabled. Check applicable law and current provider policy.',parent=dialog)
            ttk.Button(bar,text='Agent requirements',command=requirements).pack(side='left',padx=4)
            bar2=ttk.Frame(dialog);bar2.pack(fill='x',pady=5)
            ttk.Combobox(bar2,textvariable=domain,values=cases.eligible(),state='readonly',width=30).pack(side='left',padx=4)
            Choice(bar2,state,cases.STATES,width=30).pack(side='left',padx=4)
            ttk.Button(bar2,text='Record local status',command=record).pack(side='left',padx=4)
            ttk.Button(bar2,text='Close',command=dialog.destroy).pack(side='right',padx=4)
            def record_check():
                if not messagebox.askyesno('Subject-reported listing check','Confirm the selected adult personally inspected their own listing and explicitly permits storing this reported outcome locally. This is not independent verification or permission to contact the broker.',parent=dialog):return
                try:cases.record_check(v,i,domain.get(),check.get(),attested=True,subject_confirmed=True,expected=displayed['profile']);refresh()
                except Exception:
                    tree.delete(*tree.get_children());status.set('Review unavailable; close and reopen after checking consent.')
                    messagebox.showerror('Adult cases','Check rejected: current consent and a completed case are required.',parent=dialog)
            bar3=ttk.Frame(dialog);bar3.pack(fill='x',pady=5)
            Choice(bar3,check,cases.CHECK_OUTCOMES,width=42).pack(side='left',padx=4)
            ttk.Button(bar3,text='Record subject-reported listing check',command=record_check).pack(side='left',padx=4)
            tree.bind('<<TreeviewSelect>>',select)
            refresh();dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
        self.with_vault(show)
    def local_consent(self):
        i=self.selected(self.pt)
        if not i:return messagebox.showinfo('Consent','Identify and select the correct profile first.')
        def run(v):
            from . import provider_history as history
            data=v.get(i);state=history.consent_state(data)
            if data['authorization']!='explicit_subject_consent':
                return messagebox.showinfo('Consent','Selected profile status: '+words(state)+'. Only adult representative profiles use this record.')
            if not messagebox.askyesno('Adult local-only consent','Current status: '+words(state)+'.\n\nConfirm the adult subject has explicitly authorized you to store and review their prior removal history locally for 90 days. They can withdraw permission at any time. No external searches, disclosures, or requests are authorized. Do not proceed for a minor or without permission. Recording or renewing this attestation also ends any existing separate case permission. Obtain that permission again if needed. Record or renew?'):return
            c=history.record_consent(v,i,adult_confirmed=True,subject_confirmed=True,local_only_confirmed=True,expected=data)
            messagebox.showinfo('Consent','Local-only attestation expires '+c['expires']+'. External representative actions remain disabled.')
        self.with_vault(run)

    def provider_history(self):
        i=self.selected(self.pt)
        if not i:return messagebox.showinfo('History','Identify and select the correct profile first.')
        def show(v):
            from . import provider_history as history
            dialog=tk.Toplevel(self.w);dialog.title('Previous removal history — selected profile');dialog.geometry('1000x650')
            ttk.Label(dialog,text='Local provider-reported history only. No account access, automatic import from provider, or verified deletion. Paste a normalized CSV or type a row manually below. Never include names, addresses, passwords or raw reports.',wraplength=940).pack(anchor='w',padx=10,pady=8)
            status=tk.StringVar()
            ttk.Label(dialog,textvariable=status).pack(anchor='w',padx=10)
            tree=self.tree(dialog,[('Provider',160),('Broker domain',300),('Reported date',160),('Reported status',220)])
            ttk.Label(dialog,text='Header: provider,broker_domain,reported_date,status | Providers: incogni, pentester, other',wraplength=940).pack(anchor='w',padx=10,pady=4)
            ttk.Label(dialog,text='Statuses: reported_removed, reported_pending, reported_failed, reported_unknown. Date: YYYY-MM-DD.',wraplength=940).pack(anchor='w',padx=10)
            entry=tk.Text(dialog,height=5,wrap='none');entry.pack(fill='x',padx=10,pady=6)
            entry.insert('1.0',','.join(history.HEADER)+'\n')
            displayed={}
            def refresh():
                tree.delete(*tree.get_children())
                displayed['profile']=v.get(i)
                state=history.consent_state(displayed['profile'])
                status.set('Authorization: '+words(state)+' • provider reports are not independently verified')
                if state in ('self','local_only'):
                    for row in history.history(v,i):tree.insert('','end',values=tuple(row[k] for k in history.HEADER))
            def save():
                if not messagebox.askyesno('Import history','Confirm all rows refer only to this selected profile and accurately represent prior provider reports. Import locally?',parent=dialog):return
                try:
                    result=history.import_history(v,i,entry.get('1.0','end-1c'),confirmed=True,expected=displayed['profile'])
                    entry.delete('1.0','end');entry.insert('1.0',','.join(history.HEADER)+'\n')
                    refresh()
                    messagebox.showinfo('History',str(result['added'])+' added; '+str(result['duplicates'])+' duplicates skipped. No verified removals added.',parent=dialog)
                except Exception:
                    tree.delete(*tree.get_children());status.set('Review unavailable; close and reopen after checking consent.')
                    messagebox.showerror('History','Import rejected: check consent, header, dates, domains, statuses and row limits.',parent=dialog)
            def clear():
                if not messagebox.askyesno('Delete local history','Delete this profile’s imported history from the active vault? Existing backups may retain it; this does not change provider records.',parent=dialog):return
                try:history.clear_history(v,i,confirmed=True);refresh()
                except Exception:messagebox.showerror('History','Deletion rejected.',parent=dialog)
            bar=ttk.Frame(dialog);bar.pack(fill='x',pady=6)
            ttk.Button(bar,text='Import normalized CSV',command=save).pack(side='left',padx=6)
            ttk.Button(bar,text='Clear imported history',command=clear).pack(side='left',padx=6)
            ttk.Button(bar,text='Close',command=dialog.destroy).pack(side='right',padx=6)
            refresh();dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
        self.with_vault(show)

    def ask_secret(self,prompt):
        return simpledialog.askstring('Vault',prompt,show='*',parent=self.w)
    def refresh_unlock(self):
        if hasattr(self,'unlock_button'):
            saved=desktop_unlock.state(self.core.root)=='saved'
            self.unlock_button.configure(text='Forget saved unlock' if saved else 'Remember on this PC')

    def configure_unlock(self):
        root=self.core.root
        try:
            if desktop_unlock.state(root)=='saved':
                desktop_unlock.forget(root)
                messagebox.showinfo('Vault','Saved desktop unlock removed. Close open sessions to clear active views.',parent=self.w)
            elif messagebox.askyesno('Windows desktop unlock',desktop_unlock.WARNING,parent=self.w):
                secret=self.ask_secret('Vault passphrase')
                if secret is not None:desktop_unlock.remember(root,secret,confirmed=True)
            self.refresh_unlock()
        except Exception:
            messagebox.showerror('Vault','Could not change the saved unlock. Check your passphrase and Windows account.',parent=self.w)

    def open_desktop_vault(self,dialog=None):
        from .vault import Vault
        root=self.core.root
        key=desktop_unlock.restore(root)
        if key is not None:return Vault(self.core.vaultfile,key)
        secret=(simpledialog.askstring('Unlock vault','Vault passphrase',show='*',parent=dialog)
                if dialog is not None else self.ask_secret('Vault passphrase'))
        if secret is None:return
        vault=self.core.unlock_vault(secret)
        if desktop_unlock.state(root) in ('new','saved'):
            choice=messagebox.askyesnocancel('Windows desktop unlock',desktop_unlock.WARNING,
                                            default=messagebox.YES,parent=dialog or self.w)
            if choice is None:return
            try:
                if choice:desktop_unlock.remember(root,secret,confirmed=True)
                else:desktop_unlock.forget(root)
                self.refresh_unlock()
            except Exception:
                messagebox.showwarning('Vault','Windows could not update saved unlock. This operation can still continue.',parent=self.w)
        return vault

    def with_vault(self,fn):
        if not self.core.vaultfile.exists():
            return messagebox.showinfo('No vault yet','Create your encrypted vault first. Open Home / Identity vault and click First-run setup.')
        try:vault=self.open_desktop_vault()
        except Exception:return messagebox.showerror('Vault locked','The vault could not be unlocked. Check your passphrase and try again. Nothing was changed.')
        if vault is None:return
        from .outbound import ProfileIssue
        try:fn(vault)
        except ProfileIssue as e:messagebox.showerror('Check your profile',str(e))
        except Exception:
            messagebox.showerror('Not completed','This step was stopped. '+('External actions are paused, so anything that contacts a website or mailbox is blocked. Resume them in Removal plan when you are ready.' if self.core.is_paused()
                else 'The record may have changed, be past its review date or need an earlier step first. Refresh the list and try again.')+' No details were logged.')
    def init_vault(self):
        a=self.ask_secret('New unique passphrase (12+ characters)')
        if a is None:return
        b=self.ask_secret('Repeat passphrase')
        if a!=b:return messagebox.showerror('Vault','The two passphrases do not match. No vault was created.')
        try:self.core.initialize_vault(a);messagebox.showinfo('Vault','Initialized. Keep your wrapped key and passphrase safe.')
        except Exception:messagebox.showerror('Vault','No vault was created. Use at least 12 characters, and check that this data folder does not already hold a vault.')
    def render_profiles(self,v):
        self.pt.delete(*self.pt.get_children())
        for i in v.list_profiles():self.pt.insert('','end',iid=i,values=(i,v.get(i)['authorization']))
    def list_profiles(self):self.with_vault(self.render_profiles)
    def identify_profiles(self):
        if not messagebox.askyesno('Local profile names','Temporarily display saved profile names on this screen? Nothing will be sent or logged. Close the dialog before sharing your screen.'):return
        def show(v):
            dialog=tk.Toplevel(self.w);dialog.title('Identify profiles — local only');dialog.geometry('900x350')
            ttk.Label(dialog,text='Select the correct name, then click Select profile. The main list retains IDs only.',wraplength=850).pack(anchor='w',padx=10,pady=8)
            tree=self.tree(dialog,[('Legal name',300),('Profile ID',360),('Authorization',150)])
            for i,name,authorization in v.identification_rows():
                tree.insert('','end',iid=i,values=(name, i, authorization))
            def choose():
                i=self.chosen(tree,'a profile')
                if not i:return
                self.render_profiles(v)
                if self.pt.exists(i):
                    self.pt.selection_set(i);self.pt.focus(i);self.pt.see(i)
                dialog.destroy()
            bar=ttk.Frame(dialog);bar.pack(pady=8)
            ttk.Button(bar,text='Select profile',command=choose).pack(side='left',padx=4)
            ttk.Button(bar,text='Close',command=dialog.destroy).pack(side='left',padx=4)
            dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
        self.with_vault(show)
    def fix_profile(self):
        """Open the editor on the profile that automatic emails cannot use yet."""
        def run(v):
            from .auto_email_setup import profile_issue
            i=profile_issue(v,v.active_self_ids())[0]
            if i:self.view_profile(i,'emails')
        self.with_vault(run)
    def view_profile(self,profile_id=None,start='legal_name'):
        profile_id=profile_id or self.selected(self.pt)
        if not profile_id:return messagebox.showinfo('Profile details','Select your profile using Identify profiles first.')
        if not messagebox.askyesno('Private local details','Open a masked local view of the selected self profile? Revealed values may be visible to others. Close before sharing your screen; avoid copying private data. Nothing will be sent or logged.'):return
        def show(v):
            from .exposure import active_self
            from .outbound import EMAIL_HELP,valid_email
            profile=active_self(v,profile_id)
            dialog=tk.Toplevel(self.w);dialog.title('View / Edit Profile — local only')
            dialog.geometry('950x650');dialog.minsize(760,560)
            ttk.Label(dialog,text='Select a row to show, add, edit or remove an individual value. Changes are local and staged until saved.',wraplength=720).pack(anchor='w',padx=12,pady=(10,5))
            ttk.Label(dialog,text='Authorization: Own profile   |   Profile ID: '+profile_id,wraplength=720).pack(anchor='w',padx=12,pady=5)
            fields={'legal_name':'Legal name','aliases':'Search aliases','emails':'Email addresses','records_email':'Email companies may know','phones':'Phone numbers','addresses':'Saved addresses','usernames':'Search usernames','birth_date':'Birth date','employers':'Employers','education':'Education','websites':'Websites'}
            hints={'birth_date':'Use YYYY-MM-DD.','legal_name':'One name; ordinary name punctuation.','aliases':'Up to seven aliases, with eight total name suggestions.','emails':'One email address per entry; up to eight.','records_email':'Your usual address, if removal emails go out from a different one. Given only to the marketing and work contact companies that look people up by email. Never used to send.','phones':'One phone number per entry; up to eight. Include country code if needed; automated phone matching is US-only.','addresses':'One full address per entry; up to eight.','usernames':'2–64 letters, numbers, underscores, periods or hyphens; up to eight.','websites':'One website per entry. Do not include credentials or secret tokens.'}
            single={'legal_name','birth_date','records_email'}
            initial={}
            for field in fields:
                value=profile['attributes'].get(field,[])
                initial[field]=list(value) if isinstance(value,list) else [value]
            draft={field:list(values) for field,values in initial.items()}
            body=ttk.Frame(dialog);body.pack(fill='both',expand=True,padx=12,pady=6)
            tree=self.tree(body,[('Field',190),('Entry',80),('Value',500)])
            tree.column('Field',stretch=False);tree.column('Entry',stretch=False)
            selected_value=tk.StringVar(value='')
            detail=ttk.Entry(dialog,textvariable=selected_value,state='readonly',exportselection=False)
            detail.pack(fill='x',padx=12,pady=(2,5))
            revealed=[None]
            status=tk.StringVar(value='No unsaved changes.')
            ttk.Label(dialog,textvariable=status,wraplength=720).pack(anchor='w',padx=12,pady=5)
            def row():
                selection=tree.selection()
                if not selection:return None
                field,index=selection[0].split(':',1)
                return field,int(index)
            def hide():
                old=revealed[0];revealed[0]=None;selected_value.set('')
                if old and tree.exists(old):tree.set(old,'Value','********')
                show_button.configure(text='Show selected')
            def render(field='legal_name',index=0):
                hide()
                children=tree.get_children()
                if children:tree.delete(*children)
                for f,label in fields.items():
                    if not draft[f]:tree.insert('','end',iid=f+':-1',values=(label,'—','(not set)'))
                    for i,_ in enumerate(draft[f]):
                        tree.insert('','end',iid=f+':'+str(i),values=(label,str(i+1),'********'))
                i=min(max(0,index),len(draft[field])-1)
                target=field+':'+str(i)
                tree.selection_set(target);tree.focus(target);tree.see(target)
                status.set('Unsaved changes.' if draft!=initial else 'No unsaved changes.')
            def toggle():
                item=row()
                if item is None or item[1]<0:return
                field,i=item;key=field+':'+str(i)
                if revealed[0]==key:return hide()
                hide();revealed[0]=key
                tree.set(key,'Value',draft[field][i]);selected_value.set(draft[field][i])
                show_button.configure(text='Hide selected')
            def on_select(_event):
                selection=tree.selection()
                if revealed[0] and revealed[0] not in selection:hide()
            def entry_value(field,old=''):
                hide()
                value=simpledialog.askstring(fields[field],fields[field]+' — visible on screen. '+hints.get(field,'Enter one value.'),initialvalue=old,parent=dialog)
                if dialog.winfo_exists():dialog.grab_set()
                if value is None:return None
                value=value.strip()
                if not value:
                    messagebox.showinfo('Profile details','Use Remove selected to clear an entry.',parent=dialog);return None
                if field in ('emails','records_email') and not valid_email(value):
                    messagebox.showinfo('Profile details','That is not a valid single email address. Enter '+EMAIL_HELP+'.',parent=dialog);return None
                return value
            def add():
                item=row()
                if item is None:return
                field,_=item
                if field in single and draft[field]:
                    return messagebox.showinfo('Profile details','This field accepts one value. Select Edit selected instead.',parent=dialog)
                value=entry_value(field)
                if value is not None:
                    draft[field].append(value);render(field,len(draft[field])-1)
            def edit():
                item=row()
                if item is None:return
                field,i=item
                if i<0:return add()
                value=entry_value(field,draft[field][i])
                if value is not None:draft[field][i]=value;render(field,i)
            def remove():
                item=row()
                if item is None or item[1]<0:return
                field,i=item
                if field=='legal_name' and len(draft[field])==1:
                    return messagebox.showinfo('Profile details','Legal name is required. Use Edit selected.',parent=dialog)
                draft[field].pop(i);render(field,i)
            def close():
                hide();dialog.destroy();draft.clear();initial.clear()
            def save():
                changes={field:values for field,values in draft.items() if values!=initial[field]}
                if not changes:return close()
                hide()
                if not messagebox.askyesno('Save local changes','Confirm these updates describe the SAME person. Do not reuse a profile for someone else. Saving pauses external actions and keeps prior history unchanged. Review pending removal requests and match evidence before resuming manually. Save changes?',parent=dialog):return
                try:
                    self.core.set_paused(True,confirmed=True)
                    self.refresh_pause_status()
                    self.plan_tree.delete(*self.plan_tree.get_children())
                    v.edit_profile_fields(profile_id,changes,confirmed=True,same_subject=True,expected=profile)
                except Exception:
                    messagebox.showerror('Profile details','No profile changes saved. Check field formats, limits and duplicates, or close and reopen if the profile changed. External actions may now be paused.',parent=dialog);return
                messagebox.showinfo('Profile details','Encrypted changes saved to the same profile. External actions remain paused; review pending requests and historical evidence before resuming in Removal plan.',parent=dialog)
                close()
            bar=ttk.Frame(dialog);bar.pack(fill='x',padx=12,pady=4)
            show_button=ttk.Button(bar,text='Show selected',command=toggle);show_button.pack(side='left',padx=4)
            for label,command in [('Add entry',add),('Edit selected',edit),('Remove selected',remove)]:
                ttk.Button(bar,text=label,command=command).pack(side='left',padx=4)
            footer=ttk.Frame(dialog);footer.pack(fill='x',padx=12,pady=(4,12))
            ttk.Button(footer,text='Save changes',command=save).pack(side='left',padx=4)
            ttk.Button(footer,text='Close / cancel',command=close).pack(side='right',padx=4)
            tree.bind('<<TreeviewSelect>>',on_select)
            render(start)
            dialog.protocol('WM_DELETE_WINDOW',close)
            dialog.transient(self.w);dialog.grab_set();self.w.wait_window(dialog)
        self.with_vault(show)

    def add_profile(self):
        answer=messagebox.askyesnocancel('Authorization','Is this your own profile? Choose No only for an adult who has explicitly consented.')
        if answer is None:return
        if not answer and not messagebox.askyesno('Consent','Confirm explicit permission from this adult subject.'):return
        from .outbound import EMAIL_HELP,valid_email
        attrs={}
        for name,label in (('legal_name','Legal name (required; hidden while typing)'),('emails','Email address (optional; hidden)'),('phones','Phone number (optional; hidden)'),('addresses','Home address (optional; hidden)')):
            value=self.ask_secret(label)
            while name=='emails' and value and value.strip() and not valid_email(value.strip()):
                messagebox.showinfo('Email address','That is not a valid single email address. Enter '+EMAIL_HELP+'. You can add more addresses later in View / Edit Profile.')
                value=self.ask_secret(label)
            if value is None:return
            if value.strip():attrs[name]=value.strip()
        if 'legal_name' not in attrs:return messagebox.showerror('Profile','Name required.')
        def add(v):v.put(attrs,'self' if answer else 'explicit_subject_consent');self.render_profiles(v)
        self.with_vault(add)
    def choose_search_names(self,v,profile_id,engine,parent):
        from .name_variants import suggestions
        names=suggestions(v.get(profile_id))
        dialog=tk.Toplevel(parent);dialog.title('Approve search names');dialog.geometry('680x450')
        ttk.Label(dialog,text='Select only names that belong to you. Selected names and broker domains will be disclosed to '+words(engine)+' in one browser query. Three-part name suggestions may be wrong for compound names. Nothing is sent until you approve.',wraplength=570).pack(anchor='w',padx=12,pady=10)
        flags=[]
        for i,name in enumerate(names):
            flag=tk.BooleanVar(value=(i==0));flags.append(flag)
            ttk.Checkbutton(dialog,text=name,variable=flag).pack(anchor='w',padx=16,pady=2)
        include_addresses=tk.BooleanVar(value=False)
        ttk.Checkbutton(dialog,text='Optionally narrow search with my address variants (separate approval)',variable=include_addresses).pack(anchor='w',padx=12,pady=8)
        result=[]
        def approve():
            selected=[name for name,flag in zip(names,flags) if flag.get()]
            if selected:result.extend(selected);dialog.destroy()
        bar=ttk.Frame(dialog);bar.pack(pady=12)
        ttk.Button(bar,text='Open approved search',command=approve).pack(side='left',padx=4)
        ttk.Button(bar,text='Cancel',command=dialog.destroy).pack(side='left',padx=4)
        dialog.transient(parent);dialog.grab_set();parent.wait_window(dialog)
        if parent is not self.w and parent.winfo_exists():parent.grab_set()
        if not result:return None
        if not include_addresses.get():return tuple(result),None
        addresses=self.choose_search_addresses(v,profile_id,engine,parent)
        return (tuple(result),addresses) if addresses else None

    def choose_search_addresses(self,v,profile_id,engine,parent):
        from .address_variants import suggestions
        addresses=suggestions(v.get(profile_id))
        if not addresses:
            messagebox.showinfo('Address search','No supported saved addresses. Edit addresses in Identity Vault, or use name-only search.',parent=parent)
            return None
        dialog=tk.Toplevel(parent);dialog.title('Separate address disclosure approval');dialog.geometry('800x480')
        ttk.Label(dialog,text='Optional: selected full address variants will be sent to '+words(engine)+' together with your selected names and broker domains. This may reveal your home address to the search provider and browser history. All are unchecked by default. No address is sent on cancellation.',wraplength=750).pack(anchor='w',padx=12,pady=10)
        flags=[]
        for address in addresses:
            flag=tk.BooleanVar(value=False);flags.append(flag)
            ttk.Checkbutton(dialog,text=address,variable=flag).pack(anchor='w',padx=16,pady=3)
        result=[]
        def approve():
            chosen=[address for address,flag in zip(addresses,flags) if flag.get()]
            if chosen:result.extend(chosen);dialog.destroy()
        bar=ttk.Frame(dialog);bar.pack(pady=12)
        ttk.Button(bar,text='Disclose selected addresses and search',command=approve).pack(side='left',padx=4)
        ttk.Button(bar,text='Cancel search',command=dialog.destroy).pack(side='left',padx=4)
        dialog.transient(parent);dialog.grab_set();parent.wait_window(dialog)
        if parent is not self.w and parent.winfo_exists():parent.grab_set()
        return tuple(result)

    def edit_aliases(self):
        profile_id=self.selected(self.pt)
        if not profile_id:return messagebox.showinfo('Aliases','Select an active self profile first.')
        def run(v):
            from .exposure import active_self
            profile=active_self(v,profile_id)
            old=profile['attributes'].get('aliases',[])
            if isinstance(old,str):old=[old]
            value=simpledialog.askstring('Search aliases','Enter your own alternate names, separated by semicolons. Replaces saved aliases; blank clears. Search suggestions are reviewed before disclosure.',initialvalue='; '.join(old),show='*',parent=self.w)
            if value is None:return
            aliases=[a.strip() for a in value.split(';') if a.strip()]
            v.set_aliases(profile_id,aliases,confirmed=True)
            messagebox.showinfo('Aliases','Encrypted aliases updated. Legal name and profile ID unchanged.')
        self.with_vault(run)

    def edit_addresses(self):
        profile_id=self.selected(self.pt)
        if not profile_id:return messagebox.showinfo('Addresses','Select an active self profile first.')
        def run(v):
            from .exposure import active_self
            profile=active_self(v,profile_id)
            old=profile['attributes'].get('addresses',[])
            if isinstance(old,str):old=[old]
            value=simpledialog.askstring('Addresses','Enter your own current and previous addresses, separated by semicolons. Replaces saved addresses; blank clears. No external disclosure.',initialvalue='; '.join(old),show='*',parent=self.w)
            if value is None:return
            v.set_addresses(profile_id,[a.strip() for a in value.split(';') if a.strip()],confirmed=True)
            messagebox.showinfo('Addresses','Encrypted addresses updated; profile ID unchanged.')
        self.with_vault(run)

    def letter_law(self):
        """Choose which reviewed law a profile's request letters cite. Stored locally; nothing is sent."""
        from . import laws
        profile_id=self.selected(self.pt)
        if not profile_id:return messagebox.showinfo('Letter law','Select a profile first.')
        try:current=self.core.delivery.jurisdiction(profile_id)
        except ValueError:return messagebox.showerror('Letter law','Select a valid profile.')
        dialog=tk.Toplevel(self.w);dialog.title('Letter law');dialog.geometry('720x420');dialog.transient(self.w)
        ttk.Label(dialog,text='Where does this person live? Letters will cite that law. Choose "Generic letter" to keep the plain wording.',wraplength=680).pack(anchor='w',padx=12,pady=8)
        labels=['Generic letter']+[label for _,label in laws.choices()]
        keys=[None]+[key for key,_ in laws.choices()]
        choice=tk.StringVar(value=labels[keys.index(current)])
        box=ttk.Combobox(dialog,textvariable=choice,values=labels,state='readonly',width=50);box.pack(anchor='w',padx=12)
        info=tk.StringVar()
        ttk.Label(dialog,textvariable=info,wraplength=680,justify='left').pack(anchor='w',padx=12,pady=10)
        def show(event=None):
            key=keys[labels.index(choice.get())]
            if key is None:return info.set('Generic letter: asks for deletion without citing a specific law.')
            try:route=laws.complaint_route(key)
            except ValueError:return info.set('This wording is past its legal review date and cannot be used until it is re-reviewed.')
            info.set(f"Letters will cite the {route['law']} and ask for a reply within {route['deadline_days']} days.\n\n"
                     f"If a company refuses or stays silent, you can complain to {route['regulator']}: {route['complaint_url']}\n"
                     +(route['note'] and '\n'+route['note']))
        def save():
            key=keys[labels.index(choice.get())]
            try:self.core.delivery.set_jurisdiction(profile_id,key)
            except ValueError:return messagebox.showerror('Letter law','Not saved.',parent=dialog)
            messagebox.showinfo('Letter law','Saved locally. New letters for this profile will use this wording. Nothing was sent.',parent=dialog);dialog.destroy()
        box.bind('<<ComboboxSelected>>',show);show()
        bar=ttk.Frame(dialog);bar.pack(fill='x',padx=8,pady=8)
        ttk.Button(bar,text='Save',command=save).pack(side='left',padx=4)
        ttk.Button(bar,text='Close',command=dialog.destroy).pack(side='right',padx=4)
    def edit_usernames(self):
        profile_id=self.selected(self.pt)
        if not profile_id:return messagebox.showinfo('Usernames','Select an active self profile first.')
        def run(v):
            from .exposure import active_self
            profile=active_self(v,profile_id)
            old=profile['attributes'].get('usernames',[])
            if isinstance(old,str):old=[old]
            value=simpledialog.askstring('Search usernames','Enter up to eight of your own usernames separated by semicolons. Use 2–64 ASCII letters, digits, underscores, periods or hyphens; start with a letter, digit or underscore. Blank clears. Saved locally; separate approval required for search.',initialvalue='; '.join(old),show='*',parent=self.w)
            if value is None:return
            v.set_usernames(profile_id,[u.strip() for u in value.split(';') if u.strip()],confirmed=True,expected=profile)
            messagebox.showinfo('Usernames','Encrypted search usernames updated. No external disclosure.')
        self.with_vault(run)

    def change_profile(self,action):
        i=self.chosen(self.pt,'a profile')
        if not i:return
        if not messagebox.askyesno('Confirm',f'{action.title()} selected local profile? Prior requests and backups are unaffected.'):return
        def change(v):getattr(v,action)(i);self.render_profiles(v)
        self.with_vault(change)
    def backup(self):
        path=filedialog.asksaveasfilename(parent=self.w,defaultextension='.vault',filetypes=[('Encrypted vault','*.vault')])
        if path:self.with_vault(lambda v:(v.backup(path),messagebox.showinfo('Backup','Snapshot saved. Preserve the wrapped key separately.')))
    def backup_set(self):
        parent=filedialog.askdirectory(parent=self.w,title='Select parent folder for a new backup set')
        if not parent:return
        name=simpledialog.askstring('Backup','New folder name (letters, digits, hyphens only)',parent=self.w)
        if not name or not name.isascii() or not all(c.isalnum() or c=='-' for c in name):return
        if not messagebox.askyesno('Backup','Close other Centurion instances first. Create an encrypted identity and exposure backup set, including the wrapped key?'):return
        include=messagebox.askyesnocancel('Optional operational backup','Include broker registry, request history and email delivery ledgers? These contain sensitive metadata and are NOT separately encrypted. Use an encrypted destination with restrictive permissions. Yes: include; No: identity/exposure only; Cancel: stop.',parent=self.w)
        if include is None:return
        secret=self.ask_secret('Vault passphrase')
        if secret is None:return
        try:
            self.core.backup_identity(Path(parent)/name,secret,include_operations=include)
            messagebox.showinfo('Backup','Backup set created. Recovery is inspection-only. '+('Operational request ledgers included; keep on encrypted storage.' if include else 'Operational request ledgers excluded.')+' OAuth credentials and scheduled tasks are excluded.')
            return True
        except Exception:messagebox.showerror('Backup','Backup rejected or failed. Existing folders are not overwritten.')
    def refresh_due(self):
        due=self.core.due()
        outbound=self.core.outbound_due()
        self.overview.update(due,outbound);self.refresh_mode()
        self.notice.set(('EXTERNAL ACTIONS PAUSED • ' if self.core.is_paused() else '')+f'Form follow-ups due: {len(due)} • Email reviews due: {len(outbound)} • Brokers in the directory: {len(self.records)}')
        signature=tuple((x['procedure_id'],x['due']) for x in due)+tuple((x['id'],x['state'],x['next_review']) for x in outbound)
        from datetime import date
        if signature:signature=(date.today(),*signature)
        from .monitoring import settings,recent
        prefs=settings(self.core.root)
        if prefs['watch']:
            counts=recent(self.core.root)
            self.notice.set(self.notice.get()+' • Latest runs (24h): '+str(sum(counts[:2]))+' mail alerts, '+str(counts[2])+' possible returns, '+str(counts[3])+' leads')
            if any(counts):signature=(*signature,counts)
        from .windows_tray import notify_due
        notify_due(self,len(due)+len(outbound),prefs.get('tray',False))
        if prefs['bell'] and signature and signature!=self.due_signature:self.w.bell()
        self.due_signature=signature
    def poll(self):
        try:self.refresh_due();self.poll_updates()
        finally:self._poll_id=self.w.after(60000,self.poll)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path)
    parser.add_argument('--smoke-test',action='store_true')
    parser.add_argument('--browser-smoke-test',action='store_true')
    parser.add_argument('--review-once',action='store_true')
    parser.add_argument('--service-review-once',action='store_true')
    parser.add_argument('--dpapi-smoke-test',action='store_true')
    parser.add_argument('--create-synthetic-review-fixture',action='store_true')
    parser.add_argument('--scheduled-backup-once',action='store_true')
    parser.add_argument('--scheduled-discovery-once',action='store_true')
    parser.add_argument('--auto-send-once',action='store_true')
    parser.add_argument('--inbox-auto-once',action='store_true')
    parser.add_argument('--recheck-once',action='store_true')
    parser.add_argument('--owner-ui-checks',type=Path,metavar='RESULTS_JSON',help='Run the automated owner checks (Q01-Q10, E01-E11, L01-L04) against a new temporary fictional vault and write results to a new file')
    parser.add_argument('--notify',action='store_true',help='With --review-once: show a local count-only reminder when items are due')
    parser.add_argument('--runtime-evidence',type=Path)
    parser.add_argument('--loaded-native-evidence',type=Path)
    parser.add_argument('--libffi-evidence',type=Path)
    parser.add_argument('--sqlite-candidate-fixture',choices=['create','upgrade','rollback','verify'])
    parser.add_argument('--version',action='version',version=__version__)
    a=parser.parse_args()
    if a.libffi_evidence is not None:
        if sum((a.smoke_test,a.dpapi_smoke_test,a.browser_smoke_test))!=1 or any((a.root,a.sqlite_candidate_fixture,a.loaded_native_evidence,a.runtime_evidence,a.review_once,a.service_review_once)):
            parser.error('libffi evidence requires one isolated synthetic smoke mode')
        from .libffi_release import measure as measure_ffi,write as write_ffi
        ffi_before=measure_ffi()
    def finish_ffi():
        if a.libffi_evidence is not None:write_ffi(a.libffi_evidence,ffi_before,measure_ffi())
    if a.create_synthetic_review_fixture:
        if a.root is None or any((a.smoke_test,a.dpapi_smoke_test,a.browser_smoke_test,a.review_once,a.service_review_once,a.sqlite_candidate_fixture,a.runtime_evidence,a.loaded_native_evidence,a.libffi_evidence)):
            parser.error('synthetic fixture requires only --root')
        from .synthetic_fixture import create_review_fixture
        create_review_fixture(a.root)
        return
    if a.sqlite_candidate_fixture is not None:
        from .sqlite_candidate import fixture
        fixture(a.root,a.sqlite_candidate_fixture)
        return
    if a.loaded_native_evidence is not None:
        from .loaded_native_evidence import write
        write(a.loaded_native_evidence)
        return
    if a.runtime_evidence is not None:
        from .runtime_evidence import write
        write(a.runtime_evidence)
        return
    if a.owner_ui_checks is not None:
        if any((a.root,a.smoke_test,a.dpapi_smoke_test,a.browser_smoke_test,a.review_once,a.service_review_once,a.sqlite_candidate_fixture,a.runtime_evidence,a.loaded_native_evidence,a.libffi_evidence)):
            parser.error('--owner-ui-checks runs alone against its own temporary fictional vault')
        from .owner_ui_checks import run as owner_ui_checks
        summary=owner_ui_checks(a.owner_ui_checks)
        if summary['failed'] or summary['blocked']:raise SystemExit(3)
        return
    if a.browser_smoke_test:
        from .browser_smoke import run
        run();finish_ffi()
        return
    if a.dpapi_smoke_test:
        from .service_review import smoke
        smoke();finish_ffi();return
    if a.service_review_once:
        from .service_runs import scheduled as run
        if run(a.root or Path.home()/'.privacy-guardian')['status']!='ok':raise SystemExit(2)
        return
    if a.notify and not a.review_once:parser.error('--notify requires --review-once')
    if a.scheduled_discovery_once:
        from .scheduled_discovery import run_once as scheduled_discovery
        if scheduled_discovery(a.root or Path.home()/'.privacy-guardian')['status'] not in ('ok','not_enrolled'):raise SystemExit(2)
        return
    if a.auto_send_once:
        from .auto_send import run_once as auto_send_once
        if auto_send_once(a.root or Path.home()/'.privacy-guardian')['status'] not in ('ok','not_enabled'):raise SystemExit(2)
        return
    if a.inbox_auto_once:
        from .inbox_auto import run_once as inbox_auto_once
        if inbox_auto_once(a.root or Path.home()/'.privacy-guardian')['status'] not in ('ok','not_enabled'):raise SystemExit(2)
        return
    if a.recheck_once:
        from .recheck import run_once as recheck_once
        if recheck_once(a.root or Path.home()/'.privacy-guardian')['status'] not in ('ok','not_enabled'):raise SystemExit(2)
        return
    if a.scheduled_backup_once:
        from .scheduled_backup import run_once as scheduled_backup
        if scheduled_backup(a.root or Path.home()/'.privacy-guardian')['status'] not in ('ok','not_enabled'):raise SystemExit(2)
        return
    if a.review_once:
        review_root=a.root or Path.home()/'.privacy-guardian'
        result=write_status(review_root)
        if result['status']!='ok':raise SystemExit(2)
        if a.notify:
            from .review_notify import notify_after_review
            try:notify_after_review(review_root,result)
            except Exception:pass  # A reminder failure must never fail the locked review itself.
        return
    if a.smoke_test:
        with TemporaryDirectory() as t:
            # Assert the bundled provider libraries import before packaging is accepted.
            from google_auth_oauthlib.flow import InstalledAppFlow
            from google.oauth2.credentials import Credentials
            from google.auth.transport.requests import Request
            from msal import PublicClientApplication,SerializableTokenCache
            c=DesktopCore(t)
            assert len(c.registry.list())>=1002 and len(c.procedures())>=6
            w=tk.Tk();w.withdraw();app=App(w,c);w.update_idletasks()
            assert app.active_page=='profiles'
            for page in app.pages:app.navigate(page);w.update_idletasks()
            w.destroy()
        from .packaged_recovery_smoke import run as recovery_smoke
        recovery_smoke()
        from .packaged_private_feature_smoke import run as private_feature_smoke
        private_feature_smoke()
        from .packaged_recovery_ui_smoke import run as recovery_ui_smoke
        ui_window=tk.Tk();ui_window.withdraw()
        try:recovery_ui_smoke(ui_window,App)
        finally:ui_window.destroy()
        from .packaged_private_ui_smoke import run as private_ui_smoke
        private_window=tk.Tk();private_window.withdraw()
        try:private_ui_smoke(private_window,App)
        finally:private_window.destroy()
        finish_ffi()
        return
    from .desktop_layout import sharp_text
    sharp_text()
    window=tk.Tk()
    App(window,DesktopCore(a.root))
    window.mainloop()

if __name__=='__main__':main()
