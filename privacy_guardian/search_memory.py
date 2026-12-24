"""Remember which search results have been shown before, so a later Search for me can point out only the new ones.

delivery.db holds a keyed hash of each result's address and the date it first appeared, plus the date each site was
searched. No address, title or name. "New" means an earlier search of that site did not show the page. It does not mean
the page is new on the site: a results page shows only a few pages.
"""
import hashlib
import hmac
from datetime import datetime,timedelta,timezone
from pathlib import Path
from .removal import stamp

SAME_SEARCH=timedelta(days=1)  # later rounds of one search, or a retry that day, are not a new search
STAYS_NEW=timedelta(days=30)
EVERY=timedelta(days=30)

def _tag(key,profile,url):
    mac=hmac.new(key,b'PG-SEARCH-SEEN-1\0',hashlib.sha256)
    mac.update(f'{profile}\0{url}'.encode('utf-8'))
    return mac.hexdigest()

def note(delivery,key,profile,broker_id,urls,*,now=None):
    """Record one site's answer. Returns the addresses that no earlier search of this site showed."""
    now=now or datetime.now(timezone.utc);at=stamp(now);new=set()
    with delivery.connect() as db:
        db.execute('CREATE TABLE IF NOT EXISTS search_sites(profile_id TEXT NOT NULL, broker_id TEXT NOT NULL, first_searched TEXT NOT NULL, last_searched TEXT NOT NULL, PRIMARY KEY(profile_id,broker_id))')
        db.execute('CREATE TABLE IF NOT EXISTS search_seen(profile_id TEXT NOT NULL, tag TEXT NOT NULL, first_seen TEXT NOT NULL, PRIMARY KEY(profile_id,tag))')
        db.execute('INSERT INTO search_sites VALUES (?,?,?,?) ON CONFLICT(profile_id,broker_id) DO UPDATE SET last_searched=excluded.last_searched',(profile,broker_id,at,at))
        began=datetime.fromisoformat(db.execute('SELECT first_searched FROM search_sites WHERE profile_id=? AND broker_id=?',(profile,broker_id)).fetchone()[0])
        for url in urls:
            tag=_tag(key,profile,url)
            db.execute('INSERT OR IGNORE INTO search_seen VALUES (?,?,?)',(profile,tag,at))
            first=datetime.fromisoformat(db.execute('SELECT first_seen FROM search_seen WHERE profile_id=? AND tag=?',(profile,tag)).fetchone()[0])
            if first-began>=SAME_SEARCH and now-first<STAYS_NEW:new.add(url)
    return new

def due(root,*,now=None):
    """True when this PC has searched before and the last search is a month old. Needs no unlock and creates nothing."""
    path=Path(root)/'delivery.db'
    if not path.is_file():return False
    from .backup_set import read_db
    from contextlib import closing
    with closing(read_db(path)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='search_sites'").fetchone():return False
        last=db.execute('SELECT max(last_searched) FROM search_sites').fetchone()[0]
    return bool(last) and (now or datetime.now(timezone.utc))-datetime.fromisoformat(last)>=EVERY
