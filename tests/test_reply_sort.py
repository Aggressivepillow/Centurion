"""Sorting pasted broker replies. Made-up replies and fictional people only; no mailbox, network or browser."""
import unittest
from datetime import date
from unittest import mock
import tkinter as tk
from tkinter import ttk
from privacy_guardian import auto_send,reply_sort,search_flow
from privacy_guardian.migration_inventory import validate_ledger
from privacy_guardian.outbound import build_request
from privacy_guardian.reply_sort import record,suggest
from tests import test_self_search as base

LOOKER,TRACER='privacy-peoplelooker-com','privacy-infotracer-com'
REPLIES={
 'use_form':('Hello, thank you for contacting us. To remove your information, please visit our opt-out page: https://example.invalid/optout. If you have any questions, reply here.',
             'We do not process removals by email. Please submit your request through our online privacy portal.','You must use the opt out form on our website.',
             'We received your request. We were unable to locate you. Please go to our privacy request form.'),
 'confirm':('To finish, please click the link below to confirm your request. It expires in 24 hours.','Please verify your email address to continue.','Please confirm your opt-out request by clicking this button.'),
 'more_info':('We need additional information to process your request. Please provide your date of birth.','Before we proceed we must verify your identity.','Please reply with the URL of the listing.'),
 'no_record':('Thank you for your request. We could not find any records matching your details.','We don’t have any personal information about you.','No records were found for this name.'),
 'denied':('We are unable to process this request.','This law does not apply to residents of your state.'),
 'done':('Your information has been removed from our site. Please allow 48 hours.','This is to confirm your request: we have deleted your data.','You have been opted out.\nYour record has been suppressed.'),
 'received':('We received your request and will respond within 45 days.','Thank you for contacting us. Once your data has been removed we will let you know.','Your request is being processed.\n> Your information has been removed'),
}

class Wording(unittest.TestCase):
    def test_made_up_replies(self):
        for kind,texts in REPLIES.items():
            for text in texts:self.assertEqual((suggest(text) or [None])[0],kind,text)
    def test_nothing_is_guessed_from_other_text(self):
        for text in ('','Happy holidays from the team.','For more information visit our blog.','On Monday someone wrote:\nYour information has been removed',None,'x'*200000):self.assertEqual(suggest(text),[],str(text)[:50])
    def test_an_ask_wins_and_the_rest_is_kept(self):
        self.assertEqual(suggest('We could not locate your record. Please use our opt-out form.'),['use_form','no_record'])
    def test_company_needs_one_exact_domain(self):
        sent={LOOKER:None,TRACER:None}
        self.assertEqual(reply_sort.company('From: privacy@PeopleLooker.com',sent),LOOKER)
        self.assertEqual(reply_sort.company('See https://www.peoplelooker.com/x.',sent),LOOKER)
        for text in ('peoplelooker.com.evil.invalid','notpeoplelooker.com','peoplelooker.com and infotracer.com',''):self.assertIsNone(reply_sort.company(text,sent),text)

class Sorting(base.Window):
    def sent(self,pid,state='smtp_accepted'):
        i=self.core.delivery.reserve(self.pid,pid,message_id=f'<{pid}@example.invalid>')
        if state!='reserved':self.core.delivery.finish(i,'delivery_uncertain' if state=='delivery_uncertain' else 'smtp_accepted')
        if state not in ('reserved','smtp_accepted','delivery_uncertain'):self.core.delivery.review(i,state,attested=True)
        return i
    def row(self,i):return next(r for r in self.core.delivery.list() if r['id']==i)
    def record(self,i,kind,**kw):return record(self.core.delivery,self.v,self.row(i),kind,attested=True,**kw)
    def steps(self):return search_flow.steps(self.app,self.v,self.pid)
    def page(self,url='https://www.peoplelooker.com/fictional'):self.core.add_listing(self.v,self.pid,'peoplelooker',url,{'legal_name':base.PERSON['legal_name']},confirmed=True)

    def test_our_own_letter_is_not_an_answer(self):
        self.assertEqual(suggest(build_request(self.v,self.pid,LOOKER,'sender@example.invalid').get_content()),[])
    def test_use_our_form_without_a_saved_page(self):
        i=self.sent(LOOKER);self.assertEqual(self.steps(),({},{}))
        self.record(i,'use_form');emails,manual=self.steps();row=manual['reply:'+LOOKER]
        self.assertEqual((emails,row['sites'],row['status'],self.row(i)['state']),({},['PeopleLooker'],search_flow.TODO,'manual_review'))
        self.assertEqual(row['link'],'https://www.peoplelooker.com/svc/optout/search/optouts')
        search_flow.mark_sent(self.app,self.v,self.pid,'reply:'+LOOKER,row);row=self.steps()[1]['reply:'+LOOKER]
        self.assertEqual((row['status'],self.row(i)['state']),(search_flow.SENT,'acknowledged'));self.assertTrue(row['due'])
        with self.assertRaises(ValueError):reply_sort.finished(self.core.delivery,self.v,i,attested=True)
    def test_not_listed_there(self):
        i=self.sent(LOOKER);self.record(i,'use_form');reply_sort.finished(self.core.delivery,self.v,i,not_listed=True,attested=True)
        emails,manual=self.steps();self.assertEqual(manual,{});self.assertEqual(emails[LOOKER]['status'],'Not listed when you looked');self.assertTrue(self.row(i)['next_review'])
    def test_one_row_with_a_saved_page(self):
        self.page();i=self.sent(LOOKER);self.assertEqual(list(self.steps()[0]),[LOOKER])
        self.record(i,'confirm');emails,manual=self.steps();self.assertEqual((emails,list(manual)),({},['reply:'+LOOKER]));self.assertEqual(manual['reply:'+LOOKER]['link'],'')
    def test_a_form_already_on_the_list_is_not_listed_twice(self):
        self.core.add_listing(self.v,self.pid,'zoominfo','https://www.zoominfo.com/p/fictional',{'legal_name':base.PERSON['legal_name']},confirmed=True)
        i=self.sent('zoominfo-profile');self.record(i,'use_form');emails,manual=self.steps();self.assertEqual((emails,list(manual)),({},['zoominfo-assisted']))
        self.record(i,'more_info');self.assertEqual(set(self.steps()[1]),{'zoominfo-assisted','reply:zoominfo-profile'})
    def test_send_all_stays_after_sorting_the_only_reply(self):
        i=self.sent(LOOKER,'reserved');self.assertFalse(auto_send.proven(self.core.delivery))
        self.core.delivery.finish(i,'smtp_accepted');self.assertTrue(auto_send.proven(self.core.delivery))
        self.record(i,'use_form');self.assertEqual(self.row(i)['state'],'manual_review');self.assertTrue(auto_send.proven(self.core.delivery))
    def test_no_record(self):
        i=self.sent(LOOKER);self.assertEqual(self.record(i,'no_record'),'completion_claimed');self.assertEqual(self.steps()[0][LOOKER]['status'],'No record found')
        self.page();self.assertEqual(self.record(i,'no_record',has_page=True),'manual_review');self.assertIn('page you saved',self.steps()[1]['reply:'+LOOKER]['what'])
    def test_every_meaning_from_every_state(self):
        for n,state in enumerate(('smtp_accepted','reserved','delivery_uncertain','acknowledged','completion_claimed','manual_review')):
            i=self.sent(list(reply_sort.EMAILS)[n],state)
            for kind in reply_sort.KINDS:self.assertEqual(self.record(i,kind),self.row(i)['state'],(state,kind));self.steps()
        self.assertEqual(validate_ledger(self.core.root/'delivery.db')['reply_notes'],6)
    def test_later_changes_replace_the_note(self):
        i=self.sent(LOOKER);self.record(i,'use_form')
        self.core.delivery.review(i,'completion_claimed',attested=True)
        emails,manual=self.steps();self.assertEqual((manual,emails[LOOKER]['status']),({},search_flow.DONE))
        with self.assertRaises(ValueError):reply_sort.finished(self.core.delivery,self.v,i,attested=True)
    def test_guards(self):
        i=self.sent(LOOKER);row=self.row(i)
        for kw in ({'kind':'use_form'},{'kind':'junk','attested':True}):
            with self.assertRaises(ValueError):record(self.core.delivery,self.v,row,**kw)
        self.core.delivery.review(i,'acknowledged',attested=True)
        with self.assertRaises(ValueError):record(self.core.delivery,self.v,row,'use_form',attested=True)
        self.assertEqual(reply_sort.notes(self.core.delivery),{})
    def test_links(self):
        today=date.today()
        self.assertEqual(search_flow.form_link(TRACER,today)[0],reply_sort.EMAILS[TRACER]['source'])
        self.assertIn('zoominfo',search_flow.form_link('zoominfo-profile',today)[0])

    def test_paste_in_the_window(self):
        i=self.sent(LOOKER);self.sent(TRACER);d=search_flow.dialog(self.app,self.v,self.pid)
        self.button(d,'Sort a reply').invoke();w=self.top(reply_sort.TITLE);save=self.button(w,'Save')
        self.assertEqual(str(save.cget('state')),'disabled');box=next(x for x in self.walk(w) if isinstance(x,tk.Text))
        secret='Fictional-Reply-Text';box.insert('1.0','From: privacy@peoplelooker.com\n'+secret+'. '+REPLIES['use_form'][0]);self.window.update()
        self.assertEqual([c.get() for c in self.walk(w) if isinstance(c,ttk.Combobox)],['PeopleLooker','Use our form or website'])
        with mock.patch.object(reply_sort.messagebox,'askyesno',side_effect=[False,True]) as ask,mock.patch('webbrowser.open',side_effect=AssertionError):
            save.invoke();self.assertEqual(self.row(i)['state'],'smtp_accepted');save.invoke();self.assertIn('PeopleLooker',ask.call_args[0][1])
        self.window.update();self.assertIsNone(self.top(reply_sort.TITLE))
        for f in self.core.root.rglob('*'):
            if f.is_file():self.assertNotIn(secret.encode(),f.read_bytes())
        hand=[x for x in self.walk(d) if isinstance(x,ttk.Treeview)][1];hand.selection_set('reply:'+LOOKER);self.window.update()
        self.assertTrue(self.button(d,'Not listed there').winfo_manager())
        with mock.patch.object(search_flow.messagebox,'askyesno',return_value=True):self.button(d,'Not listed there').invoke()
        self.assertEqual(hand.get_children(),())
    def test_inspected_mailbox_reply_opens_the_same_window(self):
        i=self.sent(LOOKER);result={'request_id':i,'procedure_id':LOOKER,'subject':'Re','plain_text':REPLIES['confirm'][0],'category_hint':'confirmation_requested',
            'suggested_review':'x','sender_authenticated':False,'state_changed':False,'review_required':True}
        def press(d):self.button(d,'Sort into Next steps').invoke()
        with mock.patch.object(self.core,'oauth_reply_detail',return_value=result),mock.patch('privacy_guardian.desktop.messagebox.askyesno',return_value=True),\
             mock.patch.object(self.window,'wait_window',side_effect=press):self.app.inspect_saved_reply()
        self.window.update();w=self.top(reply_sort.TITLE)
        self.assertEqual([c.get() for c in self.walk(w) if isinstance(c,ttk.Combobox)],['PeopleLooker','Confirm by link or code'])
    def test_own_choice_is_kept_and_empty_history(self):
        reply_sort.dialog(self.app,self.v,self.pid);self.assertIn('not sent any',self.info[-1])
        self.sent(LOOKER);w=reply_sort.dialog(self.app,self.v,self.pid,text=REPLIES['done'][0]);self.window.update()
        who,kind=[c for c in self.walk(w) if isinstance(c,ttk.Combobox)];self.assertEqual((who.get(),kind.get()),('PeopleLooker','Done, removed or opted out'))
        kind.set('They said no');box=next(x for x in self.walk(w) if isinstance(x,tk.Text));box.insert('end',' '+REPLIES['confirm'][0]);self.window.update()
        self.assertEqual(kind.get(),'They said no')

for _name in [n for n in dir(base.Window) if n.startswith('test_')]:setattr(Sorting,_name,None)  # already run by their own module

if __name__=='__main__':unittest.main()
