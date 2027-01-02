"""Fixed local shortcuts. No user data or search history."""
import tkinter as tk
from tkinter import ttk


def matches(choices, query):
    terms = query.casefold().split()
    return [name for name in choices if all(t in name.casefold() for t in terms)]


def picker(app):
    if app.w.grab_current():
        return
    from .monitoring import configure
    choices = {title:lambda k=key:app.navigate(k) for key,(_,title) in app.pages.items()}
    choices.update({"Review due tasks":app.show_review_queue,
                    "Batch review queue":app.batch_review_queue,"Add a listing":app.add_listing,
                    "Do today's work":app.todays_work,"Search for me":app.search_for_me,"Next steps":app.next_steps,"Check back":app.check_back,"Clear from Google":app.google_cleanup,"Before and after screenshots":app.page_screenshots,"Records and breaches":app.records_check,"Other places":app.other_places,
                    "View / Edit Profile":app.view_profile,"Notifications":lambda:configure(app),
                    "Photo check":app.photo_check,
                    "Setup checklist":app.automatic_email_setup,
                    "Automation dashboard":app.automation_dashboard,
                    "Profile dashboard":app.selected_profile_report,
                    "Exposure timeline":app.exposure_timeline})
    def run(key,button):app.navigate(key);button.invoke()
    # Tools tucked under More tools stay easy to find by name.
    for key,more in app.more_tools:
        for button in more.tools:choices.setdefault(button.cget("text"),lambda k=key,b=button:run(k,b))
    dialog=tk.Toplevel(app.w)
    dialog.title("Find a page or task")
    dialog.transient(app.w)
    dialog.geometry("500x410")
    dialog.grab_set()
    frame=ttk.Frame(dialog,padding=16)
    frame.pack(fill="both",expand=True)
    ttk.Label(frame,text="Jump to",font=("Segoe UI",15,"bold")).pack(anchor="w")
    term=tk.StringVar(dialog)
    entry=ttk.Entry(frame,textvariable=term)
    entry.pack(fill="x",pady=10)
    tree=ttk.Treeview(frame,columns=("task",),show="tree",selectmode="browse")
    tree["displaycolumns"]=()
    tree.pack(fill="both",expand=True)
    def update(*_):
        tree.delete(*tree.get_children())
        for name in matches(choices,term.get()):
            tree.insert("","end",iid=name,text=name)
        if tree.get_children():
            first=tree.get_children()[0]
            tree.selection_set(first)
            tree.focus(first)
    def choose(event=None):
        selected=tree.selection()
        if not selected:return
        dialog.destroy()
        choices[selected[0]]()
        return "break"
    def double(event):
        if tree.identify_row(event.y):choose()
    term.trace_add("write",update)
    entry.bind("<Down>",lambda e:tree.focus_set())
    dialog.bind("<Escape>",lambda e:dialog.destroy())
    dialog.bind("<Return>",choose)
    tree.bind("<Double-1>",double)
    ttk.Button(frame,text="Open selected",command=choose).pack(anchor="e",pady=6)
    update()
    entry.focus_set()
