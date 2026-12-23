"""Where to delete an account: official pages checked by hand, then links from JustDeleteMe, an open community list.

Offline lookup; opens nothing by itself.
"""
import json
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

EFFORT={'easy':'Easy','medium':'Some steps','hard':'Must contact the site','limited':'Only in some places','impossible':'Site does not offer it'}

CHECKED_ON='2026-12-23'
_ENVATO=('hard','https://help.market.envato.com/hc/en-us/articles/202500394-How-do-I-close-my-account')
_HABBO=('hard','https://help.habbo.com/hc/en-us/requests/new')
# Each page was read on the company's own website or help centre on CHECKED_ON, except the Steam, X and Habbo pages, which need a
# sign-in or a form and were only confirmed to be the company's own address.
CHECKED={
    'archive.org':('medium','https://help.archive.org/help/how-do-i-delete-my-account/'),
    'artstation.com':('easy','https://help.artstation.com/en/articles/16155193-how-do-i-delete-my-account'),
    'audiojungle.net':_ENVATO,'codecanyon.net':_ENVATO,'graphicriver.net':_ENVATO,'themeforest.net':_ENVATO,'videohive.net':_ENVATO,
    'bandlab.com':('easy','https://help.bandlab.com/hc/en-us/articles/115003830774-Delete-Account'),
    'bere.al':('easy','https://help.bereal.com/hc/en-us/articles/7531255012381-Delete-your-Account'),
    'bit.ly':('easy','https://support.bitly.com/hc/en-us/articles/360004560491-How-do-I-delete-my-Bitly-account'),
    'bitbucket.org':('medium','https://support.atlassian.com/atlassian-account/docs/delete-your-atlassian-account/'),
    'blogger.com':('easy','https://support.google.com/blogger/answer/41387'),'blogspot.com':('easy','https://support.google.com/blogger/answer/41387'),
    'calendly.com':('easy','https://calendly.com/help/how-to-delete-your-account'),
    'clubhouse.com':('easy','https://support.clubhouse.com/hc/en-us/articles/1500002162522-How-can-I-deactivate-and-delete-my-account'),
    'couchsurfing.com':('medium','https://support.couchsurfing.org/hc/en-us/articles/50048356425371-How-Do-I-Permanently-Delete-My-Account'),
    'depop.com':('medium','https://depophelp.zendesk.com/hc/en-gb/articles/360001772988-How-do-I-delete-my-Depop-account'),
    'freelancer.com':('medium','https://www.freelancer.com/support/profile/account-closure-vs-account-deletion'),
    'habbo.com':_HABBO,'habbo.com.br':_HABBO,'habbo.de':_HABBO,'habbo.es':_HABBO,'habbo.fi':_HABBO,'habbo.fr':_HABBO,'habbo.it':_HABBO,'habbo.nl':_HABBO,
    'inaturalist.org':('easy','https://help.inaturalist.org/en/support/solutions/articles/151000105160-how-can-i-delete-my-account-'),
    'knowyourmeme.com':('easy','https://knowyourmeme.com/contact'),
    'picsart.com':('easy','https://support.picsart.com/hc/en-us/articles/360002256137-How-to-delete-your-Picsart-account'),
    'poshmark.com':('medium','https://poshmark.com/account/delete'),
    'slideshare.net':('easy','https://support.scribd.com/hc/en-us/articles/360000894843-How-to-delete-your-Scribd-account'),
    'steamcommunity.com':('hard','https://help.steampowered.com/en/wizard/HelpDeleteAccount'),
    't.me':('easy','https://my.telegram.org/auth?to=delete'),'telegram.me':('easy','https://my.telegram.org/auth?to=delete'),
    'tenor.com':('easy','https://support.google.com/tenor/answer/10455265'),
    'topcoder.com':('hard','https://help.topcoder.com/hc/en-us/articles/24961270394139-How-To-Delete-Your-Topcoder-Account'),
    'twitter.com':('easy','https://x.com/settings/deactivate'),
    'untappd.com':('easy','https://help.untappd.com/hc/en-us/articles/360034503471-How-can-I-delete-my-Untappd-account'),
    'youtube.com':('easy','https://support.google.com/youtube/answer/55759'),
}

@lru_cache(maxsize=1)
def _links():
    return json.loads((Path(__file__).parent/'data'/'account_deletion_links.json').read_text(encoding='utf-8'))['links']

def find(host):
    """{'host','effort','url','checked'} for a website or its parent site, or None. An unchecked link is always on that same website."""
    parts=str(host).casefold().removeprefix('www.').split('.')
    for n in range(len(parts)-1):
        name='.'.join(parts[n:]);row=CHECKED.get(name)
        if row:return {'host':name,'effort':EFFORT[row[0]],'url':row[1],'checked':True}
        row=_links().get(name)
        if not row:continue
        p=urlsplit(row[1])
        if row[0] in EFFORT and p.scheme=='https' and p.hostname and (p.hostname==name or p.hostname.endswith('.'+name)):return {'host':name,'effort':EFFORT[row[0]],'url':row[1],'checked':False}
    return None

def open_page(app,host,parent,opener=None):
    """Shows the full address and asks before opening. Returns a message to show, or '' when opened or cancelled."""
    from tkinter import messagebox
    row=find(host)
    if not row:return f'No deletion link is known for {host}. Sign in there and look under account or privacy settings.'
    if app.core.is_paused():return 'External actions are paused. Use Resume external actions on Removal plan first.'
    if messagebox.askyesno('Delete an account',f"Open the account deletion page for {host} in your browser?\n\n{row['url']}\n\nFollow the steps there to delete the account yourself. "
                           +('' if row['checked'] else 'The link comes from a community list and may be out of date. ')+'Deleting usually cannot be undone, so save anything you need first.',parent=parent):
        import webbrowser
        (opener or webbrowser.open)(row['url'])
    return ''
