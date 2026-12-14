"""Read-only operational reminder service. No network calls or automatic submissions."""
import argparse
import json
from pathlib import Path
from .operations import Operations
from .outbound import DeliveryLedger

def status(root):
    root=Path(root)
    manual=Operations(root/'operations.db').status()['due']
    delivery=DeliveryLedger(root/'delivery.db').due()
    return {'mode':'local_review_only','manual_due':len(manual),'delivery_review':len(delivery),'total':len(manual)+len(delivery)}
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=Path.home()/'.privacy-guardian')
    a=p.parse_args()
    print(json.dumps(status(a.root)))
if __name__=='__main__':main()
