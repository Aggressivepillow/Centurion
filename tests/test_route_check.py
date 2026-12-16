"""Route checker classification with a fake fetcher; no network."""
import unittest
from datetime import date
from privacy_guardian.route_check import routes,classify,check,summary,site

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
        self.assertEqual(seen,[r['url'] for r in routes(date(2026,12,16))])
        self.assertTrue(all('?' not in u or 'example' not in u for u in seen))
        self.assertIn('| Procedure |',summary(results))

    def test_site(self):
        self.assertEqual(site('www.optout.example.com'),'example.com')

if __name__=='__main__':
    unittest.main()
