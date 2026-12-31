"""Assisted original-page recovery for removal cases."""
import tkinter as tk
from tkinter import messagebox, ttk

from . import original_discovery as discovery, waiting
from .exposure import active_self
from .first_listing import dialog as save_page
from .search_browser import clipboard_html

TITLE = 'Recover original listings'

def show(app, vault, profile):
    core = app.core
    brokers = discovery.targets(core, vault, profile)
    person = active_self(vault, profile)
    window = tk.Toplevel(app.w)
    window.title(TITLE)
    window.geometry('900x540')
    window.transient(app.w)
    note = tk.StringVar(window, value='Open a lookup, search in your browser, then copy the results with Ctrl+A and Ctrl+C. Gmail recovery reads recently matched replies.')
    ttk.Label(window, textvariable=note, wraplength=850).pack(fill='x', padx=12, pady=10)
    sites = app.tree(window, [('Broker site', 280), ('Available lookup', 490)])
    for domain in sorted(brokers):
        sites.insert('', 'end', iid=domain, values=(domain, discovery.LOOKUPS.get(domain, ('', 'No reviewed public lookup'))[1]))
    sites.configure(height=7)
    controls = ttk.Frame(window)
    controls.pack(fill='x', padx=12, pady=6)
    results = app.tree(window, [('Original page candidate', 585), ('Source', 205)])
    results.configure(height=5)
    links = {}

    def add(items):
        for url, source in items:
            if url not in links.values() and len(links) < discovery.MAX_LINKS:
                key = results.insert('', 'end', values=(url, source))
                links[key] = url

    def visit():
        domain = app.selected(sites)
        if domain not in discovery.LOOKUPS:
            return note.set('Select a site with a reviewed public lookup.')
        url = discovery.LOOKUPS[domain][0]
        if not messagebox.askyesno(TITLE, 'Open '+domain+' in your browser? Enter your details only if you choose. Stop at access, payment or identity checks.', parent=window):
            return
        try:
            vault.require_external_actions()
            if active_self(vault, profile) != person:
                raise ValueError('Profile changed')
            if domain not in discovery.targets(core, vault, profile):
                raise ValueError('Broker eligibility changed')
            import webbrowser
            if not webbrowser.open(url):
                raise ValueError('Browser unavailable')
        except (ValueError, OSError):
            note.set('Could not open the lookup. Check pause settings or reopen this window.')

    def copied():
        domain = app.selected(sites)
        if domain not in discovery.LOOKUPS:
            return note.set('Select the public lookup you used.')
        try:
            if active_self(vault, profile) != person:
                raise ValueError('Profile changed. Reopen the window.')
            items = discovery.browser_candidates(clipboard_html(), brokers[domain], person)
        except (ValueError, OSError) as error:
            return note.set(str(error))
        add(items)
        note.set(f'{len(items)} candidate links. Inspect each original page before saving. You can also use Add a listing with its address.')

    def mailbox():
        if not messagebox.askyesno(TITLE, 'Check recent replies in the saved Gmail mailbox for original page links?', parent=window):
            return
        try:
            result = waiting.run(window, 'Checking saved Gmail…', lambda: discovery.mailbox_candidates(core, vault, profile))
        except Exception:
            return note.set('Gmail recovery could not finish. Check the mailbox connection and pause settings.')
        add(result['candidates'])
        note.set(f"{len(result['candidates'])} candidate links across {result['sites']} open sites. Unreadable replies {result['unreadable']}.")

    def save():
        url = links.get(app.selected(results))
        if not url:
            return note.set('Select an original page candidate.')
        child = save_page(app, url, vault, profile, parent=window)
        if child:
            window.wait_window(child)
            window.grab_set()

    def inspect():
        url = links.get(app.selected(results))
        if not url:
            return note.set('Select an original page candidate.')
        if not messagebox.askyesno(TITLE, 'Check this candidate in your browser? The broker can see the visit.\n\n'+url, parent=window):
            return
        try:
            vault.require_external_actions()
            if active_self(vault, profile) != person:
                raise ValueError('Profile changed')
            import webbrowser
            if not webbrowser.open(url):
                raise ValueError('Browser unavailable')
        except (ValueError, OSError):
            note.set('Could not open the page. Check pause settings or reopen this window.')

    for text, action in [('Open lookup', visit), ('Read copied results', copied), ('Find links in Gmail', mailbox)]:
        ttk.Button(controls, text=text, command=action).pack(side='left', padx=(0, 6))
    footer = ttk.Frame(window)
    footer.pack(fill='x', padx=12, pady=8)
    ttk.Button(footer, text='Inspect selected', command=inspect).pack(side='left', padx=(0, 6))
    ttk.Button(footer, text='Review and save selected', command=save).pack(side='left')
    ttk.Button(footer, text='Close', command=window.destroy).pack(side='right')
    window.bind('<Escape>', lambda _: window.destroy())
    window.grab_set()
    return window
