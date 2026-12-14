"""Read-only, loopback development dashboard. Synthetic data only."""
import os
from pathlib import Path
from html import escape
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, Response
from .engine import initialize,snapshot
from .registry import Registry
from .scheduler import Scheduler
from .reporting import report,export_json
from .services import CATALOG
from .security import authorized,validate_token
from .operations_web import operations_router
TOKEN=os.environ.get('PG_DASHBOARD_TOKEN','')
validate_token(TOKEN)

DB=os.environ.get('PG_DEMO_DB','data/demo.sqlite3')
ROOT=Path(DB).parent
ROOT.mkdir(parents=True,exist_ok=True)
initialize(DB)
registry=Registry(ROOT/'demo-registry.sqlite3')
registry.seed()
scheduler=Scheduler(ROOT/'demo-queue.sqlite3')
app=FastAPI(title='Privacy Guardian Demo',docs_url=None,redoc_url=None,openapi_url=None)
app.include_router(operations_router(TOKEN,ROOT/'operations.db'))

@app.middleware('http')
async def headers(request,call_next):
    if TOKEN and not authorized(request.headers.get('authorization'),TOKEN):
        response=Response('Authentication required',status_code=401,headers={'WWW-Authenticate':'Basic realm="Privacy Guardian"'})
    else:
        response=await call_next(request)
    response.headers['Cache-Control']='no-store'
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Referrer-Policy']='no-referrer'
    response.headers['Content-Security-Policy']="default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action " + ("'self'" if request.url.path.startswith('/operations') else "'none'")
    return response

@app.get('/api/status')
def status():
    return snapshot(DB)

@app.get('/api/report')
def summary():
    return report(DB,registry,scheduler)

@app.get('/api/brokers')
def brokers():
    return [{'id':b.id,'name':b.name,'category':b.category,'priority':b.priority,'readiness':b.readiness()} for b in registry.list()]

@app.get('/api/services')
def services():
    return [{'id':s.id,'name':s.name,'scope':s.scope,'guide_url':s.guide_url,'instruction':s.instruction,'verification':s.verification} for s in CATALOG]

@app.get('/reports/download')
def download():
    return Response(export_json(summary()),media_type='application/json',headers={'Content-Disposition':'attachment; filename="privacy-guardian-demo-report.json"'})

def e(value):
    return escape(str(value),quote=True)

def table(headers,rows):
    return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+e(h)+'</th>' for h in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+e(c)+'</td>' for c in row)+'</tr>' for row in rows)+'</tbody></table></div>'

@app.get('/',response_class=HTMLResponse)
def dashboard():
    data=status()
    r=summary()
    coverage=r['broker_coverage']
    metrics=[('Broker candidates',coverage['known']),('Documented procedures',coverage['documented']),('Live integrations',coverage['live_integrations']),('Real verified removals',0)]
    cards=''.join(f'<div class="metric"><small>{e(k)}</small><strong>{e(v)}</strong></div>' for k,v in metrics)
    cases=table(['Demo broker','State','Next check (UTC)'],[(c['name'],c['state'],c['next_check']) for c in data['cases']])
    bro=table(['Broker','Category','Priority','Readiness'],[(b['name'],b['category'],b['priority'],b['readiness']) for b in brokers()])
    events=table(['UTC time','Demo broker','Event'],[(x['occurred'],x['broker_id'],x['event']) for x in data['events']])
    history=table(['UTC day','Recent events'],r['recent_event_counts_by_day'].items())
    tasks=table(['Queue state','Count'],r['scheduler']['counts'].items())
    svc=''.join(f'<article><h3>{e(s.name)}</h3><p>{e(s.instruction)}</p><p class="muted">Verification: {e(s.verification)}</p>'+ (f'<a href="{e(s.guide_url)}" rel="noreferrer noopener">Official guidance</a>' if s.guide_url else '')+'</article>' for s in CATALOG)
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Privacy Guardian</title><style>
    :root{{color-scheme:dark}}body{{font:15px system-ui;background:#0c1420;color:#e5edf5;max-width:1150px;margin:0 auto;padding:24px}}h1{{color:#85e2cc;margin-bottom:4px}}h2{{margin-top:36px}}a{{color:#85e2cc}}nav{{display:flex;gap:18px;flex-wrap:wrap;padding:16px 0}}.notice{{padding:16px;background:#26354a;border-left:4px solid #e6b95c;border-radius:6px}}.metrics,.services{{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px}}.metric,article{{background:#162334;border:1px solid #304055;padding:16px;border-radius:9px}}strong{{display:block;font-size:30px;margin-top:8px}}small,.muted{{color:#aebed0}}.scroll{{overflow-x:auto}}table{{width:100%;border-collapse:collapse}}td,th{{padding:11px;text-align:left;border-bottom:1px solid #304055}}th{{color:#aebed0}}footer{{margin-top:32px;color:#aebed0}} </style></head><body>
    <header><h1>Privacy Guardian</h1><p class="muted">Local development console · v0.7</p></header>
    <nav><a href="#overview">Overview</a><a href="#cases">Cases</a><a href="#coverage">Coverage</a><a href="#queue">Queue</a><a href="#services">Privacy services</a><a href="/reports/download">Export demo report</a><a href="/operations">Assisted real-world tracker (token required)</a></nav>
    <p class="notice">Synthetic development data only. No live scans, requests, real identities or verified real-world removals. Do not expose this unauthenticated dashboard outside loopback.</p>
    <section id="overview"><h2>Coverage overview</h2><div class="metrics">{cards}</div><p>Real exposure assessment: unavailable. No privacy score is calculated.</p></section>
    <section id="cases"><h2>Simulated removal cases</h2>{cases}<h3>Recent activity</h3>{events}<h3>Recent event counts (last 50 events only)</h3>{history}</section>
    <section id="coverage"><h2>Broker research registry</h2>{bro}</section>
    <section id="queue"><h2>Demo task queue</h2><p>Paused: {e(r['scheduler']['paused'])} · Manual tasks: {e(r['manual_task_count'])}</p>{tasks}<p>Queue is isolated from real case databases. No daemon health claim.</p></section>
    <section id="services"><h2>Assisted privacy services</h2><div class="services">{svc}</div></section>
    <footer><a href="/">Refresh</a> · <a href="/api/report">JSON report</a> · No live actions available.</footer></body></html>'''
