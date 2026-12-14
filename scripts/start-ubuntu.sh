#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade 'pip>=26.2,<27'
.venv/bin/python -m pip install -r requirements.txt
if [ -z "${PG_DASHBOARD_TOKEN:-}" ]; then
  PG_DASHBOARD_TOKEN=$(.venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(32))')
  export PG_DASHBOARD_TOKEN
  printf 'Local username: guardian\nTemporary session password: %s\n' "$PG_DASHBOARD_TOKEN"
fi
exec .venv/bin/python -m uvicorn privacy_guardian.web:app --host 127.0.0.1 --port 8765
