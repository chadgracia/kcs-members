"""Backfill past Intermission attendance from Chad's seat sheet (credits only: NO emails, NO notifications, NO new accounts).

MODE=export  dump the member directory needed to match the sheet (sub, display + internal name, sign-in and linked
             emails, Telegram, WhatsApp, existing credits / RSVPs for the Intermission screenings), ENCRYPTED to the
             RSA public key in PUBKEY (base64 PEM; the private key stays with whoever runs the match). The public log
             only ever shows ciphertext: no names, addresses or handles.
MODE=apply   GRANTS = "sid:sub,sid:sub,...": add an admin attendance credit (source admin, note "Intermission seat
             sheet") for each pair that is a past Intermission screening, an existing member, and has no credit for it
             yet. Prints counts and sub prefixes only.
"""
import base64
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "backend"))
os.environ.update({"TABLE_NAME": "kcs-members", "CATALOG_PATH": os.path.join(ROOT, "backend", "catalog.json"),
                   "ACHIEVEMENTS_PATH": os.path.join(ROOT, "config", "achievements.json"),
                   "PRODUCT_MAP_PATH": os.path.join(ROOT, "data", "product_map.csv")})
os.environ.setdefault("MEDIA_BUCKET", "unused")
os.environ.setdefault("PRIVATE_BUCKET", "unused")
os.environ["KCS_OPS"] = "1"  # mailer: only the admin address may be emailed (and nothing here emails anyone)
from kcs import screenings, store  # noqa: E402

INTER = sorted(s["id"] for s in screenings.all_screenings() if s.get("event") == "intermission" and screenings.is_past(s["id"]))


def scan_members():
    out, kw = {}, {"FilterExpression": store.Attr("PK").begins_with("MEMBER#")}
    while True:
        r = store.table().scan(**kw)
        for it in r["Items"]:
            sub = it["PK"].split("#", 1)[1]
            e = out.setdefault(sub, {"sub": sub, "emails": [], "credits": {}, "rsvps": {}})
            sk = it["SK"]
            if sk == "PROFILE":
                e.update(name=it.get("name", ""), internalName=it.get("internalName", ""), email=it.get("email", ""),
                         telegram=it.get("telegram", ""), whatsapp=it.get("whatsapp", ""), createdAt=it.get("createdAt", ""))
            elif sk.startswith("EMAIL#"):
                e["emails"].append(sk[6:])
            elif sk.startswith("CREDIT#") and it.get("screeningId") in INTER:
                e["credits"].setdefault(it["screeningId"], []).append(it.get("source", ""))
            elif sk.startswith("RSVP#") and it.get("screeningId") in INTER:
                e["rsvps"][it["screeningId"]] = it.get("status", "")
        if "LastEvaluatedKey" not in r:
            break
        kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
    return {k: v for k, v in out.items() if "email" in v}


def export():
    pem = base64.b64decode(os.environ["PUBKEY"])
    data = json.dumps({"intermissions": INTER, "members": list(scan_members().values())}, ensure_ascii=False).encode()
    with tempfile.TemporaryDirectory() as d:
        open(f"{d}/pub.pem", "wb").write(pem)
        open(f"{d}/data", "wb").write(data)
        key = os.urandom(32).hex()
        open(f"{d}/k", "w").write(key)
        subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-salt", "-in", f"{d}/data", "-out", f"{d}/data.enc", "-pass", f"file:{d}/k"], check=True)
        subprocess.run(["openssl", "pkeyutl", "-encrypt", "-pubin", "-inkey", f"{d}/pub.pem", "-pkeyopt", "rsa_padding_mode:oaep",
                        "-in", f"{d}/k", "-out", f"{d}/k.enc"], check=True)
        print("ENCKEY " + base64.b64encode(open(f"{d}/k.enc", "rb").read()).decode())
        blob = base64.b64encode(open(f"{d}/data.enc", "rb").read()).decode()
        for i in range(0, len(blob), 4000):
            print("ENCDATA " + blob[i:i + 4000])
    print(f"exported {len(data)} bytes (encrypted); intermissions: {INTER}")


def apply():
    members = scan_members()
    done = skipped = 0
    for pair in [p.strip() for p in os.environ.get("GRANTS", "").split(",") if p.strip()]:
        sid, _, sub = pair.partition(":")
        m = members.get(sub)
        if sid not in INTER or not m:
            print("skip (not a past Intermission or no member):", sid, sub[:8])
            skipped += 1
            continue
        if m["credits"].get(sid):
            print("skip (already credited):", sid, sub[:8], m["credits"][sid])
            skipped += 1
            continue
        store.add_admin_screening_credit(sub, sid, "Intermission seat sheet", "ops-intermission-backfill")
        print("granted:", sid, sub[:8])
        done += 1
    print(f"granted {done}, skipped {skipped}")


if __name__ == "__main__":
    {"export": export, "apply": apply}[os.environ.get("MODE", "export")]()
