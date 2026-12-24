"""Aggregate calendar report, without raw timeline values."""
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path
from .exposure_timeline import snapshot

ROWS = (
    ("Discovery reviews", "discovery_review", None),
    ("Listing checks", "listing_observation", None),
    ("Observed absent", "listing_observation", "explicit_absence"),
    ("Email accepted", "email_request", "smtp_accepted"),
    ("Form submitted", "broker_form", "submitted"),
    ("Email completion claims", "email_request", "completion_claimed"),
    ("Form completion claims", "broker_form", "completion_claimed"),
    ("Reported returns", "email_request", "recurrence"),
)


def render(counts, today):
    prior = today.replace(day=1)-timedelta(days=1)
    months = [day.strftime("%Y-%m") for day in (prior, today)]
    text = """<!doctype html><meta charset=utf-8><title>Centurion monthly report</title>
<style>body{font:17px system-ui;max-width:48rem;margin:5% auto;color:#123348}
table{width:100%;border-collapse:collapse}th,td{padding:12px;text-align:right;border-bottom:1px solid #aac}
th:first-child{text-align:left}thead{background:#e6f6f4}</style>
<h1>Centurion monthly progress</h1>"""
    text += f"<p>Selected profile · UTC through {today}</p><table><thead><tr><th>Activity</th>"
    text += "".join(f"<th>{m}</th>" for m in months)+"</tr></thead><tbody>"
    for title, kind, state in ROWS:
        text += f"<tr><th>{title}</th>"
        for m in months:
            value = sum(n for (month,k,s),n in counts.items()
                        if m==month and kind==k and (state is None or s==state))
            text += f"<td>{int(value)}</td>"
        text += "</tr>"
    return text+"""</tbody></table><p>Retained local events only. Repeat checks count separately.
History may be incomplete. Claims and observed absence do not prove deletion.</p>"""


def folder():
    """Where the monthly reports go: outside the vault, and not in a folder OneDrive uploads."""
    from .data_location import documents, synced
    try:
        base = documents()
        if synced(base):
            base = Path.home()
    except (ImportError, OSError):
        base = Path.home()
    return base/"Centurion Reports"


def latest(where=None):
    found = sorted((where or folder()).glob("centurion-report-*.html"))
    return found[-1] if found else None


def ready(core, vault, profile, *, where=None, now=None):
    """Write last month's report once. Returns the new path, or None when there is nothing new."""
    now = now or datetime.now(timezone.utc)
    prior = now.astimezone(timezone.utc).date().replace(day=1)-timedelta(days=1)
    where = where or folder()
    path = where/f"centurion-report-{prior:%Y-%m}.html"
    if path.exists():
        return None
    counts = snapshot(core.root, vault, core.registry, core.delivery, profile, now=now, monthly=True)
    if not any(key[0] == f"{prior:%Y-%m}" for key in counts):
        return None
    where.mkdir(mode=0o700, parents=True, exist_ok=True)
    export(core, vault, profile, path, confirmed=True, now=now)
    return path


def export(core, vault, profile, path, *, confirmed=False, now=None):
    dest = Path(path)
    if confirmed is not True or dest.suffix.lower() != ".html" or core.root.resolve() in dest.resolve().parents:
        raise ValueError("Choose a new HTML file outside the vault")
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("Timezone required")
    counts = snapshot(core.root, vault, core.registry, core.delivery, profile, now=now, monthly=True)
    html = render(counts, now.astimezone(timezone.utc).date())
    fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf8") as stream:
        stream.write(html)
