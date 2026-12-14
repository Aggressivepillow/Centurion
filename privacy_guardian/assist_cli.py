"""Browser handoff and local reminder commands; no automatic submissions."""
import argparse
import json
from pathlib import Path
from .controls import require_running
from .operations import Operations
from .browser_assist import open_procedure
from .reminders import due_summary,watch

def main():
    p=argparse.ArgumentParser(description='Assisted privacy tools')
    p.add_argument('--db',default='data/operations.db')
    sub=p.add_subparsers(dest='command',required=True)
    launch=sub.add_parser('open')
    launch.add_argument('procedure')
    launch.add_argument('--confirm',action='store_true')
    sub.add_parser('due')
    w=sub.add_parser('watch')
    w.add_argument('--seconds',type=int,default=3600)
    args=p.parse_args()
    try:
        if args.command=='open':
            require_running(Path(args.db).parent)
            if not open_procedure(args.procedure,confirmed=args.confirm): p.exit(1,'Browser handoff failed\n')
        elif args.command=='due': print(json.dumps(due_summary(Operations(args.db)),indent=2))
        else: watch(Operations(args.db),args.seconds,emit=lambda d:print(json.dumps(d),flush=True))
    except KeyboardInterrupt: pass
    except ValueError as e: p.exit(2,str(e)+'\n')
if __name__=='__main__': main()
