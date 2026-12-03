import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts", "ops"))
sys.path.insert(0, os.path.join(ROOT, "backend"))
import check_auth_config as c  # noqa: E402


class CheckAuthConfigTests(unittest.TestCase):
    def test_provider_casing(self):
        self.assertEqual(c.check_provider_casing(["Google"], {"google": "Google"}), [])
        self.assertEqual(len(c.check_provider_casing(["Google"], {})), 1)  # the 2026-12-03 bug: "google" != "Google"
        try:
            import auth_trigger
        except ImportError:  # boto3 missing
            return
        self.assertEqual(c.check_provider_casing(["Google"], auth_trigger.PROVIDERS), [])

    def test_audiences(self):
        self.assertEqual(c.check_audiences(["email", "google"], ["email", "google"]), [])
        self.assertEqual(len(c.check_audiences(["email", "google"], ["email"], {"google": "kcs-members-web-google"})), 1)

    def test_mapping(self):
        good = {"custom:google_email": "email", "custom:google_verified": "email_verified"}
        self.assertEqual(c.check_mapping(good, set(good)), [])
        bad = {"email": "email", "email_verified": "email_verified", "name": "name"}  # the original mapping
        errs = c.check_mapping(bad, set())
        self.assertTrue(any("own 'email'" in e for e in errs))
        self.assertTrue(any("custom:google_email" in e for e in errs))


if __name__ == "__main__":
    unittest.main()
