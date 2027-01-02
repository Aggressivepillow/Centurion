"""Do today's work, pop-ups and the monthly report. Fictional people; no network, browser, mailbox or notification."""
import tempfile,unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from unittest import mock
from privacy_guardian import monitoring,monthly_summary,popups,review_notify,today
from tests import test_check_back as base
from tests import test_self_search as search

NOTHING=dict(paused=False,saved=True,monthly_search=False,replies_to_read=False,replies=0,approved=0,proven=False,unapproved=0,gmail=True,forms=0,due=0)

class Jobs(unittest.TestCase):
    def keys(self,**changed):return [j[0] for j in today.tasks(**{**NOTHING,**changed})]
    def test_order(self):
        self.assertEqual(self.keys(),[])
        self.assertEqual(self.keys(paused=True,forms=3),['resume'])
        self.assertEqual(self.keys(saved=False),['search'])
        self.assertEqual(self.keys(monthly_search=True),['search'])
        self.assertEqual(self.keys(replies_to_read=True,replies=1,approved=2,proven=True,unapproved=1,forms=2,due=1),
                         ['inbox','replies','send','approve','forms','check'])
        # Before a first email was accepted, or without Gmail, the checklist is the way.
        self.assertEqual(self.keys(approved=2),['setup']);self.assertEqual(self.keys(unapproved=2,gmail=False),['setup'])
    def test_headline(self):
        self.assertEqual(today.headline({'removed':1,'waiting':2,'needs':1,'unsent':3}),'4 asked: 1 removed, 2 waiting, 1 needs you. 3 not sent yet.')
        self.assertEqual(today.headline({'removed':0,'waiting':0,'needs':0,'unsent':0}),'Nothing to show yet.')

class Standing(base.Setup):
    def test_bar_follows_what_the_owner_saw(self):
        i=self.page(sure=False);self.email()
        counts=today.standing(self.rows(),{},{'x':{'status':'To do'}})
        self.assertEqual((counts['removed'],counts['needs'],counts['unsent']),(0,1,1))
        self.look(i,'gone')
        counts=today.standing(self.rows(),{},{})
        self.assertEqual(counts,{'removed':1,'needs':0,'waiting':0,'unsent':0})
    def test_report_is_written_once_and_only_with_history(self):
        where=self.core.root.parent/'reports';now=datetime.now(timezone.utc)
        later=(now.replace(day=1)+timedelta(days=40)).replace(day=2)
        ready=lambda at:monthly_summary.ready(self.core,self.v,self.pid,where=where,now=at)
        self.assertIsNone(ready(later));self.assertFalse(where.exists())
        self.email(days=0)
        path=ready(later);self.assertEqual(path,monthly_summary.latest(where));self.assertIn('Email accepted',path.read_text(encoding='utf8'))
        self.assertIsNone(ready(later))

class Popups(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
    def shown(self,refuse=False):
        notify=mock.Mock(side_effect=OSError if refuse else None)
        with mock.patch.object(popups,'notify',notify),mock.patch.object(review_notify,'show_window') as window,mock.patch.object(popups.sys,'platform','win32'):
            popups.show(self.root,'long text','short')
        return notify,window
    def test_off_until_turned_on(self):
        self.assertFalse(monitoring.settings(self.root)['popups']);self.assertFalse(monitoring.settings(self.root)['monthly'])
        notify,window=self.shown();notify.assert_not_called();window.assert_called_once_with('long text')
        monitoring.save(self.root,dict(monitoring.DEFAULTS,popups=True))
        notify,window=self.shown();notify.assert_called_once_with('short');window.assert_not_called()
        notify,window=self.shown(refuse=True);window.assert_called_once_with('long text')
    def test_a_settings_file_from_before_keeps_its_choices(self):
        old={'tray':True,'bell':False,'watch':True,'discovery':True,'recheck':True}
        monitoring.save(self.root,old)
        self.assertEqual(monitoring.settings(self.root),dict(old,popups=False,monthly=False))

class Window(search.Window):
    email=base.Setup.email;ago=base.Setup.ago;page=base.Setup.page
    def test_lists_the_work_and_saves_the_ticks(self):
        self.page(sure=False);self.email()
        where=self.core.root.parent/'reports'
        with mock.patch.object(monthly_summary,'folder',return_value=where):
            d=today.dialog(self.app,self.v,self.pid);self.window.update()
            self.button(d,'Check back');self.button(d,'Start with number 1')
            self.button(d,'Windows pop-ups').invoke()
            self.assertTrue(monitoring.settings(self.core.root)['popups'])
            d.destroy()
    def test_approved_email_before_a_first_one_is_proven_points_to_autopilot(self):
        for mode,expected in (('Assisted','pilot'),('Manual','pilot')):
            self.v.pilot(mode,confirmed=True)
            with mock.patch('privacy_guardian.auto_send.pending',return_value=[{'profile_id':self.pid,'procedure_id':'fictional-company'}]):jobs=today.gather(self.app,self.v,self.pid)[0]
            self.assertEqual([j[0] for j in jobs if 'approved' in j[1]],[expected],mode)
    def test_home_shows_every_button_when_something_is_due(self):
        self.email();self.app.refresh_due();home=self.app.overview
        for width in (1250,1000):
            self.window.geometry(f'{width}x800')
            for _ in range(4):self.window.update()
            self.assertEqual(home.next.cget('text'),'Needs attention')
            self.assertTrue(home.next.winfo_viewable())
            row=[b for b in home.row.winfo_children() if b.winfo_manager()];self.assertIn(home.today,row)
            buttons=sorted((b for b in row if b.winfo_y()==home.today.winfo_y()),key=lambda b:b.winfo_x())
            for b in buttons:self.assertGreaterEqual(b.winfo_width(),b.winfo_reqwidth(),b.cget('text'))
            for a,b in zip(buttons,buttons[1:]):self.assertLessEqual(a.winfo_x()+a.winfo_width(),b.winfo_x())
            self.assertLessEqual(buttons[-1].winfo_x()+buttons[-1].winfo_width(),home.row.winfo_width())

if __name__=='__main__':unittest.main()
