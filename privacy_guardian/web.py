"""Read-only local development dashboard; never expose on a public interface."""
import os
from pathlib import Path
from html import escape
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from .engine import initialize, snapshot

DB = os.environ.get('PG_DEMO_DB','data/demo.sqlite3')
Path(DB).parent.mkdir(parents=True,exist_ok=True)
initialize(DB)
app = FastAPI(title='Privacy Guardian Demo', docs_url=None, redoc_url=None)

@app.get('/api/status')
def status():
    return snapshot(DB)

@app.get('/',response_class=HTMLResponse)
def dashboard():
    data = snapshot(DB)
    rows = ''.join('<tr>'+''.join(f'<td>{escape(str(row[k]))}</td>' for k in ('name','state','next_check'))+'</tr>' for row in data['cases'])
    events = ''.join(f'<li>{escape(e["occurred"])} — {escape(e["broker_id"])}: {escape(e["event"])}</li>' for e in data['events'])
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Privacy Guardian</title><style>body{{font:16px system-ui;background:#101827;color:#edf2f7;max-width:1000px;margin:40px auto;padding:0 20px}} h1{{color:#8ee2cc}} table{{width:100%;border-collapse:collapse}}td,th{{text-align:left;padding:12px;border-bottom:1px solid #39475b}} .notice{{background:#27364b;padding:16px;border-radius:8px}} li{{margin:12px 0}} a{{color:#8ee2cc}}</style></head><body><h1>Privacy Guardian</h1><p class="notice">Development sandbox — synthetic data only. No live searches, submissions or verified real-world removals.</p><h2>Monitoring cases</h2><table><thead><tr><th>Demo broker</th><th>State</th><th>Next check (UTC)</th></tr></thead><tbody>{rows}</tbody></table><h2>Recent events</h2><ul>{events or '<li>No events yet. Run the demo worker.</li>'}</ul><p><a href="/">Refresh</a> · <a href="/api/status">JSON status</a></p></body></html>'''
