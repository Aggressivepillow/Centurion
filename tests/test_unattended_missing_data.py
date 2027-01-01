"""A scheduled run with a missing data folder exits quietly with a failure code."""
import sys
import unittest
from unittest.mock import patch

from privacy_guardian import desktop


class UnattendedMissingDataTests(unittest.TestCase):
    def test_each_scheduled_flag_exits_without_an_unhandled_error(self):
        for flag in ('--service-review-once', '--scheduled-discovery-once', '--auto-send-once', '--inbox-auto-once',
                     '--recheck-once', '--auto-forms-once', '--scheduled-backup-once', '--review-once'):
            with self.subTest(flag), patch.object(sys, 'argv', ['centurion', flag]), \
                    patch.object(desktop, 'data_root', side_effect=ValueError('fictional folder missing')), \
                    self.assertRaises(SystemExit) as stopped:
                desktop.main()
            self.assertEqual(stopped.exception.code, 2)


if __name__ == '__main__':
    unittest.main()
