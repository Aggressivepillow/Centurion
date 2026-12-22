import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from urllib.parse import urlsplit,parse_qs
from cryptography.exceptions import InvalidTag
from privacy_guardian.vault import Vault,generate_key
from privacy_guardian.registry import Broker
from privacy_guardian.exposure import ExposureLedger,search_url,launch_search,listing_url

class ExposureTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.key=generate_key();self.v=Vault(self.root/'identity.vault',self.key)
        self.attrs={'legal_name':'Synthetic Person','emails':'test@example.invalid','phones':'5555550100'}
        self.i=self.v.put(self.attrs,'self')
        self.b=Broker('test','Test','example.invalid','people_search')
        self.l=ExposureLedger(self.root/'exposures.vault',self.key)
        self.url='https://example.invalid/listing/fictional'
        self.now=datetime(2026,12,13,tzinfo=timezone.utc)
    def add(self,attrs=None):
        return self.l.add(self.v,self.i,self.b,self.url,attrs or self.attrs,attested=True,now=self.now)
    def test_search_minimum_disclosure(self):
        q=parse_qs(urlsplit(search_url(self.v,self.i,self.b)).query)['q'][0]
        self.assertEqual(q,'site:example.invalid "Synthetic Person"')
        self.assertNotIn('test@',q)
        seen=[]
        with self.assertRaises(ValueError):launch_search(self.v,self.i,self.b,opener=lambda u:seen.append(u))
        self.assertTrue(launch_search(self.v,self.i,self.b,confirmed=True,opener=lambda u:seen.append(u) or True))
        self.assertEqual(len(seen),1)
    def test_encryption_and_dedup(self):
        i=self.add()
        self.assertEqual(i,self.add())
        raw=(self.root/'exposures.vault').read_bytes()
        self.assertNotIn(b'fictional',raw);self.assertNotIn(b'Synthetic Person',raw);self.assertNotIn(b'test@example.invalid',raw)
        self.assertEqual(len(self.l.history(self.v,i)),1)
        with self.assertRaises(InvalidTag):ExposureLedger(self.root/'exposures.vault',generate_key())
    def test_recurrence_and_blocked(self):
        i=self.add()
        self.assertEqual(self.l.record(self.v,i,'explicit_absence',attested=True,now=self.now),'operator_observed_absent')
        self.assertEqual(self.l.record(self.v,i,'blocked',attested=True,now=self.now),'review_required')
        self.assertEqual(self.l.record(self.v,i,'present',attested=True,now=self.now),'observed_recurrence')
        self.assertEqual(len(self.l.history(self.v,i)),4)
        self.assertFalse(self.l.list(self.v,self.now)[0]['due'])
        self.assertTrue(self.l.list(self.v,self.now+timedelta(days=1))[0]['due'])
    def test_ambiguous_and_no_match(self):
        i=self.add({'legal_name':'Synthetic Person'})
        self.assertEqual(self.l.get(i)['state'],'identity_review_required')
        with self.assertRaises(ValueError):self.l.record(self.v,i,'explicit_absence',attested=True)
        with self.assertRaises(ValueError):self.add({'legal_name':'Other'})
    def test_authorization(self):
        i=self.add()
        self.v.revoke(self.i)
        self.assertEqual(self.l.list(self.v)[0]['state'],'authorization_unavailable')
        self.assertFalse(self.l.list(self.v)[0]['due'])
        with self.assertRaises(ValueError):self.l.target(self.v,i)
        with self.assertRaises(ValueError):self.l.record(self.v,i,'present',attested=True)
        with self.assertRaises(ValueError):search_url(self.v,self.i,self.b)
    def test_url_and_attestation(self):
        for u in ('http://example.invalid/listing','https://example.invalid.evil.invalid/listing','https://example.invalid/','https://example.invalid/listing?secret=x','https://example.invalid/listing#x'):
            with self.assertRaises(ValueError):listing_url(u,self.b)
        with self.assertRaises(ValueError):self.l.add(self.v,self.i,self.b,self.url,self.attrs)
        i=self.add()
        with self.assertRaises(ValueError):self.l.record(self.v,i,'explicit_absence')

    def test_only_reviewed_listing_parameter_is_kept(self):
        from types import SimpleNamespace as N
        from privacy_guardian.verification_transport import resolve_target
        b=N(domain='mylife.com',validate=lambda:None);page='https://www.mylife.com/site/ob/init/ps-bgc.pubview'
        good=page+'?epid=FICTIONAL-123'
        self.assertEqual(listing_url(good,b),good)
        self.assertEqual(listing_url(page+'?utm_source=x&epid=FICTIONAL-123&email=a%40example.invalid',b),good)
        for u in (page,page+'?id=1',page+'?epid=',page+'?epid=a&epid=b',page+'?epid=a%40b',page+'?epid='+'a'*129,good+'#x',
                  'https://www.mylife.com/other?epid=FICTIONAL-123','https://www.mylife.com/site/ob/init/ps-bgc.pubview/x?epid=1'):
            with self.assertRaises(ValueError,msg=u):listing_url(u,b)
        with self.assertRaises(ValueError):listing_url('https://example.invalid/site/ob/init/ps-bgc.pubview?epid=1',self.b)
        # The unattended checker requests only a path, so it must refuse rather than read the wrong page.
        with self.assertRaises(ValueError):resolve_target(good,b,('www.mylife.com',),resolver=lambda *a:self.fail())

    def test_stale_observation_refused(self):
        i=self.add()
        later=self.now+timedelta(days=1)
        self.l.record(self.v,i,'explicit_absence',attested=True,now=later)
        with self.assertRaises(ValueError):self.add()
        with self.assertRaises(ValueError):self.l.record(self.v,i,'present',attested=True,now=self.now)
        self.assertEqual(self.l.get(i)['state'],'operator_observed_absent')
    def test_partial_contact_overlap_requires_review(self):
        attrs=dict(self.attrs,emails=['test@example.invalid','other@example.invalid'])
        i=self.add(attrs)
        self.assertEqual(self.l.get(i)['state'],'identity_review_required')

    def test_recurrence_survives_uncertain_review(self):
        i=self.add()
        self.l.record(self.v,i,'explicit_absence',attested=True,now=self.now)
        self.l.record(self.v,i,'present',attested=True,now=self.now)
        later=self.now+timedelta(days=1)
        self.l.record(self.v,i,'blocked',attested=True,now=later)
        self.assertEqual(self.l.get(i)['state'],'review_required')
        self.assertTrue(self.l.get(i)['recurrence_context'])
        self.assertEqual(self.l.record(self.v,i,'present',attested=True,now=later),'observed_recurrence')
        self.l.record(self.v,i,'explicit_absence',attested=True,now=later)
        self.assertFalse(self.l.get(i)['recurrence_context'])

    def test_ordinary_exposure_not_promoted_to_recurrence(self):
        i=self.add()
        self.l.record(self.v,i,'uncertain',attested=True,now=self.now)
        self.assertEqual(self.l.record(self.v,i,'present',attested=True,now=self.now),'observed_present')
        self.assertFalse(self.l.get(i)['recurrence_context'])

    def test_recurrence_survives_ambiguous_identity_then_readd(self):
        i=self.add()
        self.l.record(self.v,i,'explicit_absence',attested=True,now=self.now)
        self.l.record(self.v,i,'present',attested=True,now=self.now)
        self.add({'legal_name':'Synthetic Person'})
        self.assertEqual(self.l.get(i)['state'],'identity_review_required')
        self.add()
        self.assertEqual(self.l.get(i)['state'],'observed_recurrence')

    def test_fresh_readd_refreshes_recurrence_but_same_timestamp_deduplicates(self):
        i=self.add()
        self.l.record(self.v,i,'explicit_absence',attested=True,now=self.now)
        self.l.record(self.v,i,'present',attested=True,now=self.now)
        before=len(self.l.history(self.v,i))
        self.add()
        self.assertEqual(len(self.l.history(self.v,i)),before)
        later=self.now+timedelta(days=2)
        self.assertEqual(self.l.add(self.v,self.i,self.b,self.url,self.attrs,attested=True,now=later),i)
        data=self.l.get(i)
        self.assertEqual(data['state'],'observed_recurrence')
        self.assertEqual(data['updated'],later.isoformat(timespec='microseconds'))
        self.assertEqual(data['next_review'],(later+timedelta(days=1)).isoformat(timespec='microseconds'))
        self.assertEqual(self.l.history(self.v,i)[-1]['outcome'],'identity_corroborated')
        self.assertEqual(len(self.l.history(self.v,i)),before+1)

    def test_literal_attestation_and_directory_binding(self):
        with self.assertRaises(ValueError):self.l.add(self.v,self.i,self.b,self.url,self.attrs,attested=1)
        i=self.add()
        with self.assertRaises(ValueError):self.l.record(self.v,i,'present',attested=1)
        with self.assertRaises(ValueError):self.l.record_excerpt(self.v,i,self.b,self.url,'Synthetic Person',attested=1)
        with self.assertRaises(ValueError):launch_search(self.v,self.i,self.b,confirmed=1,opener=lambda _:self.fail('nonliteral approval'))
        other=Vault(self.root/'other'/'identity.vault',self.key)
        with self.assertRaises(ValueError):self.l.list(other)
        with self.assertRaises(ValueError):self.l.history(other,i)
        with self.assertRaises(ValueError):self.l.target(other,i)
        with self.assertRaises(ValueError):self.l.add(other,self.i,self.b,self.url,self.attrs,attested=True)
        self.assertEqual(len(self.l.history(self.v,i)),1)

    def test_observation_parent_binding_and_backup_integrity(self):
        from privacy_guardian.backup_set import check_db
        i=self.add()
        j=self.l.add(self.v,self.i,self.b,'https://example.invalid/listing/other',self.attrs,attested=True,now=self.now)
        self.assertEqual(self.l.history(self.v,i)[0]['exposure_id'],i)
        with self.l.db() as db:
            db.execute('UPDATE observations SET exposure_id=? WHERE exposure_id=?',(j,i))
        with self.assertRaises(ValueError):self.l.history(self.v,j)
        with self.assertRaises(ValueError):check_db(self.l.path,self.key,True)

    def test_legacy_event_preserved_without_parent_binding(self):
        i=self.add()
        with self.l.db() as db:
            row=db.execute('SELECT id,payload FROM observations WHERE exposure_id=?',(i,)).fetchone()
            data=self.l.decode(row['id'],row['payload']);data.pop('exposure_id')
            db.execute('UPDATE observations SET payload=? WHERE id=?',(self.l.seal(row['id'],data),row['id']))
        self.assertNotIn('exposure_id',self.l.history(self.v,i)[0])
        self.l.record(self.v,i,'explicit_absence',attested=True,now=self.now)
        self.assertEqual(self.l.history(self.v,i)[-1]['exposure_id'],i)

    def test_pause_requires_literal_confirmation(self):
        from privacy_guardian.controls import set_paused,paused
        with self.assertRaises(ValueError):set_paused(self.root,True,confirmed=1)
        self.assertFalse(paused(self.root))
