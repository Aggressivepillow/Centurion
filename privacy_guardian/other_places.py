"""Other places that hold your information: specialty files, pictures of your home, caller ID, chatbots and public accounts.

Data brokers are handled elsewhere. Each place here opens a fixed page in the owner's own browser, with no profile data in the
address. The owner does the step there, and Centurion keeps only what they say they did and when to look again.
"""
import tkinter as tk
from datetime import datetime,timezone
from tkinter import messagebox,ttk
from .desktop_layout import when
from .exposure import active_self
from .records_check import snapshot as read
from .service_cases import FIXED_TARGETS,OUTCOMES,ServiceCases
from .services import service

TITLE='Other places'
_CFPB='https://www.consumerfinance.gov/consumer-tools/credit-reports-and-scores/consumer-reporting-companies/companies-list/'
_OWN_SITE=' They ask for your Social Security number to find you. Type it only on their site, never here.'
# (group, ((place id, what to do, ((button, address), ...)), ...)). Names and reviewed guides live in services.py.
GROUPS=(
    ('Files lenders and employers buy',(
        ('place-lexisnexis','LexisNexis sells files of past addresses, property, licenses and court records. Ask for your free report first. If it shows a file on you, '
         'the freeze is free, and you can lift it when you need it.'+_OWN_SITE,
         (('Ask for the report','https://consumer.risk.lexisnexis.com/consumer'),('Freeze','https://consumer.risk.lexisnexis.com/freeze'),('About it',_CFPB+'lexis-nexis-risk-solutions/'))),
        ('place-innovis','Innovis is a smaller credit bureau that the three big freezes do not cover. Its report and its freeze are free.'+_OWN_SITE,
         (('Freeze','https://innovis.com/personal/lc_securityFreeze'),('About it',_CFPB+'innovis/'))),
        ('place-worknumber','The Work Number keeps pay and job history that employers send to Equifax. Ask for your free report first. A freeze is free, but it can slow down '
         'a loan, a new job or benefits until you lift it.'+_OWN_SITE,
         (('Ask for the report','https://employees.theworknumber.com/employment-data-report'),('Freeze','https://employees.theworknumber.com/employee-data-freeze'),('About it',_CFPB+'work-number/'))),
        ('place-insurance','CLUE, run by LexisNexis, keeps home and car insurance claims and some driving data. Ask for your free report and dispute anything wrong.'+_OWN_SITE,
         (('How to ask',_CFPB+'comprehensive-loss-underwriting-exchange/'),)),
        ('place-other-files','The official list of every company like these, with the ones that offer a freeze. Most only have a file if you applied for a payday loan, '
         'a rental or a job they checked, so skip the rest.',
         (('Companies with a freeze',_CFPB+'?topics=freeze-your-report'),('Companies with a free report',_CFPB+'?topics=free-report'))),
    )),
    ('Pictures of your home',(
        ('place-streetview','Open your home in Street View, click Report a problem, then choose My home. Google wants a recent bill or lease showing the address. '
         'Black out your name and account numbers first. The blur is permanent.',
         (('Google steps','https://support.google.com/maps/answer/15439776?hl=en'),('Open Google Maps','https://www.google.com/maps'))),
        ('place-applemaps','Ask Apple to blur your own house in Look Around with its privacy form, or email MapsImageCollection@apple.com. Give the address and describe the house.',
         (('Apple privacy form','https://www.apple.com/legal/privacy/contact/ww/'),)),
        ('place-redfin','Sign in, open My homes, claim your home if it is not there, then choose Edit Photos and Hide listing photos. This works on the website, not in the app.',
         (('Redfin steps','https://support.redfin.com/hc/en-us/articles/360013247432-Removing-Photos-on-a-Sold-Home'),)),
        ('place-zillow','Find your home, claim it as the owner, then edit it and remove the photos. Zillow may make you keep one. Trulia belongs to Zillow, so look there afterwards.',
         (('Open Zillow','https://www.zillow.com/'),('Open Trulia','https://www.trulia.com/'))),
        ('place-realtor','Claim your home on the site and remove the photos, or email customercare@realtor.com with something that proves you own it. Black out anything else on it.',
         (('Open Realtor.com','https://www.realtor.com/'),)),
    )),
    ('Caller ID',(
        ('place-hiya','Hiya shows names for phone numbers in its own app and for some phone makers. If yours shows up, ask it to remove the caller ID for your personal number. '
         'Truecaller is already in Next steps.',
         (('Hiya form','https://hiyahelp.zendesk.com/hc/en-us/requests/new?ticket_form_id=33394399463699'),('How it works','https://spamblocker-support.hiya.com/en/articles/38-your-data-and-privacy'))),
    )),
    ('AI chatbots',(
        ('place-chatgpt','Only if ChatGPT gives out private details about you. Choose Make a privacy request, then ask to remove personal data from its responses. '
         'It may want an account or ID. Stop there if you would rather not give one.',
         (('OpenAI requests','https://privacy.openai.com/'),)),
        ('place-gemini','Only if Gemini gives out private or wrong details about you. Under that answer choose More, then Report legal issue. Its help page also links a form.',
         (('Google steps','https://support.google.com/gemini/answer/13594961?hl=en'),)),
        ('place-perplexity','Only if Perplexity shows private details about you. It searches live pages, so removing the page it quotes matters most. Its privacy notice links a request form, which checks your phone or email.',
         (('Perplexity notice','https://www.perplexity.ai/hub/legal/privacy-notice'),)),
    )),
    ('Stop new details getting out',(
        ('place-maskedemail','Give shops and sign-ups a made-up address that forwards to your real one. DuckDuckGo does this free, with as many addresses as you like. '
         'If one starts getting junk, you know who shared it, and you can switch it off.',
         (('How it works','https://duckduckgo.com/duckduckgo-help-pages/email-protection/what-is-duckduckgo-email-protection'),('Get started','https://duckduckgo.com/email/'))),
        ('place-facebook','Run Privacy Checkup. Under How people can find you, limit who can use your phone number and email, and stop search engines linking to your profile.',
         (('Privacy Checkup','https://www.facebook.com/privacy/checkup/'),)),
        ('place-linkedin','People-search sites copy job details from public profiles. Turn your public profile off, or hide the parts you do not want strangers to see.',
         (('LinkedIn steps','https://www.linkedin.com/help/linkedin/answer/83'),)),
        ('place-venmo','Payments set to Public can be seen by anyone on the internet. Set new ones to Private and change your past ones too.',
         (('Venmo steps','https://help.venmo.com/cs/articles/manage-your-venmo-privacy-settings-vhel351'),)),
    )),
)
PLACES={place:(group,text,links) for group,items in GROUPS for place,text,links in items}
STATUS={'none':'To do','clear':'Done','other':'Waiting for them','found':'To do'}

def snapshot(root,vault,profile_id,*,now=None):return read(root,vault,profile_id,now=now,checks=tuple(PLACES))

def record(root,vault,profile_id,place,done,*,attested=False,now=None):
    """Store that the owner did this step, or asked and is waiting. Contacts nobody and proves nothing."""
    if attested is not True or type(done) is not bool or place not in PLACES:raise ValueError('Actual step confirmation required')
    now=now or datetime.now(timezone.utc);active_self(vault,profile_id)
    row=next(r for r in snapshot(root,vault,profile_id,now=now) if r['id']==place)
    store=ServiceCases(root,vault)
    case=row['case'] or store.add(profile_id,place,FIXED_TARGETS[place],confirmed=True,now=now)
    if done:return store.record(case,OUTCOMES['place_review'],attested=True,now=now)
    if row['status']=='other':raise ValueError('Already waiting')
    # A finished place has to be reopened before it can wait again.
    if row['status']=='clear':store.record(case,'review_required',attested=True,now=now)
    return store.record(case,'submitted',attested=True,now=now)

def summary(rows):
    done=sum(r['status']=='clear' for r in rows);waiting=sum(r['status']=='other' for r in rows);due=sum(r['due'] for r in rows)
    return f'{done} of {len(rows)} done'+(f', {waiting} waiting for an answer' if waiting else '')+(f', {due} to look at again' if due else '')+'.'

def dialog(app):
    def show(v):
        from .first_listing import own_profile
        profile=own_profile(app,v,TITLE)
        if profile is None:return
        root=app.core.root
        d=tk.Toplevel(app.w);d.title(TITLE);d.geometry('1000x660');d.minsize(880,580);d.transient(app.w)
        frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
        bar=ttk.Frame(frame);bar.pack(side='bottom',fill='x',pady=(8,0))
        ttk.Label(frame,text='Other places that hold your information',font=('Segoe UI',15,'bold')).pack(anchor='w')
        ttk.Label(frame,text='These are not data brokers, so the rest of Centurion does not cover them. Each one is free, and you only need the ones that fit you. '
                  'Pages open in your browser. Centurion sends nothing and cannot see what you do there.',wraplength=940).pack(anchor='w',pady=6)
        count=tk.StringVar(d);ttk.Label(frame,textvariable=count).pack(anchor='w',pady=(0,4))
        tree=app.tree(frame,[('Place',340),('Kind',260),('Status',150),('Look again',130)])
        detail=tk.StringVar(d);ttk.Label(frame,textvariable=detail,wraplength=940,justify='left').pack(anchor='w',pady=8)
        opens=ttk.Frame(frame);opens.pack(fill='x')
        message=tk.StringVar(d);ttk.Label(frame,textvariable=message,style='Warning.TLabel',wraplength=940).pack(anchor='w',pady=6)
        finished=ttk.Button(bar,text='Done or not for me');finished.pack(side='left',padx=4)
        waiting=ttk.Button(bar,text='I asked, waiting');waiting.pack(side='left',padx=4)
        ttk.Button(bar,text='Close',command=d.destroy).pack(side='right',padx=4);bar.lift()
        state={}
        def visit(label,url):
            if app.core.is_paused():return message.set('External actions are paused. Use Resume external actions on Removal plan first.')
            v.require_external_actions()
            import webbrowser
            webbrowser.open(url);message.set(label+' opened in your browser. Come back here when you are finished.')
        def refresh():
            chosen=app.selected(tree);rows=snapshot(root,v,profile);state.clear();state.update({r['id']:r for r in rows});tree.delete(*tree.get_children())
            count.set(summary(rows))
            for r in rows:
                tree.insert('','end',iid=r['id'],values=(service(r['id']).name,PLACES[r['id']][0],STATUS[r['status']],'Now' if r['due'] else when(r['next'])[:10] if r['next'] else '—'))
            if chosen:tree.selection_set(chosen)
        def select(_event=None):
            place=app.selected(tree)
            for w in opens.winfo_children():w.destroy()
            finished.configure(state='normal' if place else 'disabled');waiting.configure(state='normal' if place and state[place]['status']!='other' else 'disabled')
            if not place:return detail.set('Select a place to see what to do.')
            detail.set(PLACES[place][1])
            for label,url in PLACES[place][2]:ttk.Button(opens,text=label,command=lambda a=label,b=url:visit(a,b)).pack(side='left',padx=4)
        def save(done):
            place=app.selected(tree)
            if not place:return
            try:record(root,v,profile,place,done,attested=True)
            except Exception:return message.set('Not saved. Close this window and try again.')
            refresh();select();message.set('Saved. Centurion reminds you to look again in '+('6 months.' if done else '30 days.'))
        finished.configure(command=lambda:save(True));waiting.configure(command=lambda:save(False))
        tree.bind('<<TreeviewSelect>>',select);d.bind('<Escape>',lambda _:d.destroy())
        refresh();d.grab_set();tree.focus_set();first=next(iter(PLACES));tree.selection_set(first);tree.focus(first)
    app.with_vault(show)
