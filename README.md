# Privacy Guardian v0.1.0 — synthetic development foundation

Self-hosted personal privacy application. This milestone is a local-only simulation, not a data removal service. It makes no network calls, collects no real identities, and has no live broker adapters. Never input real PII or expose the demo on the internet.

## Run on Windows (PowerShell)

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m privacy_guardian run
.venv\Scripts\python.exe -m uvicorn privacy_guardian.web:app --host 127.0.0.1 --port 8765
```

Open http://127.0.0.1:8765 in your browser. Stop with Ctrl+C.

## Run on Ubuntu

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m privacy_guardian run
.venv/bin/python -m uvicorn privacy_guardian.web:app --host 127.0.0.1 --port 8765
```

## Simulate a removal and recurrence

In another terminal using the virtual environment Python:

```bash
python -m privacy_guardian observe demo-a absent
python -m privacy_guardian run
python -m privacy_guardian observe demo-a present
python -m privacy_guardian run
python -m privacy_guardian status
python -m privacy_guardian watch --seconds 60
```

The watch process handles due synthetic jobs only while running. It is not an installed service. Dashboard refresh is manual. SQLite is a temporary development choice; production migration to PostgreSQL is planned. No authentication is implemented; loopback only. Do not share the local port or use actual identity details.

## Tests

`python -m unittest discover -s tests -v` (standard library only). Dependencies are version ranges for development; lock and audit before production.

See docs/architecture.md for scope and acceptance gates.
