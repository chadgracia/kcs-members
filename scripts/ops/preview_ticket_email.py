"""Send a '[Preview]' copy of the ticket confirmation email (real mail_ticket text, live screening settings) through SES
to one member, chosen by an 8+ char sha256 prefix of their sign-in email. Prints the text, never the address.
Env: MEMBER_HASH, SID, QTY, GUESTS (comma names), AMOUNT (minor units), CURRENCY."""
import hashlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "backend"))
os.environ.update({"TABLE_NAME": "kcs-members", "CATALOG_PATH": os.path.join(ROOT, "backend", "catalog.json"),
                   "ACHIEVEMENTS_PATH": os.path.join(ROOT, "config", "achievements.json"),
                   "PRODUCT_MAP_PATH": os.path.join(ROOT, "data", "product_map.csv"),
                   "SETTINGS_PATH": os.path.join(ROOT, "config", "settings.json"),
                   "SITE_URL": "https://members.kyivcinemasociety.org",
                   "MAIL_FROM": "Kyiv Cinema Society <no-reply@kyivcinemasociety.org>"})
os.environ.setdefault("MEDIA_BUCKET", "unused")
os.environ["KCS_OPS"] = "1"  # mailer: only the admin address (settings rsvpNotify) may be emailed
os.environ.setdefault("PRIVATE_BUCKET", "unused")
import lambda_function as lf  # noqa: E402
from kcs import mailer, store  # noqa: E402

H = lambda e: hashlib.sha256((e or "").strip().lower().encode()).hexdigest()
prefix = os.environ.get("MEMBER_HASH", "").strip().lower()
if len(prefix) < 8:
    sys.exit("MEMBER_HASH (8+ chars) required")
profiles, kw = [], {"FilterExpression": store.Attr("SK").eq("PROFILE")}
while True:
    r = store.table().scan(**kw)
    profiles += r["Items"]
    if "LastEvaluatedKey" not in r:
        break
    kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
prof = next((p for p in profiles if H(p.get("email")).startswith(prefix)), None)
if not prof:
    sys.exit("no member with that sign-in hash")
sid = os.environ["SID"]
conf = lf.ticket_conf(sid)
order = {"qty": int(os.environ.get("QTY", "2")), "guests": [g.strip() for g in os.environ.get("GUESTS", "").split(",") if g.strip()],
         "amount": int(os.environ.get("AMOUNT", "1000")), "currency": os.environ.get("CURRENCY", "usd"), "email": prof["email"]}
real_send = mailer.send


def preview_send(to, subject, text, kind="mail"):
    print("SUBJECT: [Preview] " + subject)
    print(text)
    return real_send(to, "[Preview] " + subject, text, kind)


lf.mailer.send = preview_send
print("sent:", lf.mail_ticket(order, sid, conf))
