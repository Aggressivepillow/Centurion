"""Offline desktop callback acceptance with real widgets and synthetic dialog responses."""
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from .desktop_core import DesktopCore
from .provider_history import record_consent
from .representative_cases import grant,withdraw

def _require(condition):
    if not condition:raise ValueError('Synthetic desktop recovery interface acceptance failed')

def run(window,app_class):
    # Only dialog functions are replaced; exercise the actual App and backend.
    # Avoid unittest.mock in the frozen executable dependency graph.
    from . import desktop
    with TemporaryDirectory(prefix='pg-recovery-ui-') as directory:
        base=Path(directory)
        core=DesktopCore(base/'active')
        secret='synthetic-ui-rehearsal-only'
        vault=core.initialize_vault(secret)
        owner=vault.put({'legal_name':'Fictional Private Owner'},'self')
        adult=vault.put({'legal_name':'Fictional Private Adult'},'explicit_subject_consent')
        today=date.today()
        record_consent(vault,adult,adult_confirmed=True,subject_confirmed=True,local_only_confirmed=True,today=today)
        grant(vault,adult,adult_confirmed=True,subject_confirmed=True,scope_confirmed=True,today=today)
        backup=base/'backup'
        core.backup_identity(backup,secret,include_operations=True)
        withdraw(vault,adult,confirmed=True)
        vault.revoke(owner)
        app=app_class(window,core)
        app.navigate('maintenance')
        window.update_idletasks()
        info=[];errors=[];questions=[];choices=[];prompts=[]
        original=(desktop.messagebox.showinfo,desktop.messagebox.showerror,desktop.messagebox.askyesno,desktop.filedialog.askdirectory,app.ask_secret)
        try:
            desktop.messagebox.showinfo=lambda *a,**kw:info.append(a)
            desktop.messagebox.showerror=lambda *a,**kw:errors.append(a)
            def confirm(*a,**kw):
                questions.append(a)
                return True
            def select(*a,**kw):
                choices.append(a)
                return str(backup)
            def ask(prompt):
                prompts.append(prompt)
                return secret
            desktop.messagebox.askyesno=confirm
            desktop.filedialog.askdirectory=select
            app.ask_secret=ask
            def buttons(widget):
                for child in widget.winfo_children():
                    if isinstance(child,desktop.ttk.Button) and child.cget('text')=='Compare operational backup':
                        yield child
                    yield from buttons(child)
            matches=list(buttons(app.maintenance))
            _require(len(matches)==1)
            button=matches[0]
            button.invoke()
            _require(len(info)==1 and not choices and not prompts and not questions)
            core.set_paused(True,confirmed=True)
            desktop.messagebox.askyesno=lambda *a,**kw:False
            button.invoke()
            _require(not choices and not prompts)
            desktop.messagebox.askyesno=confirm
            button.invoke()
            result=app.health_text.get()
            _require(not errors and len(choices)==1 and len(prompts)==2)
            _require('Currently revoked: 1' in result and 'Case permission lost: 1' in result)
            _require('No activation, merge or external action authorized.' in result)
            _require(owner not in result and adult not in result and secret not in result and 'Fictional Private' not in result)
            with (backup/'delivery.db').open('ab') as stream:stream.write(b'synthetic tamper')
            button.invoke()
            _require(len(errors)==1 and app.health_text.get()=='Backup comparison not completed. No activation authorized.')
            _require(core.is_paused())
        finally:
            desktop.messagebox.showinfo,desktop.messagebox.showerror,desktop.messagebox.askyesno,desktop.filedialog.askdirectory,app.ask_secret=original
    return True
