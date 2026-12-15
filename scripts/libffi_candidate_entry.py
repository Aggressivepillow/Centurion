"""Diagnostic entrypoint; never used by the standard package."""
from scripts.libffi_candidate_probe import measure,write
from privacy_guardian.desktop import main
import os
import sys
if __name__=='__main__':
    # The restricted SQLite packaging helper needs its normal fixture/probe
    # modes before libffi candidate staging. No diagnostic override then.
    if 'PG_LIBFFI_EXPECTED' in os.environ:
        if sys.argv[1:] not in (['--smoke-test'],['--dpapi-smoke-test']):raise ValueError('Synthetic modes only')
        before=measure()
        main()
        write(before,measure(),passed=True)
    else:
        if not any(x in sys.argv for x in ('--runtime-evidence','--sqlite-candidate-fixture')):
            raise ValueError('Diagnostic runtime setup only')
        main()
