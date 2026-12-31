"""Route checker classification with a fake fetcher; no network."""
import unittest
from datetime import date
from privacy_guardian.route_check import routes,classify,check,summary,site,main

class RouteCheckTests(unittest.TestCase):
    def test_routes_cover_all_procedures_https(self):
        r=routes(date(2026,12,16))
        self.assertGreaterEqual(len({x['procedure_id'] for x in r}),29)
        self.assertTrue(all(x['url'].startswith('https://') for x in r))

    def test_classification(self):
        base={'procedure_id':'x','kind':'form','url':'https://www.example.com/opt-out','reviewed':'2026-12-01','review_age_days':15}
        self.assertEqual(classify(base,200,'https://example.com/opt-out',None)['result'],'reachable')
        self.assertEqual(classify(base,404,base['url'],None)['result'],'gone')
        self.assertEqual(classify(base,200,'https://other.test/landing',None)['result'],'redirected_off_site')
        self.assertEqual(classify(base,403,base['url'],None)['result'],'blocked_by_site')
        self.assertEqual(classify(base,None,base['url'],'timeout')['result'],'unreachable')
        self.assertTrue(classify(dict(base,review_age_days=91),200,base['url'],None)['revalidation_due'])

    def test_check_uses_only_procedure_urls_and_no_personal_data(self):
        seen=[]
        def fake(url):seen.append(url);return 200,url,None
        results=check(fetcher=fake,delay=0,today=date(2026,12,16))
        expected=[r['url'] for r in routes(date(2026,12,16))]
        self.assertEqual(sorted(seen),sorted(expected))  # each page once
        self.assertEqual([r['url'] for r in results],expected)
        self.assertTrue(all('?' not in u or 'example' not in u for u in seen))
        self.assertIn('| Procedure |',summary(results))

    def test_one_site_is_never_read_twice_at_once(self):
        import threading,time
        busy=set();most=[0];clash=[];lock=threading.Lock()
        def fake(url):
            host=site(url.split('/')[2])
            with lock:
                if host in busy:clash.append(host)
                busy.add(host);most[0]=max(most[0],len(busy))
            time.sleep(.002)
            with lock:busy.discard(host)
            return 200,url,None
        check(fetcher=fake,delay=0,today=date(2026,12,16))
        self.assertEqual(clash,[]);self.assertLessEqual(most[0],4)
        def broken(url):raise RuntimeError('fake')
        with self.assertRaises(RuntimeError):check(fetcher=broken,delay=0,today=date(2026,12,16))

    def test_failing_routes_are_named_in_the_log(self):
        import contextlib,io,os,tempfile
        from unittest.mock import patch
        base={'procedure_id':'fixture','kind':'form','url':'https://www.example.com/opt-out','reviewed':'2026-12-01','review_age_days':15}
        rows=[classify(base,404,base['url'],None),classify(dict(base,procedure_id='fine'),200,base['url'],None)]
        out=io.StringIO()
        with tempfile.TemporaryDirectory() as d,patch('privacy_guardian.route_check.check',return_value=rows),contextlib.redirect_stdout(out):
            self.assertEqual(main(['--output',os.path.join(d,'r.json')]),1)
        self.assertIn('Needs review: fixture form https://www.example.com/opt-out -> gone',out.getvalue())
        self.assertNotIn('fine',out.getvalue())

    def test_site(self):
        self.assertEqual(site('www.optout.example.com'),'example.com')

if __name__=='__main__':
    unittest.main()
