"""Protected local manual operations console, separate from synthetic case dashboard."""
import hashlib
import hmac
from html import escape
from urllib.parse import parse_qs
from fastapi import APIRouter,Request
from fastapi.responses import HTMLResponse,Response,RedirectResponse
from .operations import Operations,ACTIONS,PROCEDURES
from .security import authorized,validate_token

LABELS={'record_submitted':'Record actual submission','record_acknowledged':'Record acknowledgment','record_completion_claim':'Record completion claim','record_denied':'Record denial','record_followup':'Record actual follow-up','record_recheck':'Record actual recheck','record_recurrence':'Record recurrence','record_uncertain':'Record uncertainty','reopen':'Reopen for review'}
ORIGINS={'http://127.0.0.1:8765','http://localhost:8765'}

def e(x): return escape(str(x),quote=True)

def operations_router(token,path):
    validate_token(token)
    router=APIRouter()
    csrf=hmac.new(token.encode(),b'privacy-guardian-operations-v1',hashlib.sha256).hexdigest() if token else ''
    def guard(request):
        if not token: return Response('Operations requires a configured dashboard token.',status_code=403)
        if not authorized(request.headers.get('authorization'),token):
            return Response('Authentication required',status_code=401,headers={'WWW-Authenticate':'Basic realm="Privacy Guardian"'})
        return None
    @router.get('/operations',response_class=HTMLResponse)
    def view(request:Request):
        if (denied:=guard(request)) is not None: return denied
        op=Operations(path)
        status=op.status()
        cases={c['procedure_id']:c for c in status['cases']}
        cards=[]
        for item in op.catalog():
            i=item['id']
            case=cases.get(i)
            state=case['state'] if case else 'not_tracked'
            due=case['due'] if case and case['due'] else 'Not scheduled'
            actions=ACTIONS.get(state,{}) if case else {'start':'not_started'}
            choices=''.join(f'<option value="{e(a)}">{e(LABELS.get(a,"Start tracking"))}</option>' for a in actions)
            form=(f'<form method="post" action="/operations/record"><input type="hidden" name="csrf" value="{e(csrf)}"><input type="hidden" name="procedure" value="{e(i)}"><label>Action <select name="action">{choices}</select></label><label><input type="checkbox" name="attest" value="yes" required> I confirm this action or recorded event is accurate.</label><button>Save record</button></form>' if choices else '')
            cards.append(f'<article><h2>{e(item["broker"])} — {e(item["scope"])}</h2><p>{e(item["note"])}</p><p>Procedure review: {e(item["review_status"])} · {e(item["reviewed"])}</p><p><a href="{e(item["guide"])}" rel="noreferrer noopener">Official guidance</a> · <a href="{e(item["form"])}" rel="noreferrer noopener">Official request form</a></p><p>State: <strong>{e(state)}</strong> · Next review: {e(due)}</p>{form}</article>')
        history=''.join(f'<li>{e(r["at"])} — {e(r["procedure_id"])}: {e(r["action"])}</li>' for r in op.history()[-30:])
        return HTMLResponse(f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Assisted privacy operations</title><style>body{{font:15px system-ui;background:#0c1420;color:#e5edf5;max-width:1000px;margin:auto;padding:24px}}a{{color:#85e2cc}}article{{background:#162334;border:1px solid #304055;padding:18px;border-radius:9px;margin:12px 0}}form{{display:grid;gap:10px}}select,button{{padding:8px;max-width:100%}}h1{{color:#85e2cc}}</style></head><body><a href="/">Synthetic dashboard</a><h1>Assisted privacy operations</h1><p>Single-subject manual tracker. No automatic submissions or independent verification. Only record events that actually happened. Do not enter personal details here. Use official forms directly after checking eligibility and current instructions.</p><p>Tracked: {len(cases)} · Due: {len(status["due"])} · Independently verified removals: 0</p>{''.join(cards)}<h2>Recent attested history</h2><ul>{history}</ul></body></html>''')
    @router.post('/operations/record')
    async def record(request:Request):
        if (denied:=guard(request)) is not None: return denied
        origin=request.headers.get('origin')
        if origin not in ORIGINS or origin!='http://'+request.headers.get('host',''):
            return Response('Origin rejected',status_code=403)
        if request.headers.get('content-type','').split(';')[0]!='application/x-www-form-urlencoded':
            return Response('Unsupported content type',status_code=415)
        raw=bytearray()
        async for chunk in request.stream():
            raw.extend(chunk)
            if len(raw)>4096: return Response('Too large',status_code=413)
        try:
            data=parse_qs(raw.decode('utf-8'),strict_parsing=True,max_num_fields=4)
            if set(data)!={'csrf','procedure','action','attest'} or any(len(v)!=1 for v in data.values()):
                return Response('Invalid form',status_code=400)
            if not hmac.compare_digest(data['csrf'][0].encode(),csrf.encode()) or data['attest']!=['yes']:
                return Response('Attestation or CSRF rejected',status_code=403)
            op=Operations(path)
            procedure,action=data['procedure'][0],data['action'][0]
            if procedure not in PROCEDURES: raise ValueError('Unknown procedure')
            if action=='start': op.start(procedure)
            else: op.record(procedure,action,attested=True)
            return RedirectResponse('/operations',status_code=303)
        except (ValueError,UnicodeError):
            return Response('Invalid or premature transition. Return to the tracker.',status_code=400)
    return router
