"""Year standings for Member of the Year (read-only). Public log: rank, first letter of the display name, counts and whether
the member has a seat at the year's remaining screenings. Never names, emails or ids."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "backend"))
os.environ.update({"TABLE_NAME": "kcs-members", "CATALOG_PATH": os.path.join(ROOT, "backend", "catalog.json"),
                   "ACHIEVEMENTS_PATH": os.path.join(ROOT, "config", "achievements.json"),
                   "SETTINGS_PATH": os.path.join(ROOT, "config", "settings.json"),
                   "ADMIN_EMAIL_HASHES": open(os.path.join(ROOT, "config", "admin_email_hashes.txt")).read()})
os.environ.setdefault("MEDIA_BUCKET", "unused")
os.environ.setdefault("PRIVATE_BUCKET", "unused")
os.environ["KCS_OPS"] = "1"
import lambda_function as lf  # noqa: E402
from kcs import rsvp, screenings, store  # noqa: E402

YEAR = os.environ.get("YEAR") or screenings.today_kyiv()[:4]
today = screenings.today_kyiv()
left = [s for s in screenings.all_screenings() if today <= s["date"] <= YEAR + "-12-31" and s.get("event") != "special"]
print("still to come in", YEAR, ":", [s["id"] for s in left])
total = {s["id"] for s in screenings.all_screenings() if s["date"].startswith(YEAR) and s["date"] < today and s.get("event") != "special"}
print("screened so far:", len(total))
rows = []
for sub, e in store.members_with_credits().items():
    p, em = e["profile"], (e["profile"].get("email") or "").strip().lower()
    admin = bool(em) and (lf.email_hash(em) in lf.bootstrap_hashes() or store.is_extra_admin(em))
    sids = {c["screeningId"] for c in e["items"] if store.is_screening_credit(c)}
    done = sids & total
    src = {}
    for c in e["items"]:
        if store.is_screening_credit(c) and c["screeningId"] in done:
            src.setdefault(c["screeningId"], set()).add(c.get("source"))
    honor_only = sum(1 for v in src.values() if v == {"honor"})
    if done:
        rows.append((len(done), (p.get("name") or "?")[:1], (p.get("name") or "").lower().startswith(("anton", "антон")), admin,
                     p.get("leaderboard", True) is not False, honor_only,
                     {s["id"][5:16]: (rsvp.get(sub, s["id"]) or {}).get("status", "-") for s in left}))
    if done and len(done) >= 13 and not admin:
        n = (p.get("name") or "").lower()
        by = {}
        for v in src.values():
            k = "+".join(sorted(str(x) for x in v))
            by[k] = by.get(k, 0) + 1
        hosts = sum(1 for h in lf.host_index().values() if h["sub"] == sub)
        print(f"  {n[:1]}. all-time {store.screenings_attended(e['items'])} | {YEAR}: {len(done)} by source {by} | hosted {hosts} | "
              f"looks like co-founder Marc: {n.startswith(('marc', 'mark', 'марк'))} | hidden={bool(p.get('profileHidden'))}")
rows.sort(key=lambda r: -r[0])
for r in rows[:9]:
    print(f"{r[0]:3} | {r[1]}. | anton={r[2]} | admin={r[3]} | on board={r[4]} | self-reported only={r[5]} | seats: {r[6]}")
