import argparse
import json
import os
import time
from pathlib import Path
from .engine import initialize, run_due, snapshot, set_observation

def main():
    parser = argparse.ArgumentParser(description='Privacy Guardian — synthetic demo only')
    parser.add_argument('--db', default=os.environ.get('PG_DEMO_DB','data/demo.sqlite3'))
    sub = parser.add_subparsers(dest='command',required=True)
    sub.add_parser('init')
    sub.add_parser('run')
    sub.add_parser('status')
    watch = sub.add_parser('watch')
    watch.add_argument('--seconds',type=int,default=60)
    observe = sub.add_parser('observe')
    observe.add_argument('broker',choices=['demo-a','demo-b','demo-c'])
    observe.add_argument('presence',choices=['present','absent'])
    args=parser.parse_args()
    Path(args.db).parent.mkdir(parents=True,exist_ok=True)
    initialize(args.db)
    if args.command=='run':
        print(f'Simulated tasks processed: {run_due(args.db)}')
    elif args.command=='status':
        print(json.dumps(snapshot(args.db),indent=2))
    elif args.command=='observe':
        set_observation(args.db,args.broker,args.presence=='present')
    elif args.command=='watch':
        if args.seconds<1: parser.error('seconds must be positive')
        try:
            while True:
                run_due(args.db)
                time.sleep(args.seconds)
        except KeyboardInterrupt:
            pass

if __name__=='__main__': main()
