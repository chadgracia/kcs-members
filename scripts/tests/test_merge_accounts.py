import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "ops"))
try:
    import merge_accounts as m
except ImportError:  # boto3 not installed
    m = None


@unittest.skipIf(m is None, "boto3 not installed")
class BlockerTests(unittest.TestCase):
    def test_near_empty_account_may_go(self):
        self.assertEqual(m.blockers([{"SK": "PROFILE"}, {"SK": "RSVP#x", "status": "declined"}], []), [])

    def test_anything_of_value_blocks(self):
        items = [{"SK": "PROFILE"}, {"SK": "CREDIT#x"}, {"SK": "RSVP#x", "status": "approved"}, {"SK": "EMAIL#x"}]
        self.assertEqual(m.blockers(items, [{"PK": "TORDER#x"}]), ["CREDIT", "EMAIL", "RSVP", "TORDER"])
