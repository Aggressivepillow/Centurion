"""Recognising the boxes of a reviewed form. No browser or network. tests_browser covers the real pages."""
import unittest
from datetime import date
from privacy_guardian import form_fill
from privacy_guardian.browser_assist import reviewed_url
from privacy_guardian.by_hand import ASKS,LABELS
from privacy_guardian.form_worksheet import FIELDS
from privacy_guardian.form_fill import CHOICE,READY,clean,kind,option

def box(label,**k):return {'form':0,'tag':'INPUT','type':'text','label':label,'auto':'','value':'','usable':True,'visible':True,'options':[],**k}

class Recognising(unittest.TestCase):
    def test_labels_seen_on_checked_forms(self):
        for label,code in {'First Name*':'first','Last Name (Required)':'last','Consumer First Name *':'first','ZIP / Postal Code':'zip','State / Province / Region':'state','State or Region':'state',
                'E-mail:':'email','Enter your email':'email','Confirm Email':'again','Your Address':'street','Phone(Required)':'phone','Name':'name'}.items():self.assertEqual(kind(box(label)),code,label)
    def test_anything_else_is_left_empty(self):
        for label in ('','Company Name','Middle Name','Address Line 2','Date of Birth','Social Security Number','City of birth','Previous city','Captcha *','Relative first name'):self.assertIsNone(kind(box(label)),label)
        for change in ({'visible':False},{'usable':False},{'form':-1},{'tag':'TEXTAREA'},{'type':'checkbox'},{'type':'password'},{'type':'hidden'},{'auto':'postal-code'},{'type':'email'},{'tag':'SELECT'}):
            self.assertIsNone(kind(box('City',**change)),change)
    def test_state_lists(self):
        info={'options':[['','State'],['PA','Pennsylvania'],['WV','West Virginia'],['VA','Virginia']]}
        self.assertEqual((option(info,'VA'),option(info,'pa'),option(info,'OH')),('VA','PA',None))
        self.assertIsNone(option({'options':[['1','Virginia'],['2','Virginia']]},'VA'))
    def test_details_are_checked(self):
        self.assertEqual(clean({'state':'PA ','city':'Sampletown'}),{'state':'PA','city':'Sampletown'})
        for bad in ({'city':''},{'city':'a\nb'},{'email':'nope'},{'state':'ZZ'},{'birth':'1990'},{'again':'a@example.invalid'},{'city':None}):
            with self.assertRaises(ValueError):clean(bad)
    def test_every_ready_form_is_reviewed_and_uses_known_details(self):
        self.assertEqual(len(READY),85);self.assertEqual(len(CHOICE),14);self.assertTrue(set(CHOICE)<=set(READY))
        for pid,codes in READY.items():
            self.assertTrue(reviewed_url(pid,date(2027,1,1)).startswith('https://'),pid);self.assertTrue(set(codes)<=set(ASKS.get(pid) or FIELDS[pid])<=set(LABELS),pid)

if __name__=='__main__':unittest.main()
