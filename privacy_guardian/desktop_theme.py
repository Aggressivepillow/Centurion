"""High contrast local desktop palettes; no changes to Windows system settings."""
import tkinter as tk
from tkinter import ttk

PALETTES={
 'dark':dict(bg='#151A23',panel='#202836',field='#101620',text='#F1F5F9',muted='#AAB8CB',border='#46566C',selected='#245D99',selected_text='#FFFFFF',hover='#34465E'),
 'light':dict(bg='#F1F5F9',panel='#FFFFFF',field='#FFFFFF',text='#172033',muted='#475569',border='#8795A8',selected='#215C99',selected_text='#FFFFFF',hover='#DDE7F3')
}

def apply(root,mode):
    p=PALETTES[mode];style=ttk.Style(root);style.theme_use('clam')
    root.configure(background=p['bg'])
    style.configure('.',background=p['bg'],foreground=p['text'],font=('Segoe UI',10),bordercolor=p['border'],lightcolor=p['panel'],darkcolor=p['panel'],troughcolor=p['field'],focuscolor=p['border'],selectbackground=p['selected'],selectforeground=p['selected_text'])
    style.configure('TFrame',background=p['bg'])
    style.configure('TLabel',background=p['bg'],foreground=p['text'])
    style.configure('TButton',background=p['panel'],foreground=p['text'],padding=(8,5))
    style.map('TButton',background=[('disabled',p['bg']),('pressed',p['selected']),('active',p['hover'])],foreground=[('disabled',p['muted']),('pressed',p['selected_text'])])
    style.configure('Nav.TButton',padding=(8,9),font=('Segoe UI',11,'bold'),anchor='center')
    style.configure('ActiveNav.TButton',background=p['selected'],foreground=p['selected_text'],padding=(8,9),font=('Segoe UI',11,'bold'))
    style.map('ActiveNav.TButton',background=[('active',p['selected']),('pressed',p['selected'])],foreground=[('active',p['selected_text'])])
    style.configure('TEntry',fieldbackground=p['field'],foreground=p['text'],insertcolor=p['text'])
    style.configure('TCombobox',fieldbackground=p['field'],foreground=p['text'],arrowcolor=p['text'])
    style.map('TCombobox',fieldbackground=[('readonly',p['field'])],foreground=[('readonly',p['text'])],selectbackground=[('readonly',p['selected'])],selectforeground=[('readonly',p['selected_text'])])
    style.configure('Treeview',background=p['field'],fieldbackground=p['field'],foreground=p['text'],rowheight=28)
    style.map('Treeview',background=[('selected',p['selected'])],foreground=[('selected',p['selected_text'])])
    style.configure('Treeview.Heading',background=p['panel'],foreground=p['text'],font=('Segoe UI',10,'bold'),padding=5)
    style.map('Treeview.Heading',background=[('active',p['hover'])])
    style.configure('TCheckbutton',background=p['bg'],foreground=p['text'],indicatorbackground=p['field'],indicatorforeground=p['text'])
    style.map('TCheckbutton',background=[('active',p['bg'])],indicatorbackground=[('selected',p['selected'])],indicatorforeground=[('selected',p['selected_text'])])
    style.configure('TScrollbar',background=p['panel'],arrowcolor=p['text'],troughcolor=p['field'])
    for cls in ('Listbox','Text','Entry','Label','Toplevel','Frame'):
        for option,value in [('background',p['field'] if cls in ('Listbox','Text','Entry') else p['bg']),('foreground',p['text']),('selectBackground',p['selected']),('selectForeground',p['selected_text']),('insertBackground',p['text'])]:
            root.option_add('*'+cls+'.'+option,value)
    root.option_add('*TCombobox*Listbox.background',p['field'])
    root.option_add('*TCombobox*Listbox.foreground',p['text'])
    def recolor(widget):
        for child in widget.winfo_children():
            if isinstance(child,tk.Toplevel):child.configure(background=p['bg'])
            elif isinstance(child,(tk.Listbox,tk.Text,tk.Entry)) and not isinstance(child,ttk.Widget):
                child.configure(background=p['field'],foreground=p['text'],selectbackground=p['selected'],selectforeground=p['selected_text'])
                if isinstance(child,(tk.Text,tk.Entry)):child.configure(insertbackground=p['text'])
            recolor(child)
    recolor(root)
