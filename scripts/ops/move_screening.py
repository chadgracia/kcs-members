"""Move everything recorded against one screening id to another (Chad 2026-12-15: the 2024-08-28 screening was
A Woman Under the Influence, not sex, lies, and videotape). Rewrites every item whose keys or string fields mention FROM:
attendance credits (CREDIT#<sid>#..., GSI1 SCREENING#<sid>), held PENDING# credits, ORDERLINE markers, activity entries,
claim requests, etc. Keys that change = new item written, old one deleted. Sends nothing. Prints counts only.
Also reports (never changes) ratings / reviews / "seen" marks on FROM's film slug by members credited for FROM.
Env: FROM, TO (screening ids), APPLY=1 to write (otherwise dry run)."""
import collections
import os
import sys

import boto3

FROM, TO = os.environ.get("FROM", "").strip(), os.environ.get("TO", "").strip()
if not FROM or not TO or FROM == TO:
    sys.exit("FROM and TO screening ids required")
APPLY = os.environ.get("APPLY") == "1"
t = boto3.resource("dynamodb").Table(os.environ.get("TABLE_NAME", "kcs-members"))
KEYS = ("PK", "SK")


def swap(v):
    if isinstance(v, str):
        return v.replace(FROM, TO)
    if isinstance(v, list):
        return [swap(x) for x in v]
    if isinstance(v, dict):
        return {k: swap(x) for k, x in v.items()}
    return v


def mentions(v):
    if isinstance(v, str):
        return FROM in v
    if isinstance(v, list):
        return any(mentions(x) for x in v)
    if isinstance(v, dict):
        return any(mentions(x) for x in v.values())
    return False


items, kw = [], {}
while True:
    r = t.scan(**kw)
    items += r["Items"]
    if "LastEvaluatedKey" not in r:
        break
    kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]

hits = [it for it in items if any(mentions(v) for v in it.values())]
kinds = collections.Counter()
for it in hits:
    pk, sk = it["PK"].split("#")[0], it["SK"].split("#")[0]
    # public log: outside MEMBER / PENDING items the SK can be a member id, order id or link token, so it's never printed
    kinds[f"{pk}/{sk}" if pk in ("MEMBER", "PENDING") else pk] += 1
print(f"{len(items)} items scanned; {len(hits)} mention {FROM}")
for k, n in sorted(kinds.items()):
    print(f"  {k}: {n}")

old_slug = FROM.split("_", 1)[1]
credited = {it["PK"][7:] for it in hits if it["PK"].startswith("MEMBER#") and it["SK"].startswith("CREDIT#")}
other = collections.Counter()
for it in items:
    if it["PK"].startswith("MEMBER#") and it["PK"][7:] in credited:
        for pre in ("RATING#", "SEEN#", "WANT#"):
            if it["SK"] == pre + old_slug:
                other[pre.rstrip("#") + (" + review" if it.get("review") else "")] += 1
print(f"members credited for {FROM}: {len(credited)}; their marks on '{old_slug}' (left unchanged): {dict(other) or 'none'}")

if not APPLY:
    print("dry run: nothing written (APPLY=1 to move)")
    sys.exit(0)
moved = 0
for it in hits:
    new = swap(dict(it))
    t.put_item(Item=new)
    if any(new[k] != it[k] for k in KEYS):
        t.delete_item(Key={k: it[k] for k in KEYS})
    moved += 1
left = sum(1 for it in hits if any(swap(it[k]) != it[k] for k in KEYS))
print(f"moved {moved} items ({left} with new keys, old keys deleted)")
