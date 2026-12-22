"""Opt-in auto-send: single-use digest-pinned standing approvals. Fake mailbox, no network."""
import json
import tempfile
import unittest
from datetime import datetime,timezone,timedelta,date
from pathlib import Path
from privacy_guardian import auto_send
from privacy_guardian.desktop_core import DesktopCore
from privacy_guardian.google_oauth import SCOPES,TOKEN
from privacy_guardian.oauth_store import OAuthStore
from privacy_guardian.removal import stamp
from privacy_guardian.service_credentials import enroll as enroll_key
from tests.test_service_review import Fake

class AutoSendTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name).resolve();self.c=DesktopCore(self.root);self.secret='synthetic-auto-send-passphrase'
        self.v=self.c.initialize_vault(self.secret)
        self.attrs={'legal_name':'Fictional Auto Person','emails':'auto@example.invalid','phones':'5555550100'}
        self.i=self.v.put(self.attrs,'self')
        self.now=datetime.now(timezone.utc).replace(microsecond=0)
        b=self.c.broker('apollo')
        self.e=self.c.exposure_ledger(self.v).add(self.v,self.i,b,'https://apollo.io/fictional',self.attrs,attested=True,now=self.now)
        self.store=OAuthStore(self.root,self.v)
        self.store.write('gmail',{'mailbox':'mail@example.invalid','credentials':{'scopes':SCOPES,'token_uri':TOKEN,'token':'old'}})
        self.sent=[];self.shown=[]
        self.args=(self.root,self.v,self.c.registry,self.c.delivery,self.c.operations,self.store)
    def approve(self):
        msg,digest=auto_send.preview(*self.args,self.e)
        auto_send.grant(*self.args,self.e,digest,confirmed=True,now=self.now)
        return msg
    def run_auto(self,**kw):
        if not getattr(self,'_enrolled',False):
            enroll_key(self.root,self.secret,confirmed=True,now=self.now,backend=Fake);self._enrolled=True
        return auto_send.run_once(self.root,backend=Fake,refresh_google=lambda d:('fresh',dict(d,token='fresh')),
                                  transport=lambda *a:self.sent.append(a),clock=lambda:self.now+timedelta(minutes=1),show=self.shown.append,**kw)

    def test_summary_states_what_is_on_without_granting_anything(self):
        off=auto_send.summary(self.root,False)
        self.assertIn('Automatic emails: off',off);self.assertIn('fictional data only',off)
        self.approve();path=self.root/auto_send.APPROVALS;before=path.read_bytes()
        self.assertIn('1 approved',auto_send.summary(self.root,False,self.now))
        self.assertIn('paused, 1 approved',auto_send.summary(self.root,True,self.now))
        self.assertIn('Automatic emails: off',auto_send.summary(self.root,False,self.now+timedelta(days=31)))
        self.assertEqual(path.read_bytes(),before);self.assertEqual(self.sent,[])
        for bad in ('{','[]','{"approvals":[{}]}','{"approvals":[{"expires":"2027-01-01"}]}'):
            path.write_text(bad,encoding='utf-8');self.assertIn('unreadable',auto_send.summary(self.root,False,self.now),bad)

    def test_revoke_during_refresh(self):
        self.approve()
        def refresh(data):
            auto_send.revoke(self.root,self.v,confirmed=True)
            return 'fresh',dict(data,token='fresh')
        result=auto_send.run_with_vault(self.root,self.v,refresh_google=refresh,
                                        transport=lambda *a:self.sent.append(a),now=self.now)
        self.assertEqual(result['sent'],0)
        self.assertEqual(self.sent,[])
        self.assertFalse(auto_send.pending(self.root,self.v))
        self.assertEqual(self.c.delivery.list(),[])

    def test_off_by_default(self):
        self.assertEqual(auto_send.run_once(self.root,backend=Fake)['status'],'not_enabled')

    def test_sends_exact_approved_message_once(self):
        msg=self.approve()
        self.assertNotIn(b'Fictional Auto Person',(self.root/auto_send.APPROVALS).read_bytes())
        r=self.run_auto()
        self.assertEqual((r['status'],r['sent']),('ok',1))
        self.assertEqual(len(self.sent),1)
        self.assertEqual(self.sent[0][3].get_content().replace('\r\n','\n'),msg.get_content().replace('\r\n','\n'))
        self.assertEqual([x['state'] for x in self.c.delivery.list()],['smtp_accepted'])
        self.assertIn('Acceptance is not removal',self.shown[0])
        # Single use: second run sends nothing, duplicate guard also blocks.
        self.assertEqual(self.run_auto()['sent'],0);self.assertEqual(len(self.sent),1)

    def test_changed_message_invalidates_approval(self):
        self.approve()
        rev,data=self.store.read('gmail')
        self.store.write('gmail',dict(data,mailbox='other@example.invalid'),expected=rev)  # From would differ
        r=self.run_auto()
        self.assertEqual((r['sent'],len(self.sent)),(0,0));self.assertEqual(self.c.delivery.list(),[])
        self.assertEqual(auto_send.pending(self.root,self.v),[])

    def test_profile_edit_invalidates_approval(self):
        self.approve()
        self.c.set_paused(True,confirmed=True)
        self.v.edit_profile_fields(self.i,{'legal_name':['Edited Fictional Person']},confirmed=True,same_subject=True,expected=self.v.get(self.i))
        self.c.set_paused(False,confirmed=True)
        r=auto_send.run_with_vault(self.root,self.v,transport=lambda *a:self.sent.append(a),refresh_google=lambda d:('f',d),now=self.now)
        self.assertEqual((r['sent'],len(self.sent)),(0,0));self.assertEqual(auto_send.pending(self.root,self.v,now=self.now),[])

    def test_tampered_or_copied_approvals_ignored(self):
        self.approve()
        p=self.root/auto_send.APPROVALS;data=json.loads(p.read_text())
        data['approvals'][0]['expires']=(self.now+timedelta(days=365)).isoformat();p.write_text(json.dumps(data))
        self.assertEqual(self.run_auto()['status'],'unavailable');self.assertEqual(self.sent,[])

    def test_pause_revocation_and_expiry(self):
        self.approve()
        enroll_key(self.root,self.secret,confirmed=True,now=self.now,backend=Fake);self._enrolled=True
        self.c.set_paused(True,confirmed=True)
        self.assertEqual(self.run_auto()['status'],'unavailable');self.assertEqual(self.sent,[])
        self.c.set_paused(False,confirmed=True)
        auto_send.revoke(self.root,self.v,confirmed=True)
        self.assertEqual(self.run_auto()['sent'],0);self.assertEqual(self.sent,[])
        self.approve()
        r=auto_send.run_with_vault(self.root,self.v,transport=lambda *a:self.sent.append(a),refresh_google=lambda d:('f',d),now=self.now+timedelta(days=31))
        self.assertEqual((r['expired'],len(self.sent)),(1,0))

    def test_grant_requires_matching_preview_and_ready_item(self):
        with self.assertRaises(ValueError):auto_send.grant(*self.args,self.e,'0'*64,confirmed=True)
        msg,digest=auto_send.preview(*self.args,self.e)
        with self.assertRaises(ValueError):auto_send.grant(*self.args,self.e,digest)
        self.c.delivery.reserve(self.i,'apollo-privacy',self.now)
        with self.assertRaises(ValueError):auto_send.preview(*self.args,self.e)

    def test_per_run_cap(self):
        self.approve()
        r=auto_send.run_with_vault(self.root,self.v,transport=lambda *a:self.sent.append(a),refresh_google=lambda d:('f',d),now=self.now,limit=0)
        self.assertEqual(self.sent,[]);self.assertEqual(len(auto_send.pending(self.root,self.v,now=self.now)),1)

if __name__=='__main__':
    unittest.main()


class InitialRequestApprovalTests(AutoSendTests):
    """Phase 1: proactive initial requests to every reviewed email route, still single-use and digest-pinned."""
    def next_day(self):
        # The ledger stamps real time, so age its rows instead of only moving the run's clock.
        with self.c.delivery.connect() as db:db.execute('UPDATE delivery SET created=?',(stamp(self.now-timedelta(days=1)),))
    def grant_all(self):
        rows=auto_send.initial_candidates(self.root,self.v,self.c.delivery,self.store,self.i)
        auto_send.grant_initial(self.root,self.v,self.c.delivery,self.store,self.i,{r['procedure_id']:r['digest'] for r in rows},confirmed=True,now=self.now)
        return rows

    def test_one_grant_per_route_across_both_paths(self):
        self.approve();self.grant_all()
        self.assertEqual(len(auto_send.pending(self.root,self.v,now=self.now)),len(auto_send.DESTINATIONS))
        self.approve()
        self.assertEqual(len(auto_send.pending(self.root,self.v,now=self.now)),len(auto_send.DESTINATIONS))
        self.assertEqual(self.run_auto()['sent'],3)

    def test_destination_and_limits(self):
        msg=self.approve()
        msg['Bcc']='test@example.invalid'
        with self.assertRaises(ValueError):auto_send._checked('apollo-privacy',msg)
        with self.assertRaises(ValueError):auto_send.run_with_vault(self.root,self.v,limit=4)

    def test_candidates_cover_unused_reviewed_routes(self):
        rows=auto_send.initial_candidates(self.root,self.v,self.c.delivery,self.store,self.i)
        from privacy_guardian.outbound import PROCEDURES
        from privacy_guardian.expanded_routes import EMAILS
        self.assertEqual([r['procedure_id'] for r in rows],list(auto_send.DESTINATIONS))
        self.assertEqual(len(rows),23)
        for pid in set(EMAILS)-set(auto_send.DESTINATIONS):
            with self.assertRaises(ValueError):auto_send._initial_message(self.v,self.store,self.i,pid,None)
        for r in rows:self.assertEqual(str(r['message']['To']),PROCEDURES[r['procedure_id']]['recipient'])

    def test_sends_each_previewed_message_once_within_cap(self):
        rows=self.grant_all()
        self.assertNotIn(b'Fictional Auto Person',(self.root/auto_send.APPROVALS).read_bytes())
        r=self.run_auto()
        self.assertEqual(r['sent'],min(len(rows),auto_send.MAX_PER_RUN))
        byto={str(r['message']['To']):r['message'] for r in rows}
        for call in self.sent:
            m=call[3];self.assertEqual(m.get_content().replace('\r\n','\n'),byto[str(m['To'])].get_content().replace('\r\n','\n'))
        # People-search sites go first, and every later run stays within the cap.
        self.assertEqual({str(c[3]['To']) for c in self.sent},{'privacy@beenverified.com','privacy@peoplelooker.com','privacy@ownerly.com'})
        # A second run on the same day shares the allowance, so it sends nothing more.
        self.assertEqual(self.run_auto()['sent'],0);self.assertEqual(len(self.sent),auto_send.MAX_PER_RUN)
        while len(self.sent)<len(rows):self.next_day();self.assertIn(self.run_auto()['sent'],range(1,auto_send.MAX_PER_RUN+1))
        self.assertEqual(sorted(x['procedure_id'] for x in self.c.delivery.list()),sorted(r['procedure_id'] for r in rows))
        # Already used routes are no longer offered and nothing is sent twice.
        self.assertEqual(auto_send.initial_candidates(self.root,self.v,self.c.delivery,self.store,self.i),[])
        self.assertEqual(self.run_auto()['sent'],0);self.assertEqual(len(self.sent),len(rows))

    def test_only_included_emails_are_sent(self):
        rows=auto_send.initial_candidates(self.root,self.v,self.c.delivery,self.store,self.i)
        pick=next(r for r in rows if r['procedure_id']=='privacy-pipl-com')
        auto_send.grant_initial(self.root,self.v,self.c.delivery,self.store,self.i,{pick['procedure_id']:pick['digest']},confirmed=True,now=self.now)
        self.assertEqual(self.run_auto()['sent'],1);self.assertEqual(self.run_auto()['sent'],0)
        self.assertEqual([str(c[3]['To']) for c in self.sent],['privacy@pipl.com'])

    def test_city_and_state_only_for_people_search(self):
        from privacy_guardian.outbound import build_request,city_state
        i=self.v.put(dict(self.attrs,addresses=['1 Example Street, Unit 2, Example City, tx 75001']),'self')
        def body(pid):return build_request(self.v,i,pid,'mail@example.invalid').get_content()
        text=body('privacy-infotracer-com')
        self.assertIn('City and state: Example City, TX',text)
        self.assertNotIn('Example Street',text);self.assertNotIn('75001',text)
        self.assertNotIn('City and state',body('privacy-clay-com'));self.assertNotIn('City and state',body('apollo-privacy'))
        self.assertNotIn('City and state',build_request(self.v,self.i,'privacy-infotracer-com','mail@example.invalid').get_content())
        for unclear in ('Example City','1 Example Street, Example City','1 Example Street, Example City, ZZ 75001','1 Example Street, 12, TX',5,[]):
            self.assertEqual(city_state({'addresses':unclear}),'',unclear)

    def test_stale_preview_or_unknown_route_refused(self):
        rows=auto_send.initial_candidates(self.root,self.v,self.c.delivery,self.store,self.i)
        with self.assertRaises(ValueError):
            auto_send.grant_initial(self.root,self.v,self.c.delivery,self.store,self.i,{rows[0]['procedure_id']:'0'*64},confirmed=True)
        with self.assertRaises(ValueError):
            auto_send.grant_initial(self.root,self.v,self.c.delivery,self.store,self.i,{'not-a-route':rows[0]['digest']},confirmed=True)
        with self.assertRaises(ValueError):
            auto_send.grant_initial(self.root,self.v,self.c.delivery,self.store,self.i,{r['procedure_id']:r['digest'] for r in rows})
        self.assertFalse((self.root/auto_send.APPROVALS).exists())

    def test_mailbox_change_drops_initial_approvals(self):
        self.grant_all()
        rev,data=self.store.read('gmail')
        self.store.write('gmail',dict(data,mailbox='other@example.invalid'),expected=rev)
        self.assertEqual(self.run_auto()['sent'],0);self.assertEqual(self.sent,[])
        self.assertEqual(auto_send.pending(self.root,self.v),[])

    def test_dashboard_uses_only_pending_approvals(self):
        from privacy_guardian import automation_dashboard as dash
        def row(now):return dash.ran(self.root,vault=self.v,now=now)[0]
        self.grant_all()
        self.assertTrue(row(self.now)['on'])
        self.assertFalse(row(self.now+auto_send.LIFETIME)['on'])
        auto_send.revoke(self.root,self.v,confirmed=True)
        self.store.disconnect('gmail')
        s=dash.summary(self.root,self.v,self.c,now=self.now,backend=Fake)
        self.assertFalse(s['ran'][0]['on']);self.assertFalse(s['ran'][0]['late'])
        self.assertEqual(s['waiting'],[])

    def test_consumed_approvals_keep_history_without_enabling_sends(self):
        from privacy_guardian import automation_dashboard as dash
        self.grant_all()
        while auto_send.pending(self.root,self.v,now=self.now):self.assertGreater(self.run_auto()['sent'],0);self.next_day()
        job=dash.ran(self.root,vault=self.v,now=self.now+timedelta(days=5))[0]
        self.assertFalse(job['on']);self.assertFalse(job['late'])
        self.assertIn('sent',job['result'])

    def test_revoke_all_clears_initial_approvals(self):
        self.grant_all()
        auto_send.revoke(self.root,self.v,confirmed=True)
        self.assertEqual(self.run_auto()['sent'],0);self.assertEqual(self.sent,[])
