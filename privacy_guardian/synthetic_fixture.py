"""Fictional review fixture for owner-run Windows scheduler rehearsal.

Creates only synthetic request ledgers and the persistent external-action pause
inside a brand-new directory whose name starts with PG-test-. It never touches
an identity vault or key, never contacts a network and refuses any existing
path, so it cannot be pointed at real data.
"""
import re
from datetime import datetime,timezone,timedelta
from pathlib import Path
from .controls import set_paused
from .operations import Operations
from .outbound import DeliveryLedger

PREFIX='PG-test-'
FICTIONAL_PROFILE='00000000-0000-4000-8000-000000000001'

def create_review_fixture(root):
    root=Path(root)
    if not root.is_absolute() or not re.fullmatch(re.escape(PREFIX)+r'[A-Za-z0-9._-]{1,64}',root.name):
        raise ValueError('Fixture root must be an absolute path named PG-test-NAME')
    if root.exists() or root.is_symlink():
        raise ValueError('Fixture root must not already exist')
    if not root.parent.is_dir() or root.parent.is_symlink():
        raise ValueError('Fixture parent directory must exist')
    root.mkdir(mode=0o700)
    old=datetime.now(timezone.utc)-timedelta(days=20)
    operations=Operations(root/'operations.db')
    operations.start('peopleconnect-suppression',now=old)
    operations.record('peopleconnect-suppression','record_submitted',attested=True,now=old)
    DeliveryLedger(root/'delivery.db').reserve(FICTIONAL_PROFILE,'apollo-privacy',now=old)
    set_paused(root,True,confirmed=True)
    return {'fixture':'synthetic_review','manual_due':1,'delivery_review':1}
