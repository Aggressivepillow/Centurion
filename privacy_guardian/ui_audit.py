"""Layout, keyboard and contrast audits for real Tk widgets (no network, no data).

Shared by the packaged owner checks so they run inside the frozen executable.
They measure geometry and focus order; they do not judge how the window looks.
"""
import tkinter as tk
from tkinter import ttk

TEXT_CONTROLS=(ttk.Button,ttk.Checkbutton,ttk.Radiobutton,ttk.Label,ttk.Entry,ttk.Combobox,tk.Button,tk.Label)
FOCUSABLE=(ttk.Button,ttk.Checkbutton,ttk.Radiobutton,ttk.Entry,ttk.Combobox,ttk.Treeview,ttk.Notebook,tk.Button,tk.Entry,tk.Text,tk.Listbox)
# Allowed rounding slack in pixels for geometry managers and borders.
SLACK=2
# Foreground/background token pairs that carry text (WCAG 2.x AA body text needs 4.5:1).
TEXT_PAIRS=(('text','bg'),('text','field'),('text','panel'),('text','raised'),('text','hover'),
            ('muted','bg'),('muted','raised'),('disabled','bg'),('disabled','panel'),
            ('selected_text','selected'),('selected_text','selected_hover'),('selected_text','pressed'))

def walk(widget):
    for child in widget.winfo_children():
        yield child
        yield from walk(child)

def viewable(widget):
    try:return bool(widget.winfo_ismapped()) and bool(widget.winfo_viewable())
    except tk.TclError:return False

def disabled(widget):
    try:return str(widget.cget('state'))=='disabled'
    except (tk.TclError,AttributeError):return False

def text_of(widget):
    try:return str(widget.cget('text'))
    except (tk.TclError,AttributeError):return ''

def clipped(container):
    """Text controls whose allocated size is smaller than they ask for."""
    problems=[]
    for widget in walk(container):
        if not isinstance(widget,TEXT_CONTROLS) or not viewable(widget):continue
        if not text_of(widget).strip() and not isinstance(widget,(ttk.Entry,ttk.Combobox)):continue
        short_w=widget.winfo_reqwidth()-widget.winfo_width()
        short_h=widget.winfo_reqheight()-widget.winfo_height()
        if short_w>SLACK or short_h>SLACK:
            problems.append('%s %r short by %dx%d px'%(widget.winfo_class(),text_of(widget)[:30],max(short_w,0),max(short_h,0)))
    return problems

def unreachable(container,settle):
    """Enabled, visible focusable controls that Tab traversal never reaches."""
    targets=[w for w in walk(container) if isinstance(w,FOCUSABLE) and viewable(w) and not disabled(w) and str(w.cget('takefocus'))!='0']
    if not targets:return []
    reached=set();current=targets[0];current.focus_force();settle()
    for _ in range(len(targets)*4+50):
        nxt=current.tk_focusNext()
        if nxt is None:break
        reached.add(str(nxt));current=nxt
    return ['%s %r'%(w.winfo_class(),text_of(w)[:30]) for w in targets if str(w) not in reached]

def _luminance(color):
    color=color.lstrip('#')
    channels=[int(color[i:i+2],16)/255 for i in (0,2,4)]
    linear=[c/12.92 if c<=0.03928 else ((c+0.055)/1.055)**2.4 for c in channels]
    return sum(v*w for v,w in zip(linear,(0.2126,0.7152,0.0722)))

def contrast(a,b):
    x,y=sorted((_luminance(a),_luminance(b)))
    return (y+0.05)/(x+0.05)

def low_contrast(palette,minimum=4.5):
    return ['%s on %s %.2f:1'%(f,b,contrast(palette[f],palette[b])) for f,b in TEXT_PAIRS if contrast(palette[f],palette[b])<minimum]
