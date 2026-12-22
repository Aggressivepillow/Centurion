"""Where to delete an account: links copied from JustDeleteMe, an open community list. Offline lookup; opens nothing by itself."""
import json
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

EFFORT={'easy':'Easy','medium':'Some steps','hard':'Must contact the site','limited':'Only in some places','impossible':'Site does not offer it'}

@lru_cache(maxsize=1)
def _links():
    return json.loads((Path(__file__).parent/'data'/'account_deletion_links.json').read_text(encoding='utf-8'))['links']

def find(host):
    """{'effort','url'} for a website or its parent site, or None. The link is always on that same website."""
    parts=str(host).casefold().removeprefix('www.').split('.')
    for n in range(len(parts)-1):
        name='.'.join(parts[n:]);row=_links().get(name)
        if not row:continue
        p=urlsplit(row[1])
        if row[0] in EFFORT and p.scheme=='https' and p.hostname and (p.hostname==name or p.hostname.endswith('.'+name)):return {'effort':EFFORT[row[0]],'url':row[1]}
    return None

def open_page(app,host,parent,opener=None):
    """Shows the full address and asks before opening. Returns a message to show, or '' when opened or cancelled."""
    from tkinter import messagebox
    row=find(host)
    if not row:return f'No deletion link is known for {host}. Sign in there and look under account or privacy settings.'
    if app.core.is_paused():return 'External actions are paused. Use Resume external actions on Removal plan first.'
    if messagebox.askyesno('Delete an account',f"Open the account deletion page for {host} in your browser?\n\n{row['url']}\n\nSign in and delete the account there yourself. "
                           'The link comes from a community list and may be out of date. Deleting usually cannot be undone, so save anything you need first.',parent=parent):
        import webbrowser
        (opener or webbrowser.open)(row['url'])
    return ''
