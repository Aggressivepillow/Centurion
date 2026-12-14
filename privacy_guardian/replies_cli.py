"""Review saved mail headers locally. Does not trust From/References or change state."""
import argparse
import json
from pathlib import Path
from .outbound import DeliveryLedger
from .replies import correlate,MAX_HEADERS
def main():
    p=argparse.ArgumentParser()
    p.add_argument('headers',type=Path)
    p.add_argument('--root',type=Path,default=Path.home()/'.privacy-guardian')
    a=p.parse_args()
    try:
        with a.headers.open('rb') as f: raw=f.read(MAX_HEADERS+1)
        print(json.dumps(correlate(raw,DeliveryLedger(a.root/'delivery.db')),indent=2))
    except (OSError,ValueError):p.exit(2,'Header review failed.\n')
if __name__=='__main__':main()
