"""Interactive local check. No account, network, background job or export."""
from contextlib import closing, contextmanager
from pathlib import Path

from .controls import paused, present, RECOVERY
from .local_keys import unlock
from .local_storage import checked_file, connect_local
from .vault import Vault
from .data_location import data_root


@contextmanager
def inspect_db(path):
    for suffix in ("-wal", "-shm", "-journal"):
        if checked_file(Path(str(path) + suffix), missing_ok=True):
            raise ValueError("Close Centurion before inspection")
    with closing(connect_local(path, readonly=True)) as db:
        db.execute("BEGIN")
        if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
            raise ValueError("Integrity check failed")
        yield db


class InspectionVault(Vault):
    # The normal Vault constructor initializes schema and must never run here.
    def __init__(self, root, passphrase):
        self.path = root / "identity.vault"
        self.key = unlock(root / "identity.key", passphrase)

    def _db(self):
        return inspect_db(self.path)


def summary(vault, profile_id):
    profile = vault.get(profile_id)
    if profile.get("authorization") != "self":
        raise ValueError("Self profile required")
    attrs = profile["attributes"]
    root = vault.path.parent
    ledger = root / "delivery.db"
    count = None
    if checked_file(ledger, missing_ok=True):
        with inspect_db(ledger) as db:
            count = db.execute("SELECT count(*) FROM delivery WHERE profile_id=?",
                               (profile_id,)).fetchone()[0]
    return dict(name_present=bool(attrs.get("legal_name")),
                contact_present=bool(attrs.get("emails") or attrs.get("phones")),
                delivery_records=count, paused=paused(root),
                recovery_hold=present(root, RECOVERY))


def main():
    import tkinter as tk
    from tkinter import simpledialog, messagebox

    window = tk.Tk()
    window.withdraw()
    window.attributes("-topmost", True)
    title = "Centurion | Read-only local pilot"
    try:
        secret = simpledialog.askstring(title, "Unlock your local vault for a one-time check.\n"
                                        "Only field presence, delivery count and safety flags are reported.\n"
                                        "No messages or changes. Enter the vault passphrase locally.",
                                        show="*", parent=window)
        if not secret:
            return 2
        vault = InspectionVault(data_root(), secret)
        del secret
        for pid, name, authorization in vault.identification_rows():
            if authorization != "self":
                continue
            choice = messagebox.askyesnocancel(title, "Check your own profile?\n"
                    + name[:90] + " (" + pid[:8] + ")\nNo moves to the next self profile.",
                    parent=window)
            if choice is None:
                return 2
            if choice:
                print(summary(vault, pid), flush=True)
                return 0
        print("No self profile selected.")
        return 2
    except Exception:
        print("Local check unavailable. Check the passphrase and close open vault sessions.")
        return 1
    finally:
        window.destroy()


if __name__ == "__main__":
    raise SystemExit(main())
