"""Grant admin attendance (source=admin) for every past screening to one member, except listed films, then verify via the
real API handlers. The member is chosen by an 8+ char sha256 prefix of their sign-in email. Prints no addresses.
Env: MEMBER_HASH, EXCLUDE (comma slugs), APPLY=1 to write (otherwise dry run)."""
import collections
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "backend"))
os.environ.update({"TABLE_NAME": "kcs-members", "CATALOG_PATH": os.path.join(ROOT, "backend", "catalog.json"),
                   "ACHIEVEMENTS_PATH": os.path.join(ROOT, "config", "achievements.json"),
                   "PRODUCT_MAP_PATH": os.path.join(ROOT, "data", "product_map.csv")})
os.environ.setdefault("MEDIA_BUCKET", "unused")
os.environ.setdefault("PRIVATE_BUCKET", "unused")
os.environ["KCS_OPS"] = "1"  # mailer: only the admin address may be emailed
import lambda_function as lf  # noqa: E402
from kcs import screenings, store  # noqa: E402

H = lambda e: hashlib.sha256((e or "").strip().lower().encode()).hexdigest()
prefix = os.environ.get("MEMBER_HASH", "").strip().lower()
exclude = {s.strip() for s in os.environ.get("EXCLUDE", "").split(",") if s.strip()}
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
sub, email = prof["sub"], prof["email"]
past = sorted((s for s in screenings.all_screenings() if screenings.is_past(s["id"])), key=lambda s: s["date"])
grant = [s["id"] for s in past if s["slug"] not in exclude]
print(f"member {sub[:8]}...: {len(past)} past screenings, granting {len(grant)} (excluding {sorted(exclude)})")
if os.environ.get("APPLY") == "1":
    for sid in grant:
        store.add_admin_screening_credit(sub, sid, "host (all screenings)", "ops:grant_attendance")
    print("APPLY: done")


def call(path, query=None):
    e = {"rawPath": path, "requestContext": {"http": {"method": "GET"}, "authorizer": {"jwt": {"claims": {"sub": sub, "email": email, "token_use": "id"}}}}}
    if query:
        e["queryStringParameters"] = query
    r = lf.lambda_handler(e, None)
    return json.loads(r["body"])


me = call("/me")["credits"]
ach = call("/me")["achievements"]
src = collections.Counter(x for a in me["attended"] for x in a["sources"])
print(f"credits total: {me['total']} | tier: {(me.get('tier') or {}).get('en')} | sources: {dict(src)}")
print("voting (Future Films hearts / polls):", me.get("voting"))
fs = me["filmsSeen"]
print(f"films seen: {fs['seen']} of {fs['total']} ({fs['pct']}%), {fs['kcs']} at KCS, {fs['elsewhere']} elsewhere")
print("achievements earned:", [a["id"] for a in ach["items"] if a["earned"]])
for y in ("2024", "2025", "2026"):
    rc = call("/me/recap", {"year": y})["recap"]
    print(f"recap {y}: {rc['screenings']} screenings ({rc['pct']}% of {rc['yearScreenings']}), Zubyria {rc['zubyria']}, Intermission {rc['intermission']}, badge {(rc.get('tier') or {}).get('en')}")
att = {a["slug"] for a in me["attended"]}
print("rating unlocked for an attended film (the-royal-tenenbaums):", "the-royal-tenenbaums" in att)
for s in sorted(exclude):
    srcs = sorted({x for a in me["attended"] if a["slug"] == s for x in a["sources"]})
    print(f"excluded {s}: {'still credited via ' + ','.join(srcs) if srcs else 'not credited (stars locked)'}")
