"""Accessible local desktop themes; no changes to Windows system settings."""
import tkinter as tk
from tkinter import ttk

# Keep text contrast high while using matte charcoal surfaces instead of black.
# Status colors are available for semantic labels, not for decorative accents.
PALETTES={
 'dark':dict(bg='#1E1F24',panel='#2A2C33',field='#25262D',raised='#333640',
             text='#E8E8EC',muted='#B9BBC6',disabled='#A3A6B3',border='#737684',
             selected='#B79CFF',selected_text='#24212D',selected_hover='#C8B4FF',
             pressed='#9E84F2',hover='#373942',focus='#C8B4FF',
             success='#A9D6B7',warning='#F0CE94',danger='#F0A7B0'),
 'light':dict(bg='#F1F5F9',panel='#FFFFFF',field='#FFFFFF',raised='#E5EAF1',
              text='#172033',muted='#475569',disabled='#475569',border='#8795A8',
              selected='#215C99',selected_text='#FFFFFF',selected_hover='#174D88',
              pressed='#143F70',hover='#DDE7F3',focus='#215C99',
              success='#24683E',warning='#805400',danger='#A32639')
}

def apply(root,mode):
    p=PALETTES[mode];style=ttk.Style(root);style.theme_use('clam')
    root.configure(background=p['bg'])
    style.configure('.',background=p['bg'],foreground=p['text'],font=('Segoe UI',10),
                    bordercolor=p['border'],lightcolor=p['panel'],darkcolor=p['panel'],
                    troughcolor=p['field'],focuscolor=p['focus'],
                    selectbackground=p['selected'],selectforeground=p['selected_text'])
    style.configure('TFrame',background=p['bg'])
    style.configure('TLabel',background=p['bg'],foreground=p['text'])
    style.configure('Muted.TLabel',foreground=p['muted'])
    for role in ('success','warning','danger'):
        style.configure(role.title()+'.TLabel',foreground=p[role])
    style.configure('TLabelframe',background=p['bg'],bordercolor=p['border'])
    style.configure('TLabelframe.Label',background=p['bg'],foreground=p['text'])
    style.configure('TButton',background=p['panel'],foreground=p['text'],padding=(8,5))
    style.map('TButton',background=[('disabled',p['bg']),('pressed',p['pressed']),('active',p['hover'])],
              foreground=[('disabled',p['disabled']),('pressed',p['selected_text'])],
              bordercolor=[('focus',p['focus'])])
    style.configure('Nav.TButton',padding=(8,9),font=('Segoe UI',11,'bold'),anchor='center')
    style.configure('ActiveNav.TButton',background=p['selected'],foreground=p['selected_text'],
                    padding=(8,9),font=('Segoe UI',11,'bold'),anchor='center')
    style.map('ActiveNav.TButton',
              background=[('disabled',p['bg']),('pressed',p['pressed']),('active',p['selected_hover'])],
              foreground=[('disabled',p['disabled']),('pressed',p['selected_text']),('active',p['selected_text'])],
              bordercolor=[('focus',p['focus'])])
    style.configure('TEntry',fieldbackground=p['field'],foreground=p['text'],insertcolor=p['text'])
    style.map('TEntry',fieldbackground=[('disabled',p['panel']),('readonly',p['panel'])],
              foreground=[('disabled',p['disabled'])],bordercolor=[('focus',p['focus'])])
    style.configure('TCombobox',fieldbackground=p['field'],foreground=p['text'],
                    background=p['panel'],arrowcolor=p['text'])
    style.map('TCombobox',fieldbackground=[('disabled',p['panel']),('readonly',p['field'])],
              foreground=[('disabled',p['disabled']),('readonly',p['text'])],
              selectbackground=[('readonly',p['selected'])],selectforeground=[('readonly',p['selected_text'])],
              bordercolor=[('focus',p['focus'])],background=[('active',p['hover'])])
    style.configure('Treeview',background=p['field'],fieldbackground=p['field'],foreground=p['text'],rowheight=28)
    style.map('Treeview',background=[('selected',p['selected'])],foreground=[('selected',p['selected_text'])],
              bordercolor=[('focus',p['focus'])])
    style.configure('Treeview.Heading',background=p['panel'],foreground=p['text'],font=('Segoe UI',10,'bold'),padding=5)
    style.map('Treeview.Heading',background=[('active',p['hover'])])
    for name in ('TCheckbutton','TRadiobutton'):
        style.configure(name,background=p['bg'],foreground=p['text'],indicatorbackground=p['field'],indicatorforeground=p['text'])
        style.map(name,background=[('active',p['bg'])],foreground=[('disabled',p['disabled'])],
                  indicatorbackground=[('selected',p['selected'])],indicatorforeground=[('selected',p['selected_text'])])
    style.configure('TNotebook',background=p['bg'],bordercolor=p['border'])
    style.configure('TNotebook.Tab',background=p['panel'],foreground=p['text'],padding=(12,7))
    style.map('TNotebook.Tab',background=[('disabled',p['bg']),('selected',p['selected']),('active',p['hover'])],
              foreground=[('disabled',p['disabled']),('selected',p['selected_text'])])
    style.configure('TScrollbar',background=p['raised'],arrowcolor=p['text'],troughcolor=p['field'])
    style.map('TScrollbar',background=[('pressed',p['pressed']),('active',p['hover'])],
              arrowcolor=[('pressed',p['selected_text'])])
    style.configure('TProgressbar',background=p['selected'],troughcolor=p['field'])
    for cls in ('Listbox','Text','Entry','Label','Toplevel','Frame'):
        for option,value in [('background',p['field'] if cls in ('Listbox','Text','Entry') else p['bg']),
                             ('foreground',p['text']),('selectBackground',p['selected']),
                             ('selectForeground',p['selected_text']),('insertBackground',p['text'])]:
            root.option_add('*'+cls+'.'+option,value)
    for option,value in [('background',p['field']),('foreground',p['text']),
                         ('selectBackground',p['selected']),('selectForeground',p['selected_text'])]:
        root.option_add('*TCombobox*Listbox.'+option,value)
    def recolor(widget):
        for child in widget.winfo_children():
            if isinstance(child,tk.Toplevel):child.configure(background=p['bg'])
            elif isinstance(child,(tk.Listbox,tk.Text,tk.Entry)) and not isinstance(child,ttk.Widget):
                child.configure(background=p['field'],foreground=p['text'],selectbackground=p['selected'],selectforeground=p['selected_text'])
                if isinstance(child,(tk.Text,tk.Entry)):child.configure(insertbackground=p['text'])
            recolor(child)
    recolor(root)

def _pad(value):
    if isinstance(value,(tuple,list)):
        return (int(value[0]),int(value[-1]))
    value=int(str(value).split()[0]) if str(value).strip() else 0
    return (value,value)

def flow(frame,on_change=None):
    """Wrap a horizontal row of packed controls onto extra lines instead of clipping them.

    Converts a frame whose packed children all use side='left' to a reflowing layout.
    Keyboard order (stacking order) is unchanged. Returns True if converted.
    """
    slaves=frame.pack_slaves()
    if len(slaves)<2 or any(str(s.pack_info().get('side'))!='left' for s in slaves):return False
    items=[]
    for s in slaves:
        info=s.pack_info()
        items.append((s,_pad(info.get('padx',0)),_pad(info.get('pady',0))))
        s.pack_forget()
    def reflow(_event=None):
        width=frame.winfo_width()
        if width<=1:return
        x=y=row=0
        for widget,(left,right),(top,bottom) in items:
            need=widget.winfo_reqwidth()+left+right
            if x and x+need>width:x=0;y+=row;row=0
            widget.place(x=x+left,y=y+top)
            x+=need;row=max(row,widget.winfo_reqheight()+top+bottom)
        height=y+row
        if int(str(frame.cget('height')) or 0)!=height:
            frame.configure(height=height)
            if on_change is not None:on_change()
    frame.configure(height=max(w.winfo_reqheight()+t+b for w,_,(t,b) in items))
    frame.bind('<Configure>',reflow,add='+')
    # Destroying a row before the idle pass removes its Tcl command but not the queued event.
    def initial_layout():
        nonlocal pending
        pending=None
        reflow()
    def cancel_layout(event):
        if event.widget is frame and pending is not None:frame.after_cancel(pending)
    pending=frame.after_idle(initial_layout)
    frame.bind('<Destroy>',cancel_layout,add='+')
    return True

def flow_rows(container,on_change=None):
    """Apply flow() to every eligible horizontal control row under container."""
    count=0
    stack=list(container.winfo_children())
    while stack:
        widget=stack.pop()
        stack.extend(widget.winfo_children())
        if widget.winfo_class()=='TFrame' and flow(widget,on_change):count+=1
    return count
