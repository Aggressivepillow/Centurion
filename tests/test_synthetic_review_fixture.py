"""Synthetic review fixture safety and locked-review compatibility."""
import tempfile
import unittest
from pathlib import Path
from privacy_guardian.monitor import write_status
from privacy_guardian.synthetic_fixture import create_review_fixture

class SyntheticReviewFixtureTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.base=Path(t.name).resolve()

    def test_fixture_feeds_locked_review_without_identity_storage(self):
        root=self.base/'PG-test-review'
        create_review_fixture(root)
        data=write_status(root)
        self.assertEqual((data['status'],data['manual_due'],data['delivery_review'],data['total']),('ok',1,1,2))
        self.assertTrue(data['external_actions_paused'])
        self.assertFalse(data['authorization_checked'])
        self.assertFalse((root/'identity.key').exists());self.assertFalse((root/'identity.vault').exists())

    def test_refuses_unsafe_roots(self):
        existing=self.base/'PG-test-existing';existing.mkdir()
        (existing/'identity.vault').write_bytes(b'x')
        for bad in (existing,self.base/'real-vault',self.base/'PG-test-',self.base/'PG-test-a b',Path('PG-test-relative'),self.base/'missing'/'PG-test-x'):
            with self.subTest(root=str(bad)):
                with self.assertRaises(ValueError):create_review_fixture(bad)
        self.assertEqual({p.name for p in existing.iterdir()},{'identity.vault'})
        self.assertFalse((self.base/'real-vault').exists())

    def test_symlink_root_refused(self):
        target=self.base/'target';target.mkdir()
        link=self.base/'PG-test-link'
        try:link.symlink_to(target,target_is_directory=True)
        except (OSError,NotImplementedError):self.skipTest('symlinks unavailable')
        with self.assertRaises(ValueError):create_review_fixture(link)
        self.assertEqual(list(target.iterdir()),[])

if __name__=='__main__':
    unittest.main()
