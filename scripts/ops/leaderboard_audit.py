"""Leaderboard audit (read-only): which members with screenings are left off and why, and who the ranked members
without a display name are. Public log: excluded members' display names + reasons, unnamed rows as hash prefixes with
dates. Internal names and emails go ONLY to the admin address (settings.json rsvpNotify) by email. Changes nothing."""
import hashlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "backend"))
os.environ.update({"TABLE_NAME": "kcs-members", "CATALOG_PATH": os.path.join(ROOT, "backend", "catalog.json"),
                   "ACHIEVEMENTS_PATH": os.path.join(ROOT, "config", "achievements.json"),
                   "SETTINGS_PATH": os.path.join(ROOT, "config", "settings.json"),
                   "ADMIN_EMAIL_HASHES": open(os.path.join(ROOT, "config", "admin_email_hashes.txt")).read(),
                   "MAIL_FROM": "Kyiv Cinema Society <no-reply@kyivcinemasociety.org>"})
os.environ.setdefault("MEDIA_BUCKET", "unused")
os.environ.setdefault("PRIVATE_BUCKET", "unused")
os.environ["KCS_OPS"] = "1"  # mailer: admin address only
import lambda_function as lf  # noqa: E402
from kcs import mailer, store  # noqa: E402

H = lambda e: hashlib.sha256((e or "").strip().lower().encode()).hexdigest()[:8]
members = store.members_with_credits()
rows = lf.leaderboard_rows("all")
ranked = {r["sub"] for r in rows}
print(f"members with a profile: {len(members)} | ranked: {len(rows)}")
print("RULE (backend/lambda_function.py leaderboard_rows): excluded if admin (bootstrap hash or Admins list) or "
      "'Show me on the leaderboard' unticked, or 0 credited screenings. Hidden profiles are NOT excluded.")
mail = ["Leaderboard audit (read-only)\n"]
for sub, e in members.items():
    p = e["profile"]
    n = store.screenings_attended(e["items"])
    if not n or sub in ranked:
        continue
    em = p.get("email", "")
    why = []
    if em and lf.email_hash(em) in lf.bootstrap_hashes():
        why.append("admin (bootstrap list config/admin_email_hashes.txt)")
    elif em and store.is_extra_admin(em.strip().lower()):
        why.append("admin (Admins list in Admin -> Admins)")
    if p.get("leaderboard", True) is False:
        why.append("opted out ('Show me on the leaderboard' unticked)")
    print(f"EXCLUDED: {(p.get('name') or '(no display name)')!s} | {n} screenings | {', '.join(why) or 'unknown'}")
    mail.append(f"Excluded: {p.get('name') or '(no display name)'} | internal name: {p.get('internalName', '')} | {em} | "
                f"{n} screenings | {', '.join(why)}")
mail.append("")
for r in rows:
    if r["name"]:
        continue
    p = members[r["sub"]]["profile"]
    em = p.get("email", "")
    google = bool(p.get("googleLinked") or p.get("google"))
    print(f"UNNAMED ROW: rank {r['rank']} | {r['n']} screenings | email hash {H(em)} | profile created {p.get('createdAt', '?')[:16]} | "
          f"last visit {(p.get('lastSeenAt') or 'never recorded')[:16]} | internal name set: {bool(p.get('internalName'))} | "
          f"telegram: {bool(p.get('telegram'))} | whatsapp: {bool(p.get('whatsapp'))}")
    mail.append(f"Shown as 'KCS member': {r['n']} screenings | internal name: {p.get('internalName', '') or '(none)'} | {em} | "
                f"profile created {p.get('createdAt', '?')[:16]} | last visit {(p.get('lastSeenAt') or 'never recorded')[:16]}")
to = lf.settings().get("rsvpNotify", "")
print("details emailed to the admin address:", mailer.send(to, "[Ops] Leaderboard audit", "\n".join(mail) + "\n", "ops-audit"))
