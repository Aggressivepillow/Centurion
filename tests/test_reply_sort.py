"""Sorting pasted broker replies. Made-up replies and fictional people only; no mailbox, network or browser."""
import textwrap
import time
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

# Whole emails as companies and privacy request systems really phrase them, rewritten with made-up details. '' means it must not guess.
WHOLE=(
 ('done','Hi, thank you for contacting our privacy team. We have completed your deletion request and your information has been removed from our site. If you have any questions, please visit our Privacy Center.'),
 ('done','Hello, your opt-out request #000 has been processed. Your details have been added to our suppression list so they do not come back.'),
 ('done','We have deleted the personal data we held about you. We keep a short record that you made this request so that your data stays deleted.'),
 ('done','After a review of our files, your listing has now been removed. Search engines may show an old copy for a while.'),
 ('no_record','Thank you for your email. We searched our records for the details you gave and did not find any personal information about you. If you believe this is wrong, please provide further details.'),
 ('no_record','After a thorough search we have determined that we do not currently hold any personal information associated with you.'),
 ('no_record','Your email address was not found in our database, so there is nothing for us to delete.'),
 ('more_info','We were unable to locate a record with what you sent. Please reply with your current address and date of birth.'),
 ('more_info','Thanks for contacting us about your privacy rights. To protect your privacy, we need to verify your identity. Please send a copy of your driver\u2019s license.'),
 ('more_info','We received your request. To continue processing it, we need some more information from you.'),
 ('use_form','Thank you for writing. This mailbox does not accept privacy requests by email. Please submit your request through our privacy portal.'),
 ('use_form','To have your record removed, please visit https://example.invalid/opt-out and follow the steps there.'),
 ('use_form','We could not find you with the details in your email. Please fill out our opt-out request form instead.'),
 ('confirm','To help you with your data rights request, you must click on the secure link below to verify your email address. If you do not verify your email, we may close this request.'),
 ('confirm','Your privacy request verification code is 000000. It expires in 10 minutes.'),
 ('confirm','To finish your removal, please confirm it using the button below.'),
 ('denied','We reviewed your request and must decline it, because the law you name does not apply to our company.'),
 ('denied','We are unable to complete your request because we could not verify your identity.'),
 ('denied','Your privacy request has been denied. You may appeal this decision by replying to this email.'),
 ('received','We have received your privacy request and begun processing it. We will contact you if we need any additional information or once your data has been deleted.'),
 ('received','We are still working on your request and need more time. We will complete it within 45 days.'),
 ('received','Your request has been processed. Your data will be removed in our next update.'),
 ('received','Automatic reply: I am out of the office until Monday.'),
 ('received','Your request has not been completed yet. You do not need to fill in the opt-out form. Our team will email you when it is done.'),
 ('','Thank you for contacting us.'),
 ('','We have processed your request. To locate your records, we need additional information.'),
 ('','We cannot confirm that your data has been deleted.'),
 ('','Nothing has been deleted from our site.'),
 ('','We did not find any records under this email. We cannot confirm whether we hold any under another one.'),
 ('','We do not hold any information about you on our business list. If you would like us to check our consumer list, please send your postal address.'),
 ('','We have deleted your marketing profile. We are required to keep your purchase history for seven years.'),
 ('','Your data has been deleted. To opt out of other brands, please use our online request form.'),
 ('denied','We found no records matching your details and your request has been denied.'),
 ('','If you were in our database, you have been removed.'),
 ('','Hemos eliminado sus datos personales.'),
)

class Wording(unittest.TestCase):
    def test_made_up_replies(self):
        for kind,texts in REPLIES.items():
            for text in texts:self.assertEqual((suggest(text) or [None])[0],kind,text)
    def test_nothing_is_guessed_from_other_text(self):
        for text in ('','Happy holidays from the team.','For more information visit our blog.','On Monday someone wrote:\nYour information has been removed',None,'x'*200000):self.assertEqual(suggest(text),[],str(text)[:50])
    def test_whole_emails(self):
        for kind,text in WHOLE:
            with self.subTest(text=text):self.assertEqual(reply_sort.guess(text),kind)
    def test_line_breaks_do_not_change_the_answer(self):
        for kind,text in WHOLE:
            with self.subTest(text=text):self.assertEqual(reply_sort.guess(textwrap.fill(text,60)),kind)
    def test_our_quoted_letter_below_is_ignored(self):
        self.assertEqual(reply_sort.guess('We could not find any records about you.\n\nOn Tuesday, Fictional wrote:\n> Please confirm your request'),'no_record')
    def test_long_text_is_quick(self):
        start=time.perf_counter()
        for part in ('please provide we have not ','use our privacy ','no information '):suggest(part*2000)
        self.assertLess(time.perf_counter()-start,10)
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
    def test_nothing_sent_yet_is_said_without_an_error(self):
        d=search_flow.dialog(self.app,self.v,self.pid)
        with mock.patch.object(reply_sort.messagebox,'showinfo',return_value='ok') as say,mock.patch.object(self.window,'report_callback_exception') as problem:
            self.button(d,'Sort a reply').invoke();self.window.update()
        say.assert_called_once();self.assertIn('no reply to sort',say.call_args[0][1]);problem.assert_not_called();self.assertTrue(d.winfo_exists())
    def test_unclear_reply_is_left_blank(self):
        self.sent(LOOKER);w=reply_sort.dialog(self.app,self.v,self.pid,text='Your data has been deleted. To opt out of other brands, please use our online request form.');self.window.update()
        self.assertEqual([c.get() for c in self.walk(w) if isinstance(c,ttk.Combobox)],['PeopleLooker','']);self.assertEqual(str(self.button(w,'Save').cget('state')),'disabled')
        shown=' '.join(self.window.globalgetvar(str(c.cget('textvariable'))) for c in self.walk(w) if isinstance(c,ttk.Label) and str(c.cget('textvariable')))
        self.assertIn('Not sure what this one means',shown);self.assertIn('Use our form or website, Done',shown)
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
