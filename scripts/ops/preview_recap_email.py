"""Send the '[Preview]' recap email exactly as Admin's "Send [Preview] to admin" button does (h_admin_recap_mail
mode=preview): one copy to settings.json rsvpNotify, built from that member's own recap. Prints the text, never the
address. Never sends to all members. Env: YEAR."""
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
from kcs import mailer  # noqa: E402

real_send = mailer.send


def show_send(to, subject, text, kind="mail"):
    assert kind == "recap-preview", "preview only"
    print("SUBJECT: " + subject)
    print(text)
    ok = real_send(to, subject, text, kind)
    print("sent:", ok)
    return ok


lf.mailer.send = show_send
r = lf.h_admin_recap_mail({}, {"body": {"year": int(os.environ.get("YEAR", "2026")), "mode": "preview"},
                               "claims": {"sub": "ops-preview", "email": "ops@kyivcinemasociety.org"}})
print("status:", r["statusCode"])
