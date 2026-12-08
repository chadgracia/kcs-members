"""Put ONE newsletter contact back on the list because they asked Chad directly (no confirm email). Counts only.

CONTACT_HASH = sha256 prefix (12+ chars) of the lowercased address. APPLY=1 writes; otherwise dry run.
Records resubscribedAt / resubscribedBy on the contact. Sends no email.
"""
import hashlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "backend"))
os.environ.setdefault("TABLE_NAME", "kcs-members")
os.environ["KCS_OPS"] = "1"

from kcs import newsletter, store  # noqa: E402

pre = os.environ.get("CONTACT_HASH", "").strip().lower()
if len(pre) < 12:
    sys.exit("CONTACT_HASH needs 12+ characters")
hits = [c for c in newsletter.all_contacts() if hashlib.sha256(c["SK"].encode()).hexdigest().startswith(pre)]
print(f"matches: {len(hits)}")
if len(hits) != 1:
    sys.exit("need exactly one match")
c = hits[0]
print(f"current status: {c.get('status')} | source: {c.get('source', '')}")
if os.environ.get("APPLY") == "1" and c.get("status") != "subscribed":
    now = store.now_iso()
    c.update(status="subscribed", optinAt=now, resubscribedAt=now, resubscribedBy="admin: contact asked Chad directly")
    c.pop("confirmToken", None)
    newsletter._put_contact(c)
    print("status now:", newsletter.get_contact(c["SK"]).get("status"))
