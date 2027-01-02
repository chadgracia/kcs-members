"""End-to-end API tests against an in-memory DynamoDB (moto) shaped like infra/template.yml."""
import base64
import json
import re
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock
from zoneinfo import ZoneInfo

import time_machine  # test-only (deploy.yml installs it)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "backend"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

os.environ.update({"TABLE_NAME": "kcs-test", "AWS_DEFAULT_REGION": "us-east-1",
                   "AWS_ACCESS_KEY_ID": "test-key", "AWS_SECRET_ACCESS_KEY": "test-key",
                   "MEDIA_BUCKET": "site-test", "PRIVATE_BUCKET": "private-test",
                   "ACHIEVEMENTS_PATH": os.path.join(ROOT, "config", "achievements.json"),
                   "PRODUCT_MAP_PATH": os.path.join(ROOT, "data", "product_map.csv"),
                   "SETTINGS_PATH": os.path.join(ROOT, "config", "settings.json")})

import boto3  # noqa: E402
from moto import mock_aws  # noqa: E402

import build_catalog  # noqa: E402
from kcs import mailer as _mailer  # noqa: E402
REAL_SEND = _mailer.send  # before any test patches it
import lambda_function as lf  # noqa: E402
from kcs import achievements, orders, photos, rsvp, screenings, store  # noqa: E402


def typed_guest(t, m, name, note=None, sid="2026-12-06_sleuth"):
    """A request with a TYPED-IN guest name, as made before 2026-12-12 (members now bring a +1 only via the +1 link)."""
    body = {"screeningId": sid}
    if note is not None:
        body["note"] = note
    r = t.call("POST", "/me/rsvp", m, body)
    rsvp.set_note(m["sub"], sid, note or "", name)
    return r

PNG = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 200).decode()
GIF = base64.b64encode(b"GIF89a" + b"0" * 200).decode()

TODAY = "2026-11-28"
PAST = "2026-11-25_the-royal-tenenbaums"
PAST2 = "2026-11-11_the-fisher-king"
FUTURE = "2026-12-09_in-the-mood-for-love"
MEMBER = {"sub": "sub-member", "email": "Member@Example.com", "token_use": "id"}
BOSS = {"sub": "sub-boss", "email": "boss@example.com", "token_use": "id"}

# Real Squarespace export shape: 2nd+ line items have the same Order ID and EMPTY Email / Financial Status /
# Cancelled at; SKU SQ0440235 was reused for two different screenings. Names come from data/product_map.csv.
ORDERS_CSV = """Order ID,Email,Financial Status,Paid at,Lineitem quantity,Lineitem name,Lineitem price,Lineitem sku,Lineitem variant,Cancelled at
1001,member@example.com,PAID,2026-11-20,1,"Thanksgiving Eve! Royal Tenenbaums - Wednesday, November 25th",200,SQ1,,
1001,,,,2,"The Fisher King - Wednesday, November 11th",200,SQ2,,
1002,newcomer@example.com,PAID,2026-11-21,1,"Thanksgiving Eve! Royal Tenenbaums - Wednesday, November 25th",200,SQ1,,
1003,refund@example.com,refunded,2026-11-21,1,"Thanksgiving Eve! Royal Tenenbaums - Wednesday, November 25th",200,SQ1,,
1003,,,,1,"The Fisher King - Wednesday, November 11th",200,SQ2,,
1004,member@example.com,PAID,2026-11-22,1,KCS Tote Bag,300,TOTE-1,,
1005,member@example.com,PAID,2025-08-01,1,"Lord of the Rings (extended) Marathon - Saturday, August 23rd",500,SQ9,,
1006,member@example.com,PAID,2026-11-26,1,"In the Mood for Love - Wednesday, December 9th",200,SQ7,,
1007,member@example.com,PAID,2026-06-20,1,"Do the Right Thing - Wednesday, July 1st",200,SQ0440235,,
1008,member@example.com,PAID,2026-07-20,1,"High Noon - Wednesday, July 29th",200,SQ0440235,,
1009,member@example.com,PAID,2026-11-01,1,"Thanksgiving Eve! Royal Tenenbaums - Wednesday, November 25th",200,SQ1,,2026-11-02
1009,,,,1,"The Fisher King - Wednesday, November 11th",200,SQ2,,
1010,newcomer@example.com,PAID,2026-11-27,1,"It's a Wonderful Life  -  Wednesday, December 23th",200,SQ8,,
1010,,,,1,"Sex in the Soviet Union - Thursdsay, November 6th",200,SQ3,,
"""


def make_table():
    for b in ("site-test", "private-test"):
        boto3.client("s3").create_bucket(Bucket=b)
    boto3.client("dynamodb").create_table(
        TableName="kcs-test", BillingMode="PAY_PER_REQUEST",
        AttributeDefinitions=[{"AttributeName": n, "AttributeType": "S"} for n in ("PK", "SK", "GSI1PK", "GSI1SK")],
        KeySchema=[{"AttributeName": "PK", "KeyType": "HASH"}, {"AttributeName": "SK", "KeyType": "RANGE"}],
        GlobalSecondaryIndexes=[{"IndexName": "GSI1", "Projection": {"ProjectionType": "ALL"},
                                 "KeySchema": [{"AttributeName": "GSI1PK", "KeyType": "HASH"},
                                               {"AttributeName": "GSI1SK", "KeyType": "RANGE"}]}])


def _atomic_dynamo():
    """DynamoDB applies each conditional write atomically; moto checks the condition and writes in separate steps, so two test
    threads could both pass it (a false "4 of 3 seats sold", 2026-12-24). Serialise moto's writes to match the real service."""
    import functools
    import threading
    from moto.dynamodb.models import DynamoDBBackend
    lock = threading.RLock()
    for name in ("put_item", "update_item", "delete_item", "transact_write_items"):
        fn = getattr(DynamoDBBackend, name)

        def locked(self, *a, _fn=fn, **k):
            with lock:
                return _fn(self, *a, **k)
        setattr(DynamoDBBackend, name, functools.wraps(fn)(locked))


try:
    _atomic_dynamo()
except ImportError:  # moto not installed: the API tests are skipped anyway
    pass


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = build_catalog.load_rows(os.path.join(ROOT, "data", "screenings.csv"))
        cls.tmp = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        cat = build_catalog.build(rows, {})
        cands = build_catalog.load_candidates(os.path.join(ROOT, "data", "candidates.csv"))
        cands.append({"letterboxd_slug": "paris-texas", "title": "Paris, Texas", "year": "1984", "director": "Wim Wenders"})  # screened: hidden
        build_catalog.build_candidates(cat, cands, {})
        _, full = build_catalog.split_public(cat, TODAY)
        json.dump(full, cls.tmp)
        cls.tmp.close()
        os.environ["CATALOG_PATH"] = cls.tmp.name

    @classmethod
    def tearDownClass(cls):
        os.unlink(cls.tmp.name)

    def setUp(self):
        self.aws = mock_aws()
        self.aws.start()
        make_table()
        store._table = None
        store._res = None
        photos._s3 = None
        screenings.reset()
        achievements.reset()
        lf._seed_cache = None
        lf._ratings_cache["data"] = None
        lf._elig_cache["data"] = None
        lf._flag_cache["data"] = None
        lf._board_cache.clear()
        lf._twin_cache.clear()
        lf._pid_cache["data"] = None
        lf._holders_cache["data"] = None
        lf._cand_cache["data"] = None
        lf._owner_cache["data"] = None
        p = mock.patch.object(screenings, "today_kyiv", return_value=TODAY)
        p.start()
        self.addCleanup(p.stop)
        # The whole clock lives in the test world: TODAY at noon in Kyiv (time.time(), datetime.now(), every now_kyiv()).
        # Fixtures use fixed dates (FUTURE = 2026-12-09, poll closes 2026-12-05): with the real clock they turned into the
        # past and the nightly deploy failed (2026-12-06, KeyError 'id' from a 400 bad_closes).
        clock = time_machine.travel(datetime(*map(int, TODAY.split("-")), 12, 0, tzinfo=ZoneInfo("Europe/Kyiv")), tick=True)
        clock.start()
        self.addCleanup(clock.stop)
        # Most tests exercise members WITH ticket history (instant "I was there"); test_request_credit stops this patch.
        self.ticket_history = mock.patch.object(store, "has_ticket_history", return_value=True)
        self.ticket_history.start()
        self.addCleanup(self.ticket_history.stop)
        # Eligibility tests use a threshold of 3 (the mechanism); test_one_screening_is_enough stops this and uses the real setting.
        self.vote_min = mock.patch.object(lf, "vote_min", return_value=3)
        self.vote_min.start()
        self.addCleanup(self.vote_min.stop)
        # Club emails (2026-12-12) are on for fixture members; test_club_emails_gate stops this patch.
        self.club = mock.patch.object(lf, "club_status", return_value="ok")
        self.club.start()
        self.addCleanup(self.club.stop)
        os.environ["ADMIN_EMAIL_HASHES"] = lf.email_hash("boss@example.com")

    def tearDown(self):
        self.aws.stop()
        store._table = None
        store._res = None

    def call(self, method, path, claims=None, body=None, query=None):
        e = {"rawPath": path, "requestContext": {"http": {"method": method}}}
        if claims is not None:
            e["requestContext"]["authorizer"] = {"jwt": {"claims": claims}}
        if body is not None:
            e["body"] = json.dumps(body)
        if query:
            e["queryStringParameters"] = query
        r = lf.lambda_handler(e, None)
        return r["statusCode"], json.loads(r["body"])

    # ---- members ----
    def test_pmap_threads_never_share_a_dynamodb_resource(self):
        from boto3.dynamodb.conditions import Key
        for i in range(40):
            store.table().put_item(Item={"PK": f"P#{i}", "SK": "A", "v": i})

        def one(i):
            got = [int(store._query_all(KeyConditionExpression=Key("PK").eq(f"P#{i}") & Key("SK").eq("A"))[0]["v"]) for _ in range(8)]
            return set(got), id(store.table())
        main = id(store.table())
        out = lf.pmap(one, range(40))
        self.assertEqual([o[0] for o in out], [{i} for i in range(40)])  # right rows, in order
        self.assertNotIn(main, {o[1] for o in out})
        self.assertEqual(id(store.table()), main)
        self.assertEqual(lf.pmap(lambda x: x * 2, [4]), [8])

    def test_gmail_dot_spellings_are_one_member(self):
        # Squarespace bought as emmet.green@, signed up as emmetgreen@ (and the reverse): same Gmail inbox, same member.
        sid = "2026-05-06_wings-of-desire"
        store.add_pending("Emmet.Green@gmail.com", sid, "sq9", 0, 1, "Wings of Desire")
        u = {"sub": "sub-emmet", "email": "emmetgreen@gmail.com", "token_use": "id"}
        self.call("GET", "/me", u)
        self.assertEqual(store.credit_total(store.credits("sub-emmet")), 1)
        self.assertEqual(store.pending_count(), 0)
        v = {"sub": "sub-ann", "email": "ann.lee@gmail.com", "token_use": "id"}
        self.call("GET", "/me", v)
        self.assertEqual(store.member_by_email("annlee+kcs@gmail.com")["sub"], "sub-ann")
        self.assertEqual(store.member_by_email("ANN.LEE@gmail.com")["sub"], "sub-ann")

    def test_health_and_auth(self):
        self.assertEqual(self.call("GET", "/public/health")[0], 200)
        self.assertEqual(self.call("GET", "/me")[0], 401)
        self.assertEqual(self.call("GET", "/me", dict(MEMBER, token_use="access"))[0], 401)
        self.assertEqual(self.call("GET", "/nope", MEMBER)[0], 404)

    def test_me_profile_and_badge(self):
        s, b = self.call("GET", "/me", MEMBER)
        self.assertEqual(s, 200)
        self.assertTrue(b["created"])
        self.assertEqual(b["member"]["email"], "member@example.com")
        self.assertEqual(b["credits"]["total"], 0)
        self.assertIsNone(b["credits"]["tier"])
        self.assertEqual(b["credits"]["next"]["en"], "Newcomer")
        s, b = self.call("PUT", "/me", MEMBER, {"name": " Olena\x07 ", "telegram": "olena_k"})
        self.assertEqual((b["member"]["name"], b["member"]["telegram"]), ("Olena", "@olena_k"))
        self.assertEqual(self.call("PUT", "/me", MEMBER, {"telegram": "a b"})[0], 400)
        self.assertEqual(self.call("PUT", "/me", MEMBER, {"name": "   "})[1]["error"], "name_required")
        # Telegram normalisation: @, t.me links and capitals -> one canonical handle (shown with @)
        for raw in ("@Olena_K", "https://t.me/Olena_K", "t.me/olena_k?start=1", "  telegram.me/@OLENA_K/ ", "OLENA_K"):
            self.assertEqual(self.call("PUT", "/me", MEMBER, {"telegram": raw})[1]["member"]["telegram"], "@olena_k", raw)
        for bad in ("ab", "1abcde", "https://t.me/", "olena k", "x" * 40):
            self.assertEqual(self.call("PUT", "/me", MEMBER, {"telegram": bad})[1]["error"], "bad_telegram", bad)
        self.assertEqual(self.call("PUT", "/me", MEMBER, {"telegram": ""})[1]["member"]["telegram"], "")
        self.call("PUT", "/me", MEMBER, {"telegram": "olena_k"})
        self.assertEqual(self.call("GET", "/admin/overview", BOSS)[1]["members"][0]["telegram"], "@olena_k")

    def test_honor_claims(self):
        s, b = self.call("POST", "/me/claims", MEMBER, {"screeningId": PAST})
        self.assertEqual((s, b["result"], b["credits"]["total"]), (200, "ok", 1))
        self.assertEqual(b["credits"]["tier"]["en"], "Newcomer")
        self.assertEqual(b["credits"]["attended"][0]["slug"], "the-royal-tenenbaums")
        self.assertEqual(self.call("POST", "/me/claims", MEMBER, {"screeningId": PAST})[1]["result"], "exists")
        self.assertEqual(self.call("POST", "/me/claims", MEMBER, {"screeningId": FUTURE})[1]["error"], "not_past")
        self.assertEqual(self.call("POST", "/me/claims", MEMBER, {"screeningId": "nope"})[1]["error"], "bad_screening")
        s, b = self.call("POST", "/me/claims", MEMBER, {"screeningId": PAST, "attended": False})
        self.assertEqual(b["credits"]["total"], 0)

    # ---- admin ----
    def test_admin_gate_and_admins(self):
        self.assertEqual(self.call("GET", "/admin/overview", MEMBER)[0], 403)
        self.assertEqual(self.call("GET", "/admin/overview", dict(BOSS, email="BOSS@example.com"))[0], 200)
        s, b = self.call("POST", "/admin/admins", BOSS, {"email": "Member@Example.com"})
        self.assertEqual(b["extra"], ["member@example.com"])
        self.assertEqual(self.call("GET", "/admin/overview", MEMBER)[0], 200)
        self.call("POST", "/admin/admins", BOSS, {"email": "member@example.com", "action": "remove"})
        self.assertEqual(self.call("GET", "/admin/overview", MEMBER)[0], 403)

    def test_badges_config(self):
        s, b = self.call("PUT", "/admin/badges", BOSS, {"tiers": [{"min": 2, "en": "Two", "uk": "Два"}, {"min": 1, "en": "One"}]})
        self.assertEqual([t["min"] for t in b["tiers"]], [1, 2])
        self.assertEqual(self.call("PUT", "/admin/badges", BOSS, {"tiers": [{"min": 1, "en": "A"}, {"min": 1, "en": "B"}]})[0], 400)
        self.assertEqual(self.call("PUT", "/admin/badges", BOSS, {"tiers": [{"min": 0, "en": "A"}]})[0], 400)
        self.call("GET", "/me", MEMBER)
        self.call("POST", "/me/claims", MEMBER, {"screeningId": PAST})
        self.call("POST", "/me/claims", MEMBER, {"screeningId": PAST2})
        self.assertEqual(self.call("GET", "/me", MEMBER)[1]["credits"]["tier"]["en"], "Two")

    def test_manual_credits(self):
        self.call("GET", "/me", MEMBER)
        self.assertEqual(self.call("POST", "/admin/credits", BOSS, {"sub": "sub-member", "n": 4, "note": "pre-2024"})[0], 200)
        self.assertEqual(self.call("POST", "/admin/credits", BOSS, {"sub": "sub-member", "n": 0})[0], 400)
        self.assertEqual(self.call("POST", "/admin/credits", BOSS, {"sub": "ghost", "n": 1})[0], 404)
        s, b = self.call("GET", "/admin/member", BOSS, query={"sub": "sub-member"})
        self.assertEqual((b["summary"]["total"], b["credits"][0]["note"], b["credits"][0]["by"]), (4, "pre-2024", "boss@example.com"))
        self.call("POST", "/admin/credits/delete", BOSS, {"sub": "sub-member", "sk": b["credits"][0]["sk"]})
        self.assertEqual(self.call("GET", "/me", MEMBER)[1]["credits"]["total"], 0)
        ov = self.call("GET", "/admin/overview", BOSS)[1]
        self.assertEqual(ov["members"][0]["email"], "member@example.com")

    def test_orders_import_flow(self):
        self.call("GET", "/me", MEMBER)  # member is registered; newcomer@ is not yet
        self.call("POST", "/me/claims", MEMBER, {"screeningId": PAST})  # honor claim, superseded by the ticket
        s, pv = self.call("POST", "/admin/orders/preview", BOSS, {"csv": ORDERS_CSV})
        self.assertEqual(s, 200)
        # 1003 refunded and 1009 cancelled: their continuation rows inherit that from the order's first row
        self.assertEqual(pv["counts"], {"lines": 14, "new": 10, "already": 0, "refunded": 4, "no_email": 0})
        by = {p["label"]: p for p in pv["products"]}
        # mapped by exact name (seeded from data/product_map.csv), never by the reused SKU
        self.assertEqual(by["Do the Right Thing - Wednesday, July 1st"]["screeningId"], "2026-07-01_do-the-right-thing")
        self.assertEqual(by["High Noon - Wednesday, July 29th"]["screeningId"], "2026-07-29_high-noon")
        self.assertEqual(by["Lord of the Rings (extended) Marathon - Saturday, August 23rd"]["screeningId"], "date:2025-11-29")
        self.assertEqual(by["It's a Wonderful Life - Wednesday, December 23th"]["screeningId"][:10], "2026-12-23")  # quotes/spaces normalised
        self.assertEqual(by["Sex in the Soviet Union - Thursdsay, November 6th"]["screeningId"][:10], "2025-11-06")
        self.assertEqual(by["KCS Tote Bag"]["screeningId"], "")
        r = self.call("POST", "/admin/orders/import", BOSS, {"csv": ORDERS_CSV})[1]["result"]
        self.assertEqual((r["credited"], r["held"], r["unmapped"], r["refunded"], r["tickets"], r["members"]), (6, 3, 1, 4, 10, 1))
        me = self.call("GET", "/me", MEMBER)[1]["credits"]
        # Tenenbaums + Fisher King (2 tickets, once) + 3 LOTR films + Do the Right Thing + High Noon; Dec 9 is held
        self.assertEqual(me["total"], 7)
        sids = {a["screeningId"] for a in me["attended"]}
        self.assertNotIn(FUTURE, sids)
        self.assertEqual(len([x for x in sids if x.startswith("2025-11-29_")]), 3)
        self.assertEqual(self.call("POST", "/me/claims", MEMBER, {"screeningId": PAST})[1]["result"], "ticket")
        # map the tote to ignore; re-upload is idempotent
        self.assertEqual(self.call("PUT", "/admin/product-map", BOSS, {"items": [{"key": by["KCS Tote Bag"]["key"], "screeningId": "-"}]})[0], 200)
        self.assertEqual(self.call("PUT", "/admin/product-map", BOSS, {"items": [{"key": "name:x", "screeningId": "bogus"}]})[0], 400)
        self.assertEqual(self.call("PUT", "/admin/product-map", BOSS, {"items": [{"key": "name:x", "screeningId": "date:2025-01-01"}]})[0], 400)
        r = self.call("POST", "/admin/orders/import", BOSS, {"csv": ORDERS_CSV})[1]["result"]
        self.assertEqual((r["credited"], r["held"], r["duplicates"], r["ignored"]), (0, 0, 9, 1))
        self.assertEqual(self.call("GET", "/me", MEMBER)[1]["credits"]["total"], 7)
        # held credits land when that email registers (Wonderful Life is still upcoming)
        newbie = {"sub": "sub-new", "email": "Newcomer@example.com", "token_use": "id"}
        self.assertEqual(self.call("GET", "/me", newbie)[1]["credits"]["total"], 2)
        self.assertEqual(self.call("GET", "/admin/overview", BOSS)[1]["pending"], 0)
        # once the dates pass, the upcoming tickets count
        with mock.patch.object(screenings, "today_kyiv", return_value="2026-12-24"):
            self.assertEqual(self.call("GET", "/me", MEMBER)[1]["credits"]["total"], 8)
            self.assertEqual(self.call("GET", "/me", newbie)[1]["credits"]["total"], 3)

    def make_eligible(self, claims, n=3):
        """Admin-grant attendance at n past (non-special) screenings so the member may heart / vote."""
        self.call("GET", "/me", claims)
        past = [s["id"] for s in screenings.all_screenings() if s["date"] < TODAY and s.get("event") != "special"][:n]
        self.call("POST", "/admin/attendance", BOSS, {"sub": claims["sub"], "grant": past})

    def import_all(self, csv_text, claims=BOSS):
        """Drive the chunked import the way the browser does; returns summed results and the number of requests."""
        tot, start, calls = {}, 0, 0
        while start is not None:
            s, b = self.call("POST", "/admin/orders/import", claims, {"csv": csv_text, "start": start})
            self.assertEqual(s, 200)
            for k, v in b["result"].items():
                tot[k] = tot.get(k, 0) + v
            start, calls = b["next"], calls + 1
        return tot, calls

    def test_large_import_chunked_and_idempotent(self):
        names = ["Thanksgiving Eve! Royal Tenenbaums - Wednesday, November 25th", "The Fisher King - Wednesday, November 11th",
                 "Lord of the Rings (extended) Marathon - Saturday, November 29th", "In the Mood for Love - Wednesday, December 9th"]

        def export(base, who):
            """~1,600 line items in the real shape: 2nd+ items on continuation rows with empty Email / status, reused SKU."""
            rows, oid, n, lotr = ["Order ID,Email,Financial Status,Paid at,Lineitem quantity,Lineitem name,Lineitem sku,Cancelled at"], base, 0, 0
            while n < 1600:
                oid += 1
                for k in range(1 + oid % 3):
                    name = names[(oid + k) % 4]
                    rows.append(f'{oid},{"%s%d@example.com" % (who, oid % 400) if k == 0 else ""},{"PAID" if k == 0 else ""},,1,"{name}",SQ0440235,')
                    n += 1
                    lotr += "Lord of the Rings" in name
            return "\n".join(rows) + "\n", n, lotr

        big, lines, lotr = export(5000, "buyer")
        self.assertGreaterEqual(lines, 1600)
        pv = self.call("POST", "/admin/orders/preview", BOSS, {"csv": big})[1]["counts"]
        self.assertEqual((pv["lines"], pv["new"]), (lines, lines))
        # a zero time budget forces one block per request: the browser keeps calling with start=next
        with mock.patch.object(lf, "IMPORT_BLOCK", 250), mock.patch.object(lf, "IMPORT_BUDGET_S", 0.0):
            tot, calls = self.import_all(big)
        self.assertEqual(calls, -(-lines // 250))
        self.assertEqual((tot["held"], tot["tickets"]), (lines, lines))
        self.assertEqual(self.call("POST", "/admin/orders/preview", BOSS, {"csv": big})[1]["counts"]["already"], lines)
        pending = lines + 2 * lotr  # a LOTR ticket = 3 screenings
        self.assertEqual(self.call("GET", "/admin/overview", BOSS)[1]["pending"], pending)
        # re-run: nothing new, nothing doubled
        tot, _ = self.import_all(big)
        self.assertEqual((tot["held"], tot["duplicates"]), (0, lines))
        self.assertEqual(self.call("GET", "/admin/overview", BOSS)[1]["pending"], pending)

        # interrupted after the credits but before the markers (a timeout): re-import completes it with no doubles
        other, n2, lotr2 = export(20000, "other")
        real = store.write_import_block

        def crash(writes, markers):
            real(writes, [])
            raise TimeoutError("simulated Lambda timeout")
        with mock.patch.object(store, "write_import_block", side_effect=crash):
            self.assertEqual(self.call("POST", "/admin/orders/import", BOSS, {"csv": other, "start": 0})[0], 500)
        tot, _ = self.import_all(other)
        self.assertEqual((tot["held"], tot["duplicates"]), (n2, 0))
        self.assertEqual(self.call("GET", "/admin/overview", BOSS)[1]["pending"], pending + n2 + 2 * lotr2)

        # default settings: a real-size file goes through in a few requests
        third, n3, _ = export(40000, "third")
        tot, calls = self.import_all(third)
        self.assertEqual(tot["held"], n3)
        self.assertLessEqual(calls, 3)

    def test_member_ratings(self):
        TT = "the-royal-tenenbaums"
        self.assertEqual(self.call("POST", "/me/rating", MEMBER, {"slug": TT, "rating": 4})[1]["error"], "not_attended")
        self.call("POST", "/me/seen", MEMBER, {"slug": TT})
        self.assertEqual(self.call("POST", "/me/rating", MEMBER, {"slug": TT, "rating": 4})[0], 403)  # seen elsewhere doesn't qualify
        self.call("POST", "/me/claims", MEMBER, {"screeningId": PAST})
        for bad in (0, 0.25, 5.5, "4", True, 4.3):
            self.assertEqual(self.call("POST", "/me/rating", MEMBER, {"slug": TT, "rating": bad})[1]["error"], "bad_rating", bad)
        before = self.call("GET", "/me", MEMBER)[1]
        r = self.call("POST", "/me/rating", MEMBER, {"slug": TT, "rating": 4.5})[1]
        self.assertEqual(r["credits"]["myRatings"], {TT: 4.5})
        self.assertEqual(r["credits"]["total"], before["credits"]["total"])  # never a credit
        r = self.call("POST", "/me/rating", MEMBER, {"slug": TT, "rating": 3.5})[1]  # editable, still one rating
        self.assertEqual(r["credits"]["myRatings"], {TT: 3.5})
        # averages only with 3+ ratings, never individual ones
        self.assertEqual(self.call("GET", "/public/ratings")[1]["ratings"], {})
        for i, v in enumerate((5, 4)):
            who = {"sub": f"sub-r{i}", "email": f"r{i}@example.com", "token_use": "id"}
            self.call("POST", "/me/claims", who, {"screeningId": PAST})
            self.assertEqual(self.call("POST", "/me/rating", who, {"slug": TT, "rating": v})[0], 200)
        pub = self.call("GET", "/public/ratings")[1]
        self.assertEqual(pub, {"ratings": {TT: {"avg": 4.2, "n": 3}}})
        self.assertNotIn("sub-r0", json.dumps(pub))
        # remove
        r = self.call("POST", "/me/rating", MEMBER, {"slug": TT, "rating": None})[1]
        self.assertEqual(r["credits"]["myRatings"], {})
        self.assertEqual(self.call("GET", "/public/ratings")[1]["ratings"], {})
        self.assertEqual(len(self.call("GET", "/admin/overview", BOSS)[1]["members"]), 3)

    def test_critic_achievement(self):
        past = [s for s in screenings.all_screenings() if s["date"] < TODAY and s.get("event") != "special"]
        slugs = []
        for s in past:
            if s["slug"] not in slugs:
                self.call("POST", "/me/claims", MEMBER, {"screeningId": s["id"]})
                slugs.append(s["slug"])
            if len(slugs) == 10:
                break
        for i, slug in enumerate(slugs):
            r = self.call("POST", "/me/rating", MEMBER, {"slug": slug, "rating": 3})[1]
            critic = next(a for a in r["achievements"]["items"] if a["id"] == "critic")
            self.assertEqual((critic["value"], critic["earned"]), (i + 1, i == 9))

    def test_link_email(self):
        self.call("GET", "/me", MEMBER)
        csv_text = ("Order ID,Email,Financial Status,Lineitem quantity,Lineitem name\n"
                    '7001,other.address@example.com,PAID,1,"Thanksgiving Eve! Royal Tenenbaums - Wednesday, November 25th"\n'
                    '7002,third@example.com,PAID,1,"The Fisher King - Wednesday, November 11th"\n')
        self.import_all(csv_text)  # both held: nobody owns these addresses yet
        self.assertEqual(self.call("GET", "/me", MEMBER)[1]["credits"]["total"], 0)
        self.assertEqual(self.call("POST", "/admin/member/emails", MEMBER, {"sub": "sub-member", "email": "x@example.com"})[0], 403)
        self.assertEqual(self.call("POST", "/admin/member/emails", BOSS, {"sub": "sub-member", "email": "nope"})[1]["error"], "bad_email")
        r = self.call("POST", "/admin/member/emails", BOSS, {"sub": "sub-member", "email": " Other.Address@example.com "})[1]
        self.assertEqual(r["emails"], ["other.address@example.com"])
        self.assertEqual(self.call("GET", "/me", MEMBER)[1]["credits"]["total"], 1)  # held credit attached
        # later tickets for the linked address go straight to the member
        self.import_all(csv_text.replace("7001", "7003"))
        self.assertEqual(self.call("GET", "/me", MEMBER)[1]["credits"]["total"], 1)  # same screening: counts once
        me = self.call("GET", "/me", MEMBER)[1]["credits"]["attended"]
        self.assertEqual(sorted(me[0]["sources"]), ["ticket"])
        # an address owned by another member can't be linked
        self.call("GET", "/me", BOSS)
        self.assertEqual(self.call("POST", "/admin/member/emails", BOSS, {"sub": "sub-member", "email": "boss@example.com"})[0], 409)
        self.assertEqual(self.call("GET", "/admin/member", BOSS, query={"sub": "sub-member"})[1]["emails"], ["other.address@example.com"])
        r = self.call("POST", "/admin/member/emails", BOSS, {"sub": "sub-member", "email": "other.address@example.com", "action": "remove"})[1]
        self.assertEqual(r["emails"], [])

    def test_candidates_wants_and_polls(self):
        cands = screenings.catalog()["candidates"]
        self.assertEqual(len(cands), 974)  # The Breakfast Club + Ferris Bueller left for the 2027-05-16 double feature (2026-12-29); The Gold Rush left when scheduled (2026-12-29); The Thin Man left when scheduled (2026-12-25); Lawrence of Arabia, Kind Hearts and Coronets, Fitzcarraldo left when scheduled (2026-12-17); A Woman Under the Influence left (screened 2024-08-28); Sleuth + the Jan-Feb 2027 films left when scheduled; Dog Day Afternoon added back (never screened); Jazz Singer, Sunrise, The General left for the Oct 2027 1927 month
        for slug in ("sleuth", "metropolis", "persona", "koyaanisqatsi", "the-discreet-charm-of-the-bourgeoisie"):
            self.assertNotIn(slug, cands)
        self.assertNotIn("sleuth", cands)
        self.assertNotIn("paris-texas", cands)  # screened -> hidden automatically
        self.assertEqual(self.call("POST", "/me/want", MEMBER, {"slug": "paris-texas"})[1]["error"], "not_candidate")
        other = {"sub": "sub-o", "email": "o@example.com", "token_use": "id"}
        self.make_eligible(MEMBER)
        self.make_eligible(other)
        self.assertEqual(self.call("POST", "/me/want", MEMBER, {"slug": "tokyo-story"})[1], {"myWants": ["tokyo-story"]})  # no count for members
        self.call("POST", "/me/want", other, {"slug": "tokyo-story"})
        self.call("POST", "/me/want", other, {"slug": "la-strada"})
        self.assertEqual(self.call("GET", "/public/wants")[0], 404)  # counts are the owner's only (2026-12-28)
        self.assertNotIn("wants", self.call("GET", "/public/future")[1])
        self.assertNotIn("wants", self.call("GET", "/me/future-credits", MEMBER)[1])
        self.assertEqual(self.call("GET", "/me/future-credits", BOSS)[1]["wants"], {"tokyo-story": 2, "la-strada": 1})
        self.call("POST", "/me/want", other, {"slug": "la-strada", "want": False})
        self.assertEqual(self.call("GET", "/me", MEMBER)[1]["credits"]["myWants"], ["tokyo-story"])
        w = self.call("GET", "/admin/candidates", BOSS)[1]["wanted"]
        self.assertEqual((w[0]["slug"], w[0]["n"]), ("tokyo-story", 2))
        self.assertEqual(self.call("GET", "/admin/candidates", MEMBER)[0], 403)
        # polls
        opts = ["tokyo-story", "la-strada", "sunset-boulevard"]
        for bad in ({"options": opts[:2], "closes": "2026-12-05"}, {"options": opts + ["paris-texas"], "closes": "2026-12-05"},
                    {"options": opts, "closes": "2026-11-01"}):
            self.assertEqual(self.call("POST", "/admin/polls", BOSS, bad)[0], 400)
        pid = self.call("POST", "/admin/polls", BOSS, {"options": opts, "closes": "2026-12-05"})[1]["id"]
        pv = self.call("GET", "/me/polls", MEMBER)[1]["open"]
        self.assertEqual((pv["id"], pv["myVote"]), (pid, None))
        self.assertNotIn("results", pv)  # no results before voting
        self.assertEqual(self.call("POST", "/me/vote", MEMBER, {"pollId": pid, "slug": "bicycle-thieves"})[1]["error"], "bad_option")
        r = self.call("POST", "/me/vote", MEMBER, {"pollId": pid, "slug": "tokyo-story"})[1]["poll"]
        self.assertEqual(r["myVote"], "tokyo-story")
        self.assertNotIn("results", r)  # hidden from members until the poll closes, even after voting
        r = self.call("POST", "/me/vote", MEMBER, {"pollId": pid, "slug": "la-strada"})[1]["poll"]  # changeable
        self.assertEqual((r["myVote"], "results" in r), ("la-strada", False))
        adm = self.call("GET", "/admin/candidates", BOSS)[1]["polls"][0]  # admins always see the counts
        self.assertEqual((adm["results"]["tokyo-story"], adm["results"]["la-strada"], adm["total"]), (0, 1, 1))
        self.call("POST", "/me/vote", other, {"pollId": pid, "slug": "la-strada"})
        with mock.patch.object(screenings, "today_kyiv", return_value="2026-12-06"), \
                mock.patch.object(lf.tickets, "now_kyiv", return_value="2026-12-06T00:00"):
            self.assertEqual(self.call("POST", "/me/vote", MEMBER, {"pollId": pid, "slug": "tokyo-story"})[1]["error"], "poll_closed")
            b = self.call("GET", "/me/polls", {"sub": "sub-x", "email": "x@example.com", "token_use": "id"})[1]
            self.assertIsNone(b["open"])
            self.assertEqual((b["closed"]["results"]["la-strada"], b["closed"]["total"]), (2, 2))  # results after close
        self.assertEqual(self.call("GET", "/admin/candidates", BOSS)[1]["polls"][0]["total"], 2)

    def test_reviews(self):
        TT = "the-royal-tenenbaums"
        self.assertEqual(self.call("POST", "/me/review", MEMBER, {"slug": TT, "text": "Great"})[1]["error"], "rate_first")
        self.call("POST", "/me/claims", MEMBER, {"screeningId": PAST})
        self.call("PUT", "/me", MEMBER, {"name": "Olena"})
        self.call("POST", "/me/rating", MEMBER, {"slug": TT, "rating": 4})
        self.assertEqual(self.call("POST", "/me/review", MEMBER, {"slug": TT, "text": "x" * 281})[1]["error"], "too_long")
        r = self.call("POST", "/me/review", MEMBER, {"slug": TT, "text": "  Funny\nand sad.  "})[1]
        self.assertEqual(r["myReviews"], {TT: {"text": "Funny and sad.", "hidden": False}})
        self.call("POST", "/me/rating", MEMBER, {"slug": TT, "rating": 4.5})  # re-rating keeps the review
        other = {"sub": "sub-o", "email": "o@example.com", "token_use": "id"}
        rv = self.call("GET", "/me/reviews", other, query={"slug": TT})[1]["reviews"]
        self.assertEqual([(x["name"], x["text"], x["mine"]) for x in rv], [("Olena", "Funny and sad.", False)])
        self.assertNotIn("rating", rv[0])  # individual star values stay private
        self.assertNotIn("sub", rv[0])
        self.assertEqual(self.call("GET", "/me/reviews", None, query={"slug": TT})[0], 401)
        # admin hides it: others no longer see it, admin sees it flagged, the author still sees their own
        self.assertEqual(self.call("POST", "/admin/reviews/hide", other, {"sub": "sub-member", "slug": TT})[0], 403)
        self.assertEqual(self.call("POST", "/admin/reviews/hide", BOSS, {"sub": "sub-member", "slug": TT})[0], 200)
        self.assertEqual(self.call("GET", "/me/reviews", other, query={"slug": TT})[1]["reviews"], [])
        adm = self.call("GET", "/me/reviews", BOSS, query={"slug": TT})[1]["reviews"]
        self.assertEqual((adm[0]["hidden"], adm[0]["sub"]), (True, "sub-member"))
        self.assertTrue(self.call("GET", "/me/reviews", MEMBER, query={"slug": TT})[1]["reviews"][0]["hidden"])
        # author deletes it
        self.assertEqual(self.call("POST", "/me/review", MEMBER, {"slug": TT, "text": ""})[1]["myReviews"], {})
        self.assertEqual(self.call("GET", "/me/reviews", BOSS, query={"slug": TT})[1]["reviews"], [])

    def test_discussion(self):
        TT = "the-royal-tenenbaums"
        other = {"sub": "sub-o", "email": "o@example.com", "token_use": "id"}
        third = {"sub": "sub-t", "email": "t@example.com", "token_use": "id"}
        # signed out: nothing; unknown / upcoming-only films refused
        self.assertEqual(self.call("GET", "/me/discussion", None, query={"slug": TT})[0], 401)
        self.assertEqual(self.call("GET", "/me/discussion", other, query={"slug": "no-such-film"})[1]["error"], "bad_film")
        # any signed-in member can post, attended or not (Chad 2026-12-10)
        r = self.call("GET", "/me/discussion", other, query={"slug": TT})[1]
        self.assertEqual((r["posts"], r["canPost"]), ([], True))
        hid = self.call("POST", "/me/discussion", BOSS, {"slug": TT, "text": "Notes: https://example.com/x?a=1&b=2"})[1]["id"]
        self.call("PUT", "/me", MEMBER, {"name": "Olena"})
        self.assertTrue(self.call("GET", "/me/discussion", MEMBER, query={"slug": TT})[1]["canPost"])
        self.assertEqual(self.call("POST", "/me/discussion", MEMBER, {"slug": TT, "text": "   "})[1]["error"], "empty")
        self.assertEqual(self.call("POST", "/me/discussion", MEMBER, {"slug": TT, "text": "x" * 4001})[1]["error"], "too_long")
        mid = self.call("POST", "/me/discussion", MEMBER, {"slug": TT, "text": "<script>alert(1)</script>\r\n\n\n\nok"})[1]["id"]
        rid = self.call("POST", "/me/discussion", MEMBER, {"slug": TT, "text": "Agreed", "parentId": hid})[1]["id"]
        # reply depth = 1
        self.assertEqual(self.call("POST", "/me/discussion", MEMBER, {"slug": TT, "text": "x", "parentId": rid})[1]["error"], "bad_parent")
        # pin the host notes
        self.assertEqual(self.call("POST", "/admin/discussion", MEMBER, {"slug": TT, "id": hid, "action": "pin"})[0], 403)
        self.assertEqual(self.call("POST", "/admin/discussion", BOSS, {"slug": TT, "id": hid, "action": "pin"})[0], 200)
        self.assertEqual(self.call("POST", "/admin/discussion", BOSS, {"slug": TT, "id": rid, "action": "pin"})[1]["error"], "cant_pin")
        posts = self.call("GET", "/me/discussion", other, query={"slug": TT})[1]["posts"]
        self.assertEqual([p["id"] for p in posts], [hid, mid])  # pinned first, then oldest first
        self.assertTrue(posts[0]["pinned"] and posts[0]["host"])
        self.assertEqual([x["id"] for x in posts[0]["replies"]], [rid])
        self.assertEqual(posts[1]["text"], "<script>alert(1)</script>\n\nok")  # stored as text; the browser escapes it
        self.assertEqual(posts[1]["name"], "Olena")
        for k in ("sub", "email", "rating", "telegram"):
            self.assertNotIn(k, posts[1])
        # hide: others don't see it, author + admin do
        self.call("POST", "/admin/discussion", BOSS, {"slug": TT, "id": mid, "action": "hide"})
        self.assertEqual([p["id"] for p in self.call("GET", "/me/discussion", other, query={"slug": TT})[1]["posts"]], [hid])
        mine = self.call("GET", "/me/discussion", MEMBER, query={"slug": TT})[1]["posts"]
        self.assertTrue([p for p in mine if p["id"] == mid][0]["hidden"])
        adm = self.call("GET", "/me/discussion", BOSS, query={"slug": TT})[1]["posts"]
        self.assertEqual([p for p in adm if p["id"] == mid][0]["sub"], "sub-member")
        # author edits; others can't
        self.assertEqual(self.call("POST", "/me/discussion/edit", other, {"slug": TT, "id": mid, "text": "hacked"})[0], 403)
        self.call("POST", "/me/discussion/edit", MEMBER, {"slug": TT, "id": mid, "text": "Edited"})
        p = [p for p in self.call("GET", "/me/discussion", MEMBER, query={"slug": TT})[1]["posts"] if p["id"] == mid][0]
        self.assertEqual((p["text"], p["edited"]), ("Edited", True))
        # deleting a post with replies leaves "[deleted]" and keeps the replies; without replies it disappears
        self.call("POST", "/me/discussion/delete", MEMBER, {"slug": TT, "id": mid})
        self.assertNotIn(mid, [p["id"] for p in self.call("GET", "/me/discussion", BOSS, query={"slug": TT})[1]["posts"]])
        self.call("POST", "/admin/discussion", BOSS, {"slug": TT, "id": hid, "action": "delete"})
        posts = self.call("GET", "/me/discussion", other, query={"slug": TT})[1]["posts"]
        self.assertEqual((posts[0]["deleted"], posts[0]["text"], posts[0]["name"], len(posts[0]["replies"])), (True, "", None, 1))
        # admin list
        latest = self.call("GET", "/admin/discussion", BOSS)[1]["posts"]
        self.assertEqual(latest[0]["id"], rid)
        self.assertEqual(self.call("GET", "/admin/discussion", MEMBER)[0], 403)
        # rate limit: 10 posts per hour (third never attended)
        codes = [self.call("POST", "/me/discussion", third, {"slug": TT, "text": f"n{i}"})[0] for i in range(11)]
        self.assertEqual(codes, [200] * 10 + [429])
        # nothing in this feature sends email
        with mock.patch.object(lf.mailer, "send") as send:
            self.call("POST", "/me/discussion", MEMBER, {"slug": TT, "text": "quiet"})
            send.assert_not_called()

    def test_recap(self):
        self.call("PUT", "/me", MEMBER, {"name": "Olena Test"})
        y25 = [s for s in screenings.all_screenings() if s["date"].startswith("2025")]
        zub = [s for s in y25 if s.get("event") == "countryside"][:2]
        picks = zub + [s for s in y25 if not s.get("event")][:3]
        for s in picks:
            self.call("POST", "/me/claims", MEMBER, {"screeningId": s["id"]})
        self.call("POST", "/me/claims", MEMBER, {"screeningId": PAST})  # 2026: not in the 2025 recap
        self.call("POST", "/me/rating", MEMBER, {"slug": picks[1]["slug"], "rating": 5})
        self.call("POST", "/me/rating", MEMBER, {"slug": picks[2]["slug"], "rating": 3})
        self.assertEqual(self.call("GET", "/me/recap", MEMBER, query={"year": "2031"})[1]["error"], "bad_year")
        b = self.call("GET", "/me/recap", MEMBER, query={"year": "2025"})[1]
        r = b["recap"]
        self.assertEqual((r["screenings"], r["zubyria"], r["intermission"]), (5, 2, 0))
        n25 = len([s for s in y25 if s.get("event") != "special"])
        self.assertEqual((r["yearScreenings"], r["pct"]), (n25, round(500 / n25)))
        self.assertEqual(r["topPick"]["slug"], picks[1]["slug"])
        self.assertEqual(r["tier"]["en"], "Regular")
        self.assertIsNone(r["tierBefore"])
        self.assertIn("countryside", [a["id"] for a in r["achievements"]])
        # public by default (profiles are public by default): an unguessable token exists from the first view
        sh = b["share"]
        self.assertEqual((sh["public"], sh["hidden"], sh["image"]), (True, False, False))
        tok = sh["token"]
        self.assertTrue(tok and len(tok) >= 12)
        self.assertEqual(self.call("GET", "/me/recap", MEMBER, query={"year": "2025"})[1]["share"]["token"], tok)  # stable
        pub = self.call("GET", "/public/recap", None, query={"token": tok})[1]["recap"]
        self.assertEqual((pub["name"], pub["screenings"]), ("Olena Test", 5))
        self.assertNotIn("email", json.dumps(pub))
        # the old per-recap switch (cached pages) no longer hides it: only "Hide my profile" does
        self.call("POST", "/me/recap/share", MEMBER, {"year": 2025, "public": False})
        self.assertEqual(self.call("GET", "/public/recap", None, query={"token": tok})[0], 200)
        self.call("PUT", "/me", MEMBER, {"profileHidden": True})
        self.assertEqual(self.call("GET", "/public/recap", None, query={"token": tok})[0], 404)
        sh = self.call("GET", "/me/recap", MEMBER, query={"year": "2025"})[1]["share"]
        self.assertEqual((sh["public"], sh["hidden"], sh["token"]), (False, True, tok))
        self.call("PUT", "/me", MEMBER, {"profileHidden": False})
        self.assertEqual(self.call("GET", "/public/recap", None, query={"token": tok})[0], 200)
        self.assertEqual(self.call("GET", "/public/recap", None, query={"token": "x" * 16})[0], 404)

    def test_linked_email_credits_show_in_recap(self):
        """Regression (Chad, 2026-11-29): tickets bought with a second address only count once that address is linked;
        then credits, film pages and the recap all read them."""
        chad = {"sub": "sub-chad", "email": "work@example.com", "token_use": "id"}
        self.call("GET", "/me", chad)
        csv_text = ("Order ID,Email,Financial Status,Lineitem quantity,Lineitem name\n"
                    '8001,Personal@Example.com,PAID,1,"Thanksgiving Eve! Royal Tenenbaums - Wednesday, November 25th"\n'
                    '8001,,,1,"The Fisher King - Wednesday, November 11th"\n'
                    '8002,personal@example.com,PAID,1,"Badlands - June 18th - 7pm"\n')
        self.import_all(csv_text)
        self.assertEqual(self.call("GET", "/me", chad)[1]["credits"]["total"], 0)  # not linked yet: held
        self.assertEqual(self.call("POST", "/me/rating", chad, {"slug": "the-royal-tenenbaums", "rating": 4})[1]["error"], "not_attended")
        self.assertEqual(self.call("GET", "/me/recap", chad, query={"year": "2026"})[1]["recap"]["screenings"], 0)
        self.call("POST", "/admin/member/emails", BOSS, {"sub": "sub-chad", "email": "personal@example.com"})
        me = self.call("GET", "/me", chad)[1]["credits"]
        self.assertEqual(me["total"], 3)
        self.assertIn(PAST, {a["screeningId"] for a in me["attended"]})  # film page shows "✓ Ticket", not "I was there"
        self.assertEqual(self.call("POST", "/me/claims", chad, {"screeningId": PAST})[1]["result"], "ticket")
        rc = self.call("GET", "/me/recap", chad, query={"year": "2026"})[1]["recap"]
        self.assertEqual((rc["screenings"], sorted(f["slug"] for f in rc["films"])), (2, ["the-fisher-king", "the-royal-tenenbaums"]))
        self.assertEqual(self.call("GET", "/me/recap", chad, query={"year": "2025"})[1]["recap"]["screenings"], 1)
        # ...and the stars work: a linked ticket qualifies for rating (403 before the link)
        self.assertEqual(self.call("POST", "/me/rating", chad, {"slug": "the-royal-tenenbaums", "rating": 4.5})[1]["credits"]["myRatings"],
                         {"the-royal-tenenbaums": 4.5})

    def test_future_films_admin_and_asked_for_this(self):
        slug = "seven-samurai"
        self.make_eligible(MEMBER)
        self.assertTrue(lf.cand(slug))
        # admin: confirm, remove, restore, add by Letterboxd URL
        self.assertEqual(self.call("POST", "/admin/candidates/set", MEMBER, {"slug": slug, "confirmed": True})[0], 403)
        self.call("POST", "/admin/candidates/set", BOSS, {"slug": slug, "confirmed": True})
        self.assertEqual(self.call("GET", "/public/future")[1]["confirmed"], [slug])
        self.call("POST", "/admin/candidates/set", BOSS, {"slug": "vertigo", "removed": True})
        self.assertIsNone(lf.cand("vertigo"))
        self.assertEqual(self.call("POST", "/me/want", MEMBER, {"slug": "vertigo"})[1]["error"], "not_candidate")
        self.assertEqual(self.call("GET", "/public/future")[1]["removed"], ["vertigo"])
        self.call("POST", "/admin/candidates/set", BOSS, {"slug": "vertigo", "removed": False})
        self.assertTrue(lf.cand("vertigo"))
        for bad in ("https://example.com/film/x/", "not a url", ""):
            self.assertEqual(self.call("POST", "/admin/candidates/add", BOSS, {"url": bad})[1]["error"], "bad_url")
        self.assertEqual(self.call("POST", "/admin/candidates/add", BOSS, {"url": "https://letterboxd.com/film/paris-texas/"})[1]["error"], "already_screened")
        with mock.patch.object(lf, "letterboxd_title", return_value=("Perfect Days", 2023)):
            r = self.call("POST", "/admin/candidates/add", BOSS, {"url": "https://letterboxd.com/someone/film/perfect-days-2023/"})[1]
        self.assertEqual((r["slug"], r["title"], r["year"]), ("perfect-days-2023", "Perfect Days", 2023))
        self.assertEqual(self.call("GET", "/public/future")[1]["added"], [{"slug": "perfect-days-2023", "title": "Perfect Days", "year": 2023}])
        self.assertEqual(self.call("POST", "/me/want", MEMBER, {"slug": "perfect-days-2023"})[0], 200)
        # "You asked for this": a hearted film that KCS has since screened (date passed)
        self.call("POST", "/me/want", MEMBER, {"slug": slug})
        ach = {a["id"]: a for a in self.call("GET", "/me", MEMBER)[1]["achievements"]["items"]}
        self.assertFalse(ach["asked_for_this"]["earned"])
        screenings.catalog()["screenings"]["2026-11-20_seven-samurai"] = {"id": "2026-11-20_seven-samurai", "date": "2026-11-20",
                                                                         "slug": slug, "title": "Seven Samurai", "event": ""}
        try:
            lf._cand_cache["data"] = None
            self.assertIsNone(lf.cand(slug))  # screened -> leaves Future Films
            me = self.call("GET", "/me", MEMBER)[1]
            ach = {a["id"]: a for a in me["achievements"]["items"]}
            self.assertTrue(ach["asked_for_this"]["earned"])
            self.assertEqual(me["credits"]["total"], 3)  # a badge, never a credit (3 = the attendance that made them eligible)
            self.assertEqual(self.call("GET", "/me/recap", MEMBER, query={"year": "2026"})[1]["recap"]["fromList"], [slug])
        finally:
            del screenings.catalog()["screenings"]["2026-11-20_seven-samurai"]
            lf._cand_cache["data"] = None

    def test_admin_attendance_grant_revoke(self):
        """Hosts / guests / comps: admin-granted attendance per screening, survives ticket re-imports, unlocks rating."""
        host = {"sub": "sub-host", "email": "host@example.com", "token_use": "id"}
        self.call("GET", "/me", host)
        past = [s for s in screenings.all_screenings() if s["date"] < TODAY]
        skip = {"badlands", "picnic-at-hanging-rock"}
        grant = [s["id"] for s in past if s["slug"] not in skip]
        self.assertEqual(self.call("POST", "/admin/attendance", MEMBER, {"sub": "sub-host", "grant": grant})[0], 403)
        self.assertEqual(self.call("POST", "/admin/attendance", BOSS, {"sub": "sub-host", "grant": [FUTURE]})[1]["error"], "bad_screening")
        r = self.call("POST", "/admin/attendance", BOSS, {"sub": "sub-host", "grant": grant, "note": "host"})[1]
        self.assertEqual(r["granted"], len(grant))
        me = self.call("GET", "/me", host)[1]
        counted = {s["id"] for s in past if s["slug"] not in skip and s.get("event") != "special"}
        self.assertEqual(me["credits"]["total"], len(counted))
        fs = me["credits"]["filmsSeen"]
        self.assertEqual(fs["kcs"], len({s["slug"] for s in past if s["slug"] not in skip}))
        self.assertLess(fs["pct"], 100)
        self.assertEqual(me["credits"]["tier"]["en"], "Founding Circle" if len(counted) >= 50 else me["credits"]["tier"]["en"])
        ach = {a["id"]: a["earned"] for a in me["achievements"]["items"]}
        self.assertTrue(ach["countryside"] and ach["zubyria_regular"] and ach["intermission"])
        rc = self.call("GET", "/me/recap", host, query={"year": "2026"})[1]["recap"]
        n26 = len([s for s in past if s["date"].startswith("2026") and s.get("event") != "special" and s["slug"] not in skip])
        self.assertEqual(rc["screenings"], n26)
        self.assertEqual(self.call("POST", "/me/rating", host, {"slug": "the-royal-tenenbaums", "rating": 5})[0], 200)
        self.assertEqual(self.call("POST", "/me/rating", host, {"slug": "badlands", "rating": 5})[1]["error"], "not_attended")
        # a ticket import for the same screening doesn't disturb the admin credit; revoke removes only the admin one
        self.import_all('Order ID,Email,Financial Status,Lineitem quantity,Lineitem name\n9001,host@example.com,PAID,1,"Thanksgiving Eve! Royal Tenenbaums - Wednesday, November 25th"\n')
        r = self.call("POST", "/admin/attendance", BOSS, {"sub": "sub-host", "revoke": [PAST]})[1]
        self.assertEqual(r["summary"]["total"], len(counted))  # still covered by the ticket
        srcs = {a["screeningId"]: a["sources"] for a in r["summary"]["attended"]}
        self.assertEqual(srcs[PAST], ["ticket"])

    def test_member_activity(self):
        """Admin -> Activity (Chad 2026-12-14): member actions logged per Kyiv day; admins' own actions are not; failed
        requests are not; GET is admin only; the daily summary goes once, after 08:00 Kyiv, to the admin address only."""
        self.make_eligible(MEMBER)
        self.call("PUT", "/me", MEMBER, {"name": "Olena"})
        self.assertEqual(self.call("POST", "/me/want", MEMBER, {"slug": "vertigo", "want": True})[0], 200)
        with mock.patch.object(lf, "letterboxd_info", return_value={"title": "Good One", "year": 1999, "rating": 4.1}):
            self.call("POST", "/me/candidates/add", MEMBER, {"url": "https://letterboxd.com/film/good-one/"})
        self.call("POST", "/me/want", BOSS, {"slug": "vertigo", "want": True})        # admin: not logged
        self.call("POST", "/me/want", MEMBER, {"slug": "no-such-film-x", "want": True})  # refused: not logged
        self.assertEqual(self.call("GET", "/admin/activity", MEMBER)[0], 403)
        s, b = self.call("GET", "/admin/activity", BOSS, query={"days": "2"})
        self.assertEqual(s, 200)
        rows = [r for d in b["days"] for r in d["rows"]]
        texts = [(r["who"], r["text"]) for r in rows]
        self.assertIn(("Olena", "hearted Vertigo"), texts)
        self.assertIn(("Olena", "suggested Good One for Future Films"), texts)
        self.assertIn("joined the site", [t for _, t in texts])
        self.assertEqual(sum(1 for r in rows if r["kind"] == "heart"), 1)
        self.assertTrue(all(r["pid"] for r in rows if r["kind"] == "heart"))
        self.assertTrue(b["digest"])
        # daily summary: before 08:00 nothing; after, once, to the admin address only
        sent = []
        nxt = (datetime.strptime(TODAY, "%Y-%m-%d") + timedelta(days=1)).date()
        with mock.patch.object(lf.mailer, "send", side_effect=lambda to, subj, text, *a, **k: sent.append((to, subj, text)) or True):
            with time_machine.travel(datetime(nxt.year, nxt.month, nxt.day, 7, 30, tzinfo=ZoneInfo("Europe/Kyiv")), tick=False):
                lf.activity_digest_tick()
            self.assertEqual(sent, [])
            with time_machine.travel(datetime(nxt.year, nxt.month, nxt.day, 9, 0, tzinfo=ZoneInfo("Europe/Kyiv")), tick=False):
                lf.activity_digest_tick()
                lf.activity_digest_tick()
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0][0], lf.settings()["rsvpNotify"])
        self.assertIn("Olena hearted Vertigo", sent[0][2])
        self.assertNotIn("member@example.com", sent[0][2].lower())
        # off switch
        self.assertFalse(self.call("POST", "/admin/activity", BOSS, {"digest": False})[1]["digest"])

    def test_activity_backfill(self):
        """Backfill from stored timestamps: idempotent, admins skipped, stops before live entries, admin only."""
        self.call("GET", "/me", MEMBER)
        self.call("PUT", "/me", MEMBER, {"name": "Olena"})
        self.call("GET", "/me", BOSS)
        store.set_want(MEMBER["sub"], "vertigo", True)          # written directly: no live log
        store.set_want(BOSS["sub"], "vertigo", True)            # admin: skipped
        store.vote("p1", MEMBER["sub"], "vertigo")
        self.assertEqual(self.call("POST", "/admin/activity", MEMBER, {"backfill": 30})[0], 403)
        for _ in range(2):  # twice: same result
            cur, total = None, 0
            while True:
                b = self.call("POST", "/admin/activity", BOSS, {"backfill": 30, "cursor": cur})[1]
                total += b["written"]
                cur = b["cursor"]
                if not cur:
                    break
            rows = [r for d in self.call("GET", "/admin/activity", BOSS, query={"days": "2"})[1]["days"] for r in d["rows"]]
            self.assertEqual(sum(1 for r in rows if r["kind"] == "heart"), 1)
            self.assertEqual(sum(1 for r in rows if r["kind"] == "vote"), 1)
        self.assertIn(("Olena", "hearted Vertigo"), [(r["who"], r["text"]) for r in rows])

    def test_member_film_suggestions(self):
        """Members add Future Films by Letterboxd link (Chad 2026-12-14): 3+ screenings, Letterboxd >= 3.5, 3 a week,
        unreachable -> pending (hidden), admin-removed films stay out, credit is signed-in only, nothing is emailed."""
        url = lambda s: {"url": f"https://letterboxd.com/film/{s}/"}
        info = lambda r, t="Film", y=2001: mock.patch.object(lf, "letterboxd_info", return_value={"title": t, "year": y, "rating": r})
        self.assertEqual(self.call("POST", "/me/candidates/add", None, url("x-2001"))[0], 401)
        self.assertEqual(self.call("POST", "/me/candidates/add", MEMBER, url("x-2001"))[1]["error"], "not_eligible")
        self.make_eligible(MEMBER)
        self.assertEqual(self.call("POST", "/me/candidates/add", MEMBER, {"url": "https://example.com/film/x/"})[1]["error"], "bad_url")
        self.assertEqual(self.call("POST", "/me/candidates/add", MEMBER, url("paris-texas"))[1]["error"], "already_screened")
        self.assertEqual(self.call("POST", "/me/candidates/add", MEMBER, url("vertigo"))[1]["error"], "already_listed")
        with info(3.2):
            s, b = self.call("POST", "/me/candidates/add", MEMBER, url("meh-2001"))
        self.assertEqual((s, b["error"], b["rating"], b["min"]), (422, "low_rating", 3.2, 3.5))
        with info(None):
            self.assertEqual(self.call("POST", "/me/candidates/add", MEMBER, url("new-2026"))[1]["error"], "no_rating")
        self.assertIsNone(lf.cand("meh-2001"))
        # good rating -> live at once, credited (signed-in endpoint only)
        with info(4.1, "Good One", 1999):
            s, b = self.call("POST", "/me/candidates/add", MEMBER, url("good-one"))
        self.assertEqual((s, b["title"], b["pending"], b["rating"]), (200, "Good One", False, 4.1))
        self.assertTrue(lf.cand("good-one"))
        self.assertIn({"slug": "good-one", "title": "Good One", "year": 1999}, self.call("GET", "/public/future")[1]["added"])
        self.assertNotIn(MEMBER["sub"], json.dumps(self.call("GET", "/public/future")[1]))
        cr = self.call("GET", "/me/future-credits", MEMBER)[1]["credits"]
        self.assertEqual(set(cr), {"good-one"})
        self.assertEqual(cr["good-one"]["pid"], lf.public_id(MEMBER["sub"]))
        # Letterboxd unreachable -> pending: hidden, not creditable, can't be re-added meanwhile
        with mock.patch.object(lf, "letterboxd_info", return_value=None):
            b = self.call("POST", "/me/candidates/add", MEMBER, url("far-away-2010"))[1]
        self.assertTrue(b["pending"])
        self.assertIsNone(lf.cand("far-away-2010"))
        self.assertNotIn("far-away-2010", [a["slug"] for a in self.call("GET", "/public/future")[1]["added"]])
        self.assertEqual(self.call("POST", "/me/candidates/add", MEMBER, url("far-away-2010"))[1]["error"], "already_pending")
        # weekly limit: 3 counted additions (good-one, far-away + one more), the 4th is refused
        with info(3.9):
            self.assertEqual(self.call("POST", "/me/candidates/add", MEMBER, url("third-2002"))[0], 200)
            s, b = self.call("POST", "/me/candidates/add", MEMBER, url("fourth-2003"))
        self.assertEqual((s, b["error"], b["limit"]), (429, "weekly_limit", 3))
        # admin sees every suggestion with its status; removing is quiet and blocks re-adding
        sg = {x["slug"]: x for x in self.call("GET", "/admin/candidates", BOSS)[1]["suggestions"]}
        self.assertEqual((sg["good-one"]["status"], sg["far-away-2010"]["status"]), ("live", "pending"))
        self.assertTrue(sg["good-one"]["recent"])
        self.assertEqual(self.call("GET", "/admin/candidates", MEMBER)[0], 403)
        self.call("POST", "/admin/candidates/set", BOSS, {"slug": "good-one", "removed": True})
        self.assertIsNone(lf.cand("good-one"))
        other = {"sub": "sub-other", "email": "other@example.com", "token_use": "id"}
        self.make_eligible(other)
        with info(4.5):
            self.assertEqual(self.call("POST", "/me/candidates/add", other, url("good-one"))[1]["error"], "not_allowed")
        self.assertIn("good-one", [x["slug"] for x in self.call("GET", "/admin/candidates", BOSS)[1]["removed"]])
        # restore clears it; an earlier low-rating refusal isn't stored, so another member may try and gets the reason
        self.call("POST", "/admin/candidates/set", BOSS, {"slug": "good-one", "removed": False})
        self.assertTrue(lf.cand("good-one"))
        with info(3.0):
            self.assertEqual(self.call("POST", "/me/candidates/add", other, url("meh-2001"))[1]["error"], "low_rating")
        # the nightly resolver: pending rated 3.6 -> shown; 3.1 -> rejected low_rating (member then sees the reason)
        import importlib.util
        spec = importlib.util.spec_from_file_location("resolve_member_films", os.path.join(os.path.dirname(__file__), "..", "..", "scripts", "resolve_member_films.py"))
        rmf = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(rmf)
        now = datetime.now(timezone.utc)
        self.assertEqual(rmf.decide({}, {"rating": 3.6}, 3.5, now)[1], "shown")
        self.assertEqual(rmf.decide({}, {"rating": 3.1}, 3.5, now), ({"pending": None, "removed": True, "rejected": "low_rating", "rating": "3.10"}, "low_rating"))
        self.assertEqual(rmf.decide({}, {"title": "x"}, 3.5, now)[1], "no_rating")
        self.assertEqual(rmf.decide({"addedAt": now.isoformat()}, None, 3.5, now)[1], "wait")
        self.assertEqual(rmf.decide({"addedAt": "2020-01-01T00:00:00Z"}, None, 3.5, now)[1], "lookup_failed")
        store.set_candidate_override("far-away-2010", {"pending": None, "removed": True, "rejected": "low_rating", "rating": "3.10"}, "ci")
        lf._cand_cache["data"] = None
        b = self.call("POST", "/me/candidates/add", other, url("far-away-2010"))[1]
        self.assertEqual((b["error"], b["rating"]), ("low_rating", 3.1))
        self.assertNotIn("far-away-2010", [x["slug"] for x in self.call("GET", "/admin/candidates", BOSS)[1]["removed"]])

    def test_film_title_search(self):
        """Phone-friendly suggestions: title search via Wikidata (Letterboxd ID P6127) with each film's status; boxd.it links."""
        from kcs import filmsearch
        self.assertEqual(filmsearch.split_year("Scrooge (1951)"), ("Scrooge", 1951))
        self.assertEqual(filmsearch.split_year("2046"), ("2046", None))
        ents = {"Q1": {"labels": {"en": {"value": "Stalker"}, "uk": {"value": "Сталкер"}}, "claims": {
                    "P6127": [{"mainsnak": {"datavalue": {"value": "stalker"}}}],
                    "P577": [{"mainsnak": {"datavalue": {"value": {"time": "+1979-05-25T00:00:00Z"}}}}],
                    "P57": [{"mainsnak": {"datavalue": {"value": {"id": "Q9"}}}}]}},
                "Q2": {"labels": {"en": {"value": "Stalker (band)"}}, "claims": {}}}
        calls = []

        def fake(params, timeout=5):
            calls.append(params["action"])
            if params["action"] == "wbsearchentities":
                return {"search": [{"id": "Q2"}, {"id": "Q1"}]}
            if "Q9" in params["ids"]:
                return {"entities": {"Q9": {"labels": {"en": {"value": "Andrei Tarkovsky"}}}}}
            return {"entities": ents}
        filmsearch._cache.clear()
        with mock.patch.object(filmsearch, "_get", side_effect=fake):
            r = filmsearch.search("stalker")
        self.assertEqual(r, [{"slug": "stalker", "title": "Stalker", "titleUk": "Сталкер", "year": 1979, "director": "Andrei Tarkovsky", "qid": "Q1"}])
        self.assertEqual(self.call("GET", "/me/film-search", MEMBER, query={"q": "x"})[1]["error"], "query_too_short")
        self.assertEqual(self.call("GET", "/me/film-search", None, query={"q": "stalker"})[0], 401)
        found = [{"slug": s, "title": s, "titleUk": "", "year": None, "director": "", "qid": "Q"} for s in ("paris-texas", "vertigo", "brand-new-2001")]
        with mock.patch.object(filmsearch, "search", return_value=found):
            res = self.call("GET", "/me/film-search", MEMBER, query={"q": "anything"})[1]["results"]
        self.assertEqual([x["status"] for x in res], ["screened", "listed", "ok"])
        with mock.patch.object(filmsearch, "search", side_effect=OSError("down")):
            self.assertEqual(self.call("GET", "/me/film-search", MEMBER, query={"q": "anything"})[1]["error"], "search_failed")
        # boxd.it short links from the Letterboxd app
        self.make_eligible(MEMBER)
        with mock.patch.object(filmsearch, "resolve_boxd", return_value=None):
            self.assertEqual(self.call("POST", "/me/candidates/add", MEMBER, {"url": "https://boxd.it/abc1"})[1]["error"], "short_link_failed")
        with mock.patch.object(filmsearch, "resolve_boxd", return_value="good-short-2001"), \
                mock.patch.object(lf, "letterboxd_info", return_value={"title": "Good Short", "year": 2001, "rating": 3.9}):
            self.assertEqual(self.call("POST", "/me/candidates/add", MEMBER, {"url": "boxd.it/abc1"})[1]["slug"], "good-short-2001")

    def test_parse_letterboxd(self):
        html = ('<meta property="og:title" content="Perfect Days (2023)"><script type="application/ld+json">\n/* <![CDATA[ */\n'
                '{"@type":"Movie","aggregateRating":{"ratingValue":4.18,"ratingCount":9}}\n/* ]]> */\n</script>')
        self.assertEqual(lf.parse_letterboxd(html), {"title": "Perfect Days", "year": 2023, "rating": 4.18})
        self.assertEqual(lf.parse_letterboxd('<meta property="og:title" content="Brand New (2026)">')["rating"], None)
        self.assertIsNone(lf.parse_letterboxd("<html>Just a moment...</html>"))

    def test_i_missed_it(self):
        """A ticket / approved seat counts once the date passes; the member can say they weren't there, and undo it."""
        SLEUTH = "2026-12-06_sleuth"
        m = self._member(95, "Dmytro", 0)
        store.add_ticket_credit(m["sub"], PAST, "o1", 0, 2, "x")
        self.call("PUT", "/me", m, {"telegram": "dmytro_x"})
        self.assertEqual(self.call("POST", "/me/rsvp", m, {"screeningId": SLEUTH})[0], 200)
        self.call("POST", "/admin/rsvps", BOSS, {"action": "approve", "items": [{"sub": m["sub"], "screeningId": SLEUTH}]})
        self.assertEqual(self.call("POST", "/me/missed", m, {"screeningId": SLEUTH})[1]["error"], "not_past")
        self.assertEqual(self.call("POST", "/me/missed", m, {"screeningId": PAST2})[1]["error"], "not_credited")
        self.assertEqual(self.call("POST", "/me/missed", None, {"screeningId": PAST})[0], 401)
        with mock.patch.object(screenings, "today_kyiv", return_value="2026-12-07"):
            c = self.call("GET", "/me", m)[1]["credits"]
            self.assertEqual((len(c["attended"]), c["total"], c["missed"]), (2, 2, []))
            for sid in (PAST, SLEUTH):
                c = self.call("POST", "/me/missed", m, {"screeningId": sid})[1]["credits"]
            self.assertEqual((c["attended"], c["total"], c["missed"], c["voting"]["have"], c["ticketHistory"]), ([], 0, sorted([PAST, SLEUTH]), 0, True))
            self.assertEqual(c["filmsSeen"]["seen"], 0)
            self.assertNotIn(m["sub"], store.screening_counts())
            self.assertEqual(store.credit_totals().get(m["sub"], 0), 0)
            self.assertEqual(store.all_members_with_totals()[m["sub"]]["total"], 0)
            self.assertTrue(rsvp.get(m["sub"], SLEUTH)["noShow"])
            self.assertEqual(lf.morning_recipients(PAST), [])
            a = self.call("GET", "/admin/member", BOSS, query={"sub": m["sub"]})[1]
            self.assertEqual((a["summary"]["missed"], a["summary"]["total"], [x["missed"] for x in a["credits"]]), (sorted([PAST, SLEUTH]), 0, [True, True]))
            c = self.call("POST", "/me/missed", m, {"screeningId": SLEUTH, "missed": False})[1]["credits"]
            self.assertEqual(([x["screeningId"] for x in c["attended"]], c["missed"]), ([SLEUTH], [PAST]))
            self.assertFalse(rsvp.get(m["sub"], SLEUTH)["noShow"])
        rows = self.call("GET", "/admin/activity", BOSS)[1]
        self.assertIn("missed", json.dumps(rows))

    def test_one_screening_is_enough(self):
        """Chad 2026-12-28: one attended screening = Screen Test, hearts and polls; suggesting a film still needs 3."""
        self.vote_min.stop()
        self.assertEqual((lf.vote_min(), lf.suggest_min()), (1, 3))
        self.call("GET", "/me", BOSS)
        for s in sorted(screenings.catalog()["candidates"])[:12]:
            store.set_want("sub-boss", s, True)
        zero, one = self._member(90, "Zero", 0), self._member(91, "One", 1)
        lf._elig_cache["data"] = lf._owner_cache["data"] = None
        self.assertEqual(self.call("GET", "/me/screen-test", zero)[1]["films"], [])
        self.assertEqual(self.call("POST", "/me/want", zero, {"slug": "tokyo-story"})[0], 403)
        films = self.call("GET", "/me/screen-test", one)[1]["films"]
        self.assertEqual(len(films), 10)
        self.assertEqual(self.call("POST", "/me/screen-test", one, {"slug": films[0], "want": True})[0], 200)
        self.assertEqual(self.call("POST", "/me/want", one, {"slug": "tokyo-story"})[0], 200)
        me = self.call("GET", "/me", one)[1]["credits"]
        self.assertEqual((me["voting"]["eligible"], me["suggesting"]), (True, {"have": 1, "need": 3, "eligible": False}))
        self.assertEqual(self.call("POST", "/me/candidates/add", one, {"url": "https://letterboxd.com/film/x-y/"})[1], {"error": "not_eligible", "have": 1, "need": 3})
        self.assertIn(films[0], [x["slug"] for x in self.call("GET", "/admin/candidates", BOSS)[1]["screenTest"]["films"] if x["n"] == 1])

    def test_vote_eligibility(self):
        """Hearts and poll votes need settings.voteMinScreenings (3) attended screenings; counts only include eligible members."""
        self.assertEqual(lf.vote_min(), 3)
        newbie = {"sub": "sub-new", "email": "new@example.com", "token_use": "id"}
        self.call("GET", "/me", newbie)
        self.assertEqual(self.call("GET", "/me", newbie)[1]["credits"]["voting"], {"have": 0, "need": 3, "eligible": False})
        r = self.call("POST", "/me/want", newbie, {"slug": "tokyo-story"})
        self.assertEqual((r[0], r[1]), (403, {"error": "not_eligible", "have": 0, "need": 3}))
        # specials don't count; one per screening (admin + "I was there" on the same screening = 1)
        special = next(s["id"] for s in screenings.all_screenings() if s.get("event") == "special")
        self.call("POST", "/me/claims", newbie, {"screeningId": special})
        self.call("POST", "/me/claims", newbie, {"screeningId": PAST})
        self.call("POST", "/admin/attendance", BOSS, {"sub": "sub-new", "grant": [PAST, PAST2]})
        self.assertEqual(self.call("GET", "/me", newbie)[1]["credits"]["voting"]["have"], 2)
        self.assertEqual(self.call("POST", "/me/want", newbie, {"slug": "tokyo-story"})[1]["have"], 2)
        # a stray heart stored for an ineligible member is not counted
        store.set_want("sub-new", "la-strada", True)
        lf._elig_cache["data"] = None
        fut = self.call("GET", "/public/future")[1]
        self.assertEqual((lf.eligible_want_counts(), fut["voteMinScreenings"]), ({}, 3))
        pid = self.call("POST", "/admin/polls", BOSS, {"options": ["tokyo-story", "la-strada", "sunset-boulevard"], "closes": "2026-12-05"})[1]["id"]
        self.assertEqual(self.call("POST", "/me/vote", newbie, {"pollId": pid, "slug": "la-strada"})[0], 403)
        # a third screening ("I was there") -> eligible: heart and vote count
        third = next(s["id"] for s in screenings.all_screenings()
                     if s["date"] < TODAY and s.get("event") != "special" and s["id"] not in (PAST, PAST2))
        self.call("POST", "/me/claims", newbie, {"screeningId": third})
        self.assertTrue(self.call("GET", "/me", newbie)[1]["credits"]["voting"]["eligible"])
        self.assertEqual(self.call("POST", "/me/want", newbie, {"slug": "tokyo-story"})[0], 200)
        self.assertEqual(self.call("POST", "/me/vote", newbie, {"pollId": pid, "slug": "la-strada"})[1]["poll"]["myVote"], "la-strada")
        self.assertEqual(self.call("GET", "/admin/candidates", BOSS)[1]["polls"][0]["total"], 1)
        lf._elig_cache["data"] = None
        self.assertEqual(lf.eligible_want_counts(), {"tokyo-story": 1, "la-strada": 1})
        # losing eligibility drops their hearts / votes from the counts; removing a heart is always allowed
        self.call("POST", "/admin/attendance", BOSS, {"sub": "sub-new", "revoke": [PAST2]})
        self.call("POST", "/me/claims", newbie, {"screeningId": third, "attended": False})
        lf._elig_cache["data"] = None
        self.assertEqual(lf.eligible_want_counts(), {})
        self.assertEqual(self.call("GET", "/admin/candidates", BOSS)[1]["polls"][0]["total"], 0)
        self.assertEqual(self.call("POST", "/me/want", newbie, {"slug": "tokyo-story", "want": False})[0], 200)

    def test_request_credit(self):
        """No ticket history -> "Request credit": pending, counts for nothing until an admin approves it."""
        self.ticket_history.stop()
        newbie = {"sub": "sub-q", "email": "q@example.com", "token_use": "id"}
        self.call("GET", "/me", newbie)
        past = [s["id"] for s in screenings.all_screenings() if s["date"] < TODAY and s.get("event") != "special"]
        for sid in past[:3]:
            self.assertEqual(self.call("POST", "/me/claims", newbie, {"screeningId": sid})[1]["result"], "pending")
        me = self.call("GET", "/me", newbie)[1]["credits"]
        self.assertEqual((me["total"], me["attended"], me["voting"]["have"], me["pendingClaims"]), (0, [], 0, sorted(past[:3])))
        self.assertFalse(me["ticketHistory"])
        slug = screenings.get(past[0])["slug"]
        self.assertEqual(self.call("POST", "/me/rating", newbie, {"slug": slug, "rating": 4})[1]["error"], "not_attended")
        self.assertEqual(self.call("POST", "/me/want", newbie, {"slug": "tokyo-story"})[0], 403)
        self.assertEqual(self.call("GET", "/me/recap", newbie, query={"year": past[0][:4]})[1]["recap"]["screenings"], 0)
        # cancel one, re-request it
        self.call("POST", "/me/claims", newbie, {"screeningId": past[2], "attended": False})
        self.assertEqual(self.call("GET", "/me", newbie)[1]["credits"]["pendingClaims"], sorted(past[:2]))
        self.call("POST", "/me/claims", newbie, {"screeningId": past[2]})
        # admin list + permissions
        self.assertEqual(self.call("GET", "/admin/claims", newbie)[0], 403)
        self.assertEqual(self.call("GET", "/admin/member", BOSS, query={"sub": "sub-q"})[1]["pendingClaims"], sorted(past[:3]))
        cl = self.call("GET", "/admin/claims", BOSS)[1]["claims"]
        self.assertEqual(sorted(c["screeningId"] for c in cl), sorted(past[:3]))
        self.assertEqual(cl[0]["email"], "q@example.com")
        # reject one, batch-approve two
        self.call("POST", "/admin/claims", BOSS, {"action": "reject", "items": [{"sub": "sub-q", "screeningId": past[2]}]})
        r = self.call("POST", "/admin/claims", BOSS, {"action": "approve", "items": [{"sub": "sub-q", "screeningId": s} for s in past[:3]]})[1]
        self.assertEqual(r["done"], 2)  # the rejected one is no longer pending
        me = self.call("GET", "/me", newbie)[1]["credits"]
        self.assertEqual((me["total"], me["pendingClaims"], me["voting"]["have"]), (2, [], 2))
        self.assertEqual([a["sources"] for a in me["attended"]], [["honor"], ["honor"]])
        self.assertEqual(self.call("POST", "/me/rating", newbie, {"slug": slug, "rating": 4})[0], 200)
        # admin-granted attendance counts immediately (and clears a pending request for that screening)
        self.call("POST", "/me/claims", newbie, {"screeningId": past[3]})
        self.call("POST", "/admin/attendance", BOSS, {"sub": "sub-q", "grant": [past[3]]})
        me = self.call("GET", "/me", newbie)[1]["credits"]
        self.assertEqual((me["total"], me["pendingClaims"], me["voting"]["eligible"]), (3, [], True))
        # a member with an imported ticket purchase gets the instant credit
        self.call("POST", "/me/claims", newbie, {"screeningId": past[5]})
        self.import_all('Order ID,Email,Financial Status,Lineitem quantity,Lineitem name\n'
                        '9101,q@example.com,PAID,1,"In the Mood for Love - Wednesday, December 9th"\n')  # upcoming: history only
        me = self.call("GET", "/me", newbie)[1]["credits"]
        self.assertTrue(me["ticketHistory"])
        self.assertEqual(self.call("POST", "/me/claims", newbie, {"screeningId": past[4]})[1]["result"], "ok")
        self.assertEqual(self.call("GET", "/me", newbie)[1]["credits"]["total"], 4)
        self.assertEqual(self.call("GET", "/admin/claims", BOSS)[1]["claims"][0]["screeningId"], past[5])  # older request stays for review

    def test_new_badges(self):
        """Bergman / silent / B&W / documentary / Kurosawa / Wenders / countries / decades / >180 min / 2024 / reviews / contrarian."""
        fan = {"sub": "sub-fan", "email": "fan@example.com", "token_use": "id"}
        self.call("GET", "/me", fan)
        past = [s for s in screenings.all_screenings() if s["date"] < TODAY and s.get("event") != "special"]
        films = screenings.catalog()["films"]
        # the test catalog has no Letterboxd data: give three films the Documentary genre
        for slug in ("american-movie", "buena-vista-social-club", "man-on-wire"):
            films[slug]["genres"] = ["documentary"]
        try:
            self.call("POST", "/admin/attendance", BOSS, {"sub": "sub-fan", "grant": [s["id"] for s in past]})
            ach = {a["id"]: a for a in self.call("GET", "/me", fan)[1]["achievements"]["items"]}
            ids = [a["id"] for a in ach.values()]
            for gone in ("kurosawa_fan", "wenders_fan", "early_bird"):
                self.assertNotIn(gone, ids)  # replaced by sensei / wim_wanderer / founding_audience
            self.assertEqual((ach["sensei"]["value"], ach["sensei"]["earned"]), (4, True))           # Rashomon, Ikiru, Hidden Fortress, High and Low
            self.assertEqual((ach["wim_wanderer"]["value"], ach["wim_wanderer"]["earned"]), (3, True))  # Paris, Texas, Wings of Desire, Buena Vista Social Club
            self.assertEqual((ach["bergman_believer"]["value"], ach["bergman_believer"]["earned"]), (1, False))
            self.assertTrue(ach["shades_of_grey"]["earned"])
            past_slugs = {s["slug"] for s in past}
            self.assertEqual(ach["shades_of_grey"]["value"], sum(1 for k, f in films.items() if f["bw"] and k in past_slugs))
            self.assertEqual((ach["silence_is_golden"]["value"], ach["silence_is_golden"]["earned"]), (0, False))
            self.assertEqual((ach["truths_a_second"]["value"], ach["truths_a_second"]["earned"]), (3, True))
            self.assertTrue(ach["iron_bladder"]["earned"])            # The Return of the King, extended, 201 min
            self.assertTrue(ach["founding_audience"]["earned"])
            self.assertTrue(ach["time_traveller"]["earned"])
            self.assertEqual((ach["the_critic"]["value"], ach["contrarian"]["value"]), (0, 0))
            # admin flags a film silent -> Silence Is Golden; flags are validated and admin-only
            self.assertEqual(self.call("POST", "/admin/film-flags", fan, {"slug": "the-great-dictator", "silent": True})[0], 403)
            self.assertEqual(self.call("POST", "/admin/film-flags", BOSS, {"slug": "nope", "silent": True})[0], 404)
            self.call("POST", "/admin/film-flags", BOSS, {"slug": "the-great-dictator", "silent": True})
            self.call("POST", "/admin/film-flags", BOSS, {"slug": "tokyo-story", "bw": False})  # candidates too
            self.assertEqual(self.call("GET", "/public/flags")[1]["flags"]["the-great-dictator"], {"silent": True})
            self.assertEqual(self.call("GET", "/public/future")[1]["flags"], {"tokyo-story": {"bw": False}})
            ach = {a["id"]: a for a in self.call("GET", "/me", fan)[1]["achievements"]["items"]}
            self.assertTrue(ach["silence_is_golden"]["earned"])
            # reviews + contrarian
            rated = [s["slug"] for s in past if films[s["slug"]].get("rating")][:10]
            for slug in rated:
                lbr = float(films[slug]["rating"])
                self.call("POST", "/me/rating", fan, {"slug": slug, "rating": 5 if lbr < 3 else 1.5 if slug == rated[0] else round(lbr * 2) / 2})
                self.call("POST", "/me/review", fan, {"slug": slug, "text": "Worth it."})
            ach = {a["id"]: a for a in self.call("GET", "/me", fan)[1]["achievements"]["items"]}
            self.assertEqual((ach["the_critic"]["value"], ach["the_critic"]["earned"]), (10, True))
            self.assertTrue(ach["contrarian"]["earned"])
            self.assertTrue(ach["critic"]["earned"])  # the existing 10-ratings badge stays
        finally:
            for slug in ("american-movie", "buena-vista-social-club", "man-on-wire"):
                films[slug]["genres"] = []

    def test_admin_internal_name(self):
        """Admin-only internal name: never replaces the member's display name, never shown to the member or publicly."""
        self.call("GET", "/me", MEMBER)
        self.call("PUT", "/me", MEMBER, {"name": "Kino Fox"})
        self.assertEqual(self.call("POST", "/admin/member/profile", MEMBER, {"sub": "sub-member", "internalName": "X"})[0], 403)
        self.assertEqual(self.call("POST", "/admin/member/profile", BOSS, {"sub": "nobody", "internalName": "X"})[0], 404)
        r = self.call("POST", "/admin/member/profile", BOSS, {"sub": "sub-member", "internalName": "  Yuliia\x07 Test  "})[1]
        self.assertEqual(r["member"]["internalName"], "Yuliia Test")
        me = self.call("GET", "/me", MEMBER)[1]
        self.assertEqual(me["member"]["name"], "Kino Fox")
        self.assertNotIn("Yuliia", json.dumps(me))
        adm = self.call("GET", "/admin/member", BOSS, query={"sub": "sub-member"})[1]["member"]
        self.assertEqual((adm["name"], adm["internalName"]), ("Kino Fox", "Yuliia Test"))
        self.assertEqual(self.call("GET", "/admin/overview", BOSS)[1]["members"][0]["internalName"], "Yuliia Test")
        self.call("POST", "/admin/attendance", BOSS, {"sub": "sub-member", "grant": [PAST]})
        board = json.dumps(self.call("GET", "/me/leaderboard", MEMBER)[1])
        self.assertIn("Kino Fox", board)
        self.assertNotIn("Yuliia", board)

    def test_leaderboard(self):
        past = [s["id"] for s in screenings.all_screenings() if s["date"] < TODAY and s.get("event") != "special"]
        this_year = [sid for sid in past if sid.startswith(TODAY[:4])]
        last_year = [sid for sid in past if not sid.startswith(TODAY[:4])]
        people = []
        for i, (name, n_old, n_new) in enumerate([("Yuliia Makagon", 0, 6), ("Oleh Petrenko", 9, 1), ("Anna", 3, 3), ("", 2, 4),
                                                   ("Opted Out", 20, 20)] + [(f"P{i} Q", 0, 1) for i in range(9)]):
            m = {"sub": f"sub-l{i}", "email": f"l{i}@example.com", "token_use": "id"}
            people.append(m)
            self.call("GET", "/me", m)
            if name:
                self.call("PUT", "/me", m, {"name": name})
            self.call("POST", "/admin/attendance", BOSS, {"sub": m["sub"], "grant": last_year[:n_old] + this_year[:n_new]})
        self.call("PUT", "/me", people[4], {"leaderboard": False})
        self.assertFalse(self.call("GET", "/me", people[4])[1]["member"]["leaderboard"])
        self.call("GET", "/me", BOSS)
        self.call("POST", "/admin/attendance", BOSS, {"sub": "sub-boss", "grant": past})  # admins never ranked
        lf._board_cache.clear()
        b = self.call("GET", "/me/leaderboard", people[0])[1]
        top = b["top"]
        self.assertEqual((top[0]["name"], top[0]["n"], top[0]["rank"]), ("Oleh Petrenko", 10, 1))  # display name exactly as written
        self.assertEqual({(r["name"], r["rank"]) for r in top[1:4]}, {("Anna", 2), (None, 2), ("Yuliia Makagon", 2)})  # ties share a rank
        self.assertEqual(top[4]["rank"], 5)
        self.assertEqual(len(top), 10)
        blob = json.dumps(b)
        for leak in ("@example.com", "Opted Out", "telegram", "sub-l", "boss"):
            self.assertNotIn(leak, blob)
        self.assertTrue(next(r for r in top if r["name"] == "Yuliia Makagon")["me"])
        self.assertIsNone(b["me"])
        self.assertEqual(top[0]["tier"]["en"], "Cinephile")
        # a viewer outside the top 10 sees their own row below; opted-out / admin viewers aren't ranked
        last = self.call("GET", "/me/leaderboard", people[-1])[1]
        self.assertEqual((last["me"]["rank"], last["me"]["n"], last["me"]["me"]), (5, 1, True))
        self.assertFalse(self.call("GET", "/me/leaderboard", people[4])[1]["ranked"])
        # opting out takes effect immediately (no cache delay)
        self.call("PUT", "/me", people[1], {"leaderboard": False})
        self.assertNotIn("Oleh Petrenko", [r["name"] for r in self.call("GET", "/me/leaderboard", people[0])[1]["top"]])
        self.call("PUT", "/me", people[1], {"leaderboard": True})
        self.assertFalse(self.call("GET", "/me/leaderboard", BOSS)[1]["ranked"])
        # this year only
        y = self.call("GET", "/me/leaderboard", people[0], query={"period": "year"})[1]
        self.assertEqual((y["period"], y["top"][0]["name"], y["top"][0]["n"]), ("year", "Yuliia Makagon", 6))
        # an Admins-list admin is off by default; "Show on leaderboard" (Admin -> Admins) puts them back
        self.call("POST", "/admin/admins", BOSS, {"email": "l1@example.com"})
        self.assertNotIn("Oleh Petrenko", [r["name"] for r in self.call("GET", "/me/leaderboard", people[0])[1]["top"]])
        self.assertEqual(self.call("POST", "/admin/admins", BOSS, {"email": "nobody@example.com", "action": "board", "on": True})[1]["error"], "not_admin")
        r = self.call("POST", "/admin/admins", BOSS, {"email": "l1@example.com", "action": "board", "on": True})[1]
        self.assertEqual(r["board"], ["l1@example.com"])
        self.assertEqual(self.call("GET", "/me/leaderboard", people[0])[1]["top"][0]["name"], "Oleh Petrenko")
        self.assertEqual(self.call("GET", "/admin/overview", BOSS)[1]["admins"]["board"], ["l1@example.com"])
        self.assertFalse(self.call("GET", "/me/leaderboard", BOSS)[1]["ranked"])  # bootstrap admin stays off
        self.call("POST", "/admin/admins", BOSS, {"email": "l1@example.com", "action": "board", "on": False})
        self.assertNotIn("Oleh Petrenko", [r["name"] for r in self.call("GET", "/me/leaderboard", people[0])[1]["top"]])

    def _member(self, i, name, n_screenings=3):
        m = {"sub": f"sub-t{i}", "email": f"t{i}@example.com", "token_use": "id"}
        self.call("GET", "/me", m)
        self.call("PUT", "/me", m, {"name": name})
        past = [s["id"] for s in screenings.all_screenings() if s["date"] < TODAY and s.get("event") != "special"]
        self.call("POST", "/admin/attendance", BOSS, {"sub": m["sub"], "grant": past[:n_screenings]})
        return m

    def test_member_profiles(self):
        a, b = self._member(1, "Anna Film"), self._member(2, "Bohdan")
        me_a = self.call("GET", "/me", a)[1]["member"]
        self.assertEqual((me_a["profileHidden"], me_a["twinOptIn"], me_a["bio"], me_a["favourites"]), (False, False, "", []))
        pid = me_a["pid"]
        self.assertNotIn("sub-t1", pid)
        # visible by default to signed-in members, including members who never touched the setting; never public
        prof = self.call("GET", "/me/member", b, query={"id": pid})[1]["profile"]
        self.assertEqual((prof["public"], prof["own"]), (True, False))
        self.assertEqual(self.call("GET", "/me/member", None, query={"id": pid})[0], 401)
        # films seen at KCS: every credited screening, newest first, slugs only
        past = [s for s in screenings.all_screenings() if s["date"] < TODAY and s.get("event") != "special"]
        self.assertEqual(prof["films"], list(dict.fromkeys(s["slug"] for s in sorted(past[:3], key=lambda s: s["date"], reverse=True))))
        # validation
        self.assertEqual(self.call("PUT", "/me", a, {"bio": "x" * 601})[1]["error"], "bio_too_long")
        for bad in (["nope"], ["casablanca"] * 2, ["casablanca", "vertigo", "tokyo-story", "ikiru", "paris-texas"], "casablanca"):
            self.assertEqual(self.call("PUT", "/me", a, {"favourites": bad})[1]["error"], "bad_favourites", bad)
        self.call("PUT", "/me", a, {"bio": "  Noir and\nnoodles. ", "favourites": ["casablanca", "tokyo-story"]})
        self.call("POST", "/me/want", a, {"slug": "vertigo"})
        self.call("POST", "/admin/member/profile", BOSS, {"sub": "sub-t1", "internalName": "Secret Realname"})
        self.call("PUT", "/me", a, {"telegram": "anna_film"})
        prof = self.call("GET", "/me/member", b, query={"id": pid})[1]["profile"]
        self.assertEqual((prof["name"], prof["bio"], prof["favourites"], prof["hearts"], prof["screenings"]),
                         ("Anna Film", "Noir and\nnoodles.", ["casablanca", "tokyo-story"], ["vertigo"], 3))
        self.assertTrue(prof["badges"])
        blob = json.dumps(prof)
        for leak in ("@example.com", "anna_film", "Secret Realname", "sub-t1", "rating", "date", "venue", "Kino42"):
            self.assertNotIn(leak, blob)
        # leaderboard links every profile except hidden ones
        self.call("PUT", "/me", b, {"profileHidden": True})
        board = self.call("GET", "/me/leaderboard", a)[1]["top"]
        self.assertEqual({r["name"]: r["pid"] for r in board}, {"Anna Film": pid, "Bohdan": None})
        pid_b = self.call("GET", "/me", b)[1]["member"]["pid"]
        self.assertEqual(self.call("GET", "/me/member", a, query={"id": pid_b})[0], 404)
        own_b = self.call("GET", "/me/member", b, query={"id": pid_b})[1]["profile"]
        self.assertEqual((own_b["own"], own_b["public"]), (True, False))  # the owner can still preview
        # B) "me too" heart: the viewer toggles their own want for a film on someone's list (same eligibility rule)
        self.assertEqual(self.call("POST", "/me/want", b, {"slug": "vertigo"})[0], 200)
        newbie = self._member(3, "Newbie", 1)
        self.assertEqual(self.call("POST", "/me/want", newbie, {"slug": "vertigo"})[0], 403)
        # unhiding makes it visible again
        self.call("PUT", "/me", b, {"profileHidden": False})
        self.assertEqual(self.call("GET", "/me/member", a, query={"id": pid_b})[0], 200)

    def test_leaderboard_and_twins_show_private_photo_to_admins_only(self):
        past = [s for s in screenings.all_screenings() if s["date"] < TODAY and s.get("event") != "special"]
        a, b = self._member(40, "Anna", len(past)), self._member(41, "Borys", len(past))
        # the bootstrap admin is a twin candidate too
        self.call("GET", "/me", BOSS)
        self.call("POST", "/admin/attendance", BOSS, {"sub": "sub-boss", "grant": [s["id"] for s in past[:12]]})
        self.call("PUT", "/me", BOSS, {"name": "Boss"})
        for p in (a, b, BOSS):
            self.call("PUT", "/me", p, {"twinOptIn": True})
            for slug in list(dict.fromkeys(s["slug"] for s in past[:12]))[:6]:
                self.assertEqual(self.call("POST", "/me/rating", p, {"slug": slug, "rating": 4})[0], 200)
        self.call("POST", "/admin/member/profile", BOSS, {"sub": a["sub"], "internalName": "Hanna Kostiv"})
        self.assertEqual(self.call("POST", "/admin/member/photo", BOSS, {"sub": a["sub"], "image": PNG})[0], 200)
        for path, key in (("/me/leaderboard", "top"), ("/me/twins", "twins")):
            # admin first, so a shared cache would leak into the member's answer below
            rows = {r["name"]: r for r in self.call("GET", path, BOSS)[1][key]}
            self.assertIn("members/" + a["sub"] + "/photo", rows["Anna"]["photo"], path)
            self.assertEqual(rows["Anna"]["internalName"], "Hanna Kostiv")
            self.assertIsNone(rows["Borys"]["photo"])  # no private photo -> the page falls back to the avatar
            got = self.call("GET", path, b)[1]
            self.assertIn("Anna", [r["name"] for r in got[key]])
            for r in got[key]:
                self.assertFalse({"photo", "internalName", "sub"} & set(r), path)
            blob = json.dumps(got)
            self.assertNotIn("private-test", blob)
            self.assertNotIn("Hanna Kostiv", blob)

    def test_cinema_twin(self):
        past = [s for s in screenings.all_screenings() if s["date"] < TODAY and s.get("event") != "special"]
        slugs = list(dict.fromkeys(s["slug"] for s in past))[:8]
        people = [self._member(10 + i, n, len(past)) for i, n in enumerate(["Viewer", "Close", "Far", "Hidden", "Shy"])]
        v, close, far, hidden, shy = people
        mine = [5, 4.5, 4, 3.5, 3, 2.5, 2, 1.5]
        self.assertEqual(self.call("GET", "/me/twins", v)[1], {"optedIn": False, "rated": 0, "need": 5, "twins": [], "enough": True})
        for p in people[:4]:
            self.call("PUT", "/me", p, {"twinOptIn": True})
        self.call("PUT", "/me", far, {"profileHidden": True})
        for i, slug in enumerate(slugs[:4]):
            self.call("POST", "/me/rating", v, {"slug": slug, "rating": mine[i]})
        r = self.call("GET", "/me/twins", v)[1]
        self.assertEqual((r["rated"], r["twins"]), (4, []))
        self.assertFalse(r["enough"])  # nobody else has rated 5 films yet
        for i, slug in enumerate(slugs):
            self.call("POST", "/me/rating", v, {"slug": slug, "rating": mine[i]})
            self.call("POST", "/me/rating", close, {"slug": slug, "rating": mine[i] if i != 7 else 5})  # one big disagreement
            self.call("POST", "/me/rating", far, {"slug": slug, "rating": 5.5 - mine[i]})
            self.call("POST", "/me/rating", shy, {"slug": slug, "rating": mine[i]})       # identical, but not opted in
        for slug in slugs[:3]:
            self.call("POST", "/me/rating", hidden, {"slug": slug, "rating": 3})        # opted in, only 3 shared
        r = self.call("GET", "/me/twins", v)[1]
        self.assertTrue(r["enough"])
        names = [t["name"] for t in r["twins"]]
        self.assertEqual(names, ["Close", "Far"])  # Shy didn't opt in, Hidden shares < 5
        top = r["twins"][0]
        self.assertGreater(top["score"], r["twins"][1]["score"])
        self.assertEqual(top["shared"], 8)
        self.assertEqual(len(top["agree"]), 3)
        self.assertEqual(top["disagree"], slugs[7])
        self.assertTrue(top["pid"])
        self.assertIsNone(r["twins"][1]["pid"])  # hidden profile -> no link
        blob = json.dumps(r)
        self.assertNotIn("Shy", blob)
        self.assertNotIn("sub-t", blob)
        # the twin sees the viewer too (both opted in); opting out removes you from others' results
        self.assertIn("Viewer", [t["name"] for t in self.call("GET", "/me/twins", close)[1]["twins"]])
        self.call("PUT", "/me", v, {"twinOptIn": False})
        self.assertNotIn("Viewer", [t["name"] for t in self.call("GET", "/me/twins", close)[1]["twins"]])

    def test_badges_page(self):
        a, b = self._member(40, "Ann", 6), self._member(41, "Bo", 1)
        self.assertEqual(self.call("GET", "/me/badges", None)[0], 401)
        r = self.call("GET", "/me/badges", b)[1]
        ach = {x["id"]: x for x in r["achievements"]}
        self.assertEqual(ach["films_10"]["holders"], 0)
        self.assertTrue(all("desc_en" in x and "desc_uk" in x and "value" in x and "target" in x for x in r["achievements"]))
        self.assertEqual([t["min"] for t in r["tiers"]], [1, 5, 10, 25, 50])
        self.assertEqual([t["holders"] for t in r["tiers"]][:2], [1, 1])  # Bo (1) Newcomer, Ann (6) Regular
        self.assertEqual((r["myTier"]["en"], r["myTotal"], r["members"]), ("Newcomer", 1, 2))
        self.assertNotIn("sub-t4", json.dumps(r))
        # admin renames show up
        cur = self.call("GET", "/admin/achievements", BOSS)[1]["achievements"]
        items = [{"id": x["id"], "en": "Tenfold" if x["id"] == "films_10" else x["en"], "uk": x.get("uk", ""), "enabled": True,
                  "desc_en": "Ten different films." if x["id"] == "films_10" else ""} for x in cur]
        self.assertEqual(self.call("PUT", "/admin/achievements", BOSS, {"items": items})[0], 200)
        got = {x["id"]: x for x in self.call("GET", "/me/badges", b)[1]["achievements"]}["films_10"]
        self.assertEqual((got["en"], got["desc_en"]), ("Tenfold", "Ten different films."))
        self.assertTrue({x["id"]: x for x in self.call("GET", "/me/badges", b)[1]["achievements"]}["countryside"]["desc_en"])  # blank = config text
        prof = self.call("GET", "/me/member", b, query={"id": self.call("GET", "/me", a)[1]["member"]["pid"]})[1]["profile"]
        self.assertTrue(all("desc_en" in x for x in prof["badges"]))

    def test_screen_test(self):
        """Ten films a day from the shortlist, own random set, no counts; ranked for the owner by share of yes."""
        self.call("GET", "/me", BOSS)
        slugs = sorted(screenings.catalog()["candidates"])[:30]
        for s in slugs:
            store.set_want("sub-boss", s, True)
        m = [self._member(60 + i, f"M{i}") for i in range(9)]
        newbie = self._member(80, "New", 1)
        extra = sorted(screenings.catalog()["candidates"])[40:43]
        for i, x in enumerate(m[:3]):
            store.set_want(x["sub"], extra[0], True)      # 3 members' hearts: in
            if i < 2:
                store.set_want(x["sub"], extra[1], True)  # 2 hearts: not in
        store.set_candidate_override(extra[2], {"added": True, "source": "member", "addedBySub": m[0]["sub"]}, "x")  # suggested: in
        store.set_candidate_override(slugs[29], {"confirmed": True}, "x")                                          # coming up: out
        lf._elig_cache["data"] = lf._cand_cache["data"] = lf._owner_cache["data"] = None
        pool = lf.screen_test_pool()
        self.assertEqual(set(pool), set(slugs[:29]) | {extra[0], extra[2]})
        self.assertEqual((pool[extra[0]], pool[extra[2]], pool[slugs[0]]), (["hearts"], ["member"], ["owner"]))
        self.assertEqual(self.call("GET", "/me/screen-test")[0], 401)
        self.assertEqual(self.call("GET", "/me/screen-test", newbie)[1]["films"], [])
        self.assertEqual(self.call("POST", "/me/screen-test", newbie, {"slug": slugs[0], "want": True})[0], 403)
        a = self.call("GET", "/me/screen-test", m[0])[1]
        self.assertEqual((len(a["films"]), len(set(a["films"])), a["answers"], a["owner"]), (10, 10, {}, False))
        self.assertEqual(self.call("GET", "/me/screen-test", m[0])[1]["films"], a["films"])  # a refresh never rerolls
        self.assertNotEqual(self.call("GET", "/me/screen-test", m[1])[1]["films"], a["films"])
        for k in ("wants", "count", "why", "sub-", "@example.com"):
            self.assertNotIn(k, json.dumps(a))
        # only dealt films can be answered; bad values refused; null takes it back
        away = next(s for s in pool if s not in a["films"])
        self.assertEqual(self.call("POST", "/me/screen-test", m[0], {"slug": away, "want": True})[1]["error"], "not_dealt")
        for bad in ("yes", 1, 0):
            self.assertEqual(self.call("POST", "/me/screen-test", m[0], {"slug": a["films"][0], "want": bad})[0], 400)
        self.call("POST", "/me/screen-test", m[0], {"slug": a["films"][0], "want": False})
        self.assertEqual(self.call("GET", "/me/screen-test", m[0])[1]["answers"], {a["films"][0]: False})
        self.call("POST", "/me/screen-test", m[0], {"slug": a["films"][0], "want": None})
        self.assertEqual(self.call("GET", "/me/screen-test", m[0])[1]["answers"], {})
        # day after day: every film once, never one's own suggestion, then "finished"
        seen = []
        for d in range(1, 5):
            with mock.patch.object(screenings, "today_kyiv", return_value=f"2026-12-0{d}"):
                r = self.call("GET", "/me/screen-test", m[0])[1]
                seen += r["films"]
                for s in r["films"]:
                    self.assertEqual(self.call("POST", "/me/screen-test", m[0], {"slug": s, "want": True})[0], 200)
        self.assertEqual((len(seen), set(seen)), (30, set(pool) - {extra[2]}))
        self.assertTrue(r["finished"])
        # ranking = share of yes with 8+ answers, not the total; the owner's and ineligible members' answers don't count
        from kcs import screentest
        for x in m[1:]:
            screentest.answer(x["sub"], slugs[1], True)                 # 9 of 9
            screentest.answer(x["sub"], slugs[0], x is not m[1])        # 8 of 9
        for x in m[1:4]:
            screentest.answer(x["sub"], slugs[2], True)                 # 4 of 4: too few answers
        screentest.answer("sub-boss", slugs[0], False)
        screentest.answer("sub-t80", slugs[0], False)
        q = self.call("GET", "/admin/candidates", BOSS)[1]["screenTest"]
        self.assertEqual([(x["slug"], x["yes"], x["n"]) for x in q["films"] if x["ranked"]], [(slugs[1], 9, 9), (slugs[0], 8, 9)])
        # least-answered films are dealt first
        self.assertEqual(set(screentest.pick(["a", "b", "c"], {"a": 5}, 2)), {"b", "c"})
        # an extra admin votes too: no ranking, no counts; the owner's hearts aren't on his public profile
        store.table().put_item(Item={"PK": "ADMINS", "SK": m[2]["email"]})
        v = self.call("GET", "/admin/candidates", m[2])[1]
        self.assertIsNone(v["screenTest"])
        self.assertEqual({w["n"] for w in v["wanted"]}, {0})
        self.assertEqual((self.call("GET", "/me", BOSS)[1]["member"]["isOwner"], self.call("GET", "/me", m[2])[1]["member"]["isOwner"]), (True, False))
        pid = lf.public_id("sub-boss")
        self.assertEqual(self.call("GET", "/me/member", m[1], query={"id": pid})[1]["profile"]["hearts"], [])
        self.assertTrue(self.call("GET", "/me/member", BOSS, query={"id": pid})[1]["profile"]["hearts"])

    def test_wanters_list(self):
        slug = "seven-samurai"
        a, b, c = self._member(50, "Alla"), self._member(51, "Borys"), self._member(52, "Cora")
        newbie = self._member(53, "Newbie", 1)
        for m in (a, b, c):
            self.call("POST", "/me/want", m, {"slug": slug})
        store.set_want("sub-t53", slug, True)  # an ineligible member's stray heart never shows
        self.call("PUT", "/me", c, {"profileHidden": True})
        self.call("POST", "/admin/member/profile", BOSS, {"sub": "sub-t50", "internalName": "Secret Realname"})
        lf._elig_cache["data"] = None
        self.assertEqual(self.call("GET", "/me/wanters", None, query={"slug": slug})[0], 401)
        self.assertEqual(self.call("GET", "/me/wanters", a, query={"slug": slug})[0], 403)  # owner only
        self.assertEqual(self.call("GET", "/me/wanters", BOSS, query={"slug": "paris-texas"})[0], 404)
        r = self.call("GET", "/me/wanters", BOSS, query={"slug": slug})[1]["members"]
        self.assertEqual(len(r), 3)
        self.assertEqual({x["name"] for x in r}, {"Alla", "Borys", None})
        hid = next(x for x in r if x["hidden"])
        self.assertEqual((hid["name"], hid["pid"]), (None, None))
        self.assertTrue(all(x["pid"] for x in r if not x["hidden"]))
        blob = json.dumps(r)
        for leak in ("Cora", "Newbie", "Secret Realname", "@example.com", "sub-t"):
            self.assertNotIn(leak, blob)

    def test_product_map_seed(self):
        import csv
        with open(os.path.join(ROOT, "data", "product_map.csv"), encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 75)
        seed = lf.seed_product_map()
        self.assertEqual(len(seed), 75)  # every name resolves (no date without a screening)
        self.assertEqual(sum(v == "-" for v in seed.values()), 3)  # + Dog Day Afternoon (never screened)
        self.assertEqual(lf.map_targets(seed[orders.product_key("Lord of the Rings (extended) Marathon - Saturday, November 29th")]),
                         screenings.on_date("2025-11-29"))
        self.assertEqual(len(screenings.on_date("2025-11-29")), 3)

    def test_one_credit_per_screening(self):
        self.call("GET", "/me", MEMBER)
        csv = ("Order ID,Email,Lineitem quantity,Lineitem name,Lineitem variant\n"
               "3001,member@example.com,3,Reserve Seat,The Royal Tenenbaums\n"
               "3002,member@example.com,1,Reserve Seat,The Royal Tenenbaums\n")
        key = self.call("POST", "/admin/orders/preview", BOSS, {"csv": csv})[1]["products"][0]["key"]
        self.call("PUT", "/admin/product-map", BOSS, {"items": [{"key": key, "screeningId": PAST}]})
        self.call("POST", "/admin/orders/import", BOSS, {"csv": csv})
        self.call("POST", "/admin/credits", BOSS, {"sub": "sub-member", "n": 2, "note": "older"})
        me = self.call("GET", "/me", MEMBER)[1]["credits"]
        self.assertEqual((me["total"], len(me["attended"])), (3, 1))  # 1 screening + 2 manual
        ov = self.call("GET", "/admin/overview", BOSS)[1]["members"]
        self.assertEqual(ov[0]["total"], 3)

    def test_achievements(self):
        for sid in ("2025-11-29_the-lord-of-the-rings-the-fellowship-of-the-ring", "2025-11-29_the-lord-of-the-rings-the-two-towers",
                    "2025-11-29_the-lord-of-the-rings-the-return-of-the-king", "2025-05-24_cinema-paradiso",
                    "2024-12-25_die-hard", "2025-12-25_its-a-wonderful-life", "2026-03-04_ikiru", "2025-12-10_high-and-low",
                    "2026-10-28_the-court-jester", PAST2, PAST):
            self.assertEqual(self.call("POST", "/me/claims", MEMBER, {"screeningId": sid})[0], 200)
        a = self.call("GET", "/me", MEMBER)[1]["achievements"]
        got = {x["id"]: x for x in a["items"]}
        for k in ("marathoner", "countryside", "christmas_regular", "founding_audience", "streak", "completist", "films_10"):
            self.assertTrue(got[k]["earned"], k)
        self.assertEqual((got["sensei"]["value"], got["sensei"]["earned"]), (2, False))
        self.assertEqual(got["streak"]["value"], 3)  # 28 Oct, 11 Nov, 25 Nov in a row
        self.assertFalse(got["intermission"]["earned"])
        self.assertEqual(a["stats"]["films"], 11)
        # admin rename + disable
        items = [{"id": x["id"], "en": x["en"], "uk": x["uk"], "enabled": x["id"] != "streak"} for x in
                 self.call("GET", "/admin/achievements", BOSS)[1]["achievements"]]
        items[0]["en"] = "Ten Flicks"
        self.assertEqual(self.call("PUT", "/admin/achievements", BOSS, {"items": items})[0], 200)
        got = {x["id"]: x for x in self.call("GET", "/me", MEMBER)[1]["achievements"]["items"]}
        self.assertNotIn("streak", got)
        self.assertEqual(got["films_10"]["en"], "Ten Flicks")
        self.assertEqual(self.call("PUT", "/admin/achievements", MEMBER, {"items": items})[0], 403)

    def test_special_screening_not_counted_and_zubyria_repeats(self):
        s, b = self.call("POST", "/me/claims", MEMBER, {"screeningId": "2026-02-02_groundhog-day"})
        self.assertEqual((s, b["credits"]["total"]), (200, 0))  # listed, but never counted
        self.assertTrue(b["credits"]["attended"][0]["special"])
        self.assertEqual(b["achievements"]["stats"]["films"], 0)
        for sid in ("2025-12-25_its-a-wonderful-life", "2025-11-01_casablanca"):
            b = self.call("POST", "/me/claims", MEMBER, {"screeningId": sid})[1]
        got = {x["id"]: x for x in b["achievements"]["items"]}
        self.assertEqual((got["countryside"]["value"], got["countryside"]["earned"]), (2, True))
        self.assertEqual(b["credits"]["total"], 2)
        self.assertEqual(self.call("GET", "/admin/overview", BOSS)[1]["members"][0]["total"], 2)

    def test_intermission_members_only_and_admin_credit(self):
        self.assertEqual(self.call("GET", "/me/private-screenings")[0], 401)
        b = self.call("GET", "/me/private-screenings", MEMBER)[1]
        self.assertEqual(b["screenings"], [])  # Intermission is in the public catalog since RSVPs; this carries RSVP state
        self.assertEqual(list(b["rsvp"]), ["2026-11-29_a-matter-of-life-and-death", "2026-12-06_sleuth", "2026-12-10_2046", "2026-12-13_casablanca", "2026-12-15_the-muppet-christmas-carol", "2026-12-16_black-narcissus", "2026-12-27_lawrence-of-arabia", "2027-01-03_my-dinner-with-andre", "2027-03-21_burden-of-dreams", "2027-05-16_the-breakfast-club"])  # upcoming on 11-28
        sl = screenings.get("2026-12-06_sleuth")
        self.assertEqual((sl["reserveUrl"], sl["invitation"]), ("", True))
        # past Intermission: claimable, counts for films seen + the Intermission badge
        self.call("GET", "/me", MEMBER)
        r = self.call("POST", "/me/claims", MEMBER, {"screeningId": "2026-11-22_roman-holiday"})[1]
        got = {x["id"]: x for x in r["achievements"]["items"]}
        self.assertTrue(got["intermission"]["earned"])
        self.assertEqual((r["credits"]["total"], r["achievements"]["stats"]["films"]), (1, 1))
        # admin credits a specific screening (no tickets for Intermission); counts once with the claim
        self.assertEqual(self.call("POST", "/admin/credits", BOSS, {"sub": "sub-member", "screeningId": "bogus"})[0], 400)
        self.assertEqual(self.call("POST", "/admin/credits", BOSS, {"sub": "sub-member", "screeningId": "2026-11-22_roman-holiday", "note": "host list"})[0], 200)
        self.assertEqual(self.call("POST", "/admin/credits", BOSS, {"sub": "sub-member", "screeningId": PAST})[0], 200)
        me = self.call("GET", "/me", MEMBER)[1]["credits"]
        self.assertEqual(me["total"], 2)
        self.assertEqual({a["screeningId"]: a["sources"] for a in me["attended"]},
                         {"2026-11-22_roman-holiday": ["admin"], PAST: ["admin"]})

    def test_seen_elsewhere(self):
        self.assertEqual(self.call("POST", "/me/seen", None, {"slug": "paris-texas"})[0], 401)
        self.assertEqual(self.call("POST", "/me/seen", MEMBER, {"slug": "nope"})[1]["error"], "bad_film")
        b = self.call("GET", "/me", MEMBER)[1]["credits"]["filmsSeen"]
        total = b["total"]
        self.assertGreater(total, 50)
        self.assertNotIn("in-the-mood-for-love", screenings.archive_slugs())  # upcoming-only: not in the archive
        r = self.call("POST", "/me/seen", MEMBER, {"slug": "paris-texas"})[1]
        self.call("POST", "/me/seen", MEMBER, {"slug": "in-the-mood-for-love"})  # allowed, but not in the %
        r = self.call("POST", "/me/claims", MEMBER, {"screeningId": PAST})[1]
        fs = r["credits"]["filmsSeen"]
        self.assertEqual((fs["seen"], fs["kcs"], fs["elsewhere"], fs["total"]), (2, 1, 1, total))
        self.assertEqual(fs["pct"], round(200 / total))
        # never a credit, tier, achievement or streak
        self.assertEqual(r["credits"]["total"], 1)
        self.assertEqual(r["achievements"]["stats"]["films"], 1)
        self.assertEqual(sorted(r["credits"]["seenElsewhere"]), ["in-the-mood-for-love", "paris-texas"])
        # KCS attendance takes precedence over "seen elsewhere" for the same film
        self.call("POST", "/me/seen", MEMBER, {"slug": "the-royal-tenenbaums"})
        fs = self.call("GET", "/me", MEMBER)[1]["credits"]["filmsSeen"]
        self.assertEqual((fs["seen"], fs["kcs"], fs["elsewhere"]), (2, 1, 1))
        # untick
        fs = self.call("POST", "/me/seen", MEMBER, {"slug": "paris-texas", "seen": False})[1]["credits"]["filmsSeen"]
        self.assertEqual((fs["seen"], fs["elsewhere"]), (1, 0))
        self.assertEqual(self.call("GET", "/admin/overview", BOSS)[1]["members"][0]["total"], 1)

    def test_zubyria_regular(self):
        for sid in ("2025-05-24_cinema-paradiso", "2025-09-13_the-russian-woodpecker"):
            r = self.call("POST", "/me/claims", MEMBER, {"screeningId": sid})[1]
        got = {x["id"]: x for x in r["achievements"]["items"]}
        self.assertEqual((got["countryside"]["earned"], got["zubyria_regular"]["value"], got["zubyria_regular"]["earned"]), (True, 2, False))
        r = self.call("POST", "/me/claims", MEMBER, {"screeningId": "2025-12-25_its-a-wonderful-life"})[1]
        self.assertTrue({x["id"]: x for x in r["achievements"]["items"]}["zubyria_regular"]["earned"])

    def test_avatars_and_private_photo(self):
        m = self.call("GET", "/me", MEMBER)[1]["member"]
        self.assertEqual(m["avatar"]["kind"], "preset")
        self.assertIn(m["avatar"]["id"], photos.PRESETS)
        self.assertEqual(self.call("PUT", "/me", MEMBER, {"avatarPreset": "critic"})[1]["member"]["avatar"]["id"], "critic")
        self.assertEqual(self.call("PUT", "/me", MEMBER, {"avatarPreset": "mickey"})[0], 400)
        self.assertEqual(self.call("POST", "/me/avatar", MEMBER, {"image": GIF})[1]["error"], "bad_type")
        too_big = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * (5 * 1024 * 1024)).decode()
        self.assertEqual(self.call("POST", "/me/avatar", MEMBER, {"image": too_big})[1]["error"], "too_large")
        s, b = self.call("POST", "/me/avatar", MEMBER, {"image": "data:image/png;base64," + PNG})
        url = b["member"]["avatar"]["url"]
        self.assertTrue(url.startswith("/media/avatars/") and "sub-member" not in url)
        self.assertEqual(len(boto3.client("s3").list_objects_v2(Bucket="site-test").get("Contents", [])), 1)
        self.call("POST", "/me/avatar", MEMBER, {"clear": True})  # back to the default; old file removed
        self.assertEqual(boto3.client("s3").list_objects_v2(Bucket="site-test").get("KeyCount"), 0)
        # private photo: admin only, never in member/public responses
        self.assertEqual(self.call("POST", "/admin/member/photo", MEMBER, {"sub": "sub-member", "image": PNG})[0], 403)
        s, b = self.call("POST", "/admin/member/photo", BOSS, {"sub": "sub-member", "image": PNG})
        self.assertTrue(b["privatePhoto"].startswith("data:image/png;base64,"))
        self.assertTrue(self.call("GET", "/admin/member", BOSS, query={"sub": "sub-member"})[1]["privatePhoto"])
        for path, who in (("/me", MEMBER), ("/admin/overview", BOSS)):
            self.assertNotIn("privatePhoto", json.dumps(self.call("GET", path, who)[1]))
        self.assertNotIn("members/sub-member", json.dumps(self.call("GET", "/me", MEMBER)[1]))
        # Admin lists (Chad 2026-12-04) show it through a 1-hour signed link only, never the image data
        self.assertIn("X-Amz-Signature", json.dumps(self.call("GET", "/admin/overview", BOSS)[1]))
        self.assertEqual(boto3.client("s3").list_objects_v2(Bucket="site-test").get("KeyCount"), 0)
        self.call("POST", "/admin/member/photo", BOSS, {"sub": "sub-member", "clear": True})
        self.assertIsNone(self.call("GET", "/admin/member", BOSS, query={"sub": "sub-member"})[1]["privatePhoto"])

    def test_orders_bad_csv(self):
        s, b = self.call("POST", "/admin/orders/preview", BOSS, {"csv": "a,b\n1,2\n"})
        self.assertEqual(s, 200)
        self.assertIn("Missing column", b["problems"][0])
        self.assertEqual(self.call("POST", "/admin/orders/preview", BOSS, {"csv": ""})[0], 400)


if __name__ == "__main__":
    unittest.main()


SLEUTH = "2026-12-06_sleuth"


class RsvpTests(unittest.TestCase):
    """Seat requests for private (Intermission) screenings. Reuses ApiTests' fixtures, not its tests."""
    setUpClass = classmethod(ApiTests.setUpClass.__func__)
    tearDownClass = classmethod(ApiTests.tearDownClass.__func__)
    tearDown = ApiTests.tearDown
    call = ApiTests.call

    def setUp(self):
        ApiTests.setUp(self)
        from kcs import mailer, rsvp
        self.rsvp = rsvp
        self.sent, self.htmls, self.replyto = [], [], []
        p = mock.patch.object(mailer, "send", side_effect=lambda to, subj, text, kind="mail", html=None, reply_to="": self.sent.append((to, subj, text, kind)) or self.htmls.append(html) or self.replyto.append(reply_to) or True)
        p.start()
        self.addCleanup(p.stop)
        self.now = "2026-11-28T10:00"
        p2 = mock.patch.object(rsvp, "now_kyiv", side_effect=lambda: self.now)
        p2.start()
        self.addCleanup(p2.stop)

    def member(self, n):
        c = {"sub": f"sub-r{n}", "email": f"r{n}@example.com", "token_use": "id"}
        self.call("GET", "/me", c)
        self.call("PUT", "/me", c, {"name": f"Guest {n}", "telegram": f"guest_{n}x"})
        return c

    def test_default_details_in_approval_email_only(self):
        # Chad 2026-12-17: one admin-set text (his address link) added to every approval email
        self.assertEqual(self.call("POST", "/admin/rsvp-default-details", MEMBER, {"details": "x"})[0], 403)
        self.assertEqual(self.call("POST", "/admin/rsvp-default-details", BOSS, {"details": "y" * 1501})[1]["error"], "too_long")
        self.assertEqual(self.call("POST", "/admin/rsvp-default-details", BOSS, {"details": "How to find us: https://example.org/where"})[0], 200)
        self.assertEqual(self.call("GET", "/admin/rsvps", BOSS)[1]["defaultDetails"], "How to find us: https://example.org/where")
        self.call("POST", "/admin/rsvp-config", BOSS, {"screeningId": SLEUTH, "seats": 10, "details": "Ring twice"})
        a, b = self.member(1), self.member(2)
        for m in (a, b):
            self.call("POST", "/me/rsvp", m, {"screeningId": SLEUTH})
        self.assertNotIn("example.org", json.dumps(self.call("GET", "/me/private-screenings", a)[1]))
        self.sent.clear()
        self.call("POST", "/admin/rsvps", BOSS, {"action": "approve", "items": [{"sub": a["sub"], "screeningId": SLEUTH}]})
        self.call("POST", "/admin/rsvps", BOSS, {"action": "decline", "items": [{"sub": b["sub"], "screeningId": SLEUTH}]})
        approve, decline = self.sent[0][2], self.sent[1][2]
        self.assertIn("Ring twice\n\nHow to find us: https://example.org/where", approve)
        self.assertEqual(approve.count("https://example.org/where"), 2)  # EN + UK parts, once each
        self.assertNotIn("example.org", decline)
        # saved details that already include it: not added twice
        self.assertEqual(self.rsvp.approval_details("Lane 9\nHow to find us: https://example.org/where",
                                                    "How to find us: https://example.org/where"),
                         "Lane 9\nHow to find us: https://example.org/where")
        self.assertEqual(self.rsvp.approval_details("", "Link"), "Link")
        self.assertEqual(self.rsvp.approval_details("Lane 9", ""), "Lane 9")

    def test_request_flow_details_never_public(self):
        # admin sets details: never in member responses or catalog
        r = self.call("POST", "/admin/rsvp-config", BOSS, {"screeningId": SLEUTH, "seats": 10, "time": "18:30",
                                                          "closes": "", "details": "Secret Street 7, ring twice"})
        self.assertEqual(r[0], 200)
        self.assertEqual((r[1]["conf"]["seats"], r[1]["conf"]["closes"]), (10, "2026-12-06T17:30"))
        self.assertEqual(self.call("POST", "/admin/rsvp-config", MEMBER, {"screeningId": SLEUTH})[0], 403)
        self.assertEqual(self.call("POST", "/admin/rsvp-config", BOSS, {"screeningId": SLEUTH, "time": "7pm"})[1]["error"], "bad_time")
        self.assertEqual(self.call("POST", "/admin/rsvp-config", BOSS, {"screeningId": FUTURE})[1]["error"], "bad_screening")
        self.call("POST", "/admin/rsvp-config", BOSS, {"screeningId": SLEUTH, "seats": 10, "time": "18:30", "details": "Secret Street 7, ring twice"})
        ps = self.call("GET", "/me/private-screenings", MEMBER)[1]
        self.assertEqual(ps["rsvp"][SLEUTH], {"time": "18:30", "closes": "2026-12-06T17:30", "open": True})
        self.assertNotIn("Secret", json.dumps(ps))
        # request: admin emailed, member status requested
        self.assertEqual(self.call("POST", "/me/rsvp", MEMBER, {"screeningId": FUTURE})[1]["error"], "bad_screening")
        self.assertEqual(self.call("POST", "/me/rsvp", MEMBER, {"screeningId": "2026-11-22_roman-holiday"})[1]["error"], "not_upcoming")
        r = self.call("POST", "/me/rsvp", MEMBER, {"screeningId": SLEUTH, "note": "Bringing nothing but snacks"})
        self.assertEqual(r[1]["error"], "contact_required")  # no display name / Telegram / WhatsApp yet
        self.assertEqual(len(self.sent), 0)
        r = self.call("POST", "/me/rsvp", MEMBER, {"screeningId": SLEUTH, "note": "Bringing nothing but snacks",
                                                   "name": "Mem", "whatsapp": "+380 (67) 123-45-67"})
        self.assertEqual(self.call("GET", "/me", MEMBER)[1]["member"]["whatsapp"], "+380671234567")  # saved to the profile
        self.assertEqual(r[1]["rsvp"][SLEUTH]["status"], "requested")
        self.assertNotIn("Secret", json.dumps(r[1]))
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.sent[0][0], "chad@graciafilms.com")
        self.assertIn("Bringing nothing but snacks", self.sent[0][2])
        self.assertNotIn("Secret", self.sent[0][2])
        # repeat = note update, no second admin email
        self.call("POST", "/me/rsvp", MEMBER, {"screeningId": SLEUTH, "note": "edited"})
        self.assertEqual(len(self.sent), 1)
        # admin list
        a = self.call("GET", "/admin/rsvps", BOSS)[1]
        ids = [s["screeningId"] for s in a["screenings"]]
        today = lf.screenings.today_kyiv()
        up, past = [i for i in ids if i[:10] >= today], [i for i in ids if i[:10] < today]
        self.assertEqual(ids, sorted(up) + sorted(past, reverse=True))  # soonest upcoming first, then recent past
        sl = [s for s in a["screenings"] if s["screeningId"] == SLEUTH][0]
        self.assertEqual((sl["approved"], sl["conf"]["details"], sl["requests"][0]["note"]), (0, "Secret Street 7, ring twice", "edited"))
        self.assertEqual(self.call("GET", "/admin/rsvps", MEMBER)[0], 403)
        # approve: email with details to the member, credit held until the date passes
        r = self.call("POST", "/admin/rsvps", BOSS, {"action": "approve", "items": [{"sub": "sub-member", "screeningId": SLEUTH}]})[1]
        self.assertEqual((r["done"], r["mailed"]), (1, 1))
        to, subj, text, kind = self.sent[-1]
        self.assertEqual((to, kind), ("member@example.com", "rsvp-approved"))
        self.assertIn("Secret Street 7", text)
        self.assertIn("Sunday 6 December 2026, 18:30", text)
        self.assertIn("неділя, 6 грудня 2026, о 18:30", text)
        me = self.call("GET", "/me", MEMBER)[1]
        self.assertEqual(me["credits"]["total"], 0)  # not yet
        self.assertEqual(self.call("GET", "/me/private-screenings", MEMBER)[1]["rsvp"][SLEUTH]["status"], "approved")
        # after the date: counts as attendance; no-show removes it, attended restores it
        with mock.patch.object(screenings, "today_kyiv", return_value="2026-12-07"):
            me = self.call("GET", "/me", MEMBER)[1]
            self.assertEqual(me["credits"]["total"], 1)
            self.assertEqual(me["credits"]["attended"][0]["screeningId"], SLEUTH)
            self.call("POST", "/admin/rsvps", BOSS, {"action": "noshow", "items": [{"sub": "sub-member", "screeningId": SLEUTH}]})
            self.assertEqual(self.call("GET", "/me", MEMBER)[1]["credits"]["total"], 0)
            a = self.call("GET", "/admin/rsvps", BOSS, query={"sid": SLEUTH})[1]["screenings"][0]
            self.assertTrue(a["requests"][0]["noShow"])
            self.call("POST", "/admin/rsvps", BOSS, {"action": "attended", "items": [{"sub": "sub-member", "screeningId": SLEUTH}]})
            self.assertEqual(self.call("GET", "/me", MEMBER)[1]["credits"]["total"], 1)
            self.assertEqual(self.call("POST", "/me/rsvp", MEMBER, {"screeningId": SLEUTH, "cancel": True})[1]["error"], "not_upcoming")

    def test_waitlist_decline_close_cancel(self):
        self.call("POST", "/admin/rsvp-config", BOSS, {"screeningId": SLEUTH, "seats": 2})
        guests = [self.member(i) for i in range(4)]
        for g in guests:
            self.assertEqual(self.call("POST", "/me/rsvp", g, {"screeningId": SLEUTH})[0], 200)
        self.call("POST", "/admin/rsvps", BOSS, {"action": "approve", "items": [{"sub": g["sub"], "screeningId": SLEUTH} for g in guests[:2]]})
        st = lambda g: self.call("GET", "/me/private-screenings", g)[1]["rsvp"][SLEUTH].get("status")
        self.assertEqual([st(g) for g in guests], ["approved", "approved", "waitlist", "waitlist"])
        a = self.call("GET", "/admin/rsvps", BOSS, query={"sid": SLEUTH})[1]["screenings"][0]
        self.assertEqual((a["approved"], a["conf"]["seats"]), (2, 2))
        # an approved guest cancels: seat frees, admin told, waitlist goes back to requested
        self.call("POST", "/me/rsvp", guests[0], {"screeningId": SLEUTH, "cancel": True})
        self.assertEqual(self.sent[-1][3], "rsvp-cancel")
        self.assertEqual([st(g) for g in guests], [None, "approved", "requested", "requested"])
        # decline: polite email, no details; can't re-request
        self.call("POST", "/admin/rsvp-config", BOSS, {"screeningId": SLEUTH, "seats": 2, "details": "Hidden Lane 3"})
        r = self.call("POST", "/admin/rsvps", BOSS, {"action": "decline", "items": [{"sub": guests[3]["sub"], "screeningId": SLEUTH}]})[1]
        self.assertEqual(r["mailed"], 1)
        self.assertEqual(self.sent[-1][3], "rsvp-declined")
        self.assertNotIn("Hidden Lane", self.sent[-1][2])
        self.assertEqual(st(guests[3]), "declined")
        self.assertEqual(self.call("POST", "/me/rsvp", guests[3], {"screeningId": SLEUTH})[1]["error"], "declined")
        # closing time: default 1 hour before the start (seats 2 conf has no time: 19:00 -> 18:00)
        self.now = "2026-12-06T17:59"
        self.assertTrue(self.call("GET", "/me/private-screenings", guests[0])[1]["rsvp"][SLEUTH]["open"])
        self.now = "2026-12-06T18:00"
        self.assertEqual(self.call("POST", "/me/rsvp", guests[0], {"screeningId": SLEUTH})[1]["error"], "rsvp_closed")
        self.assertFalse(self.call("GET", "/me/private-screenings", guests[0])[1]["rsvp"][SLEUTH]["open"])
        self.call("POST", "/admin/rsvp-config", BOSS, {"screeningId": SLEUTH, "seats": 2, "closes": "2026-12-06T18:30"})
        self.assertEqual(self.call("POST", "/me/rsvp", guests[0], {"screeningId": SLEUTH})[0], 200)

    def test_sleuth_default_seats(self):
        a = self.call("GET", "/admin/rsvps", BOSS, query={"sid": SLEUTH})[1]["screenings"][0]
        self.assertEqual((a["conf"]["seats"], a["conf"]["closes"], a["open"]), (10, "2026-12-06T18:00", True))


class BringListTests(RsvpTests):
    """"What to bring" for private screenings: the host ticks what he needs, approved guests pick one each."""
    test_request_flow_details_never_public = test_waitlist_decline_close_cancel = test_sleuth_default_seats = None
    def approve(self, c):
        self.call("POST", "/me/rsvp", c, {"screeningId": SLEUTH})
        self.call("POST", "/admin/rsvps", BOSS, {"action": "approve", "email": False, "items": [{"sub": c["sub"], "screeningId": SLEUTH}]})

    def test_bring_flow(self):
        a, b, c = self.member(1), self.member(2), self.member(3)
        self.approve(a)
        self.approve(b)
        self.call("POST", "/me/rsvp", c, {"screeningId": SLEUTH})  # requested only
        # nothing asked yet: no bring box
        self.assertNotIn("bring", self.call("GET", "/me/private-screenings", a)[1]["rsvp"][SLEUTH])
        # admin: catalog, quantities, a custom item, note; members can't
        self.assertEqual(self.call("POST", "/admin/rsvp-bring", a, {"screeningId": SLEUTH})[0], 403)
        r = self.call("POST", "/admin/rsvp-bring", BOSS, {"screeningId": SLEUTH, "note": "Moroccan-inspired food tonight!",
                      "items": {"red-wine": 2, "baguette": 1, "nope": 3, "cola": 0}, "custom": [{"label": "Mint tea", "qty": 1}]})[1]
        self.assertTrue(any(x["id"] == "drinks" for x in r["bring"]["catalog"]))
        cid = [k for k in r["bring"]["custom"]][0]
        self.assertEqual(r["bring"]["items"], {"red-wine": 2, "baguette": 1, cid: 1})
        # approved guest sees what's left + note; a requested member doesn't
        v = self.call("GET", "/me/private-screenings", a)[1]["rsvp"][SLEUTH]["bring"]
        self.assertEqual(v["note"], "Moroccan-inspired food tonight!")
        self.assertEqual([x["id"] for x in v["items"]], ["red-wine", "baguette", cid])
        self.assertNotIn("bring", self.call("GET", "/me/private-screenings", c)[1]["rsvp"][SLEUTH])
        self.assertEqual(self.call("POST", "/me/bring", c, {"screeningId": SLEUTH, "item": "baguette"})[1]["error"], "not_approved")
        # picks: one each; a taken slot disappears for others
        r = self.call("POST", "/me/bring", a, {"screeningId": SLEUTH, "item": "baguette"})[1]
        self.assertEqual(r["rsvp"][SLEUTH]["bring"]["mine"], "baguette")
        self.assertEqual(self.call("POST", "/me/bring", b, {"screeningId": SLEUTH, "item": "baguette"})[1]["error"], "taken")
        ids = [x["id"] for x in self.call("GET", "/me/private-screenings", b)[1]["rsvp"][SLEUTH]["bring"]["items"]]
        self.assertNotIn("baguette", ids)
        self.assertEqual(self.call("POST", "/me/bring", b, {"screeningId": SLEUTH, "item": "cola"})[1]["error"], "taken")  # not asked for
        self.call("POST", "/me/bring", b, {"screeningId": SLEUTH, "item": "red-wine"})
        # changing your pick frees the old one
        self.call("POST", "/me/bring", a, {"screeningId": SLEUTH, "item": "red-wine"})  # 2 bottles asked: second slot
        adm = self.call("GET", "/admin/rsvps", BOSS, query={"sid": SLEUTH})[1]["screenings"][0]["bring"]
        self.assertEqual(adm["left"], {"red-wine": 0, "baguette": 1, cid: 1})
        self.assertEqual(sorted(x["name"] for x in adm["claims"]), ["Guest 1", "Guest 2"])
        self.assertEqual(self.call("POST", "/me/bring", c, {"screeningId": SLEUTH, "item": "red-wine"})[1]["error"], "not_approved")
        # cancelling the seat puts the pick back
        self.call("POST", "/me/rsvp", a, {"screeningId": SLEUTH, "cancel": True})
        self.assertEqual(self.call("GET", "/admin/rsvps", BOSS, query={"sid": SLEUTH})[1]["screenings"][0]["bring"]["left"]["red-wine"], 1)
        # un-pick
        self.call("POST", "/me/bring", b, {"screeningId": SLEUTH, "item": ""})
        self.assertEqual(self.call("GET", "/admin/rsvps", BOSS, query={"sid": SLEUTH})[1]["screenings"][0]["bring"]["left"]["red-wine"], 2)
        # the approval email links to the list (only when something is asked for)
        self.call("POST", "/admin/rsvps", BOSS, {"action": "approve", "items": [{"sub": c["sub"], "screeningId": SLEUTH}]})
        text = self.sent[-1][2]
        self.assertIn("Moroccan-inspired food tonight!", text)
        self.assertIn("/film/sleuth#bring", text)
        self.assertIn("Оберіть одну позицію", text)

    def test_catalog_items_and_translations(self):
        from kcs import bring
        self.assertGreaterEqual(len(bring.ITEMS), 50)
        for i, x in bring.ITEMS.items():
            self.assertTrue(x["en"] and x["uk"] and x["en"] != x["uk"], i)


class RsvpGuestTests(RsvpTests):
    """+1 guests and the contact rule (inherits RsvpTests' fixtures; its own tests only)."""
    test_request_flow_details_never_public = test_waitlist_decline_close_cancel = test_sleuth_default_seats = None

    def test_contact_rule_and_whatsapp(self):
        c = {"sub": "sub-c", "email": "c@example.com", "token_use": "id"}
        self.call("GET", "/me", c)
        self.assertEqual(self.call("PUT", "/me", c, {"whatsapp": "12345"})[1]["error"], "bad_whatsapp")
        self.assertEqual(self.call("PUT", "/me", c, {"whatsapp": "0044 20 7946 0958"})[1]["member"]["whatsapp"], "+442079460958")
        self.assertEqual(self.call("POST", "/me/rsvp", c, {"screeningId": SLEUTH})[1]["error"], "contact_required")  # no name
        self.assertEqual(self.call("POST", "/me/rsvp", c, {"screeningId": SLEUTH, "name": "", "telegram": "x"})[1]["error"], "name_required")
        self.assertEqual(self.call("POST", "/me/rsvp", c, {"screeningId": SLEUTH, "name": "Cee", "whatsapp": ""})[1]["error"], "contact_required")
        self.assertEqual(self.call("POST", "/me/rsvp", c, {"screeningId": SLEUTH, "name": "Cee", "telegram": "t.me/Cee_Film"})[0], 200)
        me = self.call("GET", "/me", c)[1]["member"]
        self.assertEqual((me["name"], me["telegram"], me["whatsapp"]), ("Cee", "@cee_film", ""))
        self.assertIn("https://t.me/cee_film", self.sent[-1][2])
        # never on member-facing profile pages or the leaderboard
        prof = self.call("GET", "/me/member", MEMBER, query={"id": me["pid"]})[1]
        self.call("PUT", "/me", c, {"whatsapp": "+442079460958"})
        prof = json.dumps(self.call("GET", "/me/member", MEMBER, query={"id": me["pid"]})[1]) + json.dumps(self.call("GET", "/me/leaderboard", MEMBER)[1])
        self.assertNotIn("442079460958", prof)
        a = self.call("GET", "/admin/rsvps", BOSS, query={"sid": SLEUTH})[1]["screenings"][0]["requests"][0]
        self.assertEqual((a["whatsapp"], a["telegram"], a["email"]), ("+442079460958", "@cee_film", "c@example.com"))

    def test_guest_seats_and_approve_without_guest(self):
        self.call("POST", "/admin/rsvp-config", BOSS, {"screeningId": SLEUTH, "seats": 4, "details": "Lane 9"})
        g = [self.member(i) for i in range(4)]
        # typed-in guest names are refused since 2026-12-12 (the +1 needs an account); older requests keep theirs
        self.assertEqual(self.call("POST", "/me/rsvp", g[0], {"screeningId": SLEUTH, "guest": True, "guestName": "Anna"})[1]["error"], "guest_account_required")
        typed_guest(self, g[0], "Anna")
        typed_guest(self, g[1], "Bob")
        self.call("POST", "/me/rsvp", g[2], {"screeningId": SLEUTH})
        typed_guest(self, g[3], "Dee")
        self.assertEqual(self.call("POST", "/me/rsvp", g[1], {"screeningId": SLEUTH, "guest": True, "guestName": "Bobby"})[1]["error"], "guest_account_required")
        r = self.call("POST", "/me/rsvp", g[1], {"screeningId": SLEUTH, "guest": True, "guestName": "Bob", "note": "x"})[1]  # unchanged = fine
        self.assertEqual(r["rsvp"][SLEUTH]["guest"], "Bob")
        rsvp.set_note(g[1]["sub"], SLEUTH, "", "Bobby")
        self.call("POST", "/admin/rsvps", BOSS, {"action": "approve", "items": [{"sub": g[0]["sub"], "screeningId": SLEUTH}]})
        self.assertIn("Your guest Anna is confirmed too", self.sent[-1][2])
        self.assertIn("Lane 9", self.sent[-1][2])
        # 2 of 4 seats taken: g1 (+1) still fits, g3 (+1) too; approve g1 without guest
        self.call("POST", "/admin/rsvps", BOSS, {"action": "approve_solo", "items": [{"sub": g[1]["sub"], "screeningId": SLEUTH}]})
        self.assertIn("couldn't fit your guest, Bobby", self.sent[-1][2])
        a = self.call("GET", "/admin/rsvps", BOSS, query={"sid": SLEUTH})[1]["screenings"][0]
        self.assertEqual((a["seatsTaken"], a["approved"]), (3, 2))
        shown = {r["sub"]: r["shown"] for r in a["requests"]}
        self.assertEqual((shown[g[2]["sub"]], shown[g[3]["sub"]]), ("requested", "waitlist"))  # 1 seat left: +1 doesn't fit
        # after approval a guest can't be added or renamed (removing is allowed since 2026-12-06), note still editable
        self.assertEqual(self.call("POST", "/me/rsvp", g[0], {"screeningId": SLEUTH, "guest": True, "guestName": "New"})[1]["error"], "guest_account_required")
        self.assertEqual(self.call("POST", "/me/rsvp", g[0], {"screeningId": SLEUTH, "note": "hi"})[0], 200)
        # g3 drops the guest while still requested: fits again
        r = self.call("POST", "/me/rsvp", g[3], {"screeningId": SLEUTH, "guest": False})[1]
        self.assertEqual((r["rsvp"][SLEUTH]["status"], r["rsvp"][SLEUTH]["guest"]), ("requested", ""))
        # guests get no credit: g0's credit is one screening after the date
        with mock.patch.object(screenings, "today_kyiv", return_value="2026-12-07"):
            self.assertEqual(self.call("GET", "/me", g[0])[1]["credits"]["total"], 1)

    def test_club_emails_gate(self):
        from kcs import newsletter as nl
        self.club.stop()
        m = self.member(0)
        email = self.call("GET", "/me", m)[1]["member"]["email"]
        self.assertEqual(self.call("GET", "/me", m)[1]["member"]["clubEmails"], "off")
        n = len(self.sent)
        self.assertEqual(self.call("POST", "/me/rsvp", m, {"screeningId": SLEUTH})[1]["error"], "club_emails_required")
        self.assertEqual(self.call("POST", "/me/rsvp", BOSS, {"screeningId": SLEUTH, "name": "Boss", "telegram": "bossname"})[0], 200)  # admins never gated
        r = self.call("POST", "/me/club-emails", m, {"on": True})[1]["member"]
        self.assertEqual((r["clubEmails"], r["newsEmails"], nl.get_contact(email)["status"]), ("ok", True, "subscribed"))
        self.assertEqual(self.call("POST", "/me/rsvp", m, {"screeningId": SLEUTH})[0], 200)
        # off = leaving: unsubscribed + news off; an existing request can still be edited / cancelled
        r = self.call("POST", "/me/club-emails", m, {"on": False})[1]["member"]
        self.assertEqual((r["clubEmails"], r["newsEmails"], nl.get_contact(email)["status"]), ("off", False, "unsubscribed"))
        self.assertEqual(self.call("POST", "/me/rsvp", m, {"screeningId": SLEUTH, "note": "hi"})[0], 200)
        # unsubscribed earlier: turning it back on needs no confirm email (signed in = address proven)
        self.assertEqual(self.call("POST", "/me/club-emails", m, {"on": True})[1]["member"]["clubEmails"], "ok")
        # the email's unsubscribe link also turns KCS news off on the account
        tok = nl.get_contact(email)["token"] if nl.get_contact(email).get("token") else None
        if tok:
            self.call("POST", "/public/newsletter/unsubscribe", None, {"t": tok})
            self.assertEqual(self.call("GET", "/me", m)[1]["member"]["newsEmails"], False)
        # bounced: can't be turned on, must change email
        nl.suppress(email, "bounced")
        self.assertEqual(self.call("POST", "/me/club-emails", m, {"on": True})[1]["error"], "club_email_blocked")
        self.assertEqual(self.call("GET", "/me", m)[1]["member"]["clubEmails"], "blocked")
        self.assertEqual(len([x for x in self.sent[n:] if x[0] == email]), 0)  # nothing emailed to the member

    def test_plus_one_link_needs_an_account(self):
        self.call("POST", "/admin/rsvp-config", BOSS, {"screeningId": SLEUTH, "seats": 10, "details": "Lane 9"})
        h, g, x = self.member(0), self.member(1), self.member(2)
        self.assertEqual(self.call("POST", "/me/rsvp-guest-link", h, {"screeningId": SLEUTH})[1]["error"], "guest_locked")  # no request yet
        self.call("POST", "/me/rsvp", h, {"screeningId": SLEUTH})
        n = len(self.sent)
        tok = self.call("POST", "/me/rsvp-guest-link", h, {"screeningId": SLEUTH})[1]["token"]
        self.assertEqual(self.call("GET", "/me/private-screenings", h)[1]["rsvp"][SLEUTH]["guestToken"], tok)
        self.assertEqual(self.call("POST", "/me/rsvp-guest-link", h, {"screeningId": SLEUTH})[1]["token"], tok)  # same link
        # preview changes nothing; own link refused; a member with their own request can't join
        info = self.call("POST", "/me/plusone", g, {"token": tok})[1]
        self.assertEqual((info["screeningId"], info["host"]), (SLEUTH, h.get("name") or self.call("GET", "/me", h)[1]["member"]["name"]))
        self.assertEqual(self.call("POST", "/me/plusone", h, {"token": tok, "accept": True})[1]["error"], "own_link")
        self.call("POST", "/me/rsvp", x, {"screeningId": SLEUTH})
        self.assertEqual(self.call("POST", "/me/plusone", x, {"token": tok, "accept": True})[1]["error"], "has_own_request")
        n = len(self.sent)  # (x's request emailed the admin)
        # g joins (contact rule applies), the link is used up
        r = self.call("POST", "/me/plusone", g, {"token": tok, "accept": True})
        self.assertEqual(r[0], 200)
        gname = self.call("GET", "/me", g)[1]["member"]["name"]
        self.assertEqual(r[1]["rsvp"][SLEUTH]["guestOf"]["status"], "requested")
        self.assertEqual(self.call("POST", "/me/plusone", x, {"token": tok})[1]["error"], "guest_link_invalid")
        hv = self.call("GET", "/me/private-screenings", h)[1]["rsvp"][SLEUTH]
        self.assertEqual((hv["guest"], hv["guestLinked"], "guestToken" in hv), (gname, True, False))
        self.assertEqual(len(self.sent), n)  # nothing emailed so far
        adm = [q for q in self.call("GET", "/admin/rsvps", BOSS, query={"sid": SLEUTH})[1]["screenings"][0]["requests"] if q["sub"] == h["sub"]][0]
        self.assertEqual(adm["guestMember"]["sub"], g["sub"])
        # approve: both credited, both emailed (the +1 gets the details too)
        self.call("POST", "/admin/rsvps", BOSS, {"action": "approve", "items": [{"sub": h["sub"], "screeningId": SLEUTH}]})
        to = [m[0] for m in self.sent[n:]]
        self.assertEqual(len(to), 2)
        self.assertIn("as ", self.sent[-1][2])
        self.assertIn("Lane 9", self.sent[-1][2])
        self.assertEqual(self.call("GET", "/me/private-screenings", g)[1]["rsvp"][SLEUTH]["guestOf"]["status"], "approved")
        with mock.patch.object(screenings, "today_kyiv", return_value="2026-12-07"):
            self.assertEqual(self.call("GET", "/me", g)[1]["credits"]["total"], 1)
        # the guest drops out: host keeps their seat, guest credit gone, admin told
        self.call("POST", "/me/plusone", g, {"screeningId": SLEUTH, "leave": True})
        hv = self.call("GET", "/me/private-screenings", h)[1]["rsvp"][SLEUTH]
        self.assertEqual((hv["status"], hv["guest"]), ("approved", ""))
        self.assertNotIn(SLEUTH, [k for k, v in self.call("GET", "/me/private-screenings", g)[1]["rsvp"].items() if v.get("guestOf")])
        with mock.patch.object(screenings, "today_kyiv", return_value="2026-12-07"):
            self.assertEqual(self.call("GET", "/me", g)[1]["credits"]["total"], 0)

    def test_invite_only_screening(self):
        xmas = "2026-12-25_the-thin-man"
        self.assertTrue(screenings.get(xmas)["private"] and screenings.get(xmas)["inviteOnly"])
        a, b = self.member(0), self.member(1)
        # not invited: invisible everywhere a member looks, and a seat request is refused like an unknown screening
        for c in (a, b):
            p = self.call("GET", "/me/private-screenings", c)[1]
            self.assertEqual((p["screenings"], xmas in p["rsvp"], "the-thin-man" in p["films"]), ([], False, False))
        self.assertEqual(self.call("POST", "/me/rsvp", a, {"screeningId": xmas})[1]["error"], "bad_screening")
        # admin invites a: a sees it and can request; b still sees nothing; nothing is emailed by inviting
        n = len(self.sent)
        r = self.call("POST", "/admin/rsvp-invite", BOSS, {"screeningId": xmas, "sub": a["sub"], "invite": True})[1]
        self.assertEqual((r["inviteOnly"], [x["sub"] for x in r["invited"]]), (True, [a["sub"]]))
        self.assertEqual(len(self.sent), n)
        p = self.call("GET", "/me/private-screenings", a)[1]
        self.assertEqual(([s["id"] for s in p["screenings"]], xmas in p["rsvp"], "the-thin-man" in p["films"]), ([xmas], True, True))
        self.assertEqual(self.call("POST", "/me/rsvp", a, {"screeningId": xmas})[0], 200)
        self.assertEqual(self.call("GET", "/me/private-screenings", b)[1]["screenings"], [])
        self.assertEqual(self.call("POST", "/me/rsvp", b, {"screeningId": xmas})[1]["error"], "bad_screening")
        # admin sees the list; members can't call the admin route; non invite-only screenings refuse invites
        adm = self.call("GET", "/admin/rsvps", BOSS, query={"sid": xmas})[1]["screenings"][0]
        self.assertEqual(([x["sub"] for x in adm["invited"]], len(adm["requests"])), ([a["sub"]], 1))
        self.assertEqual(self.call("POST", "/admin/rsvp-invite", a, {"screeningId": xmas, "sub": b["sub"]})[0], 403)
        self.assertEqual(self.call("POST", "/admin/rsvp-invite", BOSS, {"screeningId": SLEUTH, "sub": b["sub"]})[0], 400)
        # removed from the list: a keeps access through the request already made
        self.call("POST", "/admin/rsvp-invite", BOSS, {"screeningId": xmas, "sub": a["sub"], "invite": False})
        self.assertEqual(len(self.call("GET", "/me/private-screenings", a)[1]["screenings"]), 1)
        self.assertFalse(self.call("GET", "/admin/rsvps", BOSS, query={"sid": SLEUTH})[1]["screenings"][0]["inviteOnly"])

    def test_invite_link(self):
        xmas = "2026-12-25_the-thin-man"
        a, b = self.member(5), self.member(6)
        tok = self.call("GET", "/admin/rsvps", BOSS, query={"sid": xmas})[1]["screenings"][0]["inviteToken"]
        self.assertTrue(tok)
        n = len(self.sent)
        r = self.call("POST", "/me/invite", a, {"token": tok})
        self.assertEqual((r[0], r[1]["slug"]), (200, "the-thin-man"))
        self.assertEqual(self.call("POST", "/me/invite", a, {"token": tok})[0], 200)  # again: harmless
        self.assertEqual([s["id"] for s in self.call("GET", "/me/private-screenings", a)[1]["screenings"]], [xmas])
        self.assertEqual(self.call("POST", "/me/rsvp", a, {"screeningId": xmas})[0], 200)
        self.assertEqual(self.call("POST", "/me/invite", b, {"token": "nope"})[1]["error"], "invite_invalid")
        self.assertEqual(self.call("POST", "/me/invite", b, {})[0], 404)
        # reset: the old link is dead, a's place on the list stays; nothing emailed except a's seat-request notice
        new = self.call("POST", "/admin/rsvp-invite-link", BOSS, {"screeningId": xmas, "reset": True})[1]["token"]
        self.assertNotEqual(new, tok)
        self.assertEqual(self.call("POST", "/me/invite", b, {"token": tok})[0], 404)
        self.assertEqual(self.call("POST", "/me/invite", b, {"token": new})[0], 200)
        self.assertEqual(self.call("GET", "/admin/rsvps", BOSS, query={"sid": xmas})[1]["screenings"][0]["inviteToken"], new)
        self.assertTrue(all(m[0] != a["email"] and m[0] != b["email"] for m in self.sent[n:]))
        self.assertEqual(self.call("POST", "/admin/rsvp-invite-link", a, {"screeningId": xmas})[0], 403)
        self.assertEqual(self.call("POST", "/admin/rsvp-invite-link", BOSS, {"screeningId": SLEUTH})[0], 400)
        # readable link name
        self.assertEqual(self.call("POST", "/admin/rsvp-invite-link", BOSS, {"screeningId": xmas, "name": "admin"})[0], 400)
        self.assertEqual(self.call("POST", "/admin/rsvp-invite-link", BOSS, {"screeningId": xmas, "name": "Bad Name"})[0], 400)
        pretty = "christmas-feast-2026"
        r = self.call("POST", "/admin/rsvp-invite-link", BOSS, {"screeningId": xmas, "name": pretty})[1]
        self.assertEqual(r["name"], pretty)
        self.assertEqual(self.call("GET", "/public/invite-check", query={"t": pretty})[1]["ok"], True)
        self.assertEqual(self.call("GET", "/public/invite-check", query={"t": new})[1]["ok"], False)
        self.assertEqual(self.call("GET", "/public/invite-check", query={"t": "nothing-here"})[1]["ok"], False)
        c = self.member(7)
        self.assertEqual(self.call("POST", "/me/invite", c, {"token": pretty})[1]["slug"], "the-thin-man")

    def test_rsvp_sort_and_decision_note(self):
        self.call("POST", "/admin/rsvp-config", BOSS, {"screeningId": SLEUTH, "seats": 4, "details": "Lane 9"})
        g = [self.member(i) for i in range(5)]
        for i in (0, 1, 2, 3, 4):
            self.call("POST", "/me/rsvp", g[i], {"screeningId": SLEUTH})
        self.call("POST", "/admin/rsvps", BOSS, {"action": "approve", "items": [{"sub": g[1]["sub"], "screeningId": SLEUTH}]})
        n = len(self.sent)
        r = self.call("POST", "/admin/rsvps", BOSS, {"action": "decline", "note": "Sorry, we're full this time, you're first in line next week.",
                                                     "items": [{"sub": g[0]["sub"], "screeningId": SLEUTH}]})[1]
        self.assertEqual((r["done"], r["mailed"]), (1, 1))
        mail = self.sent[-1][2]
        self.assertIn("A note from us: Sorry, we're full this time, you're first in line next week.", mail)
        self.assertIn("Наша примітка: Sorry, we're full", mail)
        self.assertEqual(len(self.sent), n + 1)
        # bulk approve with a note: both emails carry it, stored on both
        self.call("POST", "/admin/rsvps", BOSS, {"action": "approve", "note": "Bring a cushion", "items": [{"sub": g[2]["sub"], "screeningId": SLEUTH}, {"sub": g[3]["sub"], "screeningId": SLEUTH}]})
        self.assertTrue(all("A note from us: Bring a cushion" in m[2] and "Lane 9" in m[2] for m in self.sent[-2:]))
        self.assertLess(self.sent[-1][2].index("A note from us"), self.sent[-1][2].index("See you there"))
        a = self.call("GET", "/admin/rsvps", BOSS, query={"sid": SLEUTH})[1]["screenings"][0]
        # undecided first, then waitlist, approved (oldest first), declined
        self.assertEqual([(x["sub"], x["shown"]) for x in a["requests"]],
                         [(g[4]["sub"], "requested"), (g[1]["sub"], "approved"), (g[2]["sub"], "approved"), (g[3]["sub"], "approved"), (g[0]["sub"], "declined")])
        notes = {x["sub"]: x["decisionNote"] for x in a["requests"]}
        self.assertEqual((notes[g[0]["sub"]], notes[g[2]["sub"]], notes[g[1]["sub"]]), ("Sorry, we're full this time, you're first in line next week.", "Bring a cushion", ""))
        # members never see the admin's note field or the internal view
        self.assertNotIn("decisionNote", json.dumps(self.call("GET", "/me/private-screenings", g[0])[1]))
        # waitlist sorts before approved
        self.call("POST", "/admin/rsvp-config", BOSS, {"screeningId": SLEUTH, "seats": 3, "details": "Lane 9"})
        a = self.call("GET", "/admin/rsvps", BOSS, query={"sid": SLEUTH})[1]["screenings"][0]
        self.assertEqual([x["shown"] for x in a["requests"]], ["waitlist", "approved", "approved", "approved", "declined"])

    def test_admin_sees_photo_and_real_name(self):
        c = self.member(1)
        self.call("POST", "/admin/member/profile", BOSS, {"sub": c["sub"], "internalName": "Hanna Kostiv"})
        self.call("POST", "/me/rsvp", c, {"screeningId": SLEUTH})
        row = lambda: self.call("GET", "/admin/rsvps", BOSS, query={"sid": SLEUTH})[1]["screenings"][0]["requests"][0]
        self.assertEqual((row()["internalName"], row()["photo"]), ("Hanna Kostiv", None))
        self.assertEqual(self.call("POST", "/admin/member/photo", BOSS, {"sub": c["sub"], "image": PNG})[0], 200)
        url = row()["photo"]
        self.assertIn("private-test", url)
        self.assertIn("members/" + c["sub"] + "/photo", url)
        self.assertIn("X-Amz-Signature", url)
        ov = {m["sub"]: m for m in self.call("GET", "/admin/overview", BOSS)[1]["members"]}
        self.assertTrue(ov[c["sub"]]["photo"])
        self.assertTrue(self.call("GET", "/admin/member", BOSS, query={"sub": c["sub"]})[1]["member"]["photo"])
        # member-facing responses never carry it
        for path in ("/me", "/me/leaderboard"):
            self.assertNotIn("private-test", json.dumps(self.call("GET", path, c)[1]))
        pid = self.call("GET", "/me", c)[1]["member"]["pid"]
        self.assertNotIn("private-test", json.dumps(self.call("GET", "/me/member", MEMBER, query={"id": pid})[1]))
        self.assertNotIn("Hanna Kostiv", json.dumps(self.call("GET", "/me/member", MEMBER, query={"id": pid})[1]))
        self.call("POST", "/admin/member/photo", BOSS, {"sub": c["sub"], "clear": True})
        self.assertIsNone(row()["photo"])


class MemberAdminPanelTests(RsvpTests):
    """One admin member page: everything admin-only comes from GET /admin/member (sub or pid), never /me/member."""
    test_request_flow_details_never_public = test_waitlist_decline_close_cancel = test_sleuth_default_seats = None

    def test_admin_member_page_data_only_for_admins(self):
        g = self.member(1)
        self.call("PUT", "/me", g, {"whatsapp": "+380671112233", "bio": "Loves noir"})
        self.call("POST", "/admin/member/profile", BOSS, {"sub": g["sub"], "internalName": "Gee Internal"})
        self.assertEqual(self.call("POST", "/admin/member/profile", MEMBER, {"sub": g["sub"], "adminNotes": "x"})[0], 403)
        r = self.call("POST", "/admin/member/profile", BOSS, {"sub": g["sub"], "adminNotes": "Met at Zubyria.\nPrefers WhatsApp."})[1]
        self.assertEqual(r["member"]["adminNotes"], "Met at Zubyria.\nPrefers WhatsApp.")
        typed_guest(self, g, "Pal", note="late")
        self.call("POST", "/admin/credits", BOSS, {"sub": g["sub"], "screeningId": PAST})
        self.call("POST", "/me/claims", g, {"screeningId": PAST2})
        self.call("POST", "/me/rating", g, {"slug": "the-royal-tenenbaums", "rating": 4.5})
        self.call("POST", "/me/review", g, {"slug": "the-royal-tenenbaums", "text": "Sad and funny"})
        pid = self.call("GET", "/me", g)[1]["member"]["pid"]
        self.assertTrue(store.get_profile(g["sub"]).get("lastSeenAt"))
        # members: the normal profile, nothing admin-only, and no access to the admin endpoint
        self.call("GET", "/me", MEMBER)
        for who in (MEMBER, BOSS):
            b = self.call("GET", "/me/member", who, query={"id": pid})[1]
            self.assertNotIn("admin", b["profile"])
            dump = json.dumps(b)
            for secret in ("r1@example.com", "380671112233", "Gee Internal", "guest_1x", "Pal", "Zubyria"):
                self.assertNotIn(secret, dump)
        self.assertEqual(self.call("GET", "/admin/member", MEMBER, query={"pid": pid})[0], 403)
        # admin: everything, by pid
        s, a = self.call("GET", "/admin/member", BOSS, query={"pid": pid})
        self.assertEqual(s, 200)
        m = a["member"]
        self.assertEqual((m["sub"], m["pid"], m["email"], m["whatsapp"], m["telegram"], m["internalName"], m["bio"]),
                         (g["sub"], pid, "r1@example.com", "+380671112233", "@guest_1x", "Gee Internal", "Loves noir"))
        self.assertIn("Prefers WhatsApp", m["adminNotes"])
        self.assertTrue(m["lastSeenAt"])
        self.assertEqual([(r["screeningId"], r["status"], r["guest"], r["note"]) for r in a["rsvps"]], [(SLEUTH, "requested", "Pal", "late")])
        self.assertEqual(a["ratings"], [{"slug": "the-royal-tenenbaums", "rating": 4.5, "review": "Sad and funny", "hidden": False}])
        self.assertEqual(a["summary"]["total"], 2)
        self.assertEqual(self.call("GET", "/admin/member", BOSS, query={"pid": "000000000000"})[0], 404)
        self.assertIn(pid, [x["pid"] for x in self.call("GET", "/admin/overview", BOSS)[1]["members"]])
        # hidden profile: members get 404; leaderboard links it for admins only
        self.call("PUT", "/me", g, {"profileHidden": True})
        self.assertEqual(self.call("GET", "/me/member", MEMBER, query={"id": pid})[0], 404)
        self.assertTrue(self.call("GET", "/admin/member", BOSS, query={"pid": pid})[1]["member"]["profileHidden"])
        lb = lambda who: {r["name"]: r["pid"] for r in self.call("GET", "/me/leaderboard", who)[1]["top"]}
        self.assertIsNone(lb(MEMBER)["Guest 1"])
        self.assertEqual(lb(BOSS)["Guest 1"], pid)


class WhatsAppTests(RsvpTests):
    """WhatsApp numbers validated with libphonenumber; stored invalid numbers are flagged, never silently fixed."""
    test_request_flow_details_never_public = test_waitlist_decline_close_cancel = test_sleuth_default_seats = None

    def test_validation_and_format(self):
        c = self.member(7)
        put = lambda body: self.call("PUT", "/me", c, body)
        self.assertEqual(put({"whatsapp": "+170341195061"})[1]["error"], "bad_whatsapp")   # US with an extra digit
        self.assertEqual(put({"whatsapp": "+380 12 345"})[1]["error"], "bad_whatsapp")
        m = put({"whatsapp": "+1 (703) 411-9506"})[1]["member"]
        self.assertEqual((m["whatsapp"], m["whatsappDisplay"], m["whatsappInvalid"]), ("+17034119506", "+1 703-411-9506", False))
        m = put({"whatsapp": "098 395 0448", "whatsappCountry": "UA"})[1]["member"]
        self.assertEqual((m["whatsapp"], m["whatsappDisplay"]), ("+380983950448", "+380 98 395 0448"))
        self.assertEqual(put({"whatsapp": "00380983950448"})[1]["member"]["whatsapp"], "+380983950448")
        self.assertEqual(put({"whatsapp": ""})[1]["member"]["whatsapp"], "")

    def test_stored_invalid_number_flagged(self):
        c = self.member(8)
        self.call("PUT", "/me", c, {"telegram": ""})
        store.update_profile(c["sub"], {"whatsapp": "+170341195061"})  # saved before validation was strict
        me = self.call("GET", "/me", c)[1]["member"]
        self.assertEqual((me["whatsapp"], me["whatsappInvalid"]), ("+170341195061", True))
        # an invalid number doesn't satisfy the contact rule
        self.assertEqual(self.call("POST", "/me/rsvp", c, {"screeningId": SLEUTH})[1]["error"], "contact_required")
        self.call("PUT", "/me", c, {"telegram": "guest_8x"})
        self.call("POST", "/me/rsvp", c, {"screeningId": SLEUTH})
        self.assertIn("CHECK NUMBER", self.sent[-1][2])
        row = self.call("GET", "/admin/rsvps", BOSS, query={"sid": SLEUTH})[1]["screenings"][0]["requests"][0]
        self.assertEqual((row["whatsappDisplay"], row["whatsappInvalid"]), ("+170341195061", True))
        self.assertTrue(self.call("GET", "/admin/member", BOSS, query={"sub": c["sub"]})[1]["member"]["whatsappInvalid"])
        ov = {x["sub"]: x["whatsappInvalid"] for x in self.call("GET", "/admin/overview", BOSS)[1]["members"]}
        self.assertTrue(ov[c["sub"]])
        # fixing it clears the flag
        self.assertFalse(self.call("PUT", "/me", c, {"whatsapp": "+17034119506"})[1]["member"]["whatsappInvalid"])


class AdminMemberEditTests(RsvpTests):
    """Admins edit any member field on the admin member page: same validation as Profile, logged, Cognito kept in sync."""
    test_request_flow_details_never_public = test_waitlist_decline_close_cancel = test_sleuth_default_seats = None

    def cognito_member(self, email):
        cg = boto3.client("cognito-idp")
        pool = cg.create_user_pool(PoolName="kcs-test", UsernameAttributes=["email"])["UserPool"]["Id"]
        os.environ["USER_POOL_ID"] = pool
        self.addCleanup(os.environ.pop, "USER_POOL_ID", None)
        u = cg.admin_create_user(UserPoolId=pool, Username=email, UserAttributes=[{"Name": "email", "Value": email}])["User"]
        sub = next(a["Value"] for a in u["Attributes"] if a["Name"] == "sub")
        return cg, pool, {"sub": sub, "email": email, "token_use": "id", "iat": 1000}

    def edit(self, sub, **kw):
        return self.call("POST", "/admin/member/edit", BOSS, dict(sub=sub, **kw))

    def test_edit_fields_same_validation_and_log(self):
        g = self.member(3)
        self.assertEqual(self.call("POST", "/admin/member/edit", MEMBER, {"sub": g["sub"], "name": "x"})[0], 403)
        for kw, code in (({"name": ""}, "name_required"), ({"telegram": "ab"}, "bad_telegram"), ({"whatsapp": "+170341195061"}, "bad_whatsapp"),
                         ({"bio": "x" * 601}, "bio_too_long"), ({"favourites": ["not-a-film"]}, "bad_favourites"), ({"email": "nope"}, "bad_email"),
                         ({"avatarPreset": "dragon"}, "bad_preset")):
            self.assertEqual(self.edit(g["sub"], **kw)[1]["error"], code)
        s, r = self.edit(g["sub"], name="Guest Three", telegram="https://t.me/Guest_Three", whatsapp="098 395 0448", whatsappCountry="UA",
                         bio="Fixed by admin", favourites=["casablanca"], profileHidden=True, leaderboard=False, twinOptIn=True, avatarPreset="usher")
        self.assertEqual(s, 200)
        p = store.get_profile(g["sub"])
        self.assertEqual((p["name"], p["telegram"], p["whatsapp"], p["bio"], p["favourites"], p["profileHidden"], p["leaderboard"], p["twinOptIn"], p["avatarPreset"]),
                         ("Guest Three", "guest_three", "+380983950448", "Fixed by admin", ["casablanca"], True, False, True, "usher"))
        a = self.call("GET", "/admin/member", BOSS, query={"sub": g["sub"]})[1]
        log = {e["field"]: (e["old"], e["new"], e["by"]) for e in a["edits"]}
        self.assertEqual(log["name"], ("Guest 1".replace("1", "3"), "Guest Three", "boss@example.com"))
        self.assertEqual(log["telegram"], ("@guest_3x", "@guest_three", "boss@example.com"))
        self.assertEqual(log["whatsapp"][1], "+380 98 395 0448")
        self.assertEqual(a["settings"], {"leaderboard": False, "twinOptIn": True, "telegramRaw": "@guest_three"})
        self.assertEqual((log["leaderboard"][:2], log["profileHidden"][:2]), (("on", "off"), ("off", "on")))
        # unchanged values aren't logged; avatar reset is
        n = len(a["edits"])
        self.edit(g["sub"], name="Guest Three")
        self.assertEqual(self.call("POST", "/admin/member/avatar", BOSS, {"sub": g["sub"], "clear": True})[0], 200)
        a = self.call("GET", "/admin/member", BOSS, query={"sub": g["sub"]})[1]
        self.assertEqual((len(a["edits"]), a["edits"][0]["field"]), (n + 1, "avatar"))
        self.assertEqual(self.call("POST", "/admin/member/avatar", MEMBER, {"sub": g["sub"], "clear": True})[0], 403)

    def test_email_change_syncs_cognito(self):
        cg, pool, m = self.cognito_member("old.address@example.com")
        self.call("GET", "/me", m)
        other = self.member(4)
        self.assertEqual(self.edit(m["sub"], email=other["email"])[1]["error"], "email_in_use")
        s, r = self.edit(m["sub"], email="New.Address@Example.com")
        self.assertEqual((s, r["changed"]), (200, ["email", "linkedEmail"]))
        u = cg.list_users(UserPoolId=pool, Filter=f'sub = "{m["sub"]}"')["Users"][0]
        attrs = {a["Name"]: a["Value"] for a in u["Attributes"]}
        self.assertEqual((attrs["email"], attrs["email_verified"]), ("new.address@example.com", "true"))
        self.assertEqual(store.get_profile(m["sub"])["email"], "new.address@example.com")
        self.assertEqual(store.member_by_email("old.address@example.com")["sub"], m["sub"])  # old address kept as linked email
        # the member's still-valid old token must not switch the profile back
        self.call("GET", "/me", m)
        self.assertEqual(store.get_profile(m["sub"])["email"], "new.address@example.com")
        # a token issued after the change carries the new address
        fresh = dict(m, email="new.address@example.com", iat=4102444800)
        self.assertEqual(self.call("GET", "/me", fresh)[1]["member"]["email"], "new.address@example.com")
        log = self.call("GET", "/admin/member", BOSS, query={"sub": m["sub"]})[1]["edits"]
        self.assertIn(("email", "old.address@example.com", "new.address@example.com"), [(e["field"], e["old"], e["new"]) for e in log])


FAKE_WH = "whsec_" + "fake-value-for-tests"  # obviously fake webhook signing value


class TicketSalesTests(RsvpTests):
    """Stripe ticket sales (test mode): settings, holds, checkout, signed webhook, refunds, CSV, keys in Secrets Manager."""
    test_request_flow_details_never_public = test_waitlist_decline_close_cancel = test_sleuth_default_seats = None
    SID = FUTURE  # 2026-12-09 In the Mood for Love (public)

    def setUp(self):
        super().setUp()
        from kcs import stripe_api, tickets
        self.sa, self.tk = stripe_api, tickets
        stripe_api._cache.update(at=-1e9, data=None)
        self.calls, self.n = [], 0

        def fake(method, path, params=None, idempotency_key=None, key=None):
            self.calls.append((method, path, params))
            if path == "/checkout/sessions" and method == "POST":
                self.n += 1
                return {"id": f"cs_test_{self.n}", "url": f"https://checkout.stripe.com/c/pay/cs_test_{self.n}"}
            if path == "/webhook_endpoints" and method == "POST":
                return {"id": "we_test_1", "secret": FAKE_WH}
            return {"id": "x", "status": "expired"}
        p = mock.patch.object(stripe_api, "request", side_effect=fake)
        p.start()
        self.addCleanup(p.stop)
        # members always have a display name (the site blocks until they set one); checkout puts it on the ticket
        store.ensure_profile(MEMBER["sub"], MEMBER["email"].lower(), None)
        store.update_profile(MEMBER["sub"], {"name": "Member One"})

    def raw(self, method, path, claims=None, body=None, headers=None, query=None, host="api.example.com"):
        e = {"rawPath": path, "requestContext": {"http": {"method": method}, "domainName": host}, "headers": headers or {}}
        if claims is not None:
            e["requestContext"]["authorizer"] = {"jwt": {"claims": claims}}
        if body is not None:
            e["body"] = body if isinstance(body, str) else json.dumps(body)
        if query:
            e["queryStringParameters"] = query
        r = lf.lambda_handler(e, None)
        return r["statusCode"], json.loads(r["body"])

    def webhook(self, event_obj, secret=FAKE_WH):
        import hashlib, hmac, time as _t
        body = json.dumps(event_obj)
        ts = int(_t.time())
        sig = hmac.new(secret.encode(), f"{ts}.{body}".encode(), hashlib.sha256).hexdigest()
        return self.raw("POST", "/public/stripe/webhook", body=body, headers={"Stripe-Signature": f"t={ts},v1={sig}"})

    def paid_event(self, n, amount=60000, livemode=False):
        create = [c for c in self.calls if c[1] == "/checkout/sessions" and c[0] == "POST"][n - 1][2]
        return {"type": "checkout.session.completed", "livemode": livemode, "data": {"object": {
            "id": f"cs_test_{n}", "payment_status": "paid", "amount_total": amount, "currency": "uah", "livemode": livemode,
            "payment_intent": f"pi_test_{n}", "metadata": create["metadata"], "customer_details": {"email": "member@example.com"}}}}

    def setup_sales(self, capacity=3):
        self.assertEqual(self.call("POST", "/admin/stripe/key", BOSS, {"secretKey": "nope"})[1]["error"], "bad_key")
        with mock.patch.object(lf, "live_allowed", return_value=False):  # the switch that kept live keys out until go-live
            self.assertEqual(self.call("POST", "/admin/stripe/key", BOSS, {"secretKey": "sk_live_" + "a" * 24})[1]["error"], "live_not_allowed")
        self.assertEqual(self.call("POST", "/admin/stripe/key", MEMBER, {"secretKey": "sk_test_" + "a" * 24})[0], 403)
        st = self.call("POST", "/admin/stripe/key", BOSS, {"secretKey": "sk_test_" + "a" * 24})[1]["stripe"]
        self.assertEqual((st["configured"], st["mode"], st["keyEnd"], st["webhook"]), (True, "test", "aaaa", False))
        self.assertNotIn("sk_test_", json.dumps(self.raw("GET", "/admin/tickets", BOSS)[1]))  # key never returned
        r = self.call("POST", "/admin/tickets/config", BOSS, {"screeningId": self.SID, "on": True, "price": "300", "currency": "UAH",
                                                             "capacity": capacity, "time": "19:30", "venue": "Kyiv Cinema", "host": "  Test Host "})
        self.assertEqual((r[0], r[1]["conf"]["host"]), (200, "Test Host"))
        self.assertEqual((r[1]["conf"]["price"], r[1]["conf"]["currency"], r[1]["conf"]["closes"]), (30000, "uah", "2026-12-09T19:30"))

    def test_host_field(self):
        base = {"screeningId": self.SID, "on": False, "price": "5", "currency": "usd", "capacity": 45, "time": "19:30", "venue": "Kino42"}
        self.assertEqual(self.call("POST", "/admin/tickets/config", MEMBER, dict(base, host="X"))[0], 403)
        self.assertEqual(self.call("POST", "/admin/tickets/config", BOSS, dict(base, host="Yulia Makogon"))[1]["conf"]["host"], "Yulia Makogon")
        # shown publicly even with sales off
        pub = self.call("GET", "/public/tickets")[1]
        self.assertEqual(pub["hosts"], {self.SID: "Yulia Makogon"})
        self.assertNotIn(self.SID, pub["tickets"])
        # a save without the field (old cached admin page) keeps it; an explicit blank clears it
        self.assertEqual(self.call("POST", "/admin/tickets/config", BOSS, base)[1]["conf"]["host"], "Yulia Makogon")
        self.assertEqual(self.call("POST", "/admin/tickets/config", BOSS, dict(base, host=""))[1]["conf"]["host"], "")
        self.assertEqual(self.call("GET", "/public/tickets")[1]["hosts"], {})
        # never on private (Intermission) screenings
        self.assertEqual(self.call("POST", "/admin/tickets/config", BOSS, dict(base, screeningId="2026-12-06_sleuth", host="X"))[1]["error"], "bad_screening")

    def test_venue_address(self):
        base = {"screeningId": self.SID, "on": True, "price": "5", "currency": "usd", "capacity": 45, "time": "19:30", "venue": "Kino42"}
        # Kino42 default (settings.json venues) when nothing is saved
        cf = self.call("POST", "/admin/tickets/config", BOSS, base)[1]["conf"]
        self.assertTrue(cf["addressDefault"])
        self.assertTrue(cf["address"].startswith("Kino42, Kostiantynivska St 11B, Kyiv"))
        self.assertIn("Костянтинівська, 11Б", cf["addressUk"])
        self.assertTrue(cf["mapUrl"].startswith("https://www.google.com/maps/"))
        pub = self.call("GET", "/public/tickets")[1]["tickets"][self.SID]
        self.assertEqual((pub["address"], pub["mapUrl"]), (cf["address"], cf["mapUrl"]))
        # explicit values win; a save without the fields keeps them; bad map links refused
        cf = self.call("POST", "/admin/tickets/config", BOSS, dict(base, address="A en", addressUk="A uk", mapUrl="https://maps.example/x"))[1]["conf"]
        self.assertEqual((cf["address"], cf["addressUk"], cf["mapUrl"], cf["addressDefault"]), ("A en", "A uk", "https://maps.example/x", False))
        self.assertEqual(self.call("POST", "/admin/tickets/config", BOSS, base)[1]["conf"]["address"], "A en")
        self.assertEqual(self.call("POST", "/admin/tickets/config", BOSS, dict(base, mapUrl="javascript:alert(1)"))[1]["error"], "bad_map_url")
        # other venues: no default address
        cf = self.call("POST", "/admin/tickets/config", BOSS, dict(base, venue="Elsewhere", address="", addressUk="", mapUrl=""))[1]["conf"]
        self.assertEqual((cf["address"], cf["mapUrl"]), ("", ""))
        # email block
        conf = dict(lf.ticket_conf(self.SID), venue="Kino42", address="", addressUk="", mapUrl="")
        conf.update({k: v for k, v in lf.venue_defaults("kino42").items()})
        with mock.patch.object(lf.mailer, "send") as send:
            lf.mail_ticket({"qty": 1, "amount": 500, "currency": "usd", "email": "m@example.com"}, self.SID, conf)
        text = send.call_args[0][2]
        self.assertIn("When: Wed 9 Dec 2026, 19:30\nWhere: Kino42, Kostiantynivska St 11B, Kyiv (in the basement of the Bursa hotel, Podil)\nMap: https://www.google.com/maps/", text)
        self.assertIn("Де: Kino42, вул. Костянтинівська, 11Б, Київ (у підвалі готелю Bursa, Поділ)\nМапа: https://www.google.com/maps/", text)

    def test_ticket_support_reply_to_and_new_order_email(self):
        if type(self) is not TicketSalesTests:
            self.skipTest("base-class test")
        self.setup_sales()
        self.call("GET", "/me", MEMBER)
        self.raw("POST", "/admin/stripe/webhook", BOSS)
        store.add_admin("anya@example.com", "test")
        store.add_admin("other@example.com", "test")
        self.assertEqual(self.call("POST", "/admin/admins", BOSS, {"email": "nobody@example.com", "action": "orderMail", "on": True})[1]["error"], "not_admin")
        self.call("POST", "/admin/admins", BOSS, {"email": "other@example.com", "action": "replyTo", "on": True})
        r = self.call("POST", "/admin/admins", BOSS, {"email": "anya@example.com", "action": "replyTo", "on": True})[1]
        self.assertEqual(r["replyTo"], "anya@example.com")  # one ticket-support admin at a time
        r = self.call("POST", "/admin/admins", BOSS, {"email": "anya@example.com", "action": "orderMail", "on": True})[1]
        self.assertEqual(r["orderMail"], ["anya@example.com"])
        self.assertEqual(self.call("GET", "/admin/overview", BOSS)[1]["admins"]["replyTo"], "anya@example.com")
        store.add_admin("member@example.com", "test")
        self.call("POST", "/me/tickets/checkout", MEMBER, {"screeningId": self.SID, "qty": 1})
        self.sent.clear(); self.replyto.clear()
        self.webhook(self.paid_event(1, amount=30000))
        kinds = [m[3] for m in self.sent]
        self.assertEqual(kinds, ["ticket", "order-notify"])
        self.assertEqual(self.replyto[0], "anya@example.com")
        self.assertIn("Problem with your ticket? Just reply to this email.\nПроблема з квитком? Просто дайте відповідь на цей лист.", self.sent[0][2])
        n = self.sent[1]
        self.assertEqual((n[0], self.replyto[1]), ("anya@example.com", ""))
        self.assertIn("Buyer: Member One <member@example.com>", n[2])
        self.assertIn(f"/admin?tab=tickets&sid={self.SID}&order=cs_test_1", n[2])
        self.assertIn("Order code: KCS-", n[2])
        # refund email: Reply-To too
        self.sent.clear(); self.replyto.clear()
        self.call("POST", "/admin/tickets/refund", BOSS, {"screeningId": self.SID, "orderId": "cs_test_1"})
        self.assertEqual([(m[3], r) for m, r in zip(self.sent, self.replyto)], [("ticket-refund", "anya@example.com")])
        # off: no Reply-To, no line, no order email
        self.call("POST", "/admin/admins", BOSS, {"email": "anya@example.com", "action": "replyTo", "on": False})
        lf._support_cache["rows"] = None
        self.assertEqual(lf.ticket_reply_to(), "")

    def test_imported_squarespace_tickets_counted(self):
        if type(self) is not TicketSalesTests:
            self.skipTest("base-class test")
        self.setup_sales()
        self.call("GET", "/me", MEMBER)
        store.add_ticket_credit(MEMBER["sub"], self.SID, "1001", 0, 2, "x")
        store.add_pending("guest@example.org", self.SID, "1002", 0, 3, "x")
        store.add_pending("guest@example.org", self.SID, "1003", 0, 1, "x")
        imp = lf.imported_tickets(self.SID)
        self.assertEqual((imp["orders"], imp["tickets"], imp["holders"], imp["orderIds"]), (3, 6, 2, ["1001", "1002", "1003"]))
        x = [r for r in self.call("GET", "/admin/tickets", BOSS)[1]["screenings"] if r["screeningId"] == self.SID][0]
        self.assertEqual(x["imported"]["tickets"], 6)
        self.assertEqual(x["conf"]["capacity"], 3)  # capacity untouched
        got = {e for e, _ in lf.morning_recipients(self.SID)}
        self.assertTrue({"member@example.com", "guest@example.org"} <= {g.lower() for g in got})

    def test_time_correction(self):
        if type(self) is not TicketSalesTests:
            self.skipTest("base-class test")
        self.setup_sales()
        sid2 = "2027-02-03_persona"
        def order(sid, sk, email, **kw):
            store.table().put_item(Item=dict({"PK": f"TORDER#{sid}", "SK": sk, "email": email, "status": "paid", "mode": "live",
                                              "time": "19:30", "buyerName": "Vera Example", "qty": 1}, **kw))
        order(self.SID, "cs_a", "vera@example.com")
        order(sid2, "cs_b", "vera@example.com")
        order(self.SID, "cs_c", "test@example.com", mode="test")
        order(self.SID, "cs_d", "refund@example.com", status="refunded")
        order(self.SID, "cs_e", "ok@example.com", time="19:00")
        order(self.SID, "cs_f", "chad@graciafilms.com")
        self.sent.clear()
        go = lambda e, send=True: self.call("POST", "/admin/tickets/time-correction", BOSS, {"email": e, "send": send})[1]
        self.assertEqual(go("vera@example.com", False), {"wouldSend": True, "screenings": [self.SID, sid2]})
        self.assertEqual(self.sent, [])
        for e in ("test@example.com", "refund@example.com", "ok@example.com"):
            self.assertEqual(go(e), {"skipped": "no_orders"})
        self.assertEqual(go("chad@graciafilms.com"), {"skipped": "admin"})
        self.assertTrue(go("vera@example.com")["sent"])
        self.assertEqual(go("vera@example.com"), {"skipped": "already_sent"})
        self.assertEqual(len(self.sent), 1)
        to, subj, text, kind = self.sent[0]
        self.assertEqual((to, kind), ("vera@example.com", "time-correction"))
        self.assertTrue(subj.startswith("Small correction: screenings start at 19:00"))
        self.assertIn("Hi Vera, a quick correction to your ticket email:", text)
        self.assertIn("Wed 9 Dec 2026 starts at 19:00, not 19:30.", text)
        self.assertIn("Wed 3 Feb 2027 starts at 19:00, not 19:30.", text)
        self.assertIn("Your ticket is unchanged. See you there!", text)
        self.assertIn("Вітаємо, Vera!", text)

    def test_sale_webhook_credit_refund(self):
        self.setup_sales()
        self.call("GET", "/me", MEMBER)
        pub = self.call("GET", "/public/tickets")[1]["tickets"][self.SID]
        self.assertEqual((pub["open"], pub["left"], pub["price"]), (True, 3, 30000))
        # no webhook endpoint yet -> refuse to sell
        self.assertEqual(self.call("POST", "/me/tickets/checkout", MEMBER, {"screeningId": self.SID, "qty": 1})[1]["error"], "stripe_not_configured")
        s, b = self.raw("POST", "/admin/stripe/webhook", BOSS)
        self.assertEqual((s, b["stripe"]["webhook"]), (200, True))
        we = [c for c in self.calls if c[1] == "/webhook_endpoints"][0][2]
        self.assertEqual(we["url"], "https://api.example.com/public/stripe/webhook")
        # validation
        for body, code in (({"screeningId": self.SID, "qty": 5}, "bad_qty"), ({"screeningId": self.SID, "qty": 2, "guests": ["a", "b"]}, "bad_guests"),
                           ({"screeningId": "2026-12-06_sleuth", "qty": 1}, "bad_screening"), ({"screeningId": PAST, "qty": 1}, "sales_closed")):
            self.assertEqual(self.call("POST", "/me/tickets/checkout", MEMBER, body)[1]["error"], code)
        # test mode: members can't buy (no real cards on a test checkout); admins can
        self.assertEqual(self.call("POST", "/me/tickets/checkout", MEMBER, {"screeningId": self.SID, "qty": 1})[1]["error"], "test_mode_admin_only")
        self.assertTrue(self.call("GET", "/public/tickets")[1]["testMode"])
        store.add_admin("member@example.com", "test")
        s, b = self.call("POST", "/me/tickets/checkout", MEMBER, {"screeningId": self.SID, "qty": 2, "guests": ["Anna"]})
        self.assertEqual((s, b["url"]), (200, "https://checkout.stripe.com/c/pay/cs_test_1"))
        sess = [c for c in self.calls if c[1] == "/checkout/sessions" and c[0] == "POST"][0][2]
        self.assertEqual((sess["line_items"][0]["quantity"], sess["line_items"][0]["price_data"]["unit_amount"], sess["locale"]), (2, 30000, "auto"))
        self.assertEqual(self.call("GET", "/public/tickets")[1]["tickets"][self.SID]["left"], 1)  # held
        self.assertEqual(self.call("POST", "/me/tickets/checkout", MEMBER, {"screeningId": self.SID, "qty": 2})[1]["error"], "sold_out")
        # bad signature is refused, good one creates the order
        self.assertEqual(self.webhook(self.paid_event(1), secret=FAKE_WH + "-wrong")[0], 400)
        self.assertEqual(self.webhook(self.paid_event(1))[0], 200)
        self.assertEqual(self.webhook(self.paid_event(1))[0], 200)  # retried by Stripe: idempotent
        mails = [m for m in self.sent if m[3] == "ticket"]
        self.assertEqual(len(mails), 1)
        self.assertIn("Tickets: 2 (guests: Anna)", mails[0][2])
        self.assertIn("When: Wed 9 Dec 2026, 19:30\nWhere: Kyiv Cinema\n", mails[0][2])
        self.assertIn("Коли: ср, 9 грудня 2026, 19:30\nДе: Kyiv Cinema\n", mails[0][2])
        self.assertIn("Hosted by Test Host", mails[0][2])
        self.assertIn("Веде показ: Test Host", mails[0][2])
        self.assertIn("19:30", mails[0][2])
        mine = self.call("GET", "/me/tickets", MEMBER)[1]["tickets"]
        self.assertEqual((len(mine), mine[0]["qty"], mine[0]["status"]), (1, 2, "paid"))
        self.assertNotIn("code", mine[0])  # members never see codes (no door check); admins keep them for reference
        code = self.raw("GET", "/admin/tickets", BOSS)[1]["screenings"]
        code = [x for x in code if x["screeningId"] == self.SID][0]["orders"][0]["code"]
        self.assertRegex(code, r"^KCS-[A-Z2-9]{4}-[A-Z2-9]{4}$")
        self.assertNotIn(code, mails[0][2] + mails[0][1])
        self.assertEqual(self.call("GET", "/me", MEMBER)[1]["credits"]["total"], 0)  # credit only after the date
        with mock.patch.object(screenings, "today_kyiv", return_value="2026-12-10"):
            me = self.call("GET", "/me", MEMBER)[1]["credits"]
            self.assertEqual((me["total"], me["attended"][0]["sources"]), (1, ["ticket"]))
        # admin list + CSV
        a = [x for x in self.raw("GET", "/admin/tickets", BOSS)[1]["screenings"] if x["screeningId"] == self.SID][0]
        self.assertEqual((a["totals"]["tickets"], a["totals"]["amount"], a["left"]), (2, 60000, 1))
        self.assertEqual(a["orders"][0]["stripeUrl"], "https://dashboard.stripe.com/test/payments/pi_test_1")
        csv_ = self.call("GET", "/admin/tickets/csv", BOSS, query={"sid": self.SID})[1]["csv"]
        self.assertIn(code, csv_)
        # refund: Stripe refund, seats back, credit gone, email
        self.assertEqual(self.call("POST", "/admin/tickets/refund", self.member(9), {"screeningId": self.SID, "orderId": "cs_test_1"})[0], 403)
        self.assertEqual(self.call("POST", "/admin/tickets/refund", BOSS, {"screeningId": self.SID, "orderId": "cs_test_1"})[0], 200)
        self.assertIn(("POST", "/refunds", {"payment_intent": "pi_test_1"}), self.calls)
        self.assertEqual(self.call("GET", "/public/tickets")[1]["tickets"][self.SID]["left"], 3)
        self.assertEqual(self.call("GET", "/me/tickets", MEMBER)[1]["tickets"][0]["status"], "refunded")
        self.assertEqual(self.sent[-1][3], "ticket-refund")
        with mock.patch.object(screenings, "today_kyiv", return_value="2026-12-10"):
            self.assertEqual(self.call("GET", "/me", MEMBER)[1]["credits"]["total"], 0)
        self.assertEqual(self.call("POST", "/admin/tickets/refund", BOSS, {"screeningId": self.SID, "orderId": "cs_test_1"})[1]["error"], "not_paid")

    def test_holds_expire_release_and_oversell(self):
        self.setup_sales(capacity=2)
        self.raw("POST", "/admin/stripe/webhook", BOSS)
        g = [self.member(i) for i in range(3)]
        for x in g:
            store.add_admin(x["email"], "test")  # test mode: admins only
        self.assertEqual(self.call("POST", "/me/tickets/checkout", g[0], {"screeningId": self.SID, "qty": 2})[0], 200)
        self.assertEqual(self.call("POST", "/me/tickets/checkout", g[1], {"screeningId": self.SID, "qty": 1})[1]["error"], "sold_out")
        # back from Checkout without paying: seats return at once
        hold = [c for c in self.calls if c[1] == "/checkout/sessions" and c[0] == "POST"][0][2]["metadata"]["hold"]
        self.assertEqual(self.call("POST", "/me/tickets/release", g[1], {"screeningId": self.SID, "hold": hold})[0], 404)  # not theirs
        self.assertTrue(self.call("POST", "/me/tickets/release", g[0], {"screeningId": self.SID, "hold": hold})[1]["released"])
        self.assertEqual(self.call("GET", "/public/tickets")[1]["tickets"][self.SID]["left"], 2)
        # a hold older than 15 min is swept (Stripe session expired) on the next checkout
        self.assertEqual(self.call("POST", "/me/tickets/checkout", g[1], {"screeningId": self.SID, "qty": 2})[0], 200)
        import time as _t
        with mock.patch.object(self.tk.time, "time", return_value=_t.time() + 16 * 60):
            self.assertEqual(self.call("POST", "/me/tickets/checkout", g[2], {"screeningId": self.SID, "qty": 2})[0], 200)
        self.assertIn(("POST", "/checkout/sessions/cs_test_2/expire", None), self.calls)
        # g1 pays anyway after their hold was released and the seats were resold -> automatic refund + apology
        self.assertEqual(self.webhook(self.paid_event(2))[0], 200)
        self.assertIn(("POST", "/refunds", {"payment_intent": "pi_test_2"}), self.calls)
        self.assertEqual(self.sent[-1][3], "ticket-soldout")
        self.assertEqual(self.call("GET", "/me/tickets", g[1])[1]["tickets"][0]["status"], "refunded")
        # g2 pays in time: fine, nothing oversold
        self.webhook(self.paid_event(3))
        self.assertEqual(self.call("GET", "/public/tickets")[1]["tickets"][self.SID]["left"], 0)
        # a refund made in the Stripe Dashboard (charge.refunded) is mirrored
        self.webhook({"type": "charge.refunded", "livemode": False, "data": {"object": {"refunded": True, "payment_intent": "pi_test_3"}}})
        self.assertEqual(self.call("GET", "/public/tickets")[1]["tickets"][self.SID]["left"], 2)
        # live events are ignored while ticketsLive is off
        with mock.patch.object(lf, "live_allowed", return_value=False):
            self.assertEqual(self.webhook(self.paid_event(3, livemode=True))[1], {"ignored": True})

    def test_import_remembers_last_ticket_price(self):
        csv_ = ("Order ID,Email,Financial Status,Paid at,Currency,Lineitem quantity,Lineitem name,Lineitem price,Lineitem sku,Lineitem variant\n"
                "3001,member@example.com,PAID,2026-11-01 10:00:00 +0200,UAH,1,\"Thanksgiving Eve! Royal Tenenbaums - Wednesday, November 25th\",250.00,SQ1,\n"
                "3002,member@example.com,PAID,2026-11-20 10:00:00 +0200,UAH,1,\"The Fisher King - Wednesday, November 11th\",300.00,SQ2,\n"
                "3003,member@example.com,PAID,2026-11-22 10:00:00 +0200,UAH,1,KCS Tote Bag,900.00,TOTE,\n")
        self.call("GET", "/me", MEMBER)
        self.call("POST", "/admin/orders/import", BOSS, {"csv": csv_, "start": 0})
        d = self.raw("GET", "/admin/tickets", BOSS)[1]["defaults"]
        self.assertEqual((d["price"], d["currency"]), (30000, "uah"))  # newest screening ticket, not the tote bag
        self.assertEqual(lf.ticket_conf(self.SID)["price"], 30000)

    def test_linked_host_profile_and_host_view(self):
        past = "2024-10-23_chungking-express"
        h = self.member(3)
        lf.store.update_profile("sub-r3", {"name": ""})  # e.g. an account that never set a display name
        self.call("PUT", "/me", h, {"bio": "Line one\n\nLine two " + "x" * 10, "bioUk": "Привіт"})
        self.assertEqual(self.call("PUT", "/me", h, {"bio": "y" * 601})[1]["error"], "bio_too_long")
        lf.store.update_profile("sub-r3", {"internalName": "Secret Real Name"})
        found = self.call("GET", "/admin/member-search", BOSS, query={"q": "@guest_3"})[1]["members"]
        self.assertEqual([m["sub"] for m in found], ["sub-r3"])
        self.assertEqual(self.call("GET", "/admin/member-search", MEMBER, query={"q": "guest"})[0], 403)
        # no display name: a name must be typed (the internal name is never shown)
        self.assertEqual(self.call("POST", "/admin/screening-host", BOSS, {"screeningId": past, "sub": "sub-r3"})[1]["error"], "host_name_required")
        r = self.call("POST", "/admin/screening-host", BOSS, {"screeningId": past, "sub": "sub-r3", "host": "Asa"})[1]
        pid = r["pid"]
        tk = self.call("GET", "/public/tickets")[1]
        self.assertEqual((tk["hosts"][past], tk["hostPids"][past]), ("Asa", pid))
        # saving the same name keeps the link; Unlink drops it
        self.call("POST", "/admin/screening-host", BOSS, {"screeningId": past, "host": "Asa"})
        self.assertEqual(self.call("GET", "/public/tickets")[1]["hostPids"][past], pid)
        # public host view: anyone, even with a hidden profile
        self.call("PUT", "/me", h, {"profileHidden": True})
        v = self.call("GET", "/public/host", query={"id": pid})[1]["host"]
        self.assertEqual((v["name"], v["bio"], v["bioUk"], [x["id"] for x in v["hosted"]]), ("Asa", "Line one\n\nLine two " + "x" * 10, "Привіт", [past]))
        self.assertNotIn("Secret Real Name", json.dumps(v))
        self.assertNotIn("r3@example.com", json.dumps(v))
        self.assertEqual(self.call("GET", "/me/member", MEMBER, query={"id": pid})[0], 404)  # full profile stays hidden
        self.call("PUT", "/me", h, {"profileHidden": False})
        prof = self.call("GET", "/me/member", MEMBER, query={"id": pid})[1]["profile"]
        self.assertEqual(([x["id"] for x in prof["hosted"]], prof["bioUk"]), ([past], "Привіт"))
        self.call("POST", "/admin/screening-host", BOSS, {"screeningId": past, "host": "Asa", "unlink": True})
        self.assertNotIn(past, self.call("GET", "/public/tickets")[1]["hostPids"])
        self.assertEqual(self.call("GET", "/public/host", query={"id": pid})[0], 404)  # not a host any more
        self.assertEqual(self.call("GET", "/public/host", query={"id": "nope"})[0], 404)
        self.assertFalse(self.sent)

    def test_linked_host_sees_sales(self):
        host, a, b = self.member(3), self.member(4), self.member(5)
        for x in (host, a, b):
            self.call("GET", "/me", x)
        self.call("PUT", "/me", b, {"name": "Bee", "profileHidden": True})
        lf.store.update_profile(a["sub"], {"internalName": "Secret Real Name"})
        self.call("POST", "/admin/tickets/config", BOSS, {"screeningId": self.SID, "on": False, "price": "5", "currency": "usd", "capacity": 10, "host": "Hosty"})
        q = {"sid": self.SID}
        order = lambda sk, m, **kw: store.table().put_item(Item=dict({"PK": f"TORDER#{self.SID}", "SK": sk, "screeningId": self.SID, "sub": m["sub"] if m else "",
            "qty": 1, "status": "paid", "amount": 500, "currency": "usd", "email": "buyer@example.com", "contact": "+380001", "code": "KCS-SECRET", "at": "2026-11-2" + sk[-1]}, **kw))
        order("o1", a, qty=2, guests=["Guest Gee"], buyerName="Alla Full")
        order("o2", a, buyerName="Alla Full")
        order("o3", b, buyerName="")
        order("o4", None, buyerName="No Account", qty=3)
        order("o5", b, status="refunded", qty=4)
        order("o6", None, buyerName="Released Rita", qty=2, resale="listed")
        store.add_ticket_credit(host["sub"], self.SID, "777", 0, 2, "x")
        store.table().put_item(Item={"PK": "PENDING#old@example.com", "SK": f"CREDIT#778#0#{self.SID}", "screeningId": self.SID, "orderId": "778", "tickets": 2, "source": "ticket"})
        self.assertEqual(self.call("GET", "/me/host-sales", None, query=q)[0], 401)
        self.assertEqual(self.call("GET", "/me/host-sales", host, query=q)[1]["error"], "not_host")  # a typed name links nobody
        self.call("POST", "/admin/screening-host", BOSS, {"screeningId": self.SID, "sub": host["sub"], "host": "Hosty"})
        self.assertEqual(self.call("GET", "/me/host-sales", a, query=q)[0], 403)
        r = self.call("GET", "/me/host-sales", host, query=q)[1]
        got = {x["name"]: (x["qty"], x["guests"], x["released"], bool(x["pid"])) for x in r["buyers"]}
        self.assertEqual((got["Alla Full"], got["Bee"], got["No Account"], got["Released Rita"]),
                         ((3, ["Guest Gee"], False, True), (1, [], False, False), (3, [], False, False), (2, [], True, False)))
        self.assertEqual((r["sold"], r["unnamed"], r["capacity"], len(r["buyers"])), (3 + 1 + 3 + 2 + 2, 2, 10, 5))
        for leak in ("@", "+380", "KCS-SECRET", "Secret Real Name", "amount", "500", "sub-r"):
            self.assertNotIn(leak, json.dumps({"b": [{k: v for k, v in x.items() if k != "avatar"} for x in r["buyers"]]}))
        self.assertEqual(self.call("GET", "/me/host-sales", BOSS, query=q)[0], 200)
        self.assertEqual(self.call("GET", "/me/host-sales", host, query={"sid": SLEUTH})[0], 404)
        self.call("POST", "/admin/screening-host", BOSS, {"screeningId": self.SID, "host": "Hosty", "unlink": True})
        self.assertEqual(self.call("GET", "/me/host-sales", host, query=q)[0], 403)

    def test_hosted_by_for_past_and_upcoming_screenings(self):
        past, fut = "2024-10-23_chungking-express", "2027-01-20_ghost-in-the-shell"
        self.assertEqual(self.call("POST", "/admin/screening-host", MEMBER, {"screeningId": past, "host": "Asa"})[0], 403)
        self.assertEqual(self.call("POST", "/admin/screening-host", BOSS, {"screeningId": SLEUTH, "host": "X"})[1]["error"], "bad_screening")
        before = lf.ticket_conf(fut)
        for sid, name in ((past, "Asa"), (fut, "Dima Soloviov")):
            self.assertEqual(self.call("POST", "/admin/screening-host", BOSS, {"screeningId": sid, "host": f"  {name} "})[1]["host"], name)
        hosts = self.call("GET", "/public/tickets")[1]["hosts"]
        self.assertEqual((hosts[past], hosts[fut]), ("Asa", "Dima Soloviov"))  # past screenings too
        after = lf.ticket_conf(fut)
        self.assertEqual({k: after[k] for k in ("on", "price", "capacity", "fromDefaults")}, {k: before[k] for k in ("on", "price", "capacity", "fromDefaults")})
        self.call("POST", "/admin/screening-host", BOSS, {"screeningId": past, "host": ""})
        self.assertNotIn(past, self.call("GET", "/public/tickets")[1]["hosts"])
        self.assertFalse(self.sent)


class WaitlistTests(TicketSalesTests):
    """Waiting list for sold-out public screenings, offers, "I can't come" resale with refund-on-resale."""
    test_sale_webhook_credit_refund = test_holds_expire_release_and_oversell = test_import_remembers_last_ticket_price = None
    test_host_field = test_venue_address = test_linked_host_sees_sales = None

    def setUp(self):
        super().setUp()
        lf._tick_state["at"] = 1e18  # no page-load tick: each test drives the engine explicitly
        self.setup_sales(capacity=2)
        self.raw("POST", "/admin/stripe/webhook", BOSS)
        self.g = [self.member(i) for i in range(6)]
        for x in self.g:
            store.add_admin(x["email"], "test")  # test mode: admins only (see TICKETS test-mode rule)
            self.call("GET", "/me", x)

    def n_sessions(self):
        return len([c for c in self.calls if c[1] == "/checkout/sessions" and c[0] == "POST"])

    def buy(self, who, qty=1, offer=False):
        b = {"screeningId": self.SID, "qty": qty}
        if offer:
            b["offer"] = True
        s, r = self.call("POST", "/me/tickets/checkout", who, b)
        self.assertEqual(s, 200, r)
        n = self.n_sessions()
        self.assertEqual(self.webhook(self.paid_event(n, amount=30000 * qty))[0], 200)
        return f"cs_test_{n}"

    def seats(self):
        return self.tk.seats(self.SID)

    def wl(self, who):
        return self.call("GET", "/me/tickets", who)[1]["waitlist"]

    def admin_row(self):
        return [x for x in self.raw("GET", "/admin/tickets", BOSS, query={"sid": self.SID})[1]["screenings"] if x["screeningId"] == self.SID][0]

    def test_offer_timing(self):
        from zoneinfo import ZoneInfo
        from datetime import datetime as _dt
        k = ZoneInfo("Europe/Kyiv")
        conf = {"time": "19:30"}
        self.assertEqual(self.tk.offer_seconds(self.SID, conf, _dt(2026, 12, 3, 12, 0, tzinfo=k)), 12 * 3600)
        self.assertEqual(self.tk.offer_seconds(self.SID, conf, _dt(2026, 12, 7, 19, 31, tzinfo=k)), 2 * 3600)  # < 48 h
        self.assertEqual(self.tk.offer_seconds(self.SID, conf, _dt(2026, 12, 7, 19, 29, tzinfo=k)), 12 * 3600)
        self.assertEqual(self.tk.offer_seconds(self.SID, conf, _dt(2026, 12, 9, 0, 5, tzinfo=k)), 30 * 60)  # screening day

    def test_join_only_when_sold_out_position_leave(self):
        g = self.g
        self.assertEqual(self.call("POST", "/me/tickets/waitlist", g[2], {"screeningId": self.SID, "qty": 1})[1]["error"], "not_sold_out")
        self.buy(g[0], 2)
        self.assertEqual(self.call("POST", "/me/tickets/waitlist", g[2], {"screeningId": self.SID, "qty": 5})[1]["error"], "bad_qty")
        self.assertEqual(self.call("POST", "/me/tickets/waitlist", g[2], {"screeningId": self.SID, "qty": 2})[1]["waitlist"]["position"], 1)
        self.assertEqual(self.call("POST", "/me/tickets/waitlist", g[2], {"screeningId": self.SID, "qty": 1})[1]["error"], "already_waiting")
        self.assertEqual(self.call("POST", "/me/tickets/waitlist", g[3], {"screeningId": self.SID, "qty": 1})[1]["waitlist"]["position"], 2)
        self.assertEqual(self.call("POST", "/me/tickets/waitlist", g[3], {"screeningId": "2026-12-06_sleuth", "qty": 1})[1]["error"], "bad_screening")
        w = self.wl(g[3])
        self.assertEqual((len(w), w[0]["position"], w[0]["qty"], w[0]["status"]), (1, 2, 1, "waiting"))
        self.call("POST", "/me/tickets/waitlist", g[2], {"screeningId": self.SID, "leave": True})
        self.assertEqual(self.wl(g[3])[0]["position"], 1)
        self.assertEqual(self.wl(g[2]), [])
        # rejoining goes to the back
        self.call("POST", "/me/tickets/waitlist", g[2], {"screeningId": self.SID, "qty": 1})
        self.assertEqual(self.wl(g[2])[0]["position"], 2)
        a = self.admin_row()
        self.assertEqual([(r["name"] or r["email"], r["status"]) for r in a["waitlist"]][-1][1], "waiting")

    def test_refund_offers_in_order_expiry_passes_on_and_offer_purchase(self):
        g = self.g
        o1 = self.buy(g[0], 1)
        self.buy(g[1], 1)
        self.call("POST", "/me/tickets/waitlist", g[2], {"screeningId": self.SID, "qty": 2})  # too big for 1 free seat
        self.call("POST", "/me/tickets/waitlist", g[3], {"screeningId": self.SID, "qty": 1})
        self.call("POST", "/me/tickets/waitlist", g[4], {"screeningId": self.SID, "qty": 1})
        # a refund frees 1 seat -> offered to the first request that fits (g3), g2 keeps first place
        self.call("POST", "/admin/tickets/refund", BOSS, {"screeningId": self.SID, "orderId": o1})
        self.assertEqual(self.wl(g[3])[0]["status"], "offered")
        self.assertEqual(self.wl(g[2])[0]["position"], 1)
        self.assertEqual(self.wl(g[4])[0]["status"], "waiting")
        self.assertEqual(self.seats()["taken"], 2)  # the offer holds the seat: never more than capacity
        offer_mail = [m for m in self.sent if m[3] == "waitlist-offer"]
        self.assertEqual(len(offer_mail), 1)
        self.assertIn("We're holding it for you until", offer_mail[0][2])
        self.assertIn("Ми тримаємо його для вас до", offer_mail[0][2])
        self.assertIn("/film/", offer_mail[0][2])
        # nobody else can buy the offered seat
        self.assertEqual(self.call("POST", "/me/tickets/checkout", g[5], {"screeningId": self.SID, "qty": 1})[1]["error"], "sold_out")
        self.assertEqual(self.call("GET", "/public/tickets")[1]["tickets"][self.SID]["soldOut"], True)
        # g3 lets the offer lapse -> it passes to g4 automatically (tick)
        import time as _t
        with mock.patch.object(lf.time, "time", return_value=_t.time() + 13 * 3600), mock.patch.object(self.tk.time, "time", return_value=_t.time() + 13 * 3600):
            lf.tickets_tick()
        self.assertEqual(self.wl(g[3]), [])
        self.assertEqual(self.wl(g[4])[0]["status"], "offered")
        self.assertEqual(self.seats()["taken"], 2)
        # only the offered member can buy with the offer; more than offered is refused
        self.assertEqual(self.call("POST", "/me/tickets/checkout", g[5], {"screeningId": self.SID, "qty": 1, "offer": True})[1]["error"], "offer_gone")
        self.assertEqual(self.call("POST", "/me/tickets/checkout", g[4], {"screeningId": self.SID, "qty": 2, "offer": True})[1]["error"], "bad_qty")
        self.buy(g[4], 1, offer=True)
        a = self.admin_row()
        st = {r["sub"]: r["status"] for r in a["waitlist"]}
        self.assertEqual((st[g[4]["sub"]], st[g[3]["sub"]], st[g[2]["sub"]]), ("bought", "expired", "waiting"))
        self.assertEqual((self.seats()["taken"], self.seats()["sold"], a["totals"]["tickets"]), (2, 2, 2))
        self.assertEqual(self.call("GET", "/me/tickets", g[4])[1]["tickets"][0]["status"], "paid")

    def test_offer_checkout_abandoned_keeps_offer_then_capacity_raise_offers(self):
        g = self.g
        o1 = self.buy(g[0], 2)
        self.call("POST", "/me/tickets/waitlist", g[2], {"screeningId": self.SID, "qty": 1})
        self.call("POST", "/me/tickets/waitlist", g[3], {"screeningId": self.SID, "qty": 2})
        self.call("POST", "/admin/tickets/refund", BOSS, {"screeningId": self.SID, "orderId": o1})  # 2 free
        self.assertEqual(self.wl(g[2])[0]["status"], "offered")
        self.assertEqual(self.wl(g[3])[0]["status"], "waiting")  # 1 left, needs 2
        # g2 opens checkout and abandons it: the offer still holds the seat
        self.assertEqual(self.call("POST", "/me/tickets/checkout", g[2], {"screeningId": self.SID, "qty": 1, "offer": True})[0], 200)
        hold = [c for c in self.calls if c[1] == "/checkout/sessions" and c[0] == "POST"][-1][2]["metadata"]["hold"]
        self.call("POST", "/me/tickets/release", g[2], {"screeningId": self.SID, "hold": hold})
        self.assertEqual(self.wl(g[2])[0]["status"], "offered")
        self.assertEqual(self.seats()["taken"], 1)
        # g2 declines -> g3 (2 seats) fits now
        self.call("POST", "/me/tickets/waitlist", g[2], {"screeningId": self.SID, "leave": True})
        self.assertEqual(self.wl(g[3])[0]["status"], "offered")
        self.assertEqual(self.seats()["taken"], 2)
        # capacity raise -> offers to the next waiting member
        self.call("POST", "/me/tickets/waitlist", g[4], {"screeningId": self.SID, "qty": 1})
        self.call("POST", "/admin/tickets/config", BOSS, {"screeningId": self.SID, "on": True, "price": "300", "currency": "UAH", "capacity": 3,
                                                         "time": "19:30", "venue": "Kyiv Cinema"})
        self.assertEqual(self.wl(g[4])[0]["status"], "offered")
        self.assertEqual(self.seats()["taken"], 3)
        # can't lower capacity below seats taken by offers
        self.assertEqual(self.call("POST", "/admin/tickets/config", BOSS, {"screeningId": self.SID, "on": True, "price": "300", "currency": "UAH",
                                                                          "capacity": 2, "time": "19:30", "venue": "Kyiv Cinema"})[1]["error"], "capacity_below_sold")
        # g3 buys only 1 of 2 offered: the other seat goes back and is offered on (nobody waiting -> free)
        self.buy(g[3], 1, offer=True)
        self.assertEqual(self.seats()["taken"], 2)  # g3's 1 + g4's offer
        self.assertEqual(self.call("GET", "/public/tickets")[1]["tickets"][self.SID]["left"], 1)

    def test_abandoned_normal_checkout_hold_goes_to_waitlist(self):
        g = self.g
        self.buy(g[0], 1)
        self.assertEqual(self.call("POST", "/me/tickets/checkout", g[1], {"screeningId": self.SID, "qty": 1})[0], 200)  # holds the last seat
        self.call("POST", "/me/tickets/waitlist", g[2], {"screeningId": self.SID, "qty": 1})
        self.assertEqual(self.wl(g[2])[0]["status"], "waiting")
        import time as _t
        with mock.patch.object(self.tk.time, "time", return_value=_t.time() + 16 * 60), mock.patch.object(lf.time, "time", return_value=_t.time() + 16 * 60):
            lf.tickets_tick()
        self.assertEqual(self.wl(g[2])[0]["status"], "offered")
        self.assertEqual(self.seats()["taken"], 2)

    def test_admin_offer_now_and_remove(self):
        g = self.g
        o1 = self.buy(g[0], 2)
        for x, q in ((g[2], 1), (g[3], 1)):
            self.call("POST", "/me/tickets/waitlist", x, {"screeningId": self.SID, "qty": q})
        self.assertEqual(self.call("POST", "/admin/tickets/waitlist", BOSS, {"screeningId": self.SID, "sub": g[3]["sub"], "action": "offer"})[1]["error"], "not_enough_free")
        self.call("POST", "/admin/tickets/config", BOSS, {"screeningId": self.SID, "on": True, "price": "300", "currency": "UAH", "capacity": 3,
                                                         "time": "19:30", "venue": "Kyiv Cinema"})
        self.assertEqual(self.wl(g[2])[0]["status"], "offered")  # automatic, in order
        self.assertEqual(self.call("POST", "/admin/tickets/waitlist", BOSS, {"screeningId": self.SID, "sub": g[2]["sub"], "action": "remove"})[0], 200)
        self.assertEqual(self.wl(g[3])[0]["status"], "offered")  # removed offer's seat passed on
        self.assertEqual(self.seats()["taken"], 3)
        self.assertEqual(self.call("POST", "/admin/tickets/waitlist", BOSS, {"screeningId": self.SID, "sub": g[2]["sub"], "action": "remove"})[1]["error"], "not_active")
        # manual Offer now: out of queue order, only when a seat is free
        self.call("POST", "/me/tickets/waitlist", g[4], {"screeningId": self.SID, "qty": 1})
        self.call("POST", "/me/tickets/waitlist", g[5], {"screeningId": self.SID, "qty": 1})
        self.tk._add_taken(self.SID, -1)  # a seat frees without the engine running yet
        self.assertEqual(self.call("POST", "/admin/tickets/waitlist", BOSS, {"screeningId": self.SID, "sub": g[5]["sub"], "action": "offer"})[0], 200)
        self.assertEqual((self.wl(g[4])[0]["status"], self.wl(g[5])[0]["status"]), ("waiting", "offered"))
        self.assertEqual(self.call("POST", "/admin/tickets/waitlist", BOSS, {"screeningId": self.SID, "sub": g[4]["sub"], "action": "offer"})[1]["error"], "not_enough_free")
        self.assertEqual(self.seats()["taken"], 3)
        # refund of 2 -> g4 offered automatically, 1 seat stays free
        self.call("POST", "/admin/tickets/refund", BOSS, {"screeningId": self.SID, "orderId": o1})
        self.assertEqual(self.wl(g[4])[0]["status"], "offered")
        self.assertEqual(self.seats()["taken"], 2)

    def test_cant_come_donates_the_ticket_no_refund(self):
        g = self.g
        o1 = self.buy(g[0], 2)
        self.call("POST", "/me/tickets/waitlist", g[2], {"screeningId": self.SID, "qty": 1})
        r = self.call("POST", "/me/tickets/cant-come", g[0], {"screeningId": self.SID, "orderId": o1})
        self.assertEqual((r[0], r[1]["ticket"]["donated"]), (200, True))
        mail = [m for m in self.sent if m[3] == "ticket-released"][0][2]
        self.assertIn("Tickets are non-refundable", mail)
        self.assertIn("Квитки не підлягають поверненню", mail)
        self.assertEqual(self.wl(g[2])[0]["status"], "offered")  # the seat is offered on
        self.buy(g[2], 1, offer=True)
        self.buy(g[3], 1)
        self.assertEqual(self.seats(), {"taken": 2, "resale": 0, "sold": 2})
        self.assertFalse([c for c in self.calls if c[1] == "/refunds"])
        self.assertFalse([m for m in self.sent if m[3] == "ticket-resold"])
        t = self.call("GET", "/me/tickets", g[0])[1]["tickets"][0]
        self.assertEqual((t["status"], t["resaleSold"], t["resaleRefunded"], t["canRelease"]), ("paid", 2, 0, False))
        with mock.patch.object(screenings, "today_kyiv", return_value="2026-12-10"):
            self.assertEqual(self.call("GET", "/me", g[0])[1]["credits"]["total"], 0)
            self.assertEqual(self.call("GET", "/me", g[3])[1]["credits"]["total"], 1)

    def test_older_release_still_refunded_when_resold(self):
        """Released before 2026-12-23 (no `donated`): the refund promised then is kept."""
        g = self.g
        o1 = self.buy(g[0], 2)
        o = self.call("GET", "/me/tickets", g[0])[1]["tickets"][0]
        self.assertTrue(o["canRelease"])
        self.assertEqual(self.call("POST", "/me/tickets/cant-come", g[1], {"screeningId": self.SID, "orderId": o1})[0], 404)  # not theirs
        self.call("POST", "/me/tickets/waitlist", g[2], {"screeningId": self.SID, "qty": 1})
        r = self.call("POST", "/me/tickets/cant-come", g[0], {"screeningId": self.SID, "orderId": o1})
        self.assertEqual((r[0], r[1]["ticket"]["resale"], r[1]["ticket"]["resaleSold"]), (200, "listed", 0))
        self.assertEqual(self.call("POST", "/me/tickets/cant-come", g[0], {"screeningId": self.SID, "orderId": o1})[1]["error"], "not_releasable")
        store.table().update_item(Key={"PK": f"TORDER#{self.SID}", "SK": o1}, UpdateExpression="REMOVE donated")
        self.assertEqual(self.seats(), {"taken": 1, "resale": 2, "sold": 0})  # 1 seat offered to g2, 1 free
        self.assertEqual(self.wl(g[2])[0]["status"], "offered")
        self.assertFalse([c for c in self.calls if c[1] == "/refunds"])  # nothing refunded yet
        # g2 buys 1 -> g0 refunded for one seat only
        self.buy(g[2], 1, offer=True)
        refunds = [c for c in self.calls if c[1] == "/refunds"]
        self.assertEqual(refunds, [("POST", "/refunds", {"payment_intent": "pi_test_1", "amount": 30000})])
        t = self.call("GET", "/me/tickets", g[0])[1]["tickets"][0]
        self.assertEqual((t["status"], t["resaleSold"], t["resaleRefunded"]), ("paid", 1, 30000))
        self.assertEqual([m for m in self.sent if m[3] == "ticket-resold"][-1][2][:40], "Someone bought 1 of your 2 released seat")
        # a normal buyer takes the last seat (the released one) -> rest refunded, order fully refunded, credit gone
        self.buy(g[3], 1)
        refunds = [c for c in self.calls if c[1] == "/refunds"]
        self.assertEqual(refunds[-1], ("POST", "/refunds", {"payment_intent": "pi_test_1", "amount": 30000}))
        t = self.call("GET", "/me/tickets", g[0])[1]["tickets"][0]
        self.assertEqual((t["status"], t["resaleSold"], t["resaleRefunded"]), ("refunded", 2, 60000))
        self.assertEqual(self.seats(), {"taken": 2, "resale": 0, "sold": 2})
        # Stripe's charge.refunded for the final refund changes no seats
        self.webhook({"type": "charge.refunded", "livemode": False, "data": {"object": {"refunded": True, "payment_intent": "pi_test_1"}}})
        self.assertEqual(self.seats(), {"taken": 2, "resale": 0, "sold": 2})
        with mock.patch.object(screenings, "today_kyiv", return_value="2026-12-10"):
            self.assertEqual(self.call("GET", "/me", g[0])[1]["credits"]["total"], 0)
            self.assertEqual(self.call("GET", "/me", g[3])[1]["credits"]["total"], 1)

    def test_cant_come_free_seats_sell_first_and_unsold_means_no_refund(self):
        g = self.g
        self.call("POST", "/admin/tickets/config", BOSS, {"screeningId": self.SID, "on": True, "price": "300", "currency": "UAH", "capacity": 3,
                                                         "time": "19:30", "venue": "Kyiv Cinema"})
        o1 = self.buy(g[0], 1)
        self.call("POST", "/me/tickets/cant-come", g[0], {"screeningId": self.SID, "orderId": o1})
        # 2 genuinely free seats: buying them doesn't resell g0's seat
        self.buy(g[1], 2)
        self.assertFalse([c for c in self.calls if c[1] == "/refunds"])
        self.assertEqual(self.seats(), {"taken": 2, "resale": 1, "sold": 2})
        # nobody buys the last seat: g0 keeps the ticket, no refund, credit stays
        t = self.call("GET", "/me/tickets", g[0])[1]["tickets"][0]
        self.assertEqual((t["status"], t["resale"], t["resaleSold"]), ("paid", "listed", 0))
        with mock.patch.object(screenings, "today_kyiv", return_value="2026-12-10"):
            self.assertEqual(self.call("GET", "/me", g[0])[1]["credits"]["total"], 1)
        # admin refunds the listed order: its unsold seat leaves the resale pool, nothing else changes
        self.call("POST", "/admin/tickets/refund", BOSS, {"screeningId": self.SID, "orderId": o1})
        self.assertEqual(self.seats(), {"taken": 2, "resale": 0, "sold": 2})

    def test_offers_and_resale_under_concurrency(self):
        from concurrent.futures import ThreadPoolExecutor
        g = self.g
        self.call("POST", "/admin/tickets/config", BOSS, {"screeningId": self.SID, "on": True, "price": "300", "currency": "UAH", "capacity": 3,
                                                         "time": "19:30", "venue": "Kyiv Cinema"})
        o1 = self.buy(g[0], 3)
        for x in g[1:6]:
            self.call("POST", "/me/tickets/waitlist", x, {"screeningId": self.SID, "qty": 1})
        # free 3 seats while 8 workers run the engine at once: exactly 3 offers, never above capacity
        self.call("POST", "/admin/tickets/config", BOSS, {"screeningId": self.SID, "on": True, "price": "300", "currency": "UAH", "capacity": 3,
                                                         "time": "19:30", "venue": "Kyiv Cinema"})
        self.tk.list_resale(self.SID, o1, g[0]["sub"])
        conf = lf.ticket_conf(self.SID)
        with ThreadPoolExecutor(8) as ex:
            list(ex.map(lambda _: lf.process_waitlist(self.SID, conf), range(16)))
        self.assertLessEqual(self.seats()["taken"], 3)
        # Two runs racing for one entry can hand a seat back after the others have finished: the next tick offers it (this
        # failed about 1 run in 25 without the extra pass, and blocked a deploy on 2026-12-24).
        lf.process_waitlist(self.SID, conf)
        offered = [w for w in self.tk.wait_entries(self.SID) if w["status"] == "offered"]
        self.assertEqual(len(offered), 3)
        self.assertEqual([w["SK"] for w in offered], [x["sub"] for x in g[1:4]])  # first three in queue order
        self.assertEqual(self.seats()["taken"], 3)
        # concurrent seat grabs: only free seats are ever given out
        self.call("POST", "/admin/tickets/config", BOSS, {"screeningId": self.SID, "on": True, "price": "300", "currency": "UAH", "capacity": 5,
                                                         "time": "19:30", "venue": "Kyiv Cinema"})  # offers g4, g5
        with ThreadPoolExecutor(8) as ex:
            got = list(ex.map(lambda _: self.tk._add_taken(self.SID, 1, 5), range(10)))
        self.assertEqual(sum(got), 0)
        self.assertEqual(self.seats()["taken"], 5)
        # concurrent resale settlement: 3 consumed seats are allocated exactly once
        self.tk.ensure_sold(self.SID)
        self.tk.add_sold(self.SID, 3)  # as if the three offered members paid
        with ThreadPoolExecutor(8) as ex:
            ns = list(ex.map(lambda _: self.tk.take_resale(self.SID, 3), range(8)))
        self.assertEqual(sum(ns), 3)
        self.assertEqual(self.seats()["resale"], 0)


class GuestCheckoutTests(TicketSalesTests):
    """Signed-out purchase: Stripe collects the email; matched to a member (Gmail-normalised) or held until sign-up."""
    test_sale_webhook_credit_refund = test_holds_expire_release_and_oversell = test_import_remembers_last_ticket_price = None
    test_host_field = test_venue_address = None

    def setUp(self):
        super().setUp()
        lf._tick_state["at"] = 1e18
        self.setup_sales(capacity=3)
        self.raw("POST", "/admin/stripe/webhook", BOSS)

    def go_live(self):
        self.call("POST", "/admin/stripe/key", BOSS, {"secretKey": "sk_live_" + "b" * 24})
        self.raw("POST", "/admin/stripe/webhook", BOSS)

    def guest_buy(self, qty=1, ip="1.2.3.4"):
        """A LEGACY guest Checkout Session (guest checkout is off since 2026-12-04; sessions / orders made before must
        keep working): same hold + metadata the old /public/tickets/checkout created."""
        hold = self.tk.reserve(self.SID, "", qty, lf.ticket_conf(self.SID)["capacity"])
        self.n += 1
        self.calls.append(("POST", "/checkout/sessions", {"metadata": {"sid": self.SID, "sub": "", "hold": hold, "qty": str(qty), "guests": "[]", "guest": "1"}}))
        self.tk.set_hold(self.SID, hold, sessionId=f"cs_test_{self.n}")
        return 200, {"url": "legacy"}

    def paid_guest(self, n, email, qty=1):
        ev = self.paid_event(n, amount=30000 * qty)
        ev["data"]["object"]["customer_details"] = {"email": email}
        return self.webhook(ev)

    def test_guest_checkout_is_off(self):
        """Members club (Chad 2026-12-04): buying needs sign-in; the old public route answers sign_in_required."""
        self.go_live()
        e = {"rawPath": "/public/tickets/checkout", "requestContext": {"http": {"method": "POST", "sourceIp": "1.2.3.4"}, "domainName": "api.example.com"},
             "headers": {}, "body": json.dumps({"screeningId": self.SID, "qty": 1})}
        r = lf.lambda_handler(e, None)
        self.assertEqual((r["statusCode"], json.loads(r["body"])["error"]), (401, "sign_in_required"))
        self.assertEqual(self.tk.taken(self.SID), 0)

    def test_guest_without_account_then_signs_up(self):
        self.go_live()
        self.guest_buy(2)
        self.assertEqual(self.call("GET", "/public/tickets")[1]["tickets"][self.SID]["left"], 1)  # same seat holds
        self.assertEqual(self.paid_guest(1, "New.Comer+kcs@Gmail.com", qty=2)[0], 200)
        self.assertTrue([m for m in self.sent if m[3] == "ticket" and m[0] == "new.comer+kcs@gmail.com"])
        a = [x for x in self.raw("GET", "/admin/tickets", BOSS)[1]["screenings"] if x["screeningId"] == self.SID][0]
        self.assertEqual((a["orders"][0]["guest"], a["orders"][0]["email"], a["orders"][0]["name"]), (True, "new.comer+kcs@gmail.com", ""))
        self.assertEqual(self.tk.seats(self.SID)["sold"], 2)
        # later signs up with the plain Gmail address: credit + order attach to the new account
        nc = {"sub": "sub-newcomer", "email": "newcomer@gmail.com", "token_use": "id"}
        self.call("GET", "/me", nc)
        with mock.patch.object(screenings, "today_kyiv", return_value="2026-12-10"):
            self.assertEqual(self.call("GET", "/me", nc)[1]["credits"]["total"], 1)
        mine = self.call("GET", "/me/tickets", nc)[1]["tickets"]
        self.assertEqual((len(mine), mine[0]["qty"], mine[0]["canRelease"]), (1, 2, True))
        self.assertEqual(self.call("POST", "/me/tickets/cant-come", nc, {"screeningId": self.SID, "orderId": "cs_test_1"})[0], 200)

    def test_name_at_checkout(self):
        """Step 1 of 2 on our page (signed in): name on the ticket, the account email locked on Stripe, optional Telegram /
        WhatsApp saved to the profile; the confirmation email names the buyer and the address."""
        self.go_live()
        self.call("GET", "/me", MEMBER)
        store.update_profile("sub-member", {"name": "Vero"})
        self.assertEqual(self.call("POST", "/me/tickets/checkout", MEMBER, {"screeningId": self.SID, "qty": 1, "telegram": "not a handle!"})[1]["error"], "bad_telegram")
        r = self.call("POST", "/me/tickets/checkout", MEMBER, {"screeningId": self.SID, "qty": 1, "buyerName": "Veronika Podosinnikova",
                                                                "telegram": "@Kvit_test1", "whatsapp": ""})
        self.assertEqual(r[0], 200, r)
        sess = [c for c in self.calls if c[1] == "/checkout/sessions" and c[0] == "POST"][-1][2]
        self.assertEqual(sess["customer_email"], "member@example.com")
        self.assertNotIn("custom_fields", sess)
        self.assertEqual((sess["metadata"]["buyerName"], sess["metadata"]["contact"]), ("Veronika Podosinnikova", "@kvit_test1"))
        self.assertEqual(store.get_profile("sub-member")["telegram"], "kvit_test1")  # saved to the profile
        self.assertEqual(store.get_profile("sub-member")["name"], "Vero")            # display name untouched
        n = len([c for c in self.calls if c[1] == "/checkout/sessions" and c[0] == "POST"])
        self.webhook(self.paid_event(n, amount=30000))
        a = [x for x in self.raw("GET", "/admin/tickets", BOSS)[1]["screenings"] if x["screeningId"] == self.SID][0]
        self.assertEqual((a["orders"][0]["buyerName"], a["orders"][0]["contact"]), ("Veronika Podosinnikova", "@kvit_test1"))
        mail = [m for m in self.sent if m[3] == "ticket"][-1]
        self.assertIn("Ticket for Veronika Podosinnikova, sent to member@example.com.", mail[2])
        self.assertNotIn("Reply to this email", mail[2])
        with mock.patch.object(lf, "settings", return_value=dict(lf.settings(), contactTelegram="https://t.me/example")):
            lf.mail_ticket({"qty": 1, "amount": 500, "currency": "usd", "email": "m@example.com", "buyerName": "M"}, self.SID, lf.ticket_conf(self.SID))
        self.assertIn("Wrong email or name? Message us on Telegram: https://t.me/example", self.sent[-1][2])
        # an account without a display name: the name given here becomes it
        nn = {"sub": "sub-noname", "email": "noname@example.org", "token_use": "id"}
        self.call("GET", "/me", nn)
        self.assertEqual(self.call("POST", "/me/tickets/checkout", nn, {"screeningId": self.SID, "qty": 1})[1]["error"], "name_required")
        self.call("POST", "/me/tickets/checkout", nn, {"screeningId": self.SID, "qty": 1, "buyerName": "Ann Example"})
        self.assertEqual(store.get_profile("sub-noname")["name"], "Ann Example")

    def test_fix_typo_email_resend_and_link(self):
        self.go_live()
        self.guest_buy(1)
        self.paid_guest(1, "jonatisw@gmail.con")
        self.assertTrue(store._query_all(KeyConditionExpression=store.Key("PK").eq("PENDING#jonatisw@gmail.con")))
        self.sent.clear()
        body = {"screeningId": self.SID, "orderId": "cs_test_1", "buyerName": "Veronika Podosinnikova", "email": "podosinnika@gmail.com"}
        self.assertEqual(self.raw("POST", "/admin/tickets/order", MEMBER, body)[0], 403)
        s, b = self.raw("POST", "/admin/tickets/order", BOSS, body)
        self.assertEqual((s, b["linked"], b["order"]["email"], b["order"]["buyerName"], b["order"]["emailWas"]),
                         (200, False, "podosinnika@gmail.com", "Veronika Podosinnikova", ["jonatisw@gmail.con"]))
        self.assertEqual(self.sent, [])  # editing sends nothing
        self.assertFalse(store._query_all(KeyConditionExpression=store.Key("PK").eq("PENDING#jonatisw@gmail.con")))
        self.assertTrue(store._query_all(KeyConditionExpression=store.Key("PK").eq(f"PENDING#{store.email_key('podosinnika@gmail.com')}")))
        s, b = self.raw("POST", "/admin/tickets/resend", BOSS, {"screeningId": self.SID, "orderId": "cs_test_1"})
        self.assertEqual((s, b["to"]), (200, "podosinnika@gmail.com"))
        self.assertEqual([m[0] for m in self.sent], ["podosinnika@gmail.com"])
        self.assertIn("Ticket for Veronika Podosinnikova, sent to podosinnika@gmail.com.", self.sent[0][2])
        # link to a member account found another way (e.g. Telegram): order + credit move to the member
        v = {"sub": "sub-veronika", "email": "vero.other@example.org", "token_use": "id"}
        self.call("GET", "/me", v)
        s, b = self.raw("POST", "/admin/tickets/order", BOSS, {"screeningId": self.SID, "orderId": "cs_test_1", "sub": "sub-veronika"})
        self.assertTrue(b["linked"])
        self.assertEqual(len(self.call("GET", "/me/tickets", v)[1]["tickets"]), 1)
        with mock.patch.object(screenings, "today_kyiv", return_value="2026-12-10"):
            self.assertEqual(self.call("GET", "/me", v)[1]["credits"]["total"], 1)

    def test_ticket_email_preview_goes_to_clicking_admin(self):
        s, b = self.raw("POST", "/admin/tickets/preview-email", BOSS, {"screeningId": self.SID})
        self.assertEqual((s, b["to"]), (200, "boss@example.com"))
        m = self.sent[-1]
        self.assertEqual(m[0], "boss@example.com")
        self.assertTrue(m[1].startswith("[Preview] "))
        self.assertIn("Ticket for Sample Buyer, sent to boss@example.com.", m[2])

    def test_guest_matches_existing_member_and_refund(self):
        self.go_live()
        self.call("GET", "/me", MEMBER)  # member@example.com
        self.guest_buy(1)
        self.paid_guest(1, "MEMBER@example.com")
        mine = self.call("GET", "/me/tickets", MEMBER)[1]["tickets"]
        self.assertEqual((len(mine), mine[0]["status"]), (1, "paid"))
        with mock.patch.object(screenings, "today_kyiv", return_value="2026-12-10"):
            self.assertEqual(self.call("GET", "/me", MEMBER)[1]["credits"]["total"], 1)
        # a guest with no account is refunded: the held credit goes too
        self.guest_buy(1)
        self.paid_guest(2, "someone@example.org")
        self.assertTrue(store._query_all(KeyConditionExpression=store.Key("PK").eq("PENDING#someone@example.org")))
        self.call("POST", "/admin/tickets/refund", BOSS, {"screeningId": self.SID, "orderId": "cs_test_2"})
        self.assertFalse(store._query_all(KeyConditionExpression=store.Key("PK").eq("PENDING#someone@example.org")))
        self.assertEqual(self.tk.seats(self.SID), {"taken": 1, "resale": 0, "sold": 1})

    def test_guest_release(self):
        self.go_live()
        self.guest_buy(3)
        hold = [c for c in self.calls if c[1] == "/checkout/sessions" and c[0] == "POST"][-1][2]["metadata"]["hold"]
        r = lf.lambda_handler({"rawPath": "/public/tickets/release", "requestContext": {"http": {"method": "POST"}},
                               "body": json.dumps({"screeningId": self.SID, "hold": hold})}, None)
        self.assertTrue(json.loads(r["body"])["released"])
        self.assertEqual(self.tk.taken(self.SID), 0)
        # a member's hold can't be released through the public route
        self.call("GET", "/me", MEMBER)
        self.assertEqual(self.call("POST", "/me/tickets/checkout", MEMBER, {"screeningId": self.SID, "qty": 1, "buyerName": "M B"})[0], 200)
        mh = [c for c in self.calls if c[1] == "/checkout/sessions" and c[0] == "POST"][-1][2]["metadata"]["hold"]
        r = lf.lambda_handler({"rawPath": "/public/tickets/release", "requestContext": {"http": {"method": "POST"}},
                               "body": json.dumps({"screeningId": self.SID, "hold": mh})}, None)
        self.assertEqual(r["statusCode"], 404)


class TicketsLiveTests(TicketSalesTests):
    """Go-live (2026-12-03): live key = everyone can buy; settings.json ticketDefaults for public screenings from 2027."""
    test_sale_webhook_credit_refund = test_holds_expire_release_and_oversell = test_import_remembers_last_ticket_price = None
    KOYA = "2027-02-17_koyaanisqatsi"

    def test_live_key_opens_sales_to_members_and_defaults(self):
        pub = self.call("GET", "/public/tickets")[1]
        # defaults apply from 2027 only: December screenings keep their Squarespace link
        self.assertNotIn(FUTURE, pub["tickets"])
        self.assertNotIn("2026-12-23_its-a-wonderful-life", pub["tickets"])
        k = pub["tickets"][self.KOYA]
        self.assertEqual((k["price"], k["currency"], k["left"], k["venue"], k["time"], k["open"]), (500, "usd", 45, "Kino42", "19:00", True))
        self.assertEqual(pub["tickets"]["2027-01-20_ghost-in-the-shell"]["closes"], "2027-01-20T19:00")  # every screening starts at 19:00
        # admin override for Ghost in the Shell
        self.call("POST", "/admin/tickets/config", BOSS, {"screeningId": "2027-01-20_ghost-in-the-shell", "on": True, "price": "5", "currency": "usd",
                                                         "capacity": 45, "time": "19:00", "venue": "Kino42"})
        self.assertEqual(self.call("GET", "/public/tickets")[1]["tickets"]["2027-01-20_ghost-in-the-shell"]["time"], "19:00")
        # live key saved (ticketsLive is on) -> not test mode, members can buy
        st = self.call("POST", "/admin/stripe/key", BOSS, {"secretKey": "sk_live_" + "b" * 24})[1]["stripe"]
        self.assertEqual(st["mode"], "live")
        self.raw("POST", "/admin/stripe/webhook", BOSS)
        self.assertFalse(self.call("GET", "/public/tickets")[1]["testMode"])
        self.call("GET", "/me", MEMBER)
        s, b = self.call("POST", "/me/tickets/checkout", MEMBER, {"screeningId": self.KOYA, "qty": 1})
        self.assertEqual(s, 200)
        self.assertEqual(self.webhook(self.paid_event(1, amount=500, livemode=True))[0], 200)
        mine = self.call("GET", "/me/tickets", MEMBER)[1]["tickets"]
        self.assertEqual((mine[0]["status"], mine[0]["venue"], mine[0]["time"]), ("paid", "Kino42", "19:00"))
        a = self.raw("GET", "/admin/tickets", BOSS, query={"sid": self.KOYA})[1]["screenings"][0]
        self.assertEqual((a["left"], a["orders"][0]["stripeUrl"]), (44, "https://dashboard.stripe.com/payments/pi_test_1"))
        self.assertTrue(a["conf"]["fromDefaults"])


class GoogleSignInTests(AdminMemberEditTests):
    """'Continue with Google': admin saves the Google client (Secrets Manager + Cognito), public config, account linking."""
    test_edit_fields_same_validation_and_log = test_email_change_syncs_cognito = None

    def test_admin_save_and_public_config(self):
        cg, pool, m = self.cognito_member("member.one@example.com")
        os.environ["AUTH_DOMAIN"] = "kyivcinemasociety.auth.us-east-1.amazoncognito.com"
        os.environ["SITE_URL"] = "https://members.kyivcinemasociety.org"
        self.addCleanup(os.environ.pop, "AUTH_DOMAIN", None)
        lf._auth_cache["data"] = None
        self.assertFalse(self.call("GET", "/public/auth")[1]["google"])
        g = self.call("GET", "/admin/google", BOSS)[1]["google"]
        self.assertEqual((g["configured"], g["redirectUri"], g["origin"]),
                         (False, "https://kyivcinemasociety.auth.us-east-1.amazoncognito.com/oauth2/idpresponse", "https://members.kyivcinemasociety.org"))
        fake_id, fake_value = "1234567890-abcdefghijklmnop.apps.googleusercontent.com", "GOCSPX-" + "f" * 28
        self.assertEqual(self.call("POST", "/admin/google", MEMBER, {"clientId": fake_id, "clientSecret": fake_value})[0], 403)
        self.assertEqual(self.call("POST", "/admin/google", BOSS, {"clientId": "nope", "clientSecret": fake_value})[1]["error"], "bad_client_id")
        s, b = self.call("POST", "/admin/google", BOSS, {"clientId": fake_id, "clientSecret": fake_value})
        self.assertEqual((s, b["google"]["configured"], b["google"]["saved"]), (200, True, True))
        self.assertNotIn(fake_value, json.dumps(b))  # write-only
        stored = json.loads(boto3.client("secretsmanager").get_secret_value(SecretId=lf.GOOGLE_SM_NAME)["SecretString"])
        self.assertEqual(stored["client_id"], fake_id)
        idp = cg.describe_identity_provider(UserPoolId=pool, ProviderName="Google")["IdentityProvider"]
        self.assertEqual((idp["ProviderType"], idp["ProviderDetails"]["client_id"]), ("Google", fake_id))
        # Google's email never maps onto the user's own email (Cognito re-applies mappings on every sign-in)
        self.assertEqual(idp["AttributeMapping"], {"custom:google_email": "email", "custom:google_verified": "email_verified"})
        pub = self.call("GET", "/public/auth")[1]
        self.assertTrue(pub["google"])
        c = cg.describe_user_pool_client(UserPoolId=pool, ClientId=pub["clientId"])["UserPoolClient"]
        self.assertEqual((c["SupportedIdentityProviders"], c["CallbackURLs"], c["RefreshTokenValidity"], c["AllowedOAuthFlows"]),
                         (["Google"], ["https://members.kyivcinemasociety.org/auth/callback"], 365, ["code"]))
        self.assertNotIn("ClientSecret", c)  # public client (PKCE)
        # saving again updates the same client, never creates a second one
        self.call("POST", "/admin/google", BOSS, {"clientId": fake_id, "clientSecret": fake_value})
        lf._auth_cache["data"] = None
        self.assertEqual(self.call("GET", "/public/auth")[1]["clientId"], pub["clientId"])

    def test_trigger_links_google_to_the_same_account(self):
        import auth_trigger
        cg, pool, m = self.cognito_member("member.two@example.com")
        auth_trigger._idp = None
        ev = lambda email, verified="true", src="PreSignUp_ExternalProvider": {
            "triggerSource": src, "userPoolId": pool, "userName": "google_1122334455",  # Cognito lowercases it
            "request": {"userAttributes": {"email": email, "email_verified": verified}}}
        self.assertEqual(auth_trigger.handler(ev("x@example.com", src="PreSignUp_SignUp")), ev("x@example.com", src="PreSignUp_SignUp"))
        with self.assertRaises(Exception) as e:
            auth_trigger.handler(ev("member.two@example.com", verified="false"))
        self.assertIn("UNVERIFIED_EMAIL", str(e.exception))
        links = []
        with mock.patch.object(auth_trigger.idp(), "admin_link_provider_for_user", side_effect=lambda **kw: links.append(kw)):
            # existing member: Google is linked to their own user (same sub = same tickets, credits, badges)
            with self.assertRaises(auth_trigger.Linked):
                auth_trigger.handler(ev("Member.Two@Example.com"))
            self.assertEqual(links[-1]["DestinationUser"], {"ProviderName": "Cognito", "ProviderAttributeValue": m["sub"]})
            self.assertEqual(links[-1]["SourceUser"], {"ProviderName": "Google", "ProviderAttributeName": "Cognito_Subject", "ProviderAttributeValue": "1122334455"})
            # brand-new person: their email user is created first (so email-code sign-in later is the same account), then linked
            with self.assertRaises(auth_trigger.Linked):
                auth_trigger.handler(ev("new.person@example.com"))
        users = cg.list_users(UserPoolId=pool, Filter='email = "new.person@example.com"')["Users"]
        self.assertEqual((len(users), users[0]["UserStatus"]), (1, "CONFIRMED"))
        self.assertEqual(links[-1]["DestinationUser"]["ProviderAttributeValue"], users[0]["Username"])

    def test_trigger_gmail_variant_lands_on_linked_account(self):
        """Chad's case: account chad@ (sign-in), chadgracia@gmail.com linked by an admin; Google sends Chad.Gracia@gmail.com."""
        import auth_trigger
        cg, pool, m = self.cognito_member("owner@example.org")
        self.call("GET", "/me", m)
        self.assertEqual(self.call("POST", "/admin/member/emails", BOSS, {"sub": m["sub"], "email": "ownername@gmail.com"})[0], 200)
        auth_trigger._idp = None
        ev = {"triggerSource": "PreSignUp_ExternalProvider", "userPoolId": pool, "userName": "google_998877",
              "request": {"userAttributes": {"custom:google_email": "Owner.Name+kcs@gmail.com", "custom:google_verified": "true"}}}
        links = []
        with mock.patch.object(auth_trigger.idp(), "admin_link_provider_for_user", side_effect=lambda **kw: links.append(kw)):
            with self.assertRaises(auth_trigger.Linked):
                auth_trigger.handler(ev)
        self.assertEqual(links[-1]["DestinationUser"]["ProviderAttributeValue"], cg.list_users(UserPoolId=pool, Filter=f'sub = "{m["sub"]}"')["Users"][0]["Username"])
        self.assertEqual(links[-1]["SourceUser"]["ProviderName"], "Google")
        self.assertEqual(len(cg.list_users(UserPoolId=pool)["Users"]), 1)  # no new account
        # ticket imports find the member by any Gmail spelling too
        self.assertEqual(lf.store.member_by_email("owner.name@gmail.com")["sub"], m["sub"])
        # Gmail-normalised match on a Cognito sign-in email (no linked email involved)
        cg.admin_create_user(UserPoolId=pool, Username="jane.doe@gmail.com", UserAttributes=[{"Name": "email", "Value": "jane.doe@gmail.com"}])
        ev["request"]["userAttributes"]["custom:google_email"] = "JaneDoe@gmail.com"
        with mock.patch.object(auth_trigger.idp(), "admin_link_provider_for_user", side_effect=lambda **kw: links.append(kw)):
            with self.assertRaises(auth_trigger.Linked):
                auth_trigger.handler(ev)
        self.assertEqual(links[-1]["DestinationUser"]["ProviderAttributeValue"],
                         cg.list_users(UserPoolId=pool, Filter='email = "jane.doe@gmail.com"')["Users"][0]["Username"])
        # a failed link never leaves a newly created account behind
        ev["request"]["userAttributes"]["custom:google_email"] = "brand.new@example.com"
        with mock.patch.object(auth_trigger.idp(), "admin_link_provider_for_user", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                auth_trigger.handler(ev)
        self.assertEqual(cg.list_users(UserPoolId=pool, Filter='email = "brand.new@example.com"')["Users"], [])


class NewsletterTests(GuestCheckoutTests):
    """Our own newsletter on SES (Mailchimp cancelled): export import, suppression, double opt-in, campaigns."""
    test_guest_checkout_is_off = test_guest_without_account_then_signs_up = test_guest_matches_existing_member_and_refund = None
    HEAD = "Email Address,First Name,Last Name,MEMBER_RATING,OPTIN_TIME,OPTIN_IP,CONFIRM_TIME,CONFIRM_IP,LATITUDE,LONGITUDE,GMTOFF,DSTOFF,TIMEZONE,CC,REGION,LAST_CHANGED,LEID,EUID,NOTES,TAGS"

    def setUp(self):
        super().setUp()
        from kcs import mailer, newsletter
        self.nl = newsletter
        self.raw_sent = []
        p = mock.patch.object(mailer, "send_raw", side_effect=lambda to, raw, kind="newsletter", cs="": self.raw_sent.append((to, raw, kind)) or f"mid-{len(self.raw_sent)}")
        p.start()
        self.addCleanup(p.stop)
        p2 = mock.patch.object(newsletter, "sync_suppressions", return_value={"marked": 0, "since": "2026-12-04T00:00:00Z"})
        self.sync_p = p2
        self.sync = p2.start()
        self.addCleanup(p2.stop)
        lf._quota.update(at=1e12, data={"production": True, "rate": 14.0, "max24h": 50000, "sent24h": 0})
        self.addCleanup(lf._quota.update, at=-1e9, data=None)

    def row(self, email, first="", tags="", optin="2024-03-01 10:00:00", changed="2024-05-01 10:00:00"):
        import csv as _csv, io as _io
        buf = _io.StringIO()
        _csv.writer(buf).writerow([email, first, "", 2, optin, "1.2.3.4", optin, "1.2.3.4", "50.45", "30.52", 2, 3, "Europe/Kiev", "UA", "Kyiv", changed, 1, "x", "", tags])
        return buf.getvalue().strip()

    def export_zip(self):
        import io as _io, zipfile as _zf, base64 as _b64
        buf = _io.BytesIO()
        with _zf.ZipFile(buf, "w") as z:
            z.writestr("subscribed_members_export_abc.csv", "\n".join([self.HEAD, self.row("Fan@Example.org", "Ivan", '"Weekly","Kino42"'),
                                                                       self.row("r5@example.com", "Ivanna"), self.row("both@example.org")]))
            z.writestr("unsubscribed_members_export_abc.csv", "\n".join([self.HEAD, self.row("member@example.com", "Olena"), self.row("both@example.org")]))
            z.writestr("cleaned_members_export_abc.csv", "\n".join([self.HEAD, self.row("dead@example.org")]))
            z.writestr("nonsubscribed_members_export_abc.csv", "\n".join([self.HEAD, self.row("never@example.org")]))
        return [{"name": "kcs_export.zip", "data": _b64.b64encode(buf.getvalue()).decode()}]

    def do_import(self):
        pv = self.call("POST", "/admin/newsletter/import", BOSS, {"files": self.export_zip()})[1]
        r = self.call("POST", "/admin/newsletter/import", BOSS, {"files": self.export_zip(), "mode": "commit", "confirm": True, "digest": pv["digest"]})
        self.assertEqual(r[0], 200, r)
        return pv, r[1]

    def test_import_dry_run_then_confirmed_commit(self):
        self.call("GET", "/me", MEMBER)
        self.call("PUT", "/me", MEMBER, {"name": "Olena Petrenko", "newsletter": True})  # ticked on the site first
        self.member(5)
        self.assertEqual(self.call("POST", "/admin/newsletter/import", MEMBER, {"files": self.export_zip()})[0], 403)
        pv = self.call("POST", "/admin/newsletter/import", BOSS, {"files": self.export_zip()})[1]
        self.assertEqual(pv["perStatus"], {"subscribed": 2, "unsubscribed": 2, "cleaned": 1})  # both@ = unsubscribed wins
        self.assertEqual((pv["total"], pv["matchedTotal"], pv["matchedMembers"]), (5, 2, {"subscribed": 1, "unsubscribed": 1}))
        self.assertIn("nonsubscribed_members_export_abc.csv", pv["ignoredFiles"])
        conf = {c["email"]: c for c in pv["conflicts"]}
        self.assertEqual(conf["member@example.com"]["result"], "unsubscribed")  # Mailchimp's unsubscribe wins over the site tick
        self.assertEqual(conf["both@example.org"]["result"], "unsubscribed")
        self.assertIsNone(self.nl.get_contact("fan@example.org"))  # dry run wrote nothing
        r = self.call("POST", "/admin/newsletter/import", BOSS, {"files": self.export_zip(), "mode": "commit", "digest": pv["digest"]})
        self.assertEqual((r[0], r[1]["error"]), (409, "preview_first"))
        r = self.call("POST", "/admin/newsletter/import", BOSS, {"files": self.export_zip(), "mode": "commit", "confirm": True, "digest": "0" * 16})
        self.assertEqual(r[1]["error"], "preview_first")
        r = self.call("POST", "/admin/newsletter/import", BOSS, {"files": self.export_zip(), "mode": "commit", "confirm": True, "digest": pv["digest"]})[1]
        self.assertEqual(r["counts"], {"subscribed": 2, "unsubscribed": 2, "cleaned": 1})
        fan = self.nl.get_contact("fan@example.org")
        self.assertEqual((fan["first"], fan["tags"], fan["optinAt"], fan["source"]), ("Ivan", ["Kino42", "Weekly"], "2024-03-01T10:00:00", "mailchimp"))
        self.assertFalse({"ip", "latitude", "longitude", "region", "cc", "timezone"} & {k.lower() for k in fan})  # never location / IP
        self.assertEqual(self.nl.get_contact("r5@example.com")["sub"], "sub-r5")
        self.assertEqual(self.call("GET", "/me", MEMBER)[1]["member"]["newsletterStatus"], "unsubscribed")
        g = self.call("GET", "/admin/newsletter", BOSS)[1]
        self.assertEqual((g["subscribers"], g["lastImport" if "lastImport" in g else "conf"]["lastImport"]["total"]), (2, 5))
        self.assertFalse(self.raw_sent)
        self.assertFalse([m for m in self.sent if m[3].startswith("newsletter")])  # an import sends nothing
        csv_r = lf.lambda_handler({"rawPath": "/admin/newsletter/csv", "requestContext": {"http": {"method": "GET"}, "authorizer": {"jwt": {"claims": BOSS}}}}, None)
        self.assertIn("dead@example.org,cleaned", json.loads(csv_r["body"])["csv"])

    def test_site_optins_join_on_import_unless_suppressed(self):
        self.member(6)
        self.call("PUT", "/me", self.member(7), {"newsletter": True})
        self.do_import()
        self.assertEqual(self.nl.get_contact("r7@example.com")["status"], "subscribed")
        self.assertIsNone(self.nl.get_contact("r6@example.com"))  # never ticked: never added

    def test_suppressed_person_ticks_box_gets_confirm_link_only(self):
        self.do_import()
        self.call("GET", "/me", MEMBER)
        me = self.call("PUT", "/me", MEMBER, {"name": "Olena", "newsletter": True})[1]["member"]
        self.assertEqual(me["newsletterStatus"], "unsubscribed")  # still suppressed until they confirm
        mails = [m for m in self.sent if m[3] == "newsletter-confirm"]
        self.assertEqual([m[0] for m in mails], ["member@example.com"])
        self.call("PUT", "/me", MEMBER, {"newsletter": True})
        self.assertEqual(len([m for m in self.sent if m[3] == "newsletter-confirm"]), 1)  # at most one a day
        import re as _re
        tok = _re.search(r"/newsletter/confirm\?t=([\w-]+)", mails[0][2]).group(1)
        self.assertEqual(self.call("POST", "/public/newsletter/confirm", None, {"t": "nope"})[1]["ok"], False)
        self.assertEqual(self.call("POST", "/public/newsletter/confirm", None, {"t": tok})[1]["ok"], True)
        self.assertEqual(self.call("GET", "/me", MEMBER)[1]["member"]["newsletterStatus"], "subscribed")
        # cleaned (bad address) + guest checkout box: the confirm link too, never straight back on
        self.assertEqual(lf.nl_join("dead@example.org", source="ticket"), "pending")
        self.assertEqual(self.nl.get_contact("dead@example.org")["status"], "cleaned")

    def campaign(self, **kw):
        body = {"subject": "This week at KCS", "bodyEn": "# Hello\n\nSee **you** [there](https://example.org/x).\n\n[[Buy tickets|https://example.org/t]]\n\n"
                "![poster](https://example.org/p.jpg)\n\n<script>alert(1)</script> [bad](javascript:alert(1))", "bodyUk": "Привіт", "screenings": True, "kind": "free"}
        body.update(kw)
        r = self.call("POST", "/admin/newsletter/campaign", BOSS, body)
        self.assertEqual(r[0], 200, r)
        return r[1]["campaign"]["id"]

    def test_preview_then_confirmed_send_once_each(self):
        self.do_import()
        self.call("GET", "/me", MEMBER)
        self.call("PUT", "/me", self.member(8), {"newsletter": True})  # site sign-up after the import
        cid = self.campaign()
        self.assertEqual(self.call("POST", "/admin/newsletter/campaign", MEMBER, {"subject": "x", "bodyEn": "y"})[0], 403)
        self.assertEqual(self.call("POST", "/admin/newsletter/send", BOSS, {"id": cid, "confirm": True, "count": 3})[1]["error"], "preview_first")
        pv = self.call("POST", "/admin/newsletter/preview", BOSS, {"id": cid})[1]
        self.assertEqual([x[0] for x in self.raw_sent], ["boss@example.com"])  # the clicking admin
        self.assertIn(b"[Test]", self.raw_sent[0][1])
        self.assertNotIn("<script>", pv["html"])
        self.assertNotIn("javascript:", pv["html"])
        self.assertIn('<img src="https://example.org/p.jpg"', pv["html"])
        self.assertIn("border-radius:50px", pv["html"])
        # editing after the preview needs a new preview
        self.campaign(id=cid, subject="This week at KCS!")
        self.assertEqual(self.call("POST", "/admin/newsletter/send", BOSS, {"id": cid, "confirm": True, "count": 3})[1]["error"], "preview_first")
        self.call("POST", "/admin/newsletter/preview", BOSS, {"id": cid})
        self.raw_sent.clear()
        r = self.call("POST", "/admin/newsletter/send", BOSS, {"id": cid, "confirm": True, "count": 99})
        self.assertEqual((r[0], r[1]["error"], r[1]["count"]), (409, "confirm_count", 3))
        self.assertEqual(self.call("POST", "/admin/newsletter/send", BOSS, {"id": cid, "count": 3})[1]["error"], "confirm_count")
        self.assertFalse(self.raw_sent)
        r = self.call("POST", "/admin/newsletter/send", BOSS, {"id": cid, "confirm": True, "count": 3})[1]
        self.assertEqual((r["remaining"], r["campaign"]["status"], r["campaign"]["sent"]), (0, "sent", 3))
        self.assertEqual(sorted(x[0] for x in self.raw_sent), ["fan@example.org", "r5@example.com", "r8@example.com"])  # never suppressed ones
        import email as _email
        msg = _email.message_from_bytes(self.raw_sent[0][1])
        self.assertEqual(msg["List-Unsubscribe-Post"], "List-Unsubscribe=One-Click")
        self.assertRegex(msg["List-Unsubscribe"], r"^<[^>]*/public/newsletter/unsubscribe\?t=[\w-]+&c=" + cid + ">$")
        self.call("POST", "/admin/newsletter/send", BOSS, {"id": cid, "action": "continue"})
        self.assertEqual(len(self.raw_sent), 3)  # once per person
        self.assertEqual(self.call("POST", "/admin/newsletter/campaign", BOSS, {"id": cid, "subject": "x", "bodyEn": "y"})[1]["error"], "not_editable")
        g = self.call("GET", "/admin/newsletter", BOSS)[1]["campaigns"][0]
        self.assertEqual((g["sent"], g["bounces"], g["unsubs"], g["total"]), (3, 0, 0, 3))

    def test_auto_newsletter_render_test_send_and_confirm(self):
        self.do_import()
        today = lf.screenings.today_kyiv()
        pub = [x for x in lf.screenings.all_screenings() if not lf.rsvp.is_rsvp_screening(x["id"]) and not lf.screenings.is_special(x["id"])]
        priv = [x for x in lf.screenings.all_screenings() if lf.rsvp.is_rsvp_screening(x["id"])]
        body = {"greetingEn": "Thanks for a great 2026!\n\nSee you <b>soon</b>.", "greetingUk": "Дякуємо!", "signature": "Chad"}
        r = self.call("POST", "/admin/newsletter/render", BOSS, body)
        self.assertEqual(r[0], 200, r)
        h = r[1]["html"]
        self.assertFalse(self.raw_sent)  # live preview sends nothing
        self.assertIn("Thanks for a great 2026!", h)
        self.assertIn("&lt;b&gt;soon&lt;/b&gt;", h)  # plain text, escaped
        self.assertIn(">Chad</p>", h)
        self.assertNotIn("monospace", h)
        self.assertIn("Arial", h)
        self.assertIn("t.me/kyivcinema", h)
        self.assertIn("Help choose what we watch next", h)
        self.assertNotIn("Kino42, Kino42", h)  # venue name not repeated before its address
        self.assertIn("/future", h)
        self.assertIn("Unsubscribe", h)
        for x in sorted((x for x in pub if x["date"] >= today), key=lambda x: (x["date"], x["id"]))[:8]:  # the newsletter lists the next 8
            self.assertIn(f"/film/{x['slug']}", h)
        for x in priv:  # private screenings never appear
            if x["date"] >= today:
                self.assertNotIn(f"/film/{x['slug']}", h)
        past = sorted((x for x in pub if x["date"] < today), key=lambda x: x["id"])
        if past:
            self.assertIn("Rate what you", h)
            self.assertIn(f"/film/{past[-1]['slug']}", h)
        # saved campaign: default subject, signature defaults to the admin's display name
        c = self.call("POST", "/admin/newsletter/campaign", BOSS, {"greetingEn": "Hi"})[1]["campaign"]
        self.assertEqual((c["kind"], c["subject"]), ("auto", "Kyiv Cinema Society: upcoming screenings"))
        self.assertEqual(self.call("POST", "/admin/newsletter/send", BOSS, {"id": c["id"], "confirm": True, "count": 2})[1]["error"], "preview_first")
        for _ in range(3):  # test to me: any number of times, only to the clicking admin
            self.assertEqual(self.call("POST", "/admin/newsletter/preview", BOSS, {"id": c["id"]})[0], 200)
        self.assertEqual({x[0] for x in self.raw_sent}, {"boss@example.com"})
        # saving the same content again keeps the test; a change needs a new one
        self.call("POST", "/admin/newsletter/campaign", BOSS, {"id": c["id"], "greetingEn": "Hi", "signature": c.get("signature", "")})
        self.assertTrue(self.nl.get_campaign(c["id"])["previewAt"])
        self.raw_sent.clear()
        self.assertEqual(self.call("POST", "/admin/newsletter/send", BOSS, {"id": c["id"], "count": 2})[1]["error"], "confirm_count")
        self.assertFalse(self.raw_sent)
        r = self.call("POST", "/admin/newsletter/send", BOSS, {"id": c["id"], "confirm": True, "count": 2})[1]
        self.assertEqual((r["remaining"], r["campaign"]["sent"]), (0, 2))
        self.assertNotIn("boss@example.com", [x[0] for x in self.raw_sent])

    def test_auto_newsletter_sold_out_never_featured(self):
        nl = self.nl
        mk = lambda t, **k: {"title": t, "when_en": "Wed", "url": f"https://x/film/{t}", "status": "info", **k}
        d = {"upcoming": [mk("Mood", status="soldout", soldOut=True), mk("Life"), mk("Charm", status="waitlist", soldOut=True), mk("Metro")],
             "poll": None, "past": []}
        h, t = nl.render_auto({"subject": "s"}, d, "https://x")
        feat, rest = h.split("Also coming up", 1)
        self.assertIn("film/Life", feat)
        self.assertNotIn("film/Mood", feat)
        self.assertNotIn("SOLD OUT", feat)
        self.assertLess(rest.index("film/Mood"), rest.index("film/Charm"))
        self.assertLess(rest.index("film/Charm"), rest.index("film/Metro"))
        self.assertEqual(rest.count("SOLD OUT"), 2)
        self.assertIn("Join the waiting list", rest)  # a full Stripe screening keeps its waiting-list button
        self.assertLess(t.index("Life"), t.index("SOLD OUT: Mood"))
        # everything sold out: no feature, one list
        h2, _ = nl.render_auto({"subject": "s"}, {"upcoming": [mk("Mood", status="soldout", soldOut=True)], "poll": None, "past": []}, "https://x")
        self.assertNotIn("Next screening", h2)
        self.assertIn("SOLD OUT", h2)

    def test_unsubscribe_link_and_one_click_post(self):
        self.do_import()
        cid = self.campaign()
        self.call("POST", "/admin/newsletter/preview", BOSS, {"id": cid})
        self.call("POST", "/admin/newsletter/send", BOSS, {"id": cid, "confirm": True, "count": 2})
        import re as _re
        import email as _email
        msg = _email.message_from_bytes(next(x[1] for x in self.raw_sent if x[0] == "fan@example.org"))
        tok = _re.search(r"unsubscribe\?t=([\w-]+)&c=", msg["List-Unsubscribe"]).group(1)
        import email.policy as _pol
        full = _email.message_from_bytes(next(x[1] for x in self.raw_sent if x[0] == "fan@example.org"), policy=_pol.default)
        self.assertIn(f"/unsubscribe?t={tok}&c={cid}", full.get_body(("plain",)).get_content())  # the footer link (site page)
        e = {"rawPath": "/public/newsletter/unsubscribe", "requestContext": {"http": {"method": "POST"}}, "queryStringParameters": {"t": tok, "c": cid},
             "headers": {"content-type": "application/x-www-form-urlencoded"}, "body": "List-Unsubscribe=One-Click"}
        r = lf.lambda_handler(e, None)
        self.assertEqual((r["statusCode"], json.loads(r["body"])["ok"]), (200, True))
        lf.lambda_handler(e, None)
        self.assertEqual(self.nl.get_contact("fan@example.org")["status"], "unsubscribed")
        self.assertEqual(self.nl.get_campaign(cid)["unsubs"], 1)  # counted once
        self.assertFalse(self.call("POST", "/public/newsletter/unsubscribe", None, query={"t": "preview"})[1]["ok"])
        self.assertFalse(self.call("POST", "/public/newsletter/unsubscribe", None, query={"t": "nope"})[1]["ok"])
        # a later tick of the box: the confirm link, not straight back on
        self.assertEqual(lf.nl_join("fan@example.org"), "pending")

    def test_scheduled_send_and_tick(self):
        self.do_import()
        cid = self.campaign(screenings=False)
        self.call("POST", "/admin/newsletter/preview", BOSS, {"id": cid})
        self.raw_sent.clear()
        self.assertEqual(self.call("POST", "/admin/newsletter/send", BOSS, {"id": cid, "confirm": True, "count": 2, "sendAt": "2020-01-01T10:00"})[1]["error"], "time_past")
        r = self.call("POST", "/admin/newsletter/send", BOSS, {"id": cid, "confirm": True, "count": 2, "sendAt": "2099-01-01T10:00"})[1]
        self.assertEqual((r["campaign"]["status"], r["campaign"]["sendAt"][:16]), ("scheduled", "2099-01-01T08:00"))
        lf.newsletter_tick()
        self.assertFalse(self.raw_sent)  # not due yet
        self.nl.set_campaign(cid, sendAt="2020-01-01T00:00:00.000000Z")
        lf.newsletter_tick()
        self.assertEqual(len(self.raw_sent), 2)
        self.assertEqual(self.nl.get_campaign(cid)["status"], "sent")
        self.assertTrue(self.sync.called)

    def test_suppression_sync_marks_bounces_and_complaints(self):
        self.do_import()
        cid = self.campaign()
        self.call("POST", "/admin/newsletter/preview", BOSS, {"id": cid})
        self.call("POST", "/admin/newsletter/send", BOSS, {"id": cid, "confirm": True, "count": 2})
        mid = {x[0]: f"mid-{i + 1}" for i, x in enumerate(self.raw_sent)}
        fake = mock.Mock()
        fake.list_suppressed_destinations.return_value = {"SuppressedDestinationSummaries": [
            {"EmailAddress": "fan@example.org", "Reason": "BOUNCE"}, {"EmailAddress": "R5@example.com", "Reason": "COMPLAINT"},
            {"EmailAddress": "stranger@example.org", "Reason": "BOUNCE"}]}
        fake.get_suppressed_destination.side_effect = lambda EmailAddress: {"SuppressedDestination": {"Attributes": {"MessageId": mid.get(EmailAddress, "")}}}
        self.sync_p.stop()
        try:
            with mock.patch("boto3.client", return_value=fake):
                r = self.nl.sync_suppressions("")
        finally:
            self.sync_p.start()
        self.assertEqual(r["marked"], 2)
        self.assertEqual((self.nl.get_contact("fan@example.org")["status"], self.nl.get_contact("r5@example.com")["status"]), ("bounced", "complained"))
        c = self.nl.get_campaign(cid)
        self.assertEqual((c["bounces"], c["complaints"]), (1, 1))
        self.assertIsNone(self.nl.get_contact("stranger@example.org"))
        self.assertEqual(lf.nl_join("fan@example.org"), "pending")  # a bounced address is never put straight back

    def test_checkout_choice_travels_with_the_order(self):
        self.go_live()
        self.call("GET", "/me", MEMBER)
        self.call("PUT", "/me", MEMBER, {"name": "Olena Petrenko"})
        self.assertEqual(self.call("POST", "/me/tickets/checkout", MEMBER, {"screeningId": self.SID, "qty": 1, "newsletter": True})[0], 200)
        self.assertIsNone(self.nl.get_contact("member@example.com"))  # nothing until paid
        self.assertEqual(self.webhook(self.paid_event(1, amount=30000))[0], 200)
        self.assertEqual(self.nl.get_contact("member@example.com")["status"], "subscribed")
        self.assertTrue(self.call("GET", "/me", MEMBER)[1]["member"]["newsletter"])
        self.guest_buy(1)  # legacy guest order without the box ticked
        self.paid_guest(2, "nope@example.org")
        self.assertIsNone(self.nl.get_contact("nope@example.org"))
        # unticking on Profile unsubscribes
        self.call("PUT", "/me", MEMBER, {"newsletter": False})
        self.assertEqual(self.nl.get_contact("member@example.com")["status"], "unsubscribed")
        self.assertFalse(self.raw_sent)


class EngagementTests(TicketSalesTests):
    """(A) Cinephile heads-up before a public announcement, (B) recap sharing + recap email, (C) members' vote."""
    locals().update({n: None for n in dir(TicketSalesTests) if n.startswith("test_")})

    def setUp(self):
        super().setUp()
        lf._tick_state["at"] = 1e18

    @staticmethod
    def kyiv_in(hours):
        from datetime import datetime as _dt, timedelta
        from zoneinfo import ZoneInfo
        return (_dt.now(ZoneInfo("Europe/Kyiv")) + timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M")

    def cinephile(self, n, credits=10, news=True):
        c = self.member(n)
        self.call("POST", "/admin/credits", BOSS, {"sub": c["sub"], "n": credits, "note": "test"})
        if not news:
            self.call("PUT", "/me", c, {"newsEmails": False})
        return c

    # ---------- (A) ----------
    def test_headsup_sent_once_to_opted_in_cinephiles(self):
        self.setup_sales()
        fans = [self.cinephile(1), self.cinephile(2), self.cinephile(3, news=False)]
        self.cinephile(4, credits=9)  # Regular: not Cinephile
        base = {"screeningId": self.SID, "on": True, "price": "300", "currency": "UAH", "capacity": 3, "time": "19:30", "venue": "Kyiv Cinema"}
        r = self.call("POST", "/admin/tickets/config", BOSS, dict(base, announceAt=self.kyiv_in(30)))[1]
        self.assertEqual((r["warning"], r["headsUp"]["sentAt"]), ("", ""))
        self.sent.clear()
        lf.announce_tick()
        self.assertEqual(self.sent, [])  # 30 h away: not yet
        # move the announcement to 23 h from now via the stored conf (as if time passed)
        self.tk.put_conf(self.SID, dict(self.tk.get_conf(self.SID), announceAt=self.kyiv_in(23)), "test")
        lf.announce_tick()
        lf.announce_tick()  # once only
        to = sorted(m[0] for m in self.sent if m[3] == "headsup")
        self.assertEqual(to, sorted([fans[0]["email"], fans[1]["email"]]))
        m = next(m for m in self.sent if m[3] == "headsup")
        self.assertIn("You get first pick: In the Mood for Love", m[1])
        self.assertIn("Tickets are on sale now", m[2])
        self.assertIn("/film/in-the-mood-for-love#tickets", m[2])
        self.assertEqual(self.call("GET", "/admin/tickets", BOSS)[0], 200)
        st = lf.headsup_view(self.SID)
        self.assertEqual(st["sent"], 2)
        self.assertTrue(st["sentAt"])
        from boto3.dynamodb.conditions import Key
        logged = store.table().query(KeyConditionExpression=Key("PK").eq(f"HEADSUPLOG#{self.SID}"))["Items"]
        self.assertEqual(sorted(x["SK"] for x in logged), sorted([fans[0]["sub"], fans[1]["sub"]]))

    def test_headsup_too_late_warns_and_never_sends(self):
        self.setup_sales()
        self.cinephile(1)
        base = {"screeningId": self.SID, "on": True, "price": "300", "currency": "UAH", "capacity": 3, "time": "19:30", "venue": "Kyiv Cinema"}
        r = self.call("POST", "/admin/tickets/config", BOSS, dict(base, announceAt=self.kyiv_in(5)))[1]
        self.assertEqual(r["warning"], "headsup_too_late")
        self.sent.clear()
        lf.announce_tick()
        self.assertEqual([m for m in self.sent if m[3] == "headsup"], [])
        self.assertEqual(self.call("POST", "/admin/tickets/config", BOSS, dict(base, announceAt="tomorrow"))[1]["error"], "bad_announce")
        # an announcement already past never sends a late "first pick"
        self.tk.put_conf(self.SID, dict(self.tk.get_conf(self.SID), announceAt=self.kyiv_in(-1)), "test")
        lf.announce_tick()
        self.assertEqual([m for m in self.sent if m[3] == "headsup"], [])

    def test_headsup_sales_closed_no_send(self):
        self.setup_sales()
        self.cinephile(1)
        base = {"screeningId": self.SID, "on": False, "price": "300", "currency": "UAH", "capacity": 3, "time": "19:30", "venue": "Kyiv Cinema"}
        self.call("POST", "/admin/tickets/config", BOSS, dict(base, announceAt=self.kyiv_in(30)))
        self.tk.put_conf(self.SID, dict(self.tk.get_conf(self.SID), announceAt=self.kyiv_in(23)), "test")
        self.sent.clear()
        lf.announce_tick()
        self.assertEqual([m for m in self.sent if m[3] == "headsup"], [])

    def test_cinephile_csv_threshold_and_lines(self):
        self.setup_sales()
        a, b = self.cinephile(1), self.cinephile(2, news=False)
        self.cinephile(3, credits=4)
        self.assertEqual(self.call("GET", "/admin/cinephiles/csv", MEMBER)[0], 403)
        r = self.call("GET", "/admin/cinephiles/csv", BOSS)[1]
        rows = r["csv"].strip().splitlines()
        self.assertEqual(rows[0], "Email,Name,Credits,Heads-up emails")
        self.assertEqual(sorted(x.split(",")[0] for x in rows[1:]), sorted([a["email"], b["email"]]))
        self.assertIn(",off", next(x for x in rows if x.startswith(b["email"])))
        self.assertEqual((r["min"], self.call("GET", "/public/tickets")[1]["cinephileMin"]), (10, 10))
        # the threshold follows the admin badge config
        tiers = [dict(t) for t in store.DEFAULT_TIERS]
        tiers[2]["min"] = 4
        self.call("PUT", "/admin/badges", BOSS, {"tiers": tiers})
        self.assertEqual(len(self.call("GET", "/admin/cinephiles/csv", BOSS)[1]["csv"].strip().splitlines()), 4)
        self.assertIn("Cinephiles (4+ screenings) hear about new screenings 24 hours early.", lf.cinephile_line("en"))
        # profile toggle round trip
        self.assertFalse(self.call("GET", "/me", b)[1]["member"]["newsEmails"])
        self.call("PUT", "/me", b, {"newsEmails": True})
        self.assertTrue(self.call("GET", "/me", b)[1]["member"]["newsEmails"])

    def test_ticket_email_has_cinephile_line(self):
        self.setup_sales()
        self.raw("POST", "/admin/stripe/webhook", BOSS)
        buyer = self.member(7)
        store.add_admin(buyer["email"], "test")  # test mode: admins only
        s, r = self.call("POST", "/me/tickets/checkout", buyer, {"screeningId": self.SID, "qty": 1})
        self.assertEqual(s, 200, r)
        self.assertEqual(self.webhook(self.paid_event(1, amount=30000))[0], 200)
        mail = next(m for m in self.sent if "In the Mood for Love" in m[1] and m[3] != "headsup")
        self.assertIn("Cinephiles (10+ screenings) hear about new screenings 24 hours early.", mail[2])
        self.assertIn("Кінофіли (10+ показів)", mail[2])

    # ---------- (B) ----------
    def recap_member(self):
        self.call("PUT", "/me", MEMBER, {"name": "Olena Test"})
        y25 = [x for x in screenings.all_screenings() if x["date"].startswith("2025") and not x.get("event")][:3]
        for x in y25:
            self.call("POST", "/me/claims", MEMBER, {"screeningId": x["id"]})
        return self.call("GET", "/me/recap", MEMBER, query={"year": "2025"})[1]["share"]["token"]  # public by default

    def page(self, path):
        e = {"rawPath": path, "requestContext": {"http": {"method": "GET"}}}
        return lf.lambda_handler(e, None)

    def test_recap_page_open_graph_and_hidden_profile(self):
        os.environ["SITE_URL"] = "https://members.example.org"
        self.addCleanup(os.environ.pop, "SITE_URL", None)
        boto3.client("s3").put_object(Bucket="site-test", Key="index.html", Body=b"<html><head><title>KCS</title></head><body></body></html>")
        lf._index_cache.update(at=-1e9, html="")
        tok = self.recap_member()
        png = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 200).decode()
        self.assertEqual(self.call("POST", "/me/recap/image", MEMBER, {"year": 2026, "image": png})[1]["error"], "not_shared")
        self.assertEqual(self.call("POST", "/me/recap/image", MEMBER, {"year": 2025, "image": "data:text/plain;base64,eA=="})[0], 400)
        self.assertEqual(self.call("POST", "/me/recap/image", MEMBER, {"year": 2025, "image": png})[0], 200)
        r = self.page(f"/recap/2025/{tok}")
        self.assertEqual((r["statusCode"], r["headers"]["content-type"]), (200, "text/html; charset=utf-8"))
        h = r["body"]
        self.assertIn('property="og:title" content="Olena Test&#x27;s 2025 at Kyiv Cinema Society"', h)
        self.assertIn('property="og:image" content="https://members.example.org/media/recaps/', h)
        self.assertIn(f'property="og:url" content="https://members.example.org/recap/2025/{tok}"', h)
        self.assertIn("3 screenings", h)
        self.assertNotIn("member@example.com", h.lower())
        # hidden profile: public link dead, page shows only generic tags
        self.call("PUT", "/me", MEMBER, {"profileHidden": True})
        self.assertEqual(self.call("GET", "/public/recap", None, query={"token": tok})[0], 404)
        h = self.page(f"/recap/2025/{tok}")["body"]
        self.assertNotIn("Olena", h)
        self.assertIn("Kyiv Cinema Society: my year in film", h)
        self.assertEqual(self.call("GET", "/me/recap", MEMBER, query={"year": "2025"})[1]["recap"]["screenings"], 3)  # own view
        # bad tokens / unknown paths still get the SPA
        self.assertEqual(self.page("/recap/2025/<script>")["statusCode"], 200)

    def test_recap_mail_preview_then_all(self):
        os.environ["SITE_URL"] = "https://members.example.org"
        self.addCleanup(os.environ.pop, "SITE_URL", None)
        self.recap_member()
        a = self.member(1)
        b = self.member(2)
        self.call("PUT", "/me", b, {"newsEmails": False})
        y = 2025
        self.assertEqual(self.call("POST", "/admin/recap-mail", MEMBER, {"year": y, "mode": "preview"})[0], 403)
        self.assertEqual(self.call("POST", "/admin/recap-mail", BOSS, {"year": y, "mode": "all"})[1]["error"], "preview_first")
        self.sent.clear()
        r = self.call("POST", "/admin/recap-mail", BOSS, {"year": y, "mode": "preview"})[1]
        self.assertEqual(len(self.sent), 1)
        self.assertTrue(self.sent[0][1].startswith("[Preview] Your 2025 at Kyiv Cinema Society"))
        self.assertEqual(self.sent[0][0], "boss@example.com")  # the clicking admin
        self.sent.clear()
        r = self.call("POST", "/admin/recap-mail", BOSS, {"year": y, "mode": "all"})[1]
        self.assertIsNone(r["next"])
        to = [m[0] for m in self.sent]
        self.assertIn(MEMBER["email"].lower(), to)  # has a 2025 recap
        self.assertNotIn(b["email"], to)  # opted out
        self.assertNotIn(a["email"], to)  # nothing in 2025: no empty recap email
        m = next(m for m in self.sent if m[0] == MEMBER["email"].lower())
        self.assertIn("Screenings: 3", m[2])
        self.assertIn("https://members.example.org/recap/2025", m[2])
        self.sent.clear()
        self.call("POST", "/admin/recap-mail", BOSS, {"year": y, "mode": "all"})
        self.assertEqual(self.sent, [])  # never twice
        st = self.call("POST", "/admin/recap-mail", BOSS, {"year": y, "mode": "status"})[1]
        self.assertTrue(st["previewAt"] and st["doneAt"])
        self.assertEqual(st["sent"], 1)

    # ---------- (C) ----------
    def voters(self, n):
        out = []
        past = [x["id"] for x in screenings.all_screenings() if x["date"] < TODAY and not x.get("event")][:3]
        for i in range(n):
            c = {"sub": f"sub-v{i}", "email": f"v{i}@example.com", "token_use": "id"}
            self.call("GET", "/me", c)
            for sid in past:
                self.call("POST", "/me/claims", c, {"screeningId": sid})
            out.append(c)
        lf._elig_cache["data"] = None
        return out

    def test_poll_close_winner_mail_and_screening(self):
        v = self.voters(3)
        opts = ["tokyo-story", "la-strada", "sunset-boulevard"]
        now = "2026-12-01T10:00"
        with mock.patch.object(lf.tickets, "now_kyiv", side_effect=lambda: now):
            self.assertEqual(self.call("POST", "/admin/polls", BOSS, {"options": opts, "closesAt": "2026-12-01T09:00"})[1]["error"], "bad_closes")
            self.assertEqual(self.call("POST", "/admin/polls", BOSS, {"options": opts, "closesAt": "2026-12-05T20:00", "target": "2026-12-01"})[1]["error"], "bad_target")
            pid = self.call("POST", "/admin/polls", BOSS, {"options": opts, "closesAt": "2026-12-05T20:00", "target": "2027-01-20"})[1]["id"]
            for c, slug in zip(v, ["la-strada", "la-strada", "tokyo-story"]):
                self.call("POST", "/me/vote", c, {"pollId": pid, "slug": slug})
            o = self.call("GET", "/me/polls", v[0])[1]["open"]
            self.assertEqual((o["closesAt"], o["target"], o["myVote"], "results" in o, "winners" in o), ("2026-12-05T20:00", "2027-01-20", "la-strada", False, False))
            self.assertEqual(self.call("POST", "/admin/polls/screening", BOSS, {"id": pid})[1]["error"], "poll_open")
            self.sent.clear()
            lf.polls_tick()
            self.assertEqual(self.sent, [])
            now = "2026-12-05T20:00"
            self.assertEqual(self.call("POST", "/me/vote", v[2], {"pollId": pid, "slug": "la-strada"})[1]["error"], "poll_closed")
            lf.polls_tick()
            lf.polls_tick()
            self.assertEqual(len(self.sent), 1)  # once
            self.assertEqual(self.sent[0][1], "Poll closed: Winner: La Strada")
            self.assertIn("La Strada: 2", self.sent[0][2])
            c = self.call("GET", "/me/polls", v[2])[1]["closed"]
            self.assertEqual((c["winners"], c["results"]["la-strada"], c["total"]), (["la-strada"], 2, 3))
            self.assertEqual(self.call("POST", "/admin/polls/screening", MEMBER, {"id": pid})[0], 403)
            r = self.call("POST", "/admin/polls/screening", BOSS, {"id": pid})[1]
            self.assertEqual(r["screeningId"], "2027-01-20_la-strada")
            add = store.table().get_item(Key={"PK": "SCREENINGADD", "SK": "2027-01-20_la-strada"})["Item"]
            self.assertEqual((add["slug"], add["date"], add["note"]), ("la-strada", "2027-01-20", "Members' choice"))
            adm = self.call("GET", "/admin/candidates", BOSS)[1]["polls"][0]
            self.assertEqual(adm["screeningAdded"], "2027-01-20_la-strada")
            self.assertTrue(adm["closedMailAt"])
            # admins see who voted for what (display + real name); members never get voter lists
            self.assertEqual(sorted(x["pid"] for x in adm["voters"]["la-strada"]), sorted(lf.public_id(c["sub"]) for c in v[:2]))
            self.assertNotIn("voters", json.dumps(self.call("GET", "/me/polls", v[2])[1]))
            # Tastemaker: winning-poll votes count once the film is screened (here: not yet screened)
            self.assertEqual(lf.poll_wins(v[0]["sub"]), {"la-strada"})
            self.assertEqual(lf.poll_wins(v[2]["sub"]), set())

    def test_poll_tie_needs_pick(self):
        v = self.voters(2)
        opts = ["tokyo-story", "la-strada", "sunset-boulevard"]
        now = "2026-12-01T10:00"
        with mock.patch.object(lf.tickets, "now_kyiv", side_effect=lambda: now):
            pid = self.call("POST", "/admin/polls", BOSS, {"options": opts, "closesAt": "2026-12-02T10:00", "target": "2027-02-03"})[1]["id"]
            self.call("POST", "/me/vote", v[0], {"pollId": pid, "slug": "la-strada"})
            self.call("POST", "/me/vote", v[1], {"pollId": pid, "slug": "tokyo-story"})
            now = "2026-12-02T10:01"
            lf.polls_tick()
            self.assertTrue(self.sent[-1][1].startswith("Poll closed: Tie:"))
            r = self.call("POST", "/admin/polls/screening", BOSS, {"id": pid})[1]
            self.assertEqual((r["error"], sorted(r["winners"])), ("pick_winner", ["la-strada", "tokyo-story"]))
            self.assertEqual(self.call("POST", "/admin/polls/screening", BOSS, {"id": pid, "slug": "sunset-boulevard"})[1]["error"], "pick_winner")
            self.assertEqual(self.call("POST", "/admin/polls/screening", BOSS, {"id": pid, "slug": "tokyo-story"})[1]["screeningId"], "2027-02-03_tokyo-story")

    def test_tastemaker_counts_poll_wins_when_screened(self):
        v = self.voters(1)
        # a past screened film as a poll option: winning vote counts toward "asked" (Tastemaker) like a heart
        screened = next(x for x in screenings.all_screenings() if x["date"] < TODAY and not x.get("event"))["slug"]
        p = {"SK": "p1", "options": [screened, "la-strada", "tokyo-story"], "closes": "2026-11-01", "closesAt": "2026-11-01T10:00"}
        with mock.patch.object(store, "votes", return_value={v[0]["sub"]: screened}), \
                mock.patch.object(store, "polls", return_value=[p]):
            self.assertEqual(lf.poll_wins(v[0]["sub"]), {screened})
            self.assertEqual(self.call("GET", "/me", v[0])[1]["credits"]["askedFor"], [screened])
        self.assertEqual(self.call("GET", "/me", v[0])[1]["credits"]["askedFor"], [])  # no poll win, no heart


class CatalogAdditionsTests(unittest.TestCase):
    def test_load_additions_skips_csv_rows(self):
        rows = [{"date": "2027-01-06", "letterboxd_slug": "the-discreet-charm-of-the-bourgeoisie"}]
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump([{"date": "2027-01-20", "slug": "la-strada", "title": "La Strada", "year": "1954", "note": "Members' choice"},
                       {"date": "2027-01-06", "slug": "the-discreet-charm-of-the-bourgeoisie"}, {"date": "bad", "slug": "x"}], f)
        self.addCleanup(os.unlink, f.name)
        out = build_catalog.load_additions(f.name, rows)
        self.assertEqual([(a["date"], a["letterboxd_slug"], a["note"]) for a in out], [("2027-01-20", "la-strada", "Members' choice")])
        self.assertEqual(build_catalog.load_additions("/nonexistent.json", rows), [])


class RsvpPartyTests(RsvpTests):
    """Admin seat changes (0 = cancelled), admin-added members and walk-ins, message to everyone coming (2026-12-06)."""
    locals().update({n: None for n in dir(RsvpTests) if n.startswith("test_")})

    def setUp(self):
        super().setUp()
        self.now = "2026-12-06T10:00"
        self.call("POST", "/admin/rsvp-config", BOSS, {"screeningId": SLEUTH, "seats": 12, "time": "18:30", "details": "x"})

    def approved_with_guest(self, n):
        m = self.member(n)
        typed_guest(self, m, "Pal")
        self.call("POST", "/admin/rsvps", BOSS, {"action": "approve", "items": [{"sub": m["sub"], "screeningId": SLEUTH}]})
        return m

    def test_party_size_and_cancel_send_nothing(self):
        m = self.approved_with_guest(1)
        self.sent.clear()
        r = self.call("POST", "/admin/rsvp-party", BOSS, {"screeningId": SLEUTH, "sub": m["sub"], "size": 1})
        self.assertEqual((r[0], r[1]["seatsTaken"]), (200, 1))
        self.assertEqual(r[1]["requests"][0]["guestDropped"], "Pal")
        r = self.call("POST", "/admin/rsvp-party", BOSS, {"screeningId": SLEUTH, "sub": m["sub"], "size": 2})
        self.assertEqual((r[1]["seatsTaken"], r[1]["requests"][0]["guest"]), (2, "Pal"))
        r = self.call("POST", "/admin/rsvp-party", BOSS, {"screeningId": SLEUTH, "sub": m["sub"], "size": 0})
        self.assertEqual((r[1]["seatsTaken"], r[1]["requests"][0]["status"]), (0, "cancelled"))
        self.assertFalse(any(k.startswith("CREDIT#") and "#admin#" in k for k in
                             [c["SK"] for c in self.rsvp.store.credits(m["sub"])]))
        self.assertEqual(self.sent, [])  # never emails
        self.assertEqual(self.call("POST", "/admin/rsvp-party", MEMBER, {"screeningId": SLEUTH, "sub": m["sub"], "size": 1})[0], 403)
        # the member can ask again: a fresh request
        r = self.call("POST", "/me/rsvp", m, {"screeningId": SLEUTH, "note": "can come after all"})
        self.assertEqual(r[1]["rsvp"][SLEUTH]["status"], "requested")

    def test_member_drops_guest_and_admin_hears_with_waitlist(self):
        m = self.approved_with_guest(6)
        w = self.member(7)
        self.call("POST", "/me/rsvp", w, {"screeningId": SLEUTH})
        self.sent.clear()
        # can't add or rename a guest after approval
        self.assertEqual(self.call("POST", "/me/rsvp", m, {"screeningId": SLEUTH, "guest": True, "guestName": "Other"})[1]["error"], "guest_account_required")
        r = self.call("POST", "/me/rsvp", m, {"screeningId": SLEUTH, "guest": False, "guestName": "", "note": "Pal is sick"})
        self.assertEqual((r[0], r[1]["rsvp"][SLEUTH]["guest"], r[1]["rsvp"][SLEUTH]["status"]), (200, "", "approved"))
        self.assertEqual(len(self.sent), 1)
        to, subj, text, _ = self.sent[0]
        self.assertEqual(to, lf.settings()["rsvpNotify"])
        self.assertIn("coming alone", text)
        self.assertIn("1 of 12 seats", text)
        self.assertIn("Guest 7", text)  # who is waiting
        # note edit on a confirmed seat notifies the admin; same note again does not
        self.sent.clear()
        self.call("POST", "/me/rsvp", m, {"screeningId": SLEUTH, "note": "running late"})
        self.call("POST", "/me/rsvp", m, {"screeningId": SLEUTH, "note": "running late"})
        self.assertEqual(len(self.sent), 1)
        self.assertIn("running late", self.sent[0][2])
        # cancel: admin told, with the waitlist
        self.sent.clear()
        self.call("POST", "/me/rsvp", m, {"screeningId": SLEUTH, "cancel": True})
        self.assertEqual(len(self.sent), 1)
        self.assertIn("cancelled their confirmed seat", self.sent[0][2])

    def test_hold_and_vip(self):
        h, v, v2 = self.member(8), self.member(9), self.member(10)
        self.assertEqual(self.call("POST", "/admin/rsvp-tier", MEMBER, {"sub": h["sub"], "tier": "hold"})[0], 403)
        self.assertEqual(self.call("POST", "/admin/rsvp-tier", BOSS, {"sub": h["sub"], "tier": "boss"})[1]["error"], "bad_tier")
        self.call("POST", "/admin/rsvp-tier", BOSS, {"sub": h["sub"], "tier": "hold"})
        self.call("POST", "/admin/rsvp-tier", BOSS, {"sub": v["sub"], "tier": "vip"})
        self.call("POST", "/admin/rsvp-tier", BOSS, {"sub": v2["sub"], "tier": "vip"})
        # VIPs get the Home Intermission box flag; held and ordinary members don't, and the tier is never named
        self.assertIs(self.call("GET", "/me/private-screenings", v)[1]["pin"], True)
        self.assertIs(self.call("GET", "/me/private-screenings", h)[1]["pin"], False)
        self.assertNotIn("vip", json.dumps(self.call("GET", "/me/private-screenings", v)[1]).lower())
        self.sent.clear()
        r = self.call("POST", "/me/rsvp", h, {"screeningId": SLEUTH})
        self.assertEqual(r[1]["rsvp"][SLEUTH]["status"], "waitlist")  # held: looks like a full night
        self.assertEqual([x[0] for x in self.sent], [lf.settings()["rsvpNotify"]])  # admin only, no member email
        self.assertIn("HOLD", self.sent[0][2])
        a = self.call("GET", "/admin/rsvps", BOSS, query={"sid": SLEUTH})[1]["screenings"][0]
        self.assertEqual({r["sub"]: r["tier"] for r in a["requests"]}[h["sub"]], "hold")
        self.sent.clear()
        r = self.call("POST", "/me/rsvp", v, {"screeningId": SLEUTH})
        self.assertEqual(r[1]["rsvp"][SLEUTH]["status"], "approved")
        self.assertIn(v["email"], [x[0] for x in self.sent])  # approval email
        self.assertTrue(any("VIP: approved automatically" in x[2] for x in self.sent))
        # VIP but full: stays a request
        self.call("POST", "/admin/rsvp-config", BOSS, {"screeningId": SLEUTH, "seats": 1, "time": "18:30", "details": "x"})
        r = self.call("POST", "/me/rsvp", v2, {"screeningId": SLEUTH})
        self.assertEqual(r[1]["rsvp"][SLEUTH]["status"], "waitlist")
        # the admin member page shows the tier (its VIP button); members never see it
        self.assertEqual(self.call("GET", "/admin/member", BOSS, query={"sub": v["sub"]})[1]["member"]["tier"], "vip")
        self.assertEqual(self.call("GET", "/admin/member", BOSS, query={"sub": h["sub"]})[1]["member"]["tier"], "hold")
        self.assertEqual(self.call("GET", "/admin/member", v, query={"sub": v["sub"]})[0], 403)
        # clearing the tier
        self.call("POST", "/admin/rsvp-tier", BOSS, {"sub": h["sub"], "tier": ""})
        self.assertEqual(lf.rsvp.get_tier(h["sub"]), "")

    def test_no_guest_to_restore(self):
        m = self.member(2)
        self.call("POST", "/me/rsvp", m, {"screeningId": SLEUTH})
        self.call("POST", "/admin/rsvps", BOSS, {"action": "approve", "items": [{"sub": m["sub"], "screeningId": SLEUTH}]})
        self.assertEqual(self.call("POST", "/admin/rsvp-party", BOSS, {"screeningId": SLEUTH, "sub": m["sub"], "size": 2})[1]["error"], "no_guest")

    def test_add_member_and_walkin_count_seats(self):
        m = self.member(3)
        self.sent.clear()
        r = self.call("POST", "/admin/rsvp-add", BOSS, {"screeningId": SLEUTH, "sub": m["sub"]})
        self.assertEqual((r[0], r[1]["seatsTaken"], r[1]["requests"][0]["status"]), (200, 1, "approved"))
        r = self.call("POST", "/admin/rsvp-add", BOSS, {"screeningId": SLEUTH, "name": "Oleg", "seats": 2, "whatsapp": "+380 67 123 4567"})
        self.assertEqual(r[1]["seatsTaken"], 3)
        w = r[1]["walkins"][0]
        self.assertEqual((w["name"], w["seats"], w["whatsapp"]), ("Oleg", 2, "+380671234567"))
        r = self.call("POST", "/admin/rsvp-party", BOSS, {"screeningId": SLEUTH, "walkinId": w["id"], "size": 0})
        self.assertEqual(r[1]["seatsTaken"], 1)
        r = self.call("POST", "/admin/rsvp-party", BOSS, {"screeningId": SLEUTH, "walkinId": w["id"], "delete": True})
        self.assertEqual(r[1]["walkins"], [])
        self.assertEqual(self.call("POST", "/admin/rsvp-add", BOSS, {"screeningId": SLEUTH, "name": ""})[1]["error"], "name_required")
        self.assertEqual(self.sent, [])
        # walk-ins never get the morning-after email
        self.call("POST", "/admin/rsvp-add", BOSS, {"screeningId": SLEUTH, "name": "Walk", "email": "walk@example.com"})
        self.assertNotIn("walk@example.com", [e for e, _ in lf.morning_recipients(SLEUTH)])

    def test_message_needs_confirm_count_and_dedupes(self):
        a, b = self.approved_with_guest(4), self.member(5)
        self.call("POST", "/me/rsvp", b, {"screeningId": SLEUTH})  # requested only: not messaged
        self.call("POST", "/admin/rsvp-add", BOSS, {"screeningId": SLEUTH, "name": "Walk", "email": "walk@example.com"})
        self.sent.clear()
        body = {"screeningId": SLEUTH, "text": "Pizza at 6:30, movie right after."}
        r = self.call("POST", "/admin/rsvp-message", BOSS, body)
        self.assertEqual((r[0], r[1]["error"], r[1]["count"]), (409, "confirm_count", 2))
        self.assertEqual(self.sent, [])
        r = self.call("POST", "/admin/rsvp-message", BOSS, {**body, "confirm": True, "count": 2})
        self.assertEqual(r[1]["sent"], 2)
        self.assertEqual(sorted(x[0] for x in self.sent), sorted([a["email"], "walk@example.com"]))
        self.assertIn("Pizza at 6:30", self.sent[0][2])
        self.assertEqual(self.call("POST", "/admin/rsvp-message", BOSS, {**body, "confirm": True, "count": 2})[1]["error"], "already_sent")
        self.assertEqual(self.call("POST", "/admin/rsvp-message", BOSS, {**body, "confirm": True, "count": 2, "again": True})[1]["sent"], 2)
        self.assertEqual(self.call("POST", "/admin/rsvp-message", MEMBER, {**body, "confirm": True, "count": 2})[0], 403)


class MailRuleTests(RsvpTests):
    """Chad's standing rule (2026-12-03): nothing Claude, a workflow, a test or a script runs may email members. Ops
    requests (top-level kcsQuiet, never produced by the HTTP API) and KCS_OPS scripts may email only the admin address."""
    locals().update({n: None for n in dir(RsvpTests) if n.startswith("test_")})

    def setUp(self):
        super().setUp()
        from kcs import mailer
        self.mailer = mailer
        self.ses = []
        os.environ["MAIL_FROM"] = "KCS <no-reply@example.org>"
        self.addCleanup(os.environ.pop, "MAIL_FROM", None)
        fake = mock.Mock()
        fake.send_email.side_effect = lambda **kw: self.ses.append(kw["Destination"]["ToAddresses"][0]) or {}
        for p in (mock.patch.object(mailer, "send", REAL_SEND), mock.patch.object(mailer, "client", return_value=fake)):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(mailer.restrict, None)

    def approve(self, quiet, sub="sub-r1"):
        e = {"rawPath": "/admin/rsvps", "requestContext": {"http": {"method": "POST"}, "authorizer": {"jwt": {"claims": BOSS}}},
             "body": json.dumps({"action": "approve", "items": [{"sub": sub, "screeningId": SLEUTH}]})}
        if quiet:
            e["kcsQuiet"] = True
        r = lf.lambda_handler(e, None)
        self.assertEqual(r["statusCode"], 200, r["body"])

    def test_quiet_ops_request_never_emails_members(self):
        admin = lf.settings()["rsvpNotify"]
        self.call("POST", "/admin/rsvp-config", BOSS, {"screeningId": SLEUTH, "seats": 10, "time": "18:30", "details": "x"})
        m, m2 = self.member(1), self.member(2)
        self.call("POST", "/me/rsvp", m, {"screeningId": SLEUTH})
        self.call("POST", "/me/rsvp", m2, {"screeningId": SLEUTH})
        self.assertEqual(self.ses, [admin, admin])  # the member's own request notifies the admin (allowed)
        self.ses.clear()
        self.approve(quiet=True)
        self.assertEqual(self.ses, [])  # approval email to the member held during an ops request
        self.assertIsNone(self.mailer._only)  # the restriction ends with the ops request
        self.approve(quiet=False, sub="sub-r2")  # Chad's own click in Admin: the member is emailed
        self.assertEqual(self.ses, [m2["email"]])

    def test_restrict_allows_only_admin_and_simulator(self):
        self.mailer.restrict(lf.ops_mail_only())
        self.assertFalse(self.mailer.send("member@example.com", "s", "t", "x"))
        self.assertTrue(self.mailer.send(lf.settings()["rsvpNotify"].upper(), "s", "t", "x"))
        self.assertTrue(self.mailer.send(self.mailer.SIMULATOR, "s", "t", "x"))
        self.assertEqual(self.ses, [lf.settings()["rsvpNotify"].upper(), self.mailer.SIMULATOR])

    def test_every_email_sender_is_reviewed(self):
        """Every function that sends email, with what triggers it. A new sender fails this test until it is reviewed
        against the rule and added here (member email only from Chad's admin action or a buyer's own ticket action)."""
        import re
        src = open(os.path.join(ROOT, "backend", "lambda_function.py"), encoding="utf-8").read()
        found = {re.findall(r"\ndef (\w+)\(", src[:m.start()])[-1] for m in re.finditer(r"mailer\.send\(|(?<!def )\bticket_mail\(|newsletter\.send_(?:one|chunk)\(", src)}
        nl = open(os.path.join(ROOT, "backend", "kcs", "newsletter.py"), encoding="utf-8").read()
        self.assertEqual({re.findall(r"\ndef (\w+)\(", nl[:m.start()])[-1] for m in re.finditer(r"mailer\.send\w*\(", nl)}, {"send_one"})
        self.assertEqual({re.findall(r"\ndef (\w+)\(", nl[:m.start()])[-1] for m in re.finditer(r"(?<!def )\bsend_one\(", nl)}, {"send_chunk"})
        reviewed = {
            "poll_close_mail": "admin address only (poll totals)",
            "h_admin_recap_mail": "preview = the clicking admin; all = Chad's second click + confirm, after a preview",
            "mail_new_request": "admin address (a member's own seat request)",
            "mail_seat_change": "admin address only (a confirmed member cancels, drops their +1 or edits the note)",
            "mail_decision": "member: Chad approves / declines an RSVP in Admin, or a VIP member's request is auto-approved (Chad 2026-12-07)",
            "mail_headsup": "Cinephiles: only for an announcement time Chad set >= 24 h ahead, never after it passed",
            "mail_offer": "waiting-list member who joined the list themselves (transactional)",
            "mail_ticket": "buyer's own purchase; Resend = Chad's click in Admin -> Tickets, to the order's current email only",
            "fulfil_session": "buyer: paid after the hold expired and sold out -> refund notice",
            "refund_bookkeeping": "buyer: refund (Chad in Admin / Stripe Dashboard)",
            "resale_refund": "buyer who pressed I can't come: their seat resold",
            "h_ticket_cant_come": "buyer's own I can't come",
            "mail_newsletter_confirm": "a suppressed person who ticked the newsletter box themselves (double opt-in link, max 1/day)",
            "h_admin_newsletter_preview": "the clicking admin only ([Preview])",
            "morning_mail": "morning-after: approved by Chad to send automatically (10:00 Kyiv the day after, once per person; global off + per-screening skip); [Preview] to the clicking admin",
            "nl_send_step": "subscribers: only after Chad's preview + Send to N with N confirmed (or a schedule he confirmed)",
            "ticket_mail": "wrapper only (Reply-To = ticket-support admin); its callers are listed here",
            "mail_order_notify": "admins with Email me new orders on (internal)",
            "activity_digest_mail": "admin address only (settings rsvpNotify): yesterday's member activity, once a day after 08:00 Kyiv; off switch in Admin -> Activity",
            "h_admin_time_correction": "one-off 19:00 correction to 19:30 ticket buyers, approved by Chad 2026-12-05; once per address",
            "h_admin_rsvp_message": "approved seats of one upcoming private screening: Chad's click + confirm with the exact count; <= 30; same text twice in 10 min needs again",
        }
        self.assertEqual(found, set(reviewed))


class MorningAfterTests(GuestCheckoutTests):
    test_name_at_checkout = test_fix_typo_email_resend_and_link = None
    """Morning-after email: ON by default (approved by Chad), 10:00 Kyiv the day after, once per person, ticket holders /
    approved private-screening seats, opt-outs excluded; one-tap signed rating link; global off + per-screening skip."""
    test_guest_checkout_is_off = test_guest_without_account_then_signs_up = test_guest_matches_existing_member_and_refund = None
    test_guest_release = test_name_at_checkout_and_guests_list = test_ticket_email_preview_goes_to_clicking_admin = None

    def tick_at(self, now):
        with mock.patch.object(lf.tickets, "now_kyiv", return_value=now), mock.patch.object(screenings, "today_kyiv", return_value=now[:10]):
            lf.morning_tick()

    def morning(self):
        return [(n, m) for n, m in enumerate(self.sent) if m[3] == "morning"]

    def test_morning_after_flow(self):
        from kcs import morning, newsletter
        self.go_live()
        self.call("GET", "/me", MEMBER)
        self.guest_buy(1)
        self.paid_guest(1, "member@example.com")          # member
        self.guest_buy(1)
        self.paid_guest(2, "guest.two@example.org")       # guest, no account
        self.guest_buy(1)
        self.paid_guest(3, "gone@example.org")            # unsubscribed from the newsletter -> excluded
        newsletter.subscribe("gone@example.org", source="test")
        newsletter.unsubscribe("gone@example.org")
        store.table().put_item(Item={"PK": "PENDING#imported@example.org", "SK": f"CREDIT#sq1#0#{self.SID}", "screeningId": self.SID,
                                     "orderId": "sq1", "line": 0, "n": 1})  # Squarespace import, no account yet
        self.tick_at("2026-12-10T09:55")
        self.assertEqual(self.morning(), [])
        self.tick_at("2026-12-10T10:00")
        got = sorted(m[0] for _, m in self.morning())
        self.assertEqual(got, ["guest.two@example.org", "imported@example.org", "member@example.com"])
        n, m = self.morning()[0]
        self.assertIn("How was In the Mood for Love?", m[1])
        self.assertIn("/rate?t=", self.htmls[n])
        self.assertIn("/film/in-the-mood-for-love#discussion", m[2])  # link to the film page discussion (text + HTML)
        self.assertIn("/film/in-the-mood-for-love#discussion", self.htmls[n])
        self.assertIn("members' comments", m[2])
        # once per person: later ticks (even after the hourly re-check) send nothing new
        store.table().update_item(Key={"PK": "MORNING", "SK": self.SID}, UpdateExpression="SET checkedEpoch = :z", ExpressionAttributeValues={":z": 0})
        self.tick_at("2026-12-10T12:00")
        self.assertEqual(len(self.morning()), 3)
        # one-tap rating: guest with no account -> held, attached when they register
        tok = [re.search(r"/rate\?t=([^&]+)&s=4", m[2]).group(1) for _, m in self.morning() if m[0] == "guest.two@example.org"][0]
        r = self.raw("POST", "/public/rate", None, {"t": tok, "stars": 4})[1]
        self.assertEqual((r["stars"], r["member"], r["title"]), (4, False, "In the Mood for Love"))
        self.assertEqual(self.raw("POST", "/public/rate", None, {"t": tok, "stars": 9})[1]["error"], "bad_rating")
        self.assertEqual(self.raw("POST", "/public/rate", None, {"t": "nope", "stars": 3})[1]["error"], "link_expired")
        two = {"sub": "sub-two", "email": "guest.two@example.org", "token_use": "id"}
        self.call("GET", "/me", two)
        self.assertEqual(self.call("GET", "/me", two)[1]["credits"]["myRatings"], {"in-the-mood-for-love": 4})
        # member's link rates straight into their account
        tok = [re.search(r"/rate\?t=([^&]+)&s=5", m[2]).group(1) for _, m in self.morning() if m[0] == "member@example.com"][0]
        self.assertTrue(self.raw("POST", "/public/rate", None, {"t": tok, "stars": 5})[1]["member"])
        self.assertEqual(self.call("GET", "/me", MEMBER)[1]["credits"]["myRatings"]["in-the-mood-for-love"], 5)
        # ... shows in Admin -> Activity once per change, and can carry one line; the line survives a later star change
        acts = lambda: [(i["kind"], i.get("text")) for _, items in lf.activity.recent(2) for i in items if i["kind"] in ("rate", "review")]
        self.assertEqual(acts(), [("rate", None)])
        r = self.raw("POST", "/public/rate", None, {"t": tok, "stars": 5, "text": " So  sad, so good. "})[1]
        self.assertTrue(r["hasLine"])
        self.assertEqual(sorted(acts()), [("rate", None), ("review", "So sad, so good.")])
        self.raw("POST", "/public/rate", None, {"t": tok, "stars": 4, "text": "x" * 500})
        me = self.call("GET", "/me", MEMBER)[1]["credits"]
        self.assertEqual((me["myRatings"]["in-the-mood-for-love"], me["myReviews"]["in-the-mood-for-love"]["text"]), (4, "So sad, so good."))
        # nothing for screenings more than 3 days old, never before 10:00 the day after
        self.sent.clear()
        morning.set_state(self.SID, checkedEpoch=0)
        self.tick_at("2026-12-14T10:00")
        self.assertEqual(self.morning(), [])

    def test_off_switch_skip_preview_and_manual_send(self):
        self.go_live()
        self.call("GET", "/me", MEMBER)
        self.guest_buy(1)
        self.paid_guest(1, "member@example.com")
        self.assertEqual(self.raw("POST", "/admin/morning", MEMBER, {"off": True})[0], 403)
        self.raw("POST", "/admin/morning", BOSS, {"off": True})
        self.tick_at("2026-12-10T10:00")
        self.assertEqual(self.morning(), [])
        self.raw("POST", "/admin/morning", BOSS, {"off": False})
        self.raw("POST", "/admin/morning", BOSS, {"screeningId": self.SID, "skip": True})
        self.tick_at("2026-12-10T10:30")
        self.assertEqual(self.morning(), [])
        # preview -> clicking admin only, rating link not saved
        s, b = self.raw("POST", "/admin/morning", BOSS, {"screeningId": self.SID, "action": "preview"})
        self.assertEqual((s, b["to"]), (200, "boss@example.com"))
        prev = [m for m in self.sent if m[3] == "morning-preview"][-1]
        self.assertTrue(prev[1].startswith("[Preview] How was"))
        tok = re.search(r"/rate\?t=([^&]+)&s=3", prev[2]).group(1)
        self.assertTrue(self.raw("POST", "/public/rate", None, {"t": tok, "stars": 3})[1]["preview"])
        # manual send: past screening, after a preview, with the confirmed count
        with mock.patch.object(screenings, "today_kyiv", return_value="2026-12-10"):
            mo = [x for x in self.raw("GET", "/admin/tickets", BOSS)[1]["screenings"] if x["screeningId"] == self.SID][0]["morning"]
            self.assertEqual((mo["recipients"], mo["skip"]), (1, True))
            self.assertEqual(self.raw("POST", "/admin/morning", BOSS, {"screeningId": self.SID, "action": "send", "confirm": True, "count": 5})[1]["error"], "count_changed")
            self.assertEqual(self.raw("POST", "/admin/morning", BOSS, {"screeningId": self.SID, "action": "send", "confirm": True, "count": 1})[1]["sent"], 1)
            self.assertEqual(self.raw("POST", "/admin/morning", BOSS, {"screeningId": self.SID, "action": "send", "confirm": True, "count": 1})[1]["error"], "already_sent")

    def test_private_screening_goes_to_approved_seats(self):
        sleuth = "2026-12-06_sleuth"
        self.call("GET", "/me", MEMBER)
        other = {"sub": "sub-other", "email": "other@example.org", "token_use": "id"}
        self.call("GET", "/me", other)
        self.rsvp.request(MEMBER["sub"], sleuth, "")
        self.rsvp.request(other["sub"], sleuth, "")
        self.rsvp.decide(MEMBER["sub"], sleuth, "approved", "boss@example.com")
        self.rsvp.decide(other["sub"], sleuth, "declined", "boss@example.com")
        self.tick_at("2026-12-07T10:00")
        got = self.morning()
        self.assertEqual([m[0] for _, m in got], ["member@example.com"])
        n, m = got[0]
        self.assertIn("private screening", m[2])
        self.assertIn("How was Sleuth?", m[1])
        # privacy: no venue / address / RSVP details in the email
        self.assertNotIn("Where", m[2])
        conf = self.rsvp.get_conf(sleuth, lf.rsvp_defaults())
        if conf.get("details"):
            self.assertNotIn(conf["details"], m[2])
        # newsletter preview / recap preview also go to the clicking admin (tested elsewhere for newsletter)
