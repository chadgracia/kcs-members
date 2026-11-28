import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("TABLE_NAME", "test-table")

import lambda_function as lf  # noqa: E402


def ev(method, path, claims=None, body=None):
    e = {"rawPath": path, "requestContext": {"http": {"method": method}}}
    if claims is not None:
        e["requestContext"]["authorizer"] = {"jwt": {"claims": claims}}
    if body is not None:
        e["body"] = json.dumps(body)
    return e


CLAIMS = {"sub": "abc-123", "email": "Member@Example.com", "token_use": "id"}


class FakeStore:
    def __init__(self):
        self.profiles = {}
        self.admins = set()

    def ensure_profile(self, sub, email):
        if sub in self.profiles:
            return self.profiles[sub], False
        self.profiles[sub] = {"sub": sub, "email": email, "name": "", "telegram": "", "createdAt": "x"}
        return self.profiles[sub], True

    def update_profile(self, sub, fields):
        self.profiles[sub].update(fields)
        return self.profiles[sub]

    def is_extra_admin(self, email):
        return email in self.admins


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.fs = FakeStore()
        p = mock.patch.object(lf, "store", self.fs)
        p.start()
        self.addCleanup(p.stop)
        os.environ["ADMIN_EMAIL_HASHES"] = lf.email_hash("boss@example.com")

    def call(self, *a, **k):
        r = lf.lambda_handler(ev(*a, **k), None)
        return r["statusCode"], json.loads(r["body"])

    def test_health_public(self):
        self.assertEqual(self.call("GET", "/public/health")[0], 200)

    def test_me_requires_claims(self):
        self.assertEqual(self.call("GET", "/me")[0], 401)

    def test_me_creates_profile_lowercased(self):
        s, b = self.call("GET", "/me", CLAIMS)
        self.assertEqual(s, 200)
        self.assertTrue(b["created"])
        self.assertEqual(b["member"]["email"], "member@example.com")
        self.assertFalse(b["member"]["isAdmin"])

    def test_update_name_and_telegram(self):
        s, b = self.call("PUT", "/me", CLAIMS, {"name": " Olena\x07 ", "telegram": "olena_k"})
        self.assertEqual(s, 200)
        self.assertEqual(b["member"]["name"], "Olena")
        self.assertEqual(b["member"]["telegram"], "@olena_k")

    def test_bad_telegram(self):
        self.assertEqual(self.call("PUT", "/me", CLAIMS, {"telegram": "a b"})[0], 400)

    def test_admin_gate(self):
        self.assertEqual(self.call("GET", "/admin/ping", CLAIMS)[0], 403)
        boss = dict(CLAIMS, email="BOSS@example.com")
        self.assertEqual(self.call("GET", "/admin/ping", boss)[0], 200)
        self.fs.admins.add("member@example.com")
        self.assertEqual(self.call("GET", "/admin/ping", CLAIMS)[0], 200)

    def test_access_token_rejected(self):
        self.assertEqual(self.call("GET", "/me", dict(CLAIMS, token_use="access"))[0], 401)

    def test_unknown_route(self):
        self.assertEqual(self.call("GET", "/nope", CLAIMS)[0], 404)


if __name__ == "__main__":
    unittest.main()
