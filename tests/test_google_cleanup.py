"""Clear from Google and new-since-last-search. Fictional people; no network or browser."""
import unittest
from datetime import timedelta
from tkinter import ttk
from unittest import mock
from privacy_guardian import check_back,google_cleanup,privacy_home,search_memory,self_search
from privacy_guardian.migration_inventory import validate_ledger
from tests import test_self_search as base

class Memory(base.Base):
    def note(self,days,urls,site='spokeo'):
        return search_memory.note(self.core.delivery,self.v.key,self.pid,site,urls,now=self.now+timedelta(days=days))
    def test_only_pages_an_earlier_search_missed_are_new(self):
        a,b='https://www.spokeo.com/a','https://www.spokeo.com/b'
        self.assertEqual(self.note(0,[a]),set());self.assertEqual(self.note(0,[a,b]),set())  # one search, two rounds
        c='https://www.spokeo.com/c'
        self.assertEqual(self.note(31,[a,b,c]),{c});self.assertEqual(self.note(40,[c]),{c});self.assertEqual(self.note(62,[c]),set())
        self.assertEqual(self.note(62,['https://www.radaris.com/a'],'radaris'),set())  # a first search of a site is its baseline
        validate_ledger(self.core.root/'delivery.db')
        self.assertNotIn(b'spokeo.com/',(self.core.root/'delivery.db').read_bytes())
    def test_reminder_after_a_month(self):
        self.assertFalse(search_memory.due(self.core.root,now=self.now))
        self.note(0,[])
        self.assertFalse(search_memory.due(self.core.root,now=self.now+timedelta(days=29)))
        self.assertTrue(search_memory.due(self.core.root,now=self.now+timedelta(days=30)))

class Gone(base.Base):
    def page(self,name,sure=True):
        attrs=base.PERSON if sure else {'legal_name':base.PERSON['legal_name']}
        return self.core.exposure_ledger(self.v).add(self.v,self.pid,self.core.broker('peoplelooker'),'https://www.peoplelooker.com/'+name,attrs,attested=True,now=self.now)
    def look(self,i,result):
        check_back.record_look(self.core,self.v,i,result,expected=self.core.exposure_ledger(self.v).get(i),attested=True,now=self.now+timedelta(minutes=1))
    def test_only_pages_seen_as_gone_are_listed(self):
        gone,held,up=self.page('gone'),self.page('held',sure=False),self.page('up')
        self.look(gone,'gone');self.look(held,'gone');self.look(up,'still')
        self.assertEqual(set(google_cleanup.rows(self.core,self.v,self.pid)),{gone,held})
        with self.assertRaises(ValueError):google_cleanup.record(self.core,self.v,self.pid,up,attested=True)
        google_cleanup.record(self.core,self.v,self.pid,gone,attested=True,now=self.now)
        self.assertEqual(list(google_cleanup.rows(self.core,self.v,self.pid)),[held,gone])
        validate_ledger(self.core.root/'delivery.db')

class Window(base.Window):
    def test_google_tool_opens_only_after_yes_and_copies_the_address(self):
        ledger=self.core.exposure_ledger(self.v)
        i=ledger.add(self.v,self.pid,self.core.broker('peoplelooker'),'https://www.peoplelooker.com/fictional',base.PERSON,attested=True,now=self.now)
        check_back.record_look(self.core,self.v,i,'gone',expected=ledger.get(i),attested=True)
        d=google_cleanup.dialog(self.app,self.v,self.pid);button=self.button(d,'Copy and open')
        with mock.patch('webbrowser.open') as opened,mock.patch.object(google_cleanup.by_hand,'copy',return_value=1) as copy,mock.patch.object(google_cleanup.by_hand,'clear'):
            with mock.patch.object(google_cleanup.messagebox,'askyesno',return_value=False):button.invoke()
            opened.assert_not_called();copy.assert_not_called()
            with mock.patch.object(google_cleanup.messagebox,'askyesno',return_value=True):
                button.invoke();self.button(d,'I asked Google').invoke()
            opened.assert_called_once_with(google_cleanup.OUTDATED);self.assertEqual(copy.call_args[0][1],'https://www.peoplelooker.com/fictional')
            d.destroy()
        self.assertTrue(google_cleanup.rows(self.core,self.v,self.pid)[i]['asked'])
    def test_a_later_search_shows_only_the_new_page(self):
        old={'url':'https://www.spokeo.com/old','result':'likely','name':base.PERSON['legal_name']}
        d,tree=self.open_results(old);d.destroy()
        later=self_search.datetime.now(self_search.timezone.utc)+timedelta(days=31)
        real=search_memory.note
        with mock.patch.object(search_memory,'note',lambda *a,**k:real(*a,now=later)):
            # The imported rating alone cannot make a name-only result a strong match.
            d,tree=self.open_results(old,dict(old,url='https://www.spokeo.com/new'),
                dict(old,url='https://www.spokeo.com/strong',phone=base.PERSON['phones'],email=base.PERSON['emails'],result='possible'))
        self.button(d,'Only new').invoke()
        values=[tree.item(x,'values') for x in tree.get_children()]
        self.assertEqual([(v[1],v[3]) for v in values],[
            ('New: Likely you','https://www.spokeo.com/strong'),
            ('New: Possible','https://www.spokeo.com/new')])
        d.destroy()

for _name in [n for n in vars(base.Window) if n.startswith('test_')]:setattr(Window,_name,None)  # those run in their own module
if __name__=='__main__':unittest.main()
