import json
import tempfile
import unittest
from pathlib import Path
from privacy_guardian.registry import Registry
from privacy_guardian.research import load,import_research,REGISTRY_SOURCE,SOURCE

class RegistryResearchLeadTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)

    def test_attributed_mit_source_with_notice(self):
        meta,rows=load(REGISTRY_SOURCE)
        self.assertEqual(meta['license'],'MIT')
        self.assertIn('Copyright (c) 2026 The fuck_data_brokers contributors',meta['license_text'])
        self.assertRegex(meta['source_commit'],r'^[0-9a-f]{40}$')
        self.assertIn(meta['source_commit'],meta['source_url'])
        self.assertGreaterEqual(len(rows),600)
        self.assertTrue(all(x.readiness()=='unverified' and not x.opt_out_url and not x.source_url for x in rows))
        self.assertEqual(len({x.domain for x in rows}),len(rows))

    def test_no_contact_data_bundled(self):
        text=REGISTRY_SOURCE.read_text(encoding='utf-8')
        body=json.loads(text)['rows']
        self.assertFalse(any('@' in cell or '://' in cell for row in body for cell in row))

    def test_only_new_hosts(self):
        primary={r[1] for r in json.loads(SOURCE.read_text(encoding='utf-8'))['rows']}
        _,rows=load(REGISTRY_SOURCE)
        self.assertFalse({x.domain for x in rows}&primary)

    def test_import_adds_both_and_is_idempotent(self):
        r=Registry(self.root/'r.db');r.seed()
        first=import_research(r)
        self.assertEqual([s['license'] for s in first['sources']],['CC BY 4.0','MIT','Mixed research notices'])
        self.assertGreaterEqual(first['coverage']['known'],2000)
        self.assertGreater(first['sources'][2]['added'],350)
        self.assertGreater(first['sources'][1]['added'],600)
        self.assertEqual(first['coverage']['live_integrations'],0)
        self.assertEqual(first['mode'],'unverified_research_only')
        self.assertEqual(import_research(r)['added'],0)
        # The additive source never duplicates a host already present (the primary directory may, by design).
        base=Registry(self.root/'base.db');base.seed();import_research(base,extra=())
        before=len(base.list())-len({b.domain for b in base.list()})
        self.assertEqual(len(r.list())-len({b.domain for b in r.list()}),before)

    def test_rejects_mit_source_without_notice(self):
        obj=json.loads(REGISTRY_SOURCE.read_text(encoding='utf-8'));obj['license_text']=''
        bad=self.root/'bad.json';bad.write_text(json.dumps(obj),encoding='utf-8')
        with self.assertRaises(ValueError):load(bad)

    def test_rejects_extra_columns(self):
        obj=json.loads(REGISTRY_SOURCE.read_text(encoding='utf-8'));obj['rows'][0]=obj['rows'][0]+['privacy@example.com']
        bad=self.root/'bad.json';bad.write_text(json.dumps(obj),encoding='utf-8')
        with self.assertRaises(ValueError):load(bad)

if __name__=='__main__':unittest.main()
