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
- `Table` shows fixed states such as `observed_present` as "Observed present" and stored UTC times in the PC's
  own time zone, without seconds. Names,
  addresses and other typed values are shown exactly as saved.
- Reminder dates (`DAY_COLUMNS`) show the day only. Events keep their time.
- `Choice` is a list with readable labels. Its variable keeps the stored code, so saved records do not change.
  It is greyed out while it has nothing to choose from.
- A button that needs a selected row says what to select instead of doing nothing.
- Vault messages separate three cases: no vault yet, vault not unlocked, and a step that was stopped. They never include
  error details or personal data.

## One look
- The window's main step is the purple button (`Primary.TButton`, or `button_row(..., main=True)`). Use one per window.
- Close or Cancel sits at the right end of the bottom row. Dialogs get the same margin on every side.
- Headings line up with the cells below them. A scroll bar shows only when there is something to scroll (`hide_when_full`).
- An empty table says why it is empty or what to click. Pass that text to `self.tree(..., empty)`, or call `say` later.
- Tables show broker and company names, not internal codes.

- Every window starts with a large heading. One without its own gets its title, up to the first " — " (`add_heading`).
- Esc presses a window's Close or Cancel button (`escape_closes`). Profile editing is left out, so Esc cannot drop unsaved edits.
- Click a column heading to sort, and again to reverse. Refreshing keeps the order, and empty cells stay last.
- Double-click a saved listing, tracked company or Action inbox item to open it, with the same question as the button. Double-click a
  profile to view it.
- Broker directory and Removal tracker search as you type. Removal tracker can also show only the companies you started. Code that
  jumps to a company there calls `show_all_requests` first, so a search never hides it.
- Use colors from `desktop_theme.PALETTE`, never a fixed color in a screen.

## Fewer buttons
- The five everyday pages follow the normal flow: Home, Exposure review, Removal plan, Email requests, Removal tracker.
  More pages shows Broker directory, Mailbox authorization, Privacy services, Reports and Maintenance. That second row
  closes again when you go back to an everyday page.
- Home has one purple button, in the next step card. The green Update now above it is the only other filled button. Do not add a second way to highlight something there.
- Each page shows its everyday buttons. Rarely used ones are grouped under More tools (`More` in `desktop_layout.py`),
  and Jump to (Ctrl+K) finds them by name.
- Before adding a button, ask whether it serves search, tick, send, or the list to do by hand. If not, put it under
  More tools.

## Adding a screen
Create a `tk.Toplevel` as usual. Sizing, wrapping and scaling are applied when it first appears. Put the buttons in one
row under the table with `side='left'` and `side='right'`, use `self.tree(...)` for tables and `Choice` for stored codes,
and always include a Close or Cancel button. A window without a table follows its content; set `window.keep_height=True`
if it adds controls while open, so it does not jump in size or outgrow the display.

Tests: `tests/test_desktop_layout.py` and `tests/test_desktop_layout_accessibility.py`, with fictional data only.
