"""Bounded offline synthetic benchmark. Never accepts an existing vault path."""
import argparse
import json
import platform
import statistics
import tempfile
import tracemalloc
from collections import Counter
from datetime import datetime,timezone,timedelta
from pathlib import Path
from time import perf_counter,process_time
from .desktop_core import DesktopCore,filter_brokers
from .vault import Vault,generate_key
from .discovery_watch import DiscoveryWatch
from .listing_requests import start
from .service_cases import ServiceCases
from .profile_report import report
from .review_queue import queue
from .service_review import review
from .backup_set import digest

def measure(fn,repeats):
    if tracemalloc.is_tracing():raise ValueError('Benchmark requires its own allocation tracer')
    samples=[];value=None
    for _ in range(repeats):
        tracemalloc.start()
        wall=perf_counter();cpu=process_time()
        try:
            value=fn()
            elapsed=perf_counter()-wall;used=process_time()-cpu
            _,peak=tracemalloc.get_traced_memory()
            samples.append({'wall_seconds':round(elapsed,6),'cpu_seconds':round(used,6),
                            'python_peak_bytes':peak})
        finally:tracemalloc.stop()
    return value,{'samples':samples,
                  'median_wall_seconds':statistics.median(s['wall_seconds'] for s in samples),
                  'median_cpu_seconds':statistics.median(s['cpu_seconds'] for s in samples),
                  'max_python_peak_bytes':max(s['python_peak_bytes'] for s in samples)}

def run(profiles=8,listings_per_profile=32,repeats=3):
    if type(profiles) is not int or not 1<=profiles<=32 or type(listings_per_profile) is not int or not 1<=listings_per_profile<=100 or profiles*listings_per_profile>1500 or type(repeats) is not int or not 1<=repeats<=5:
        raise ValueError('Bounded synthetic workload required')
    result={'format':'PG-PERFORMANCE-1','mode':'synthetic_only','external_actions':0,
            'environment':{'os':platform.system(),'architecture':platform.machine(),'python':platform.python_version()},
            'workload':{'profiles':profiles,'listings_per_profile':listings_per_profile,
                        'exposures':profiles*listings_per_profile,'repeats':repeats},'measurements':{}}
    timings=result['measurements']
    with tempfile.TemporaryDirectory(prefix='pg-synthetic-benchmark-') as folder:
        root=Path(folder);core,timings['initialize_directory']=measure(lambda:DesktopCore(root),1)
        vault=Vault(root/'identity.vault',generate_key())
        ledger=core.exposure_ledger(vault);watch=DiscoveryWatch(root,vault)
        broker=core.broker('spokeo')
        now=datetime(2026,12,13,tzinfo=timezone.utc)
        subjects=[];first=None
        def populate():
            nonlocal first
            for n in range(profiles):
                attrs={'legal_name':'Synthetic Person '+str(n),'emails':'test'+str(n)+'@example.invalid','phones':'5555550100'}
                i=vault.put(attrs,'self');subjects.append(i)
                for k in range(listings_per_profile):
                    eid=ledger.add(vault,i,broker,'https://spokeo.com/synthetic-'+str(n)+'-'+str(k),attrs,attested=True,now=now)
                    if first is None:first=eid
                watch.add(i,broker,confirmed=True,now=now)
        _,timings['populate_profiles_and_listings']=measure(populate,1)
        case=start(root,vault,core.registry,first,confirmed=True,now=now)
        services=ServiceCases(root,vault)
        services.record(case,'submitted',attested=True,now=now)
        services.record(case,'provider_claimed',attested=True,now=now)
        later=now+timedelta(days=31)
        brokers,timings['directory_load']=measure(core.registry.list,repeats)
        filtered,timings['directory_filter']=measure(lambda:filter_brokers(brokers,'spokeo'),repeats)
        rows,timings['exposure_list']=measure(lambda:ledger.list(vault,later),repeats)
        profile,timings['selected_profile_report']=measure(lambda:report(root,vault,subjects[0],core.delivery,now=later),repeats)
        due,timings['unified_review_queue']=measure(lambda:queue(root,vault,later),repeats)
        files=('registry.db','identity.vault','exposures.vault','operations.db','delivery.db')
        before={name:digest(root/name) for name in files}
        counts,timings['read_only_scheduled_review']=measure(lambda:review(root,vault.key,later),repeats)
        expected=Counter(row['kind'] for row in due)
        if len(rows)!=profiles*listings_per_profile or profile['exposures']['total']!=listings_per_profile or not filtered or any(counts.get(k,0)!=expected[k] for k in set(counts)|set(expected)) or counts['post_claim_followup']!=1 or before!={name:digest(root/name) for name in files}:
            raise ValueError('Synthetic benchmark correctness or read-only parity failed')
        result['workload'].update(broker_candidates=len(brokers),discovery_watches=profiles,direct_completion_claims=1)
        result['database_bytes']={name:(root/name).stat().st_size for name in files}
        result['total_database_bytes']=sum(result['database_bytes'].values())
        result['checks']={'review_count_parity':True,'read_only_database_bytes_unchanged':True,
                          'selected_profile_scope':True,'queue_items':len(due)}
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--profiles',type=int,default=8)
    p.add_argument('--listings-per-profile',type=int,default=32)
    p.add_argument('--repeats',type=int,default=3)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    result=run(a.profiles,a.listings_per_profile,a.repeats)
    with a.output.open('x',encoding='utf-8') as f:json.dump(result,f,indent=2);f.write('\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
