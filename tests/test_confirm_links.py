"""Confirmation links: which one may be opened, and when. Fictional people and mail; a fake mailbox and no network."""
import unittest
from datetime import timedelta
from email import message_from_bytes,policy
from email.message import EmailMessage
from unittest import mock
from privacy_guardian import check_back,confirm_links as links,inbox_auto
from privacy_guardian.migration_inventory import validate_ledger
from tests import test_inbox_auto as base

SITE='datonics.com';PID='datonics-privacy'
LINK='https://www.datonics.com/confirm?t=abc'
ASK='<p>Please confirm your request.</p>'

def mail(body='Please confirm your request: '+LINK,*,html=None,sender='privacy@datonics.com',auth=True,when=None,subject='Your request'):
    m=EmailMessage();m['From']=sender;m['To']='mail@example.invalid';m['Subject']=subject
    if when:m['Date']=when
    m.set_content(body)
    if html:m.add_alternative(html,subtype='html')
    domain=sender.split('@')[1]
    top=f'Authentication-Results: mx.google.com; dmarc={"pass" if auth else "fail"} header.from={domain}\r\n'.encode()
    return top+m.as_bytes(policy=policy.SMTP)
def pick(*a,**k):return links.choose(message_from_bytes(mail(*a,**k),policy=policy.default),SITE)

class Mailbox(base.FakeMailbox):
    def uid(self,command,*args):
        if command!='SEARCH':return super().uid(command,*args)
        assert args[0]=='SINCE' and args[2]=='FROM';self.commands.append(args)
        return 'OK',[b' '.join(b'%d'%(n+101) for n in range(len(self.messages)))]

class Choose(unittest.TestCase):
    def test_the_one_confirming_link_is_found(self):
        self.assertEqual(pick(),LINK)
        home='<a href="https://www.datonics.com/privacy">Privacy policy</a><a href="https://elsewhere.invalid/confirm">Confirm</a>'
        self.assertEqual(pick('Hello',html=ASK+home+'<a href="https://www.datonics.com/r/1"><b>Confirm</b> my request</a>'),'https://www.datonics.com/r/1')
        self.assertEqual(pick('Please verify your email address: https://www.datonics.com/r/9'),'https://www.datonics.com/r/9')
    def test_anything_else_stays_with_the_owner(self):
        for body in ('Your request was received: '+LINK,'Please confirm your request and your identity: '+LINK,'Please confirm your request with the verification code 1234: '+LINK,
                     'Please confirm your request: '+LINK+' or '+LINK+'2','Please confirm your request: https://www.datonics.com/cancel-confirm?t=1',
                     'Please confirm your request: https://datonics.com.evil.invalid/confirm','Please confirm your request: https://evildatonics.com/confirm',
                     'Please confirm your request: http://www.datonics.com/confirm','Please confirm your request: https://u@www.datonics.com/confirm',
                     'Please confirm your request: https://www.datonics.com/','Please confirm your request: https://www.datonics.com:8443/confirm','Please confirm your request: https://www.datonics.com/login/verify'):
            with self.subTest(body):self.assertIsNone(pick(body))
        for html in ('<a href="%s">This was not me</a>'%LINK,'<a href="%s">Confirm</a><a href="%s">Cancel this request</a>'%(LINK,LINK),'<a href="https://www.datonics.com/a">More</a>','<style>confirm</style><a href="https://www.datonics.com/b">Hello</a>'):
            with self.subTest(html):self.assertIsNone(pick('Hello',html=ASK+html))
    def test_redirects_stay_on_the_site_and_are_limited(self):
        def go(*steps):
            with mock.patch.object(links,'_get',side_effect=list(steps)) as get:return links.follow(LINK,SITE),get.call_count
        self.assertEqual(go((200,None)),(True,1));self.assertEqual(go((302,'/done'),(200,None)),(True,2))
        self.assertEqual(go((302,'https://elsewhere.invalid/done')),(False,1));self.assertEqual(go((302,'http://www.datonics.com/done')),(False,1))
        self.assertEqual(go(*[(302,'/again')]*9),(False,4));self.assertEqual(go((404,None)),(False,1));self.assertEqual(go(OSError()),(False,1))
    def test_private_addresses_are_refused(self):
        with mock.patch.object(links.socket,'getaddrinfo',return_value=[(0,0,0,'',('127.0.0.1',443))]),mock.patch.object(links.urllib.request,'build_opener') as build:
            self.assertFalse(links.follow(LINK,SITE));build.assert_not_called()

class Runs(base.InboxAutoTests):
    def setUp(self):
        super().setUp();links.enable(self.root)
        p=mock.patch.object(links,'_get',side_effect=lambda u:self.opened.append(u) or (200,None));p.start();self.addCleanup(p.stop)
        p=mock.patch.object(base,'FakeMailbox',Mailbox);p.start();self.addCleanup(p.stop)
    def form(self,days=0):
        if PID not in {c['procedure_id'] for c in self.c.operations.status()['cases']}:self.c.operations.start(PID,now=self.now-timedelta(days=30))
        self.c.operations.record(PID,'record_submitted',attested=True,now=self.now-timedelta(days=days,minutes=5))
    def note(self):return links.notes(self.c.delivery)
    def test_a_form_sent_this_week_is_confirmed_once(self):
        m=mail(when=self.now);self.form();r=self.handle([m]);self.assertEqual((r['links_opened'],self.opened),(1,[LINK]));self.assertEqual(self.note(),{PID:'opened'})
        self.assertEqual(self.handle([m])['links_opened'],0);self.assertEqual(self.opened,[LINK]);validate_ledger(self.root/'delivery.db')
        self.assertNotIn(SITE,' '.join(self.shown))
    def test_nothing_is_opened_without_a_recent_request_from_that_company(self):
        m=mail(when=self.now);self.handle([m]);self.form(days=8);self.handle([m]);self.assertEqual(self.opened,[])
        self.assertFalse([c for c in self.box.commands if isinstance(c,tuple)])
    def test_doubtful_mail_is_left_for_the_owner(self):
        self.form()
        r=self.handle([mail(auth=False,when=self.now)]);self.assertEqual((r['links_opened'],r['needs_owner']),(0,1));self.assertEqual(self.note(),{PID:'owner'})
        for m in (mail(sender='privacy@evil-datonics.com',when=self.now),mail(when=self.now-timedelta(days=1)),mail('Thank you for your visit.',when=self.now)):
            r=self.handle([m]);self.assertEqual((r['links_opened'],r['needs_owner']),(0,0))
        self.assertEqual(self.opened,[])
        row=next(r for r in check_back.rows(self.c,self.v,self.i,now=self.now).values() if r['request']['pid']==PID);self.assertIn('opt-out Gmail',row['next'])
    def test_a_failed_link_is_not_tried_again(self):
        self.form();m=mail(when=self.now)
        with mock.patch.object(links,'_get',side_effect=OSError) as get:
            self.assertEqual(self.handle([m])['needs_owner'],1);self.handle([m]);self.assertEqual(get.call_count,1)
        self.assertEqual(self.note(),{PID:'owner'})
    def test_off_switch_modes_and_pause(self):
        self.form();m=mail(when=self.now);links.disable(self.root);self.handle([m]);links.enable(self.root)
        self.v.pilot('Assisted',confirmed=True);self.handle([m]);self.v.pilot('Automatic',confirmed=True);self.assertEqual(self.opened,[])
        from privacy_guardian.controls import set_paused
        set_paused(self.root,True,confirmed=True);self.handle([m]);self.assertEqual(self.opened,[])
    def test_at_most_three_a_run(self):
        self.form();r=self.handle([mail(f'Please confirm your request: https://www.datonics.com/confirm?t={n}',when=self.now) for n in range(5)]);self.assertEqual(r['links_opened'],3)
    def test_an_emailed_request_is_confirmed_too(self):
        r=self.handle([self.message('Please verify your email: https://apollo.io/confirm/abc')]);self.assertEqual((r['links_opened'],self.opened),(1,['https://apollo.io/confirm/abc']))
        r=self.handle([self.message('Please verify your email now: https://apollo.io.evil.invalid/confirm/abc')]);self.assertEqual(r['needs_owner'],1);self.assertEqual(len(self.opened),1)

for _name in [n for n in vars(base.InboxAutoTests) if n.startswith('test_')]:setattr(Runs,_name,None)  # already run by their own module

if __name__=='__main__':unittest.main()
