"""Window sizing, display scaling and plain-language values shared by every desktop screen.

Local presentation only. Nothing here reads the vault, stores data or changes Windows settings.
"""
import re
import sys
import tkinter as tk
from datetime import datetime,timezone
from tkinter import ttk
from tkinter.font import Font

WORDS={'reserved':'Send not confirmed','followup_reserved':'Follow-up not confirmed','delivery_uncertain':'Delivery uncertain',
       'smtp_accepted':'Accepted by mail server','followup_smtp_accepted':'Follow-up accepted by mail server','self':'Own profile','explicit_subject_consent':'Adult with consent',
       'mapped':'Documented route','unmapped':'No documented route','google':'Google','bing':'Bing','gmail':'Gmail','outlook':'Outlook',
       'listing_url':'Listing URL','operator_attested':'You recorded it','local_delivery_metadata':'Email record','legacy_last_result':'Older record','captcha':'CAPTCHA',
       # What Removal plan suggests next.
       'review_email_request':'Review and send the email','review_official_form':'Fill in the web form','review_existing_email':'Check the email you sent',
       'review_existing_manual_tracker':'Check the form you sent','research_procedure':'Look for a way to opt out','revalidate_procedure':'Opt-out steps need a fresh check',
       'scheduled_listing_recheck':'Check later that it stays gone','reconcile_listing_requests':'Sort out your earlier requests',
       'identity_or_listing_review':'Check that the listing is you','authorization_review':'Check the profile'}
# Columns that hold fixed states. Names, addresses and other typed values are always shown exactly as saved.
STATE_COLUMNS=frozenset(('State','Status','Confidence','Outcome','Scope','Review','Category','Priority','Readiness','Authorization','Due',
    'What to do next','Exposure state','Case state','Reported status','Reported state','Reported listing check','Registry','Event type',
    'Source','Route','Watch state','Last outcome','Last search outcome','Pattern','Review pattern','Review type','Type','Tracker','Route review',
    'History permission','Case permission','Follow-up','Current status','Activity','Metric','Priority reason','Enrollment'))
# Reminder dates, where the time of day means nothing.
DAY_COLUMNS=frozenset(('Check again','Check back','Due on','Next check','Review date','Check on','Look again'))
STAMP=re.compile(r'(\d{4}-\d\d-\d\d)T(\d\d:\d\d)(:\d\d(\.\d+)?)?(Z|\+00:00)?')

def words(value):
    """A fixed code such as observed_present as readable text. Dates and ordinary text pass through."""
    text=str(value)
    if text in WORDS:return WORDS[text]
    if re.fullmatch(r'[a-z0-9]+(_[a-z0-9]+)+',text):text=text.replace('_',' ')
    return text[:1].upper()+text[1:]

def when(value):
    """A stored UTC timestamp in this PC's own time, to the minute; anything else unchanged."""
    match=STAMP.fullmatch(value) if isinstance(value,str) else None
    if not match:return value
    try:return datetime.fromisoformat(match.group(1)+'T'+match.group(2)).replace(tzinfo=timezone.utc).astimezone().strftime('%Y-%m-%d %H:%M')
    except (ValueError,OverflowError,OSError):return match.group(1)+' '+match.group(2)

def count(n,one,many=None):
    return str(n)+' '+(one if n==1 else many or one+'s')

def without_codes(data):
    """The same record without internal IDs, for showing to a person."""
    if isinstance(data,dict):return {k:without_codes(v) for k,v in data.items() if k!='id' and not k.endswith('_id')}
    return [without_codes(v) for v in data] if isinstance(data,(list,tuple)) else data

def day(value):
    """The date of a stored timestamp in this PC's time zone; anything else unchanged."""
    return when(value)[:10] if isinstance(value,str) and STAMP.fullmatch(value) else value

def sort_key(value):
    """Numbers by size, then text and ISO dates by alphabet, and empty cells last."""
    text=str(value).strip()
    if text in ('','—'):return (2,0,'')
    return (0,float(text),'') if re.fullmatch(r'-?\d+(\.\d+)?',text) else (1,0,text.casefold())

def readable(data,indent=''):
    """Nested local results as 'Label: value' lines instead of raw JSON."""
    lines=[]
    for key,value in data.items():
        label=indent+words(key)
        if isinstance(value,dict):
            lines.append(label+':'+('' if value else ' none'));lines.extend(readable(value,indent+'    ').splitlines())
        elif isinstance(value,(list,tuple)):
            if any(isinstance(x,dict) for x in value):
                lines.append(label+':')
                for item in value:lines.append(indent+'    '+', '.join(words(k)+': '+_plain(x) for k,x in item.items()) if isinstance(item,dict) else indent+'    '+_plain(item))
            else:lines.append(label+': '+(', '.join(_plain(x) for x in value) or 'none'))
        else:lines.append(label+': '+_plain(value))
    return '\n'.join(lines)

def _plain(value):
    if value is None:return 'none'
    if isinstance(value,bool):return 'Yes' if value else 'No'
    value=when(value)
    return words(value) if isinstance(value,str) and (value in WORDS or '_' in value) else str(value)

class Table(ttk.Treeview):
    """Treeview that shows fixed states and times in plain form, sorts by a clicked heading, and says so when it has no rows."""
    def __init__(self,master,empty='Nothing here yet.',**kw):
        super().__init__(master,**kw)
        self.titles={};self.order=None;self.sorting=None
        self.note=ttk.Label(self,text=empty,style='Empty.TLabel',justify='center')
        self.bind('<Configure>',lambda event:self._show_note(),add='+')
        self.bind('<Destroy>',lambda event:self.sorting and self.after_cancel(self.sorting),add='+')
    def heading(self,column,option=None,**kw):
        # Headings line up with the left-aligned cells below them.
        if kw.get('text'):
            kw.setdefault('anchor','w');self.titles[column]=kw['text']
            if 'command' not in kw:kw['command']=lambda c=column:self.sort(c)
        return super().heading(column,option,**kw)
    def sort(self,column):
        """Order the rows by one column. The same heading again turns the order around."""
        self.order=(column,self.order is not None and self.order[0]==column and not self.order[1])
        for name,title in self.titles.items():super().heading(name,text=title+((' ▼' if self.order[1] else ' ▲') if name==column else ''))
        self._sort()
    def _sort(self):
        self.sorting=None
        column,backwards=self.order
        rows=[(sort_key(self.set(i,column)),i) for i in self.get_children()]
        full=sorted((r for r in rows if r[0][0]<2),key=lambda r:r[0],reverse=backwards)
        # Empty cells stay at the end in both directions.
        for n,(_,i) in enumerate(full+[r for r in rows if r[0][0]==2]):self.move(i,'',n)
    def say(self,text):
        """Change what an empty table says."""
        self.note.configure(text=text);self._show_note()
    def _show_note(self):
        if self.get_children() or not self.note.cget('text'):return self.note.place_forget()
        self.note.configure(wraplength=max(120,self.winfo_width()-40));self.note.place(relx=.5,rely=.5,anchor='center')
    def delete(self,*items):
        super().delete(*items);self._show_note()
    def insert(self,parent,index,iid=None,**kw):
        if kw.get('values'):
            names=self['columns']
            title=lambda i:self.titles.get(names[i],names[i]) if i<len(names) else ''
            kw['values']=tuple(day(v) if title(i) in DAY_COLUMNS else words(when(v)) if isinstance(v,str) and v and title(i) in STATE_COLUMNS else when(v)
                               for i,v in enumerate(kw['values']))
        self.note.place_forget()
        # A refreshed list keeps the order the owner clicked.
        if self.order and self.sorting is None:self.sorting=self.after_idle(self._sort)
        return super().insert(parent,index,iid,**kw)

def hide_when_full(table,bar):
    """Show a table's scroll bar only while there is something to scroll."""
    def moved(first,last):
        bar.set(first,last);needed=float(first)>0 or float(last)<1
        if needed and not bar.winfo_manager():bar.pack(side='right',fill='y',before=table)
        elif not needed and bar.winfo_manager():bar.pack_forget()
    table.configure(yscrollcommand=moved)

class Choice(ttk.Combobox):
    """Read-only list that shows readable labels while the given variable keeps the stored code."""
    def __init__(self,master,variable,values=(),labels=None,**kw):
        self.code=variable;self.names=labels or {};self.shown=tk.StringVar(master)
        super().__init__(master,textvariable=self.shown,state='readonly',**kw)
        self.set_values(values)
        shown=self.shown.trace_add('write',self._picked);code=variable.trace_add('write',self._changed)
        def release(event):
            if event.widget is self:self.shown.trace_remove('write',shown);variable.trace_remove('write',code)
        self.bind('<Destroy>',release,add='+')
    def label(self,value):return self.names.get(value) or (words(value) if value else '')
    def set_values(self,values):
        self.codes={self.label(v):v for v in values}
        # Nothing to choose from yet, so the list does not invite a click.
        self.configure(state='readonly' if self.codes else 'disabled')
        self['values']=tuple(self.codes);self._changed()
    def _picked(self,*_):
        value=self.codes.get(self.shown.get(),self.shown.get())
        if value!=self.code.get():self.code.set(value)
    def _changed(self,*_):
        text=self.label(self.code.get())
        if text!=self.shown.get():self.shown.set(text)

def button_row(parent,buttons,main=False):
    """One left-aligned row of (text, command) buttons. With main, the first one stands out as the usual next click."""
    row=ttk.Frame(parent);row.pack(fill='x',pady=6)
    for n,(text,command) in enumerate(buttons):
        ttk.Button(row,text=text,command=command,style='Primary.TButton' if main and not n else 'TButton').pack(side='left',padx=4)
    return row

class More(ttk.Frame):
    """Rarely used buttons, grouped under short headings and hidden until More tools is clicked at the end of a row."""
    def __init__(self,row,groups):
        super().__init__(row.master)
        self.row=row;self.changed=None;self.tools=[]
        self.button=ttk.Button(row,text='More tools',command=self.toggle);self.button.pack(side='right',padx=4)
        for title,buttons in groups:
            ttk.Label(self,text=title,style='Group.TLabel').pack(anchor='w',padx=4,pady=(8,0))
            self.tools+=button_row(self,buttons).winfo_children()
    def toggle(self):
        if self.winfo_manager():self.pack_forget()
        else:self.pack(fill='x',after=self.row)
        self.button.configure(text='Fewer tools' if self.winfo_manager() else 'More tools')
        if self.changed:self.changed(self)

# --- display scaling -----------------------------------------------------------------------------

def sharp_text():
    """Ask Windows for real pixels instead of a stretched, blurry copy. Call before the first window."""
    if sys.platform!='win32':return
    try:
        import ctypes
        ctypes.WinDLL('shcore').SetProcessDpiAwareness(1)
    except (OSError,AttributeError):pass

def factor(widget):
    """How much larger than 100% (96 dpi) text is drawn. Never below 1."""
    try:return max(1.0,round(widget.winfo_fpixels('1i')/96,2))
    except tk.TclError:return 1.0

def usable(widget):
    """Largest window size that leaves the title bar and taskbar on screen."""
    f=factor(widget)
    return max(320,widget.winfo_screenwidth()-int(16*f)),max(240,widget.winfo_screenheight()-int(88*f))

def _pads(value,f):
    parts=[int(float(str(x))) for x in (value if isinstance(value,(tuple,list)) else str(value).split() or [0])]
    return tuple(int(x*f) for x in parts)

def enlarge(widget,f):
    """Scale fixed pixel sizes once so spacing and columns keep up with larger text."""
    for child in widget.winfo_children():
        if isinstance(child,tk.Toplevel):continue
        if f>1 and not getattr(child,'_enlarged',False):
            child._enlarged=True
            manager=child.winfo_manager()
            if manager in ('pack','grid'):
                info=child.pack_info() if manager=='pack' else child.grid_info()
                (child.pack_configure if manager=='pack' else child.grid_configure)(padx=_pads(info['padx'],f),pady=_pads(info['pady'],f))
            if isinstance(child,(ttk.Frame,ttk.LabelFrame)) and child.cget('padding'):
                child.configure(padding=_pads(child.cget('padding'),f))
            if isinstance(child,ttk.Treeview):
                for name in child['columns']:
                    child.column(name,width=int(child.column(name,'width')*f),minwidth=int(child.column(name,'minwidth')*f))
            elif isinstance(child,tk.Canvas):child.configure(height=int(child.winfo_fpixels(child.cget('height'))*f))
            elif isinstance(child,(ttk.Label,tk.Label)):
                limit=int(float(str(child.cget('wraplength') or 0)))
                if limit:child.configure(wraplength=int(limit*f))
        enlarge(child,f)

def even_margins(window):
    """Give every row packed straight into a dialog the same distance to the window edge."""
    for row in window.pack_slaves():
        info=row.pack_info()
        if str(info['side']) not in ('top','bottom') or isinstance(row,ttk.Frame) and row.cget('padding'):continue
        inner=[c.pack_info() for c in row.pack_slaves()] if isinstance(row,ttk.Frame) else []
        # Buttons in a row bring four pixels of their own.
        spaced=any(str(i['side'])=='left' and _pads(i['padx'],1)[0]>=2 for i in inner)
        edge=12 if spaced else 16
        if max(_pads(info['padx'],1))<=12:row.pack_configure(padx=edge)
    # The last row does not touch the bottom edge either.
    last=window.pack_slaves()[-1:]
    if last and str(last[0].pack_info()['side']) in ('top','left','right') and not (isinstance(last[0],ttk.Frame) and last[0].cget('padding')):
        pady=_pads(last[0].pack_info()['pady'],1);last[0].pack_configure(pady=(pady[0],max(pady[-1],12)))

def add_heading(window):
    """Every window says what it is in large text. One that does not bring its own heading gets its title."""
    from . import desktop_theme
    rows=window.pack_slaves()
    if not rows or not isinstance(rows[0],ttk.Widget) or getattr(window,'no_heading',False):return
    for label in _descendants(window):
        if isinstance(label,ttk.Label) and Font(root=window,font=str(label.cget('font')) or ttk.Style(window).lookup(label.cget('style') or 'TLabel','font')).actual('size')>=13:return
    title=window.title().split(' — ')[0].strip()
    if title:ttk.Label(window,text=title,font=desktop_theme.HEADING).pack(anchor='w',padx=12,pady=(14,2),before=rows[0])

CLOSERS=('Close','Cancel','Cancel search')
def escape_closes(window):
    """Esc presses the window's own Close or Cancel button, unless the window already handles the key."""
    if window.bind('<Escape>') or not isinstance(next(iter(window.winfo_children()),None),ttk.Widget):return
    def close(event):
        button=next((b for b in _descendants(window) if isinstance(b,ttk.Button) and str(b.cget('text')) in CLOSERS),None)
        if button is not None and event.widget.winfo_toplevel() is window:button.invoke()
        return 'break'
    window.bind('<Escape>',close)

# --- wrapping and window size --------------------------------------------------------------------

def _descendants(widget):
    for child in widget.winfo_children():
        if isinstance(child,tk.Toplevel):continue
        yield child
        yield from _descendants(child)

def wrap_labels(container):
    """Let long text use a narrower line when its window is narrower than the designed width."""
    for label in list(_descendants(container)):
        if not isinstance(label,(ttk.Label,tk.Label)) or getattr(label,'_wraps',False) or label.winfo_manager()!='pack':continue
        info=label.pack_info()
        if str(info['side']) not in ('top','bottom'):continue
        label._wraps=True
        limit=int(float(str(label.cget('wraplength') or 0))) or 10000
        margin=sum(_pads(info['padx'],1))*(1 if len(_pads(info['padx'],1))==2 else 2)+4
        def refit(event=None,label=label,limit=limit,margin=margin):
            try:
                parent=label.master;inner=_pads(parent.cget('padding'),1) if isinstance(parent,ttk.Frame) and parent.cget('padding') else (0,)
                room=parent.winfo_width()-margin-inner[0]-inner[2 if len(inner)>2 else 0]
                width=min(limit,room)
                if room>80 and int(float(str(label.cget('wraplength') or 0)))!=width:label.configure(wraplength=width)
            except tk.TclError:pass
        label.master.bind('<Configure>',refit,add='+');refit()

def _growable(window):
    return [w for w in _descendants(window) if isinstance(w,(ttk.Treeview,tk.Text,tk.Listbox)) and w.winfo_manager()]

def scrollbars_first(container):
    """Give scroll bars their space before the table or text they belong to, so they are never pushed out."""
    for bar in list(_descendants(container)):
        if isinstance(bar,(ttk.Scrollbar,tk.Scrollbar)) and bar.winfo_manager()=='pack':
            first=bar.master.pack_slaves()[0]
            if first is not bar:bar.pack_configure(before=first)

def _fit_columns(table):
    """Narrow the columns together when a table gets less width than designed, instead of losing the last ones."""
    window=table.winfo_toplevel()
    # A dialog is still at its unscaled size until fit() has finished with it.
    if isinstance(window,tk.Toplevel) and not getattr(window,'_settled',False):return
    names=table['columns'] if '#all' in str(table['displaycolumns']) else table['displaycolumns']
    widths=[table.column(c,'width') for c in names];room=table.winfo_width()-4
    if len(names)<2 or room<200 or sum(widths)<=room:return
    for name,width in zip(names,widths):
        size=int(width*room/sum(widths))
        table.column(name,minwidth=min(size,table.column(name,'minwidth')),width=size)

def _keep_footer(window):
    """Give the rows under the table their space first, so longer text or a smaller window never hides buttons."""
    rows=window.pack_slaves()
    grows=[n for n,row in enumerate(rows) if row.pack_info()['expand']]
    if not grows or any(str(row.pack_info()['side'])!='top' for row in rows):return
    for row in rows[grows[-1]+1:]:row.pack_configure(side='bottom',before=window.pack_slaves()[0])

def dark_title(window):
    """Match the Windows title bar to the app's dark theme."""
    if sys.platform!='win32':return
    try:
        import ctypes
        from ctypes import wintypes
        parent=ctypes.windll.user32.GetAncestor;parent.argtypes=[wintypes.HWND,wintypes.UINT];parent.restype=wintypes.HWND
        on=ctypes.c_int(1);attribute=ctypes.WinDLL('dwmapi').DwmSetWindowAttribute
        attribute.argtypes=[wintypes.HWND,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD]
        attribute(parent(window.winfo_id(),2),20,ctypes.byref(on),4)
    except (OSError,AttributeError,tk.TclError):pass

def fit(window):
    """Prepare a dialog the first time it appears: scale, wrap, keep every button on screen, center."""
    from .desktop_theme import flow_rows
    if getattr(window,'_fitted',False):return
    window._fitted=True
    dark_title(window)
    if window.wm_overrideredirect():return
    f=factor(window);screen=usable(window)
    natural=(window.winfo_width(),window.winfo_height())==(window.winfo_reqwidth(),window.winfo_reqheight())
    size=(window.winfo_width(),window.winfo_height()) if natural else (int(window.winfo_width()*f),int(window.winfo_height()*f))
    add_heading(window);escape_closes(window)
    for label in _descendants(window):
        # Prompts from the standard library put any amount of text on one line.
        if type(label) is tk.Label and not int(str(label.cget('wraplength') or 0)) and label.winfo_reqwidth()>560*f:label.configure(wraplength=int(560*f))
    even_margins(window);enlarge(window,f);scrollbars_first(window);window.update_idletasks()
    # Measure before rows can wrap: afterwards a row reports only its widest control.
    if natural:size=(window.winfo_reqwidth(),window.winfo_reqheight())
    flow_rows(window);window.update_idletasks()
    tables=_growable(window)
    width,height=min(size[0],screen[0]),min(size[1],screen[1])
    old=window.minsize()
    if tables:
        window.geometry(f'{width}x{height}');window.update_idletasks();wrap_labels(window);window.update_idletasks()
        # Tables and text boxes give up rows first; the buttons under them must stay visible.
        while window.winfo_reqheight()>height:
            tallest=max(tables,key=lambda w:int(w.cget('height')))
            if int(tallest.cget('height'))<=1:break
            tallest.configure(height=int(tallest.cget('height'))-1);window.update_idletasks()
        _keep_footer(window)
        height=min(max(height,window.winfo_reqheight()),screen[1])
        window.geometry(f'{width}x{height}')
        window.minsize(min(max(int(old[0]*f),int(560*f)),width),min(window.winfo_reqheight(),height))
    else:
        # Nothing here can use spare room, so the window follows its content.
        window.minsize(width,1);window.geometry('');wrap_labels(window);window.update_idletasks()
        height=min(max(window.winfo_reqheight(),1),screen[1])
        # A window that adds controls later stays at least at its designed height and never outgrows the display.
        if getattr(window,'keep_height',False):
            height=min(max(height,size[1]),screen[1]);window.minsize(width,height);window.maxsize(max(width,screen[0]),screen[1])
    center(window,width,height);window._settled=True;window.update_idletasks()
    for table in tables:
        if isinstance(table,ttk.Treeview):_fit_columns(table)

def center(window,width,height):
    if getattr(window,'corner',False):
        # Room is left below, because its text can grow by a few lines.
        screen=usable(window);return window.geometry(f'+{max(0,screen[0]-width-24)}+{max(0,screen[1]-height-80)}')
    try:owner=window.nametowidget(window.transient()) if window.transient() else window.master.winfo_toplevel()
    except (KeyError,tk.TclError,AttributeError):return
    if not owner.winfo_viewable():return
    x=owner.winfo_rootx()+(owner.winfo_width()-width)//2;y=owner.winfo_rooty()+(owner.winfo_height()-height)//2
    screen=window.winfo_screenwidth(),window.winfo_screenheight()
    middle=owner.winfo_rootx()+owner.winfo_width()//2
    # Only the main display has a known size here; on another monitor stay centered on the owner.
    if 0<=middle<screen[0]:x=max(0,min(x,screen[0]-width))
    y=max(0,min(y,usable(window)[1]-height)) if 0<=middle<screen[0] else y
    window.geometry(f'+{x}+{y}')

def main_window(window,width=1250,height=800,least=(1000,620)):
    """Open at the designed size, or smaller when the display cannot show it."""
    f=factor(window);screen=usable(window)
    width,height=min(int(width*f),screen[0]),min(int(height*f),screen[1])
    window.minsize(min(int(least[0]*f),width),min(int(least[1]*f),height))
    window.geometry(f'{width}x{height}')

# --- cut-off table text --------------------------------------------------------------------------

def _hint(event):
    table=event.widget
    row=table.identify_row(event.y);column=table.identify_column(event.x)
    if getattr(table,'_hint_at',None)==(row,column):return
    _hide(event);table._hint_at=(row,column)
    if not row or not column or column=='#0' or table.identify_region(event.x,event.y)!='cell':return
    text=str(table.set(row,column))
    if Font(root=table,font=ttk.Style(table).lookup('Treeview','font') or ttk.Style(table).lookup('.','font')).measure(text)+8<=table.column(column,'width'):return
    from .desktop_theme import PALETTE
    tip=table._hint=tk.Toplevel(table);tip._fitted=True;tip.wm_overrideredirect(True)
    tk.Label(tip,text=text,background=PALETTE['raised'],foreground=PALETTE['text'],wraplength=int(520*factor(table)),justify='left',padx=8,pady=5,relief='solid',borderwidth=1).pack()
    tip.wm_geometry(f'+{event.x_root+14}+{event.y_root+18}')

def _hide(event):
    tip=getattr(event.widget,'_hint',None);event.widget._hint_at=event.widget._hint=None
    if tip is not None:
        try:tip.destroy()
        except tk.TclError:pass

def install(root):
    """Apply the shared behavior to every current and future window of this app."""
    def shown(event):
        try:fit(event.widget)
        except (tk.TclError,AttributeError):pass  # The window closed while it was being prepared.
    root.bind_class('Toplevel','<Map>',shown,add='+')
    def first(event):
        if event.widget is root and not getattr(root,'_titled',False):root._titled=True;dark_title(root)
    root.bind('<Map>',first,add='+')
    root.bind_class('Treeview','<Motion>',_hint,add='+')
    root.bind_class('Treeview','<Configure>',lambda event:_fit_columns(event.widget),add='+')
    for name in ('<Leave>','<ButtonPress>','<MouseWheel>','<Destroy>'):root.bind_class('Treeview',name,_hide,add='+')
