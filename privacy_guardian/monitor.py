"""Read-only operational reminder service. No network calls or automatic submissions."""
import argparse
import json
import os
import tempfile
from datetime import datetime,timezone
from pathlib import Path
from .operations import Operations
from .outbound import DeliveryLedger

def status(root):
    root=Path(root)
    manual=Operations(root/'operations.db').status()['due']
    delivery=DeliveryLedger(root/'delivery.db').due()
    return {'mode':'local_review_only','manual_due':len(manual),'delivery_review':len(delivery),'total':len(manual)+len(delivery)}
def write_status(root):
    root=Path(root);root.mkdir(mode=0o700,parents=True,exist_ok=True)
    data={**status(root),'checked_at':datetime.now(timezone.utc).isoformat()}
    # Atomic local summary; no identities, request IDs, or credentials.
    fd,name=tempfile.mkstemp(prefix='review-',suffix='.tmp',dir=root)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(data,f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(name,root/'review-status.json')
    finally:
        Path(name).unlink(missing_ok=True)
    return data

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=Path.home()/'.privacy-guardian')
    a=p.parse_args()
    print(json.dumps(status(a.root)))
if __name__=='__main__':main()
