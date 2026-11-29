"""How many members earn each achievement today, computed by the real API code (lambda_function.member_payload) over
every member profile. Prints badge ids, names and counts only; no member data."""
import collections
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "backend"))
os.environ.update({"TABLE_NAME": "kcs-members", "CATALOG_PATH": os.path.join(ROOT, "backend", "catalog.json"),
                   "ACHIEVEMENTS_PATH": os.path.join(ROOT, "config", "achievements.json"),
                   "PRODUCT_MAP_PATH": os.path.join(ROOT, "data", "product_map.csv"),
                   "SETTINGS_PATH": os.path.join(ROOT, "config", "settings.json")})
os.environ.setdefault("MEDIA_BUCKET", "unused")
os.environ.setdefault("PRIVATE_BUCKET", "unused")
import lambda_function as lf  # noqa: E402
from kcs import store  # noqa: E402

subs, kw = [], {"FilterExpression": store.Attr("SK").eq("PROFILE"), "ProjectionExpression": "#s", "ExpressionAttributeNames": {"#s": "sub"}}
while True:
    r = store.table().scan(**kw)
    subs += [it["sub"] for it in r["Items"]]
    if "LastEvaluatedKey" not in r:
        break
    kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
earned, names, closest = collections.Counter(), {}, collections.Counter()
for sub in subs:
    _, ach, _ = lf.member_payload(sub)
    for a in ach["items"]:
        names[a["id"]] = a["en"]
        if a["earned"]:
            earned[a["id"]] += 1
        elif a["value"] and a["value"] >= a["target"] - 1:
            closest[a["id"]] += 1
print(f"members: {len(subs)}")
for bid, name in names.items():
    print(f"{name:<22} ({bid}): {earned[bid]} earned | {closest[bid]} one step away")
