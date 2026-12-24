"""The first-run forms' checks and the review list's status for approved and sent emails. Fictional data only."""
import unittest
from datetime import timedelta
from unittest import mock
from privacy_guardian import auto_send
from privacy_guardian.setup_forms import passphrase_problem,profile_attributes
from tests.test_auto_email_setup import Base
from tests.test_service_review import Fake

class FormTests(unittest.TestCase):
    def test_passphrase(self):
        self.assertIn('12',passphrase_problem('short','short'))
        self.assertIn('do not match',passphrase_problem('a fictional passphrase','a fictional passphrasf'))
        self.assertEqual(passphrase_problem('a fictional passphrase','a fictional passphrase'),'')

    def test_details(self):
        ok=('Fictional Person','person@example.invalid','1 Fictional St, Portland, OR 97201','',True)
        attrs,problem=profile_attributes(*ok)
        self.assertEqual((problem,sorted(attrs)),('',['addresses','emails','legal_name']))
        for i,bad in ((0,' '),(1,'not an address'),(2,'Portland Oregon'),(4,False)):
            values=list(ok);values[i]=bad
            self.assertIsNone(profile_attributes(*values)[0])

class StatusTests(Base):
    def test_approved_only_while_the_message_is_unchanged(self):
        self.person();self.gmail();self.approve()
        def status():
            rows=auto_send.initial_candidates(self.root,self.v,self.c.delivery,self.store,self.i)
            return len(rows),*auto_send.request_status(self.root,self.v,self.c.delivery,self.i,rows)
        n,approved,recorded=status()
        self.assertEqual((len(approved),recorded),(n,{}))
        data=self.v.get(self.i)['attributes']
        with mock.patch.object(self.v,'get',return_value={'authorization':'self','attributes':dict(data,legal_name='Fictional Renamed Person')}):
            self.assertEqual(status()[1],{})

    def test_sent_request_shows_its_date(self):
        self.person();self.gmail();self.key();self.approve()
        r=auto_send.run_once(self.root,backend=Fake,refresh_google=lambda d:('f',d),transport=lambda *a:None,clock=lambda:self.now+timedelta(seconds=30),show=lambda t:None)
        self.assertGreater(r['sent'],0,r)
        rows=auto_send.initial_candidates(self.root,self.v,self.c.delivery,self.store,self.i)
        recorded=auto_send.request_status(self.root,self.v,self.c.delivery,self.i,rows)[1]
        self.assertEqual(len(recorded),r['sent'])
        self.assertRegex(next(iter(recorded.values()))[1],r'^Sent \d{4}-\d\d-\d\d$')

if __name__=='__main__':
    unittest.main()
