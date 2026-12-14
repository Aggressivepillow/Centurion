import unittest
from datetime import datetime,timezone
from privacy_guardian.postgres_lab import validate,Queue

class PostgresPolicyTests(unittest.TestCase):
    def test_explicit_lab_only(self):
        with self.assertRaises(ValueError):Queue('synthetic')
    def test_identifier_bounds(self):
        for bad in ('https://example.invalid','name@example.invalid','real-record','synthetic-','synthetic-'+ 'a'*101):
            with self.assertRaises(ValueError):
                validate(bad,'synthetic-broker','synthetic-case','verification',datetime.now(timezone.utc),4)
    def test_valid_and_invalid_policy(self):
        validate('synthetic-job','synthetic-broker','synthetic-case','verification',datetime.now(timezone.utc),4)
        for kind,due,attempts in [('send',datetime.now(timezone.utc),4),('verification',datetime.now(),4),('verification',datetime.now(timezone.utc),0)]:
            with self.assertRaises(ValueError):validate('synthetic-job','synthetic-broker','synthetic-case',kind,due,attempts)
