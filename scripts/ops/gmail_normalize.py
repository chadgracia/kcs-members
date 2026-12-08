"""One-off: make every stored Gmail spelling match (dots / +tags / case ignored), counts only, no addresses printed.

1. Member sign-in (PROFILE) and linked (EMAIL#) items get GSI1PK = EMAIL#<email_key> (store.email_gsi).
2. Held ticket credits PENDING#<spelling> move to PENDING#<email_key>.
3. Every member then collects held credits for their sign-in and linked addresses (store.claim_pending).
4. Reports groups of 2+ members whose addresses are the same Gmail inbox (duplicate accounts; not merged).

APPLY=1 writes; anything else is a dry run. Sends no email.
"""
import collections
import hashlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "backend"))
os.environ.setdefault("TABLE_NAME", "kcs-members")
os.environ["KCS_OPS"] = "1"

from kcs import store  # noqa: E402

APPLY = os.environ.get("APPLY", "0") == "1"
CHECK = os.environ.get("CHECK_HASH", "").strip().lower()
H = lambda e: hashlib.sha256(store.email_key(e).encode()).hexdigest()
t = store.table()

items, kw = [], {}
while True:
    r = t.scan(**kw)
    items += r["Items"]
    if "LastEvaluatedKey" not in r:
        break
    kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]

addr = [it for it in items if it["PK"].startswith("MEMBER#") and (it["SK"] == "PROFILE" or it["SK"].startswith("EMAIL#"))]
fix_gsi = [it for it in addr if it.get("email") and it.get("GSI1PK") != store.email_gsi(it["email"])]
pending = [it for it in items if it["PK"].startswith("PENDING#")]
move = [it for it in pending if it["PK"] != f"PENDING#{store.email_key(it['PK'][8:])}"]

inbox = collections.defaultdict(set)
for it in addr:
    if it.get("email"):
        inbox[store.email_key(it["email"])].add(it["PK"][7:])
dups = [k for k, subs in inbox.items() if len(subs) > 1]

print(f"mode: {'APPLY' if APPLY else 'dry run'}")
print(f"member address items: {len(addr)} | GSI keys to normalise: {len(fix_gsi)}")
print(f"held credits: {len(pending)} | stored under a non-normalised spelling: {len(move)}")
print(f"Gmail inboxes shared by 2+ member accounts (duplicates, not merged): {len(dups)}")

if APPLY:
    for it in fix_gsi:
        t.update_item(Key={"PK": it["PK"], "SK": it["SK"]}, UpdateExpression="SET GSI1PK = :g",
                      ExpressionAttributeValues={":g": store.email_gsi(it["email"])})
    for it in move:
        new = dict(it, PK=f"PENDING#{store.email_key(it['PK'][8:])}")
        t.put_item(Item=new)
        t.delete_item(Key={"PK": it["PK"], "SK": it["SK"]})
    before = store.pending_count()
    claimed = 0
    for it in addr:
        if it.get("email"):
            claimed += store.claim_pending(it["PK"][7:], it["email"])
    print(f"GSI keys normalised: {len(fix_gsi)} | held credits re-keyed: {len(move)}")
    print(f"held credits now collected by their members: {claimed} | still held (no account yet): {store.pending_count()} (was {before})")

if len(CHECK) >= 8:
    subs = {s for k, ss in inbox.items() if H(k).startswith(CHECK) for s in ss}
    for s in subs:
        print(f"check {CHECK[:8]}: member {s[:8]}... screenings with a credit {len({c.get('screeningId') for c in store.credits(s) if c.get('screeningId')})}")
    if not subs:
        print(f"check {CHECK[:8]}: no member account with that inbox")
