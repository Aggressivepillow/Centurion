"""Bounded subprocess rehearsal; no live transport or identity data."""
import math
import subprocess
import sys
import time

MAX_SECONDS=30.0
# Fixed trusted fixture code only. No shell, URLs, keys or arbitrary commands.
FIXTURES={
    'success':'raise SystemExit(0)',
    'failure':'raise SystemExit(1)',
    'hang':'import time; time.sleep(300)',
}

def run_fixture(scenario,*,guard,timeout=MAX_SECONDS):
    if scenario not in FIXTURES or not callable(guard):
        raise ValueError('Known fixture and authorization guard required')
    if type(timeout) not in (int,float) or not math.isfinite(timeout) or not 0<timeout<=MAX_SECONDS:
        raise ValueError('Invalid execution deadline')
    if getattr(sys,'frozen',False):
        raise ValueError('Source interpreter rehearsal only')
    def result(reason):
        return {'reason':reason,'synthetic':True,'external_authorized':False}
    start=time.monotonic()
    guard()
    if time.monotonic()-start>=timeout:return result('deadline_exceeded')
    proc=subprocess.Popen([sys.executable,'-I','-c',FIXTURES[scenario]],
                          stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL,shell=False,close_fds=True)
    try:
        while True:
            remaining=timeout-(time.monotonic()-start)
            if remaining<=0:return result('deadline_exceeded')
            try:guard()
            except (ValueError,KeyError,OSError):return result('cancelled')
            remaining=timeout-(time.monotonic()-start)
            if remaining<=0:return result('deadline_exceeded')
            try:status=proc.wait(timeout=min(remaining,0.1))
            except subprocess.TimeoutExpired:continue
            if time.monotonic()-start>=timeout:return result('deadline_exceeded')
            try:guard()
            except (ValueError,KeyError,OSError):return result('cancelled')
            if time.monotonic()-start>=timeout:return result('deadline_exceeded')
            return result('fixture_completed' if status==0 else 'fixture_failed')
    finally:
        if proc.poll() is None:
            try:proc.kill()
            except ProcessLookupError:pass
            # A bounded reap; if the OS cannot terminate it, surface the failure.
            proc.wait(timeout=2)
