"""Local operational CLI. Never submit real personal data or credentials as arguments."""
import argparse
import json
from pathlib import Path
from .operations import Operations
from .assistant import analyze

def main():
    p=argparse.ArgumentParser(description='Privacy Guardian assisted operations — manual requests only')
    p.add_argument('--db',default='data/operations.db')
    sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('catalog')
    sub.add_parser('status')
    sub.add_parser('history')
    start=sub.add_parser('start')
    start.add_argument('procedure')
    record=sub.add_parser('record')
    record.add_argument('procedure')
    record.add_argument('action')
    record.add_argument('--attest',action='store_true')
    ai=sub.add_parser('analyze-public')
    ai.add_argument('file')
    ai.add_argument('--confirm-public',action='store_true')
    ai.add_argument('--model')
    args=p.parse_args()
    try:
        if args.cmd=='analyze-public':
            with Path(args.file).open('rb') as f: raw=f.read(160001)
            if len(raw)>160000: raise ValueError('Public text too large')
            output=analyze(raw.decode('utf-8'),public_text_confirmed=args.confirm_public,model=args.model)
        else:
            op=Operations(args.db)
            if args.cmd=='catalog': output=op.catalog()
            elif args.cmd=='status': output=op.status()
            elif args.cmd=='history': output=op.history()
            elif args.cmd=='start':
                op.start(args.procedure)
                output=op.status()
            else: output={'state':op.record(args.procedure,args.action,attested=args.attest)}
        print(json.dumps(output,indent=2))
    except (ValueError,OSError) as exc:
        p.exit(2,'Operation rejected: '+str(exc)+'\n')

if __name__=='__main__': main()
