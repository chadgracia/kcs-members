"""Diagnose / repair linked emails for the bootstrap admins (Chad) without printing any address.

Addresses are identified only by the sha256 hashes already public in config/admin_email_hashes.txt (shown as
8-character prefixes). With APPLY=1 and LINK_FROM / LINK_TO set to two of those hash prefixes, the address behind
LINK_FROM (found among held PENDING# credits or ORDERLINE markers in the table) is linked to the member whose sign-in
address hashes to LINK_TO, exactly like the admin "Link another email" button (held credits move to that member).
"""
import collections
import hashlib
import os
import sys

import boto3
from boto3.dynamodb.conditions import Key

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "backend"))
os.environ.setdefault("TABLE_NAME", "kcs-members")

H = lambda e: hashlib.sha256(e.strip().lower().encode()).hexdigest()
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
hashes = [h.strip() for h in open(os.path.join(ROOT, "config", "admin_email_hashes.txt")).read().replace("\n", ",").split(",")
          if h.strip() and not h.strip().startswith("#")]
t = boto3.resource("dynamodb", region_name="us-east-1").Table("kcs-members")

items, kw = [], {}
while True:
    r = t.scan(**kw)
    items += r["Items"]
    if "LastEvaluatedKey" not in r:
        break
    kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]

profiles = {it["PK"][7:]: it for it in items if it["PK"].startswith("MEMBER#") and it["SK"] == "PROFILE"}
links = [it for it in items if it["PK"].startswith("MEMBER#") and it["SK"].startswith("EMAIL#")]
pending = collections.Counter(it["PK"][8:] for it in items if it["PK"].startswith("PENDING#"))
marker_emails = collections.Counter(it.get("assigned", "") for it in items if it["PK"].startswith("ORDERLINE#"))
credits = collections.defaultdict(collections.Counter)
for it in items:
    if it["PK"].startswith("MEMBER#") and it["SK"].startswith("CREDIT#"):
        credits[it["PK"][7:]][it.get("source", "?")] += 1
def canon(e):
    """Gmail ignores dots and +tags in the local part: chad.gracia+x@googlemail.com == chadgracia@gmail.com."""
    e = e.strip().lower()
    local, _, dom = e.partition("@")
    if dom in ("gmail.com", "googlemail.com"):
        return local.split("+", 1)[0].replace(".", "") + "@gmail.com"
    return e


by_hash_email, variants = {}, collections.defaultdict(set)
for e in list(pending) + [e for e in marker_emails if "@" in e]:
    by_hash_email[H(e)] = e
    variants[H(canon(e))].add(e)
extra = os.environ.get("EXTRA_HASH", "").strip().lower()
if len(extra) >= 8:
    hashes = hashes + [h for h in variants if h.startswith(extra) and h not in hashes]
    print(f"extra address prefix {extra[:8]}: {sum(1 for h in variants if h.startswith(extra))} match(es) in held credits / import markers")

print(f"members: {len(profiles)} | linked-email items: {len(links)} | held (pending) credits: {sum(pending.values())}")
for h in hashes:
    p = next((p for p in profiles.values() if H(p.get("email", "")) == h), None)
    ln = [l for l in links if H(l["SK"][6:]) == h]
    e = by_hash_email.get(h)
    print(f"\naddress {h[:8]}:")
    print("  sign-in member:", f"yes (sub {p['sub'][:8]}..., credits {dict(credits[p['sub']])})" if p else "no")
    print("  linked to member:", ", ".join(f"sub {l['PK'][7:15]}..." for l in ln) or "no")
    vs = sorted(variants.get(h, set()))
    print("  held credits under this address (incl. Gmail dot/+tag variants):", sum(pending.get(v, 0) for v in vs),
          f"across {len(vs)} spelling(s)")
    print("  imported order lines marked to it (unregistered at import):", sum(marker_emails.get(v, 0) for v in vs))

import csv as _csv
from datetime import datetime, timedelta, timezone
_dates = {f"{r['date']}_{r['letterboxd_slug']}": (r["date"], r.get("event", "")) for r in _csv.DictReader(open(os.path.join(ROOT, "data", "screenings.csv")))}
_today = (datetime.now(timezone.utc) + timedelta(hours=2)).strftime("%Y-%m-%d")
for sub, p in profiles.items():
    if H(p.get("email", "")) not in hashes:
        continue
    per = collections.defaultdict(set)
    upcoming = 0
    for it in items:
        if it["PK"] == f"MEMBER#{sub}" and it["SK"].startswith("CREDIT#") and it.get("source") != "manual":
            d, ev = _dates.get(it.get("screeningId", ""), ("", ""))
            if d and d >= _today:
                upcoming += 1
            elif d and ev != "special":
                per[d[:4]].add(it["screeningId"])
    print(f"\nmember {sub[:8]}...: counted screenings per year (= recap 'screenings'):",
          {y: len(v) for y, v in sorted(per.items())}, f"| held for upcoming screenings: {upcoming}")

if os.environ.get("APPLY") == "1":
    src, dst = os.environ.get("LINK_FROM", ""), os.environ.get("LINK_TO", "")
    sh = next((h for h in hashes if h.startswith(src) and h in variants), None) if len(src) >= 8 else None
    dh = next((h for h in hashes if h.startswith(dst)), None) if len(dst) >= 8 else None
    sh = sh or (next((h for h in variants if h.startswith(src)), None) if len(src) >= 8 else None)
    emails = sorted(variants.get(sh, set())) if sh else []
    member = next((p for p in profiles.values() if dh and H(p.get("email", "")) == dh), None)
    if not (emails and member):
        sys.exit("APPLY: source address not found in the table or target member has not signed in; nothing changed.")
    from kcs import store  # same code path as the admin button
    for email in emails:
        res = store.link_email(member["sub"], email, "ops:member_link_state")
        print(f"APPLY: link spelling {H(email)[:8]} -> member {member['sub'][:8]}...: {res}")
    after = collections.Counter(c.get("source") for c in store.credits(member["sub"]))
    left = sum(len(t.query(KeyConditionExpression=Key("PK").eq(f"PENDING#{e}"))["Items"]) for e in emails)
    print("APPLY: member credits now", dict(after), "| held left for those addresses:", left)
