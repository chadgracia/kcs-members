"""Set the admin-only internal name for one member, found by an 8+ char sha256 prefix of their sign-in or linked email.
The name is read from the workflow_dispatch event file (never from code, env or arguments) and is masked in the logs.
Prints no name and no address."""
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "backend"))
os.environ.setdefault("TABLE_NAME", "kcs-members")
from kcs import store  # noqa: E402

inputs = json.load(open(os.environ["GITHUB_EVENT_PATH"])).get("inputs") or {}
prefix, name = (inputs.get("member_hash") or "").strip().lower(), (inputs.get("internal_name") or "").strip()
if len(prefix) < 8 or not name:
    sys.exit("member_hash (8+ chars) and internal_name are required")
H = lambda e: hashlib.sha256((e or "").strip().lower().encode()).hexdigest()
items, kw = [], {"FilterExpression": store.Attr("PK").begins_with("MEMBER#") & (store.Attr("SK").eq("PROFILE") | store.Attr("SK").begins_with("EMAIL#"))}
while True:
    r = store.table().scan(**kw)
    items += r["Items"]
    if "LastEvaluatedKey" not in r:
        break
    kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
subs = {it["PK"][7:] for it in items if H(it.get("email")).startswith(prefix)}
if len(subs) != 1:
    held = any(H(it["PK"][8:]).startswith(prefix) for it in store.table().scan(FilterExpression=store.Attr("PK").begins_with("PENDING#"),
                                                                                 ProjectionExpression="PK")["Items"])
    sys.exit(f"found {len(subs)} member(s) for that address (held ticket credits under it: {held}); nothing changed. "
             "The member must sign in once before an internal name can be set.")
sub = subs.pop()
store.update_profile(sub, {"internalName": name[:80]})
print(f"internal name set for member {sub[:8]}... ({len(name)} characters)")
