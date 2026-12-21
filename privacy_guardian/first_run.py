"""Private synthetic first-run setup; no network or scheduled task registration."""
from .local_storage import checked_directory,checked_file
from .controls import present,RECOVERY,PENDING,RETIRED
from .name_variants import clean

# These stores or checkpoints may outlive a lost identity pair. Do not re-key them.
RESIDUAL=('exposures.vault','oauth.vault','service-credential.vault','verification-attempts.db','identity.key.rewrap-lock')

def status(core):
    try:
        checked_directory(core.root)
        if any(present(core.root,m) for m in (RECOVERY,PENDING,RETIRED)):
            return 'recovery_required'
        key=checked_file(core.keyfile,missing_ok=True)
        vault=checked_file(core.vaultfile,missing_ok=True)
    except (OSError,ValueError):return 'invalid'
    if key is None and vault is None:
        try:
            if any(present(core.root,n) for n in RESIDUAL):return 'recovery_required'
            for name in ('identity.vault','exposures.vault','oauth.vault','verification-attempts.db'):
                if any(present(core.root,name+s) for s in ('-journal','-wal','-shm')):
                    return 'recovery_required'
            # The constructor creates empty operational databases; only actual
            # profile-linked email history is evidence of a previous identity.
            if core.delivery.list():return 'recovery_required'
        except Exception:return 'invalid'
        return 'fresh'
    if key is not None and vault is not None:return 'existing'
    return 'recovery_required'

def initialize(core,password,*,confirmed=False):
    if confirmed is not True or status(core)!='fresh':
        raise ValueError('Fresh local vault and explicit approval required')
    if not isinstance(password,str) or not 12<=len(password)<=1024:
        raise ValueError('Unique passphrase required')
    core.set_paused(True,confirmed=True)
    return core.initialize_vault(password)

def add_owner(core,vault,name,*,confirmed=False):
    if confirmed is not True or status(core)!='existing' or vault.path.resolve()!=core.vaultfile.resolve():
        raise ValueError('Existing matching vault and explicit approval required')
    if vault.list_profiles():raise ValueError('Existing profiles are not overwritten')
    name=clean(name)
    core.set_paused(True,confirmed=True)
    return vault.put({'legal_name':name},'self')


def setup_step(state,unlocked=False,backed_up=False):
    if state=='fresh':return 1,'Create an encrypted vault. External actions will start paused.'
    if state!='existing':return 0,'Setup blocked. Check local files and recovery status in Maintenance before proceeding.'
    if not unlocked:return 2,'Unlock this vault. Existing profiles are preserved.'
    if not backed_up:return 3,'Create a backup set on separate encrypted storage. Cancelling keeps you here.'
    return 4,'Backup created. Verify recovery separately. Select a self profile before adding local watches.'
