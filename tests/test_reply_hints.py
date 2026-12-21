import unittest
from privacy_guardian.reply_detail import category_hint, MANUAL, NEXT_STEPS
from privacy_guardian.inbox_auto import EVENTS

class Hints(unittest.TestCase):
    def test_no_new_automatic_actions(self):
        for kind, terms in MANUAL.items():
            self.assertEqual(category_hint(terms[0].upper()), kind)
            self.assertIn(kind, NEXT_STEPS)
            self.assertNotIn(kind, EVENTS)
            self.assertEqual(category_hint("> "+terms[0]), "unclassified")
        self.assertEqual(category_hint("Request completed. Please respond by Monday"), "ambiguous")
        self.assertEqual(category_hint("Confirm your request. Expires in two days"), "ambiguous")
        self.assertEqual(category_hint("If we declined your request"), "ambiguous")
