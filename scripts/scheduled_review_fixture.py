"""CI-only synthetic locked monitor fixture; no identity vault or network."""
import os
import sys
from pathlib import Path
from datetime import datetime,timezone,timedelta
from privacy_guardian.operations import Operations
from privacy_guardian.outbound import DeliveryLedger
from privacy_guardian.controls import set_paused

def main():
    if os.environ.get('GITHUB_ACTIONS')!='true' or os.environ.get('RUNNER_OS')!='Windows':
        raise ValueError('Disposable Windows CI only')
    root=Path.home()/'.privacy-guardian'
    if len(sys.argv)!=2 or Path(sys.argv[1]).resolve()!=root.resolve() or not root.is_dir() or any(root.iterdir()):
        raise ValueError('Expected fresh empty runner directory')
    old=datetime.now(timezone.utc)-timedelta(days=20)
    operations=Operations(root/'operations.db')
    operations.start('peopleconnect-suppression',now=old)
    operations.record('peopleconnect-suppression','record_submitted',attested=True,now=old)
    DeliveryLedger(root/'delivery.db').reserve('00000000-0000-4000-8000-000000000001','apollo-privacy',now=old)
    set_paused(root,True,confirmed=True)

if __name__=='__main__':main()
