"""Accessible local dark desktop theme; no changes to Windows system settings."""
import base64
from pathlib import Path
import struct
import sys
import tkinter as tk
from tkinter import ttk
from .desktop_layout import factor

# Keep text contrast high while using matte charcoal surfaces instead of black.
# Status colors are available for semantic labels, not for decorative accents.
PALETTE=dict(bg='#1E1F24',panel='#2A2C33',field='#25262D',raised='#333640',
             text='#E8E8EC',muted='#B9BBC6',disabled='#A3A6B3',border='#737684',
             selected='#B79CFF',selected_text='#24212D',selected_hover='#C8B4FF',
             pressed='#9E84F2',hover='#373942',focus='#C8B4FF',
             success='#A9D6B7',warning='#F0CE94',danger='#F0A7B0')

HEADING=('Segoe UI',15,'bold')
ICON=Path(__file__).with_name('data')/'centurion.ico'

def apply(root):
    p=PALETTE;style=ttk.Style(root);style.theme_use('clam')
    f=factor(root)
    def px(*sizes):return tuple(int(n*f) for n in sizes)
    root.configure(background=p['bg'])
    style.configure('.',background=p['bg'],foreground=p['text'],font=('Segoe UI',10),
                    bordercolor=p['border'],lightcolor=p['panel'],darkcolor=p['panel'],
                    troughcolor=p['field'],focuscolor=p['focus'],
                    selectbackground=p['selected'],selectforeground=p['selected_text'])
    style.configure('TFrame',background=p['bg'])
    style.configure('TLabel',background=p['bg'],foreground=p['text'])
    style.configure('Muted.TLabel',foreground=p['muted'])
    style.configure('Group.TLabel',foreground=p['muted'],font=('Segoe UI',9,'bold'))
    style.configure('Card.TFrame',background=p['panel'],bordercolor=p['border'],borderwidth=1,relief='solid')
    style.configure('Card.TLabel',background=p['panel'])
    style.configure('CardNote.TLabel',background=p['panel'],foreground=p['muted'],font=('Segoe UI',9,'bold'))
    style.configure('CardTitle.TLabel',background=p['panel'],font=('Segoe UI',15,'bold'))
    style.configure('Empty.TLabel',background=p['field'],foreground=p['muted'])
    for role in ('success','warning','danger'):
        style.configure(role.title()+'.TLabel',foreground=p[role])
    style.configure('TLabelframe',background=p['bg'],bordercolor=p['border'])
    style.configure('TLabelframe.Label',background=p['bg'],foreground=p['text'])
    style.configure('TButton',background=p['panel'],foreground=p['text'],padding=px(8,5))
    style.map('TButton',background=[('disabled',p['bg']),('pressed',p['pressed']),('active',p['hover'])],
              foreground=[('disabled',p['disabled']),('pressed',p['selected_text'])],
              bordercolor=[('focus',p['focus'])])
    # One filled button per screen marks the usual next click.
    style.configure('Primary.TButton',background=p['selected'],foreground=p['selected_text'],font=('Segoe UI',10,'bold'))
    style.map('Primary.TButton',background=[('disabled',p['bg']),('pressed',p['pressed']),('active',p['selected_hover'])],
              foreground=[('disabled',p['disabled']),('pressed',p['selected_text']),('active',p['selected_text'])])
    # Update on Home: its own color, so it is easy to find and not mistaken for the next step.
    style.configure('Update.TButton',background=p['success'],foreground=p['selected_text'],font=('Segoe UI',12,'bold'),padding=px(18,9))
    style.map('Update.TButton',background=[('pressed',p['success']),('active',_blend(p['success'],'#ffffff',.3))],foreground=[('pressed',p['selected_text']),('active',p['selected_text'])])
    style.configure('Nav.TButton',padding=px(8,9),font=('Segoe UI',11,'bold'),anchor='center')
    style.configure('ActiveNav.TButton',background=p['selected'],foreground=p['selected_text'],
                    padding=px(8,9),font=('Segoe UI',11,'bold'),anchor='center')
    style.map('ActiveNav.TButton',
              background=[('disabled',p['bg']),('pressed',p['pressed']),('active',p['selected_hover'])],
              foreground=[('disabled',p['disabled']),('pressed',p['selected_text']),('active',p['selected_text'])],
              bordercolor=[('focus',p['focus'])])
    style.configure('TEntry',fieldbackground=p['field'],foreground=p['text'],insertcolor=p['text'],padding=px(5,4))
    style.map('TEntry',fieldbackground=[('disabled',p['panel']),('readonly',p['panel'])],
              foreground=[('disabled',p['disabled'])],bordercolor=[('focus',p['focus'])])
    style.configure('TCombobox',fieldbackground=p['field'],foreground=p['text'],
                    background=p['panel'],arrowcolor=p['text'],padding=px(5,4),arrowsize=px(13)[0])
    style.map('TCombobox',fieldbackground=[('disabled',p['panel']),('readonly',p['field'])],
              foreground=[('disabled',p['disabled']),('readonly',p['text'])],
              selectbackground=[('readonly',p['selected'])],selectforeground=[('readonly',p['selected_text'])],
              bordercolor=[('focus',p['focus'])],background=[('active',p['hover'])])
    style.configure('Treeview',background=p['field'],fieldbackground=p['field'],foreground=p['text'],rowheight=px(28)[0])
    style.map('Treeview',background=[('selected',p['selected'])],foreground=[('selected',p['selected_text'])],
              bordercolor=[('focus',p['focus'])])
    style.configure('Treeview.Heading',background=p['panel'],foreground=p['text'],font=('Segoe UI',10,'bold'),padding=px(5))
    style.map('Treeview.Heading',background=[('active',p['hover'])])
    for name in ('TCheckbutton','TRadiobutton'):
        style.configure(name,background=p['bg'],foreground=p['text'],indicatorbackground=p['field'],indicatorforeground=p['text'])
        style.map(name,background=[('active',p['bg'])],foreground=[('disabled',p['disabled'])],
                  indicatorbackground=[('selected',p['selected'])],indicatorforeground=[('selected',p['selected_text'])])
    _check_marks(root,style,p,px(16)[0])
    style.configure('TNotebook',background=p['bg'],bordercolor=p['border'])
    style.configure('TNotebook.Tab',background=p['panel'],foreground=p['text'],padding=px(12,7))
    style.map('TNotebook.Tab',background=[('disabled',p['bg']),('selected',p['selected']),('active',p['hover'])],
              foreground=[('disabled',p['disabled']),('selected',p['selected_text'])],
              padding=[('selected',px(12,7))])
    style.configure('TScrollbar',background=p['raised'],arrowcolor=p['text'],troughcolor=p['field'])
    # A bar with nothing to scroll disappears into the window but keeps its space, so nothing jumps.
    style.map('TScrollbar',background=[('disabled',p['bg']),('pressed',p['pressed']),('active',p['hover'])],
              arrowcolor=[('disabled',p['bg']),('pressed',p['selected_text'])],troughcolor=[('disabled',p['bg'])],
              **{edge:[('disabled',p['bg'])] for edge in ('bordercolor','lightcolor','darkcolor')})
    style.configure('TProgressbar',background=p['selected'],troughcolor=p['field'])
    for cls in ('Listbox','Text','Entry','Label','Toplevel','Frame'):
        for option,value in [('background',p['field'] if cls in ('Listbox','Text','Entry') else p['bg']),
                             ('foreground',p['text']),('selectBackground',p['selected']),
                             ('selectForeground',p['selected_text']),('insertBackground',p['text'])]:
            root.option_add('*'+cls+'.'+option,value)
    # Standard-library prompts use classic buttons, which would otherwise stay light.
    for option,value in [('background',p['panel']),('foreground',p['text']),('activeBackground',p['hover']),('activeForeground',p['text']),
                         ('highlightBackground',p['bg']),('highlightColor',p['focus']),('relief','flat'),('borderWidth',1)]:
        root.option_add('*Button.'+option,value)
    for option,size in (('padX',6),('padY',4)):root.option_add('*Text.'+option,px(size)[0])
    root.option_add('*Canvas.background',p['bg'])
    root.option_add('*Text.font',('Segoe UI',10));root.option_add('*Listbox.font',('Segoe UI',10))
    for cls in ('Label','Button','Entry'):root.option_add('*'+cls+'.font',('Segoe UI',10))
    for cls in ('Text','Listbox','Entry'):
        root.option_add('*'+cls+'.highlightBackground',p['border']);root.option_add('*'+cls+'.highlightColor',p['focus'])
        root.option_add('*'+cls+'.highlightThickness',1);root.option_add('*'+cls+'.relief','flat')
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

def _blend(back,front,amount):
    a,b=([int(c[i:i+2],16) for i in (1,3,5)] for c in (back,front))
    return '#%02x%02x%02x'%tuple(round(x+(y-x)*amount) for x,y in zip(a,b))

def _line(x,y,a,b):
    """Distance from a point to the line between a and b."""
    dx,dy=b[0]-a[0],b[1]-a[1];t=max(0,min(1,((x-a[0])*dx+(y-a[1])*dy)/(dx*dx+dy*dy)))
    return ((x-a[0]-t*dx)**2+(y-a[1]-t*dy)**2)**.5

def _picture(root,size,shade):
    """A square image whose pixel colors come from shade(x, y), with x and y between 0 and 1."""
    image=tk.PhotoImage(master=root,width=size,height=size)
    image.put(' '.join('{'+' '.join(shade((x+.5)/size,(y+.5)/size) for x in range(size))+'}' for y in range(size)))
    return image

def _check_marks(root,style,p,size):
    """Replace the X in ticked boxes with a check mark."""
    if 'Centurion.indicator' in style.element_names():return
    def box(fill,edge,mark=None):
        def shade(x,y):
            if min(x,y,1-x,1-y)<1.2/size:return edge
            if mark is None:return fill
            far=min(_line(x,y,(.24,.53),(.43,.72)),_line(x,y,(.43,.72),(.77,.31)))
            return _blend(fill,mark,max(0,min(1,(.085-far)*size+.5)))
        return _picture(root,size,shade)
    images=[box(p['field'],p['border']),box(p['selected'],p['selected'],p['selected_text']),box(p['field'],p['focus']),
            box(p['panel'],p['border'],p['disabled']),box(p['bg'],p['border'])]
    root._check_images=images  # Tk drops images that Python no longer holds.
    style.element_create('Centurion.indicator','image',images[0],('disabled','selected',images[3]),('disabled',images[4]),('selected',images[1]),('focus',images[2]),
                         width=size+max(4,size//3),sticky='w')
    style.layout('TCheckbutton',[('Checkbutton.padding',{'sticky':'nswe','children':[('Centurion.indicator',{'side':'left','sticky':''}),
        ('Checkbutton.focus',{'side':'left','sticky':'w','children':[('Checkbutton.label',{'sticky':'nswe'})]})]})])

def window_icon(root):
    """The Centurion helmet for the title bar and taskbar instead of the Tk feather."""
    try:
        if sys.platform=='win32':root.iconbitmap(default=str(ICON))
        else:
            root._icons=[tk.PhotoImage(master=root,data=base64.b64encode(png).decode('ascii')) for png in icon_images()]
            root.iconphoto(True,*root._icons)
    except (tk.TclError,OSError):pass

def icon_images():
    """The PNG pictures stored in the .ico, smallest first (drawn by scripts/build_icon.py)."""
    data=ICON.read_bytes()
    sizes=[struct.unpack_from('<II',data,6+16*n+8) for n in range(struct.unpack_from('<H',data,4)[0])]
    return [data[offset:offset+length] for length,offset in sizes]

def _pad(value):
    if isinstance(value,(tuple,list)):
        return (int(value[0]),int(value[-1]))
    value=int(str(value).split()[0]) if str(value).strip() else 0
    return (value,value)

def _stretches(frame):
    """Whether the frame gets its width from its parent; otherwise it must ask for the whole row."""
    if frame.winfo_manager()=='pack':return str(frame.pack_info()['fill']) in ('x','both')
    return frame.winfo_manager()!='grid' or {'e','w'}<=set(str(frame.grid_info()['sticky']))

def flow(frame,on_change=None):
    """Wrap a horizontal row of packed controls onto extra lines instead of clipping them.

    Converts a frame whose packed children all sit left or right to a reflowing layout; right-hand
    controls keep the right edge. Keyboard order (stacking order) is unchanged. Returns True if converted.
    """
    slaves=frame.pack_slaves()
    if len(slaves)<2 or getattr(frame,'fixed_row',False):return False
    if any(str(s.pack_info()['side']) not in ('left','right') or s.pack_info()['expand'] or str(s.pack_info()['fill'])!='none' for s in slaves):return False
    items=[];gap=int(6*factor(frame))
    for s in slaves:
        info=s.pack_info()
        items.append((s,_pad(info.get('padx',0)),_pad(info.get('pady',0)),str(info['side'])=='right'))
        s.pack_forget()
    def need(item):return item[0].winfo_reqwidth()+sum(item[1])
    def reflow(_event=None):
        width=frame.winfo_width()
        if width<=1:return
        shown=[i for i in items if i[0] not in getattr(frame,'left_out',())]
        left=[i for i in shown if not i[3]];right=[i for i in shown if i[3]]
        lines=[[]];used=0
        for item in left:
            if lines[-1] and used+need(item)>width:lines.append([]);used=0
            lines[-1].append(item);used+=need(item)
        ends=right
        if right and lines[-1] and used+sum(map(need,right))>width:lines.append([])
        y=0
        for n,line in enumerate(lines):
            last=n==len(lines)-1
            tall=max([w.winfo_reqheight()+t+b for w,_,(t,b),_ in line+(ends if last else [])] or [0])
            x=0
            for item in line:
                widget,(before,after),(top,bottom),_=item
                widget.place(x=x+before,y=y+top+(tall-top-bottom-widget.winfo_reqheight())//2)
                x+=need(item)
            if last:
                x=width
                for item in ends:
                    widget,(before,after),(top,bottom),_=item
                    x-=need(item)
                    widget.place(x=max(0,x)+before,y=y+top+(tall-top-bottom-widget.winfo_reqheight())//2)
            y+=tall+(0 if last else gap)
        if int(str(frame.cget('height')) or 0)!=y:
            frame.configure(height=y)
            if on_change is not None:on_change()
    frame.configure(height=max(w.winfo_reqheight()+t+b for w,_,(t,b),_ in items),width=(max if _stretches(frame) else sum)(map(need,items)))
    frame.reflow=reflow
    frame.bind('<Configure>',reflow,add='+')
    for item in items:item[0].bind('<Configure>',reflow,add='+')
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

def show_in_row(widget,visible):
    """Show or hide one control of a flow() row. Packing it again would break the row's layout."""
    frame=widget.master
    if not hasattr(frame,'left_out'):frame.left_out=set()
    (frame.left_out.discard if visible else frame.left_out.add)(widget)
    if hasattr(frame,'reflow'):
        if not visible:widget.place_forget()
        frame.reflow()

def flow_rows(container,on_change=None):
    """Apply flow() to every eligible horizontal control row under container."""
    count=0
    stack=list(container.winfo_children())
    while stack:
        widget=stack.pop()
        if isinstance(widget,tk.Toplevel):continue
        stack.extend(widget.winfo_children())
        if widget.winfo_class()=='TFrame' and flow(widget,on_change):count+=1
    return count
