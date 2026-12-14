"""Aggregate synthetic-only reports; no profile details or listing URLs."""
from collections import Counter
from datetime import datetime,timezone
import json
from .engine import snapshot

def report(demo_path,registry,scheduler,now=None):
    data=snapshot(demo_path)
    states=Counter(x['state'] for x in data['cases'])
    dates=Counter(x['occurred'][:10] for x in data['events'])
    return {
        'mode':'synthetic-only',
        'generated_at':(now or datetime.now(timezone.utc)).isoformat(),
        'broker_coverage':registry.coverage(),
        'demo_case_count':len(data['cases']),
        'demo_states':dict(sorted(states.items())),
        'recent_event_counts_by_day':dict(sorted(dates.items())),
        'event_history_limit':50,
        'scheduler':scheduler.status(),
        'manual_task_count':len(scheduler.manual_queue()),
        'real_removals_verified':0,
        'real_exposure_assessment':'not_available',
    }

def export_json(data):
    return json.dumps(data,indent=2,sort_keys=True)+'\n'
