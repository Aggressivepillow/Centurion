# Desktop window layout and wording

`privacy_guardian/desktop_layout.py` holds the presentation rules every screen shares. It reads no vault data, stores
nothing and changes no Windows settings.

## Size and display scaling
- The normal app draws at the display's real resolution, so text is sharp at 125%, 150%, 175% and higher. Fixed spacing,
  column widths and window sizes grow with the text. The packaged smoke and owner-check modes keep their earlier behavior.
- The main window and every dialog open no larger than the display, with room for the title bar and taskbar. Dialogs are
  centered on the window that opened them.
- When space is short, tables and text boxes shrink first. Buttons and scroll bars keep their space, button rows wrap and
  long explanations use shorter lines.
- Columns narrow together if a table is given less width than designed. Point at a shortened cell to read all of it.

On a very small display (for example 1366x768 at 125%) a few long cells are still shortened.

## Wording
- `Table` shows fixed states such as `observed_present` as "Observed present" and UTC times without seconds. Names,
  addresses and other typed values are shown exactly as saved.
- `Choice` is a list with readable labels. Its variable keeps the stored code, so saved records do not change.
- A button that needs a selected row says what to select instead of doing nothing.
- Vault messages separate three cases: no vault yet, vault not unlocked, and a step that was stopped. They never include
  error details or personal data.

## Fewer buttons
- The five everyday pages follow the normal flow: Home, Exposure review, Removal plan, Email requests, Removal tracker.
  More pages shows Broker directory, Mailbox authorization, Privacy services, Reports and Maintenance.
- Each page shows its everyday buttons. Rarely used ones are grouped under More tools (`More` in `desktop_layout.py`),
  and Jump to (Ctrl+K) finds them by name.
- Before adding a button, ask whether it serves search, tick, send, or the list to do by hand. If not, put it under
  More tools.

## Adding a screen
Create a `tk.Toplevel` as usual. Sizing, wrapping and scaling are applied when it first appears. Put the buttons in one
row under the table with `side='left'` and `side='right'`, use `self.tree(...)` for tables and `Choice` for stored codes,
and always include a Close or Cancel button.

Tests: `tests/test_desktop_layout.py` and `tests/test_desktop_layout_accessibility.py`, with fictional data only.
