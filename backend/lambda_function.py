"""KCS Members API (API Gateway HTTP API, payload 2.0).

Routes under /public/* are anonymous (GET only). Everything else arrives with a Cognito
id token already verified by the API Gateway JWT authorizer; claims are in the event.
"""
import csv
import hashlib
import json
import os
import re
import time
import traceback

from kcs import achievements, badges, orders, photos, screenings, store

MAX_NAME = 80
MAX_CSV = 5 * 1024 * 1024  # also the image limit (kcs/photos.py)
TELEGRAM_RE = re.compile(r"^@?[A-Za-z0-9_]{5,32}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class HttpError(Exception):
    def __init__(self, status, code):
        super().__init__(code)
        self.status, self.code = status, code


def resp(status, body):
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json", "cache-control": "no-store"},
        "body": json.dumps(body, default=str),
    }


def claims_of(event):
    return (((event.get("requestContext") or {}).get("authorizer") or {}).get("jwt") or {}).get("claims") or {}


def email_hash(email):
    return hashlib.sha256(email.strip().lower().encode()).hexdigest()


def bootstrap_hashes():
    return {h.strip() for h in os.environ.get("ADMIN_EMAIL_HASHES", "").split(",") if h.strip()}


def is_admin(email):
    if not email:
        return False
    if email_hash(email) in bootstrap_hashes():
        return True
    return store.is_extra_admin(email.strip().lower())


def clean_text(v, limit):
    v = "" if v is None else str(v)
    v = re.sub(r"[\x00-\x1f\x7f]", "", v).strip()
    return v[:limit]


def public_view(profile, admin):
    return {
        "email": profile.get("email", ""),
        "name": profile.get("name", ""),
        "telegram": profile.get("telegram", ""),
        "createdAt": profile.get("createdAt", ""),
        "isAdmin": admin,
        "avatar": photos.avatar_view(profile),
    }


def summarize(credit_items, tiers):
    """Badge status + attended screenings (newest first). One credit per screening; manual items add n."""
    total, by_sid, manual = store.credit_total(credit_items), {}, []
    for c in credit_items:
        if not store.is_screening_credit(c):
            manual.append({"n": int(c.get("n", 1)), "note": c.get("note", ""), "at": c.get("at", "")})
            continue
        sid = c["screeningId"]
        if not store.counts_now(sid):
            continue  # ticket for an upcoming screening: held until the date passes
        e = by_sid.setdefault(sid, {"screeningId": sid, "sources": []})
        if c["source"] not in e["sources"]:
            e["sources"].append(c["source"])
    attended = []
    for sid, e in by_sid.items():
        s = screenings.get(sid) or {}
        e.update({"date": s.get("date", sid[:10]), "slug": s.get("slug", sid[11:]), "title": s.get("title", ""),
                  "venue": s.get("venue", ""), "special": s.get("event") == "special"})
        attended.append(e)
    attended.sort(key=lambda e: e["date"], reverse=True)
    out = badges.status(total, tiers)
    out.update({"attended": attended, "manual": manual})
    return out


def films_seen(summary, elsewhere):
    """Share of archive films seen: KCS attendance (any past screening) wins over 'seen elsewhere'."""
    archive = screenings.archive_slugs()
    kcs = {a["slug"] for a in summary["attended"]} & archive
    other = (set(elsewhere) & archive) - kcs
    total = len(archive)
    seen = len(kcs) + len(other)
    return {"seen": seen, "total": total, "kcs": len(kcs), "elsewhere": len(other),
            "pct": round(100 * seen / total) if total else 0}


def member_payload(sub, items=None):
    items = store.credits(sub) if items is None else items
    tiers = store.get_tiers()
    summary = summarize(items, tiers)
    summary["seenElsewhere"] = store.seen_elsewhere(sub)
    summary["filmsSeen"] = films_seen(summary, summary["seenElsewhere"])
    summary["myRatings"] = store.my_ratings(sub)  # the member's own ratings only
    ach = achievements.compute([a["screeningId"] for a in summary["attended"]], store.get_achievement_overrides(),
                               {"ratings": len(summary["myRatings"])})
    return summary, ach, tiers


def body_csv(ctx):
    text = ctx["body"].get("csv")
    if not isinstance(text, str) or not text.strip():
        raise HttpError(400, "no_csv")
    if len(text) > MAX_CSV:
        raise HttpError(413, "csv_too_large")
    return text


def valid_sid(sid):
    return isinstance(sid, str) and screenings.get(sid) is not None


# ---------------- member handlers ----------------

def h_health(event, ctx):
    return resp(200, {"ok": True})


def h_me_get(event, ctx):
    c = ctx["claims"]
    profile, created = store.ensure_profile(c["sub"], c["email"])
    summary, ach, tiers = member_payload(c["sub"])
    return resp(200, {"member": public_view(profile, ctx["admin"]), "created": created,
                      "credits": summary, "achievements": ach, "tiers": tiers})


def h_me_put(event, ctx):
    c = ctx["claims"]
    body = ctx["body"]
    fields = {}
    if "name" in body:
        fields["name"] = clean_text(body.get("name"), MAX_NAME)
    if "telegram" in body:
        t = clean_text(body.get("telegram"), 33)
        if t and not TELEGRAM_RE.match(t):
            return resp(400, {"error": "bad_telegram"})
        fields["telegram"] = ("@" + t.lstrip("@")) if t else ""
    if "avatarPreset" in body:
        preset = body.get("avatarPreset")
        if preset not in photos.PRESETS:
            return resp(400, {"error": "bad_preset"})
        fields["avatarPreset"] = preset
    if not fields:
        return resp(400, {"error": "nothing_to_update"})
    old, _ = store.ensure_profile(c["sub"], c["email"])
    if "avatarPreset" in fields and old.get("avatarKey"):
        profile = store.set_profile_fields(c["sub"], fields, ["avatarKey"])
        photos.delete_avatar(old["avatarKey"])
    else:
        profile = store.update_profile(c["sub"], fields)
    return resp(200, {"member": public_view(profile, ctx["admin"])})


def h_me_avatar(event, ctx):
    """POST /me/avatar {image: base64 (square, resized in the browser)} or {clear: true} -> default illustrated avatar."""
    c = ctx["claims"]
    old, _ = store.ensure_profile(c["sub"], c["email"])
    if ctx["body"].get("clear"):
        profile = store.set_profile_fields(c["sub"], {}, ["avatarKey", "avatarPreset"])
    else:
        try:
            key = photos.put_avatar(c["sub"], ctx["body"].get("image"))
        except photos.BadImage as e:
            return resp(400, {"error": str(e)})
        profile = store.set_profile_fields(c["sub"], {"avatarKey": key}, ["avatarPreset"])
    photos.delete_avatar(old.get("avatarKey"))
    return resp(200, {"member": public_view(profile, ctx["admin"])})


def h_seen(event, ctx):
    """POST /me/seen {slug, seen: bool}: 'seen elsewhere' (outside KCS). Never a credit."""
    c = ctx["claims"]
    slug = ctx["body"].get("slug")
    if not isinstance(slug, str) or not screenings.has_film(slug):
        return resp(400, {"error": "bad_film"})
    store.ensure_profile(c["sub"], c["email"])
    store.set_seen_elsewhere(c["sub"], slug, ctx["body"].get("seen", True) is not False)
    summary, ach, _ = member_payload(c["sub"])
    return resp(200, {"credits": summary, "achievements": ach})


def h_rating(event, ctx):
    """POST /me/rating {slug, rating: 0.5..5 in half steps, or null to remove}. Only for films the member has a KCS
    credit for (ticket, 'I was there', admin) on a past screening; 'seen elsewhere' does not qualify."""
    c = ctx["claims"]
    slug, val = ctx["body"].get("slug"), ctx["body"].get("rating")
    if not isinstance(slug, str) or not screenings.has_film(slug):
        return resp(400, {"error": "bad_film"})
    halves = 0
    if val is not None:
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not 0.5 <= val <= 5 or (val * 2) % 1:
            return resp(400, {"error": "bad_rating"})
        halves = int(val * 2)
    store.ensure_profile(c["sub"], c["email"])
    summary, _, _ = member_payload(c["sub"])
    if halves and slug not in {a["slug"] for a in summary["attended"]}:
        return resp(403, {"error": "not_attended"})
    store.set_rating(c["sub"], slug, halves)
    _ratings_cache["data"] = None  # this container serves the new average at once; others within 60 s
    summary, ach, _ = member_payload(c["sub"])
    return resp(200, {"credits": summary, "achievements": ach})


_ratings_cache = {"at": 0, "data": None}


def h_public_ratings(event, ctx):
    """GET /public/ratings: members' average per film, only with 3+ ratings. Individual ratings stay private."""
    if _ratings_cache["data"] is None or time.monotonic() - _ratings_cache["at"] > 60:
        _ratings_cache.update(at=time.monotonic(), data=store.rating_averages(3))
    return resp(200, {"ratings": _ratings_cache["data"]})


def h_private_screenings(event, ctx):
    return resp(200, screenings.private_payload())


def h_claim(event, ctx):
    """POST /me/claims {screeningId, attended: true|false} - the "I was there" honor claim."""
    c = ctx["claims"]
    sid = ctx["body"].get("screeningId")
    if not valid_sid(sid):
        return resp(400, {"error": "bad_screening"})
    if not screenings.is_past(sid):
        return resp(400, {"error": "not_past"})
    store.ensure_profile(c["sub"], c["email"])
    result = "removed"
    if ctx["body"].get("attended", True):
        result = store.claim_honor(c["sub"], sid)
    else:
        store.unclaim_honor(c["sub"], sid)
    summary, ach, _ = member_payload(c["sub"])
    return resp(200, {"result": result, "credits": summary, "achievements": ach})


# ---------------- admin handlers ----------------

def h_admin_ping(event, ctx):
    return resp(200, {"ok": True})


def h_admin_overview(event, ctx):
    tiers = store.get_tiers()
    members = []
    for sub, e in store.all_members_with_totals().items():
        p = e["profile"]
        st = badges.status(e["total"], tiers)
        members.append({"sub": sub, "name": p.get("name", ""), "email": p.get("email", ""), "telegram": p.get("telegram", ""),
                        "createdAt": p.get("createdAt", ""), "total": e["total"], "tier": st["tier"],
                        "avatar": photos.avatar_view(p)})
    members.sort(key=lambda m: (-m["total"], m["name"].lower() or m["email"]))
    return resp(200, {"members": members, "pending": store.pending_count(), "tiers": tiers,
                      "admins": {"extra": sorted(store.list_admins()), "bootstrapCount": len(bootstrap_hashes())}})


def h_admin_member(event, ctx):
    sub = (event.get("queryStringParameters") or {}).get("sub", "")
    p = store.get_profile(sub) if sub else None
    if not p:
        return resp(404, {"error": "no_member"})
    items = store.credits(sub)
    rows = []
    for c in sorted(items, key=lambda c: c.get("at", ""), reverse=True):
        s = screenings.get(c.get("screeningId") or "") or {}
        rows.append({"sk": c["SK"], "source": c.get("source"), "n": int(c.get("n", 1)), "screeningId": c.get("screeningId", ""),
                     "date": s.get("date", ""), "title": s.get("title", ""), "note": c.get("note", ""), "by": c.get("by", ""),
                     "orderId": c.get("orderId", ""), "at": c.get("at", "")})
    summary, ach, _ = member_payload(sub, items)
    return resp(200, {"member": {"sub": sub, "name": p.get("name", ""), "email": p.get("email", ""), "telegram": p.get("telegram", ""),
                                 "createdAt": p.get("createdAt", ""), "avatar": photos.avatar_view(p)},
                      "privatePhoto": photos.get_private(sub),
                      "credits": rows, "summary": summary, "achievements": ach})


def h_admin_member_photo(event, ctx):
    """POST /admin/member/photo {sub, image} or {sub, clear: true}: admin-only private photo (private bucket)."""
    b = ctx["body"]
    sub = b.get("sub", "")
    if not sub or not store.get_profile(sub):
        return resp(404, {"error": "no_member"})
    if b.get("clear"):
        photos.delete_private(sub)
        return resp(200, {"privatePhoto": None})
    try:
        photos.put_private(sub, b.get("image"))
    except photos.BadImage as e:
        return resp(400, {"error": str(e)})
    return resp(200, {"privatePhoto": photos.get_private(sub)})


def h_admin_achievements_get(event, ctx):
    return resp(200, {"achievements": achievements.with_overrides(store.get_achievement_overrides())})


def h_admin_achievements_put(event, ctx):
    items = ctx["body"].get("items")
    if not isinstance(items, list):
        return resp(400, {"error": "bad_items"})
    ids = {r["id"] for r in achievements.rules()}
    overrides = {}
    for it in items:
        if not isinstance(it, dict) or it.get("id") not in ids:
            return resp(400, {"error": "bad_id"})
        en, uk = clean_text(it.get("en"), 40), clean_text(it.get("uk"), 40)
        if not en:
            return resp(400, {"error": "name_required"})
        overrides[it["id"]] = {"en": en, "uk": uk, "enabled": it.get("enabled", True) is not False}
    store.put_achievement_overrides(overrides, ctx["claims"]["email"])
    return resp(200, {"achievements": achievements.with_overrides(overrides)})


def h_admin_credit_add(event, ctx):
    b = ctx["body"]
    sub = b.get("sub", "")
    if b.get("screeningId"):
        sid = b["screeningId"]
        if not valid_sid(sid):
            return resp(400, {"error": "bad_screening"})
        if not store.get_profile(sub):
            return resp(404, {"error": "no_member"})
        store.add_admin_screening_credit(sub, sid, clean_text(b.get("note"), 200), ctx["claims"]["email"])
        return resp(200, {"ok": True})
    try:
        n = int(b.get("n"))
    except (TypeError, ValueError):
        return resp(400, {"error": "bad_n"})
    if n == 0 or abs(n) > 100:
        return resp(400, {"error": "bad_n"})
    if not store.get_profile(sub):
        return resp(404, {"error": "no_member"})
    store.add_manual_credit(sub, n, clean_text(b.get("note"), 200), ctx["claims"]["email"])
    return resp(200, {"ok": True})


def h_admin_credit_delete(event, ctx):
    b = ctx["body"]
    sub, sk = b.get("sub", ""), b.get("sk", "")
    if not sub or not isinstance(sk, str) or not sk.startswith("CREDIT#"):
        return resp(400, {"error": "bad_credit"})
    store.delete_credit(sub, sk)
    return resp(200, {"ok": True})


def h_admin_badges(event, ctx):
    tiers, err = badges.validate(ctx["body"].get("tiers"))
    if err:
        return resp(400, {"error": err})
    store.put_tiers(tiers, ctx["claims"]["email"])
    return resp(200, {"tiers": tiers})


def h_admin_admins(event, ctx):
    b = ctx["body"]
    email = clean_text(b.get("email"), 254).lower()
    if not EMAIL_RE.match(email):
        return resp(400, {"error": "bad_email"})
    if b.get("action") == "remove":
        if email == ctx["claims"]["email"]:
            return resp(400, {"error": "cannot_remove_self"})
        store.remove_admin(email)
    else:
        store.add_admin(email, ctx["claims"]["email"])
    return resp(200, {"extra": sorted(store.list_admins())})


_seed_cache = None


def seed_product_map():
    """data/product_map.csv (bundled as product_map.csv): exact Lineitem name -> screening date or IGNORE.
    A date with one screening maps to that sid; several (LOTR marathon) -> "date:<d>" = every screening that day."""
    global _seed_cache
    if _seed_cache is None:
        path = os.environ.get("PRODUCT_MAP_PATH") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "product_map.csv")
        out = {}
        try:
            with open(path, encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    d = (row.get("screening_date") or "").strip()
                    if d.upper() == "IGNORE":
                        v = "-"
                    else:
                        sids = screenings.on_date(d)
                        v = sids[0] if len(sids) == 1 else (f"date:{d}" if sids else "")
                    if v:
                        out[orders.product_key(row.get("lineitem_name"))] = v
        except FileNotFoundError:
            pass
        _seed_cache = out
    return _seed_cache


def product_map():
    """Effective mapping: the seed file, overridden by anything saved in the admin Ticket import tab."""
    m = dict(seed_product_map())
    m.update(store.product_map())
    return m


def map_targets(v):
    """Mapping value -> screening ids ([] = unmapped / ignored)."""
    if v.startswith("date:"):
        return screenings.on_date(v[5:])
    return [v] if v and v != "-" else []


def h_admin_product_map_get(event, ctx):
    return resp(200, {"map": product_map()})


def h_admin_product_map_put(event, ctx):
    items = ctx["body"].get("items")
    if not isinstance(items, list) or len(items) > 500:
        return resp(400, {"error": "bad_items"})
    for it in items:
        key, sid = str(it.get("key") or ""), str(it.get("screeningId") or "")
        if not key.startswith(("sku:", "name:")) or len(key) > 300:
            return resp(400, {"error": "bad_key"})
        if sid not in ("", "-") and not (valid_sid(sid) or (sid.startswith("date:") and screenings.on_date(sid[5:]))):
            return resp(400, {"error": "bad_screening"})
    for it in items:
        store.set_product_map(it["key"], it.get("screeningId") or "", ctx["claims"]["email"])
    return resp(200, {"map": product_map()})


IMPORT_BLOCK = 100          # order lines per batch (one BatchGet + batched writes)
IMPORT_BUDGET_S = 12.0      # stop and hand back `next` well inside the 29 s API Gateway / Lambda limit


def h_admin_orders_preview(event, ctx):
    lines, problems = orders.parse(body_csv(ctx))
    pmap = product_map()
    products, counts = {}, {"lines": len(lines), "new": 0, "already": 0, "refunded": 0, "no_email": 0}
    done = store.orderlines_existing([(ln["orderId"], ln["line"]) for ln in lines if not ln["skipped"]])
    for ln in lines:
        p = products.setdefault(ln["key"], {"key": ln["key"], "label": ln["label"], "lines": 0, "tickets": 0, "new": 0,
                                            "screeningId": pmap.get(ln["key"], "")})
        p["lines"] += 1
        p["tickets"] += ln["qty"]
        if ln["skipped"] in ("refunded", "no_email"):
            counts[ln["skipped"]] += 1
            continue
        if ln["skipped"] or p["screeningId"] == "-":
            continue
        if (ln["orderId"], ln["line"]) in done:
            counts["already"] += 1
        else:
            counts["new"] += 1
            p["new"] += 1
    return resp(200, {"products": sorted(products.values(), key=lambda p: p["label"].lower()), "counts": counts,
                      "problems": problems[:50]})


def h_admin_orders_import(event, ctx):
    """POST {csv, start}: imports parsed lines from index `start` in blocks until the time budget is used, then returns
    `next` (index to continue from, or null when finished). The browser calls again with start=next until done.
    Idempotent: lines already marked (ORDERLINE#) are skipped, and every write uses a deterministic key."""
    t0 = time.monotonic()
    lines, problems = orders.parse(body_csv(ctx))
    start = ctx["body"].get("start", 0)
    if not isinstance(start, int) or start < 0:
        return resp(400, {"error": "bad_start"})
    pmap = product_map()
    r = {"credited": 0, "held": 0, "tickets": 0, "duplicates": 0, "unmapped": 0, "ignored": 0, "refunded": 0, "no_email": 0,
         "members": 0}
    touched, unmapped, members = set(), {}, {}
    i = start
    while i < len(lines) and (i == start or time.monotonic() - t0 < IMPORT_BUDGET_S):  # always at least one block
        block = lines[i:i + IMPORT_BLOCK]
        i += len(block)
        todo = []
        for ln in block:
            if ln["skipped"] in ("refunded", "no_email"):
                r[ln["skipped"]] += 1
            elif ln["skipped"]:
                continue
            else:
                sid = pmap.get(ln["key"], "")
                if not sid:
                    r["unmapped"] += 1
                    unmapped[ln["label"]] = unmapped.get(ln["label"], 0) + 1
                elif sid == "-":
                    r["ignored"] += 1
                else:
                    todo.append((ln, sid))
        done = store.orderlines_existing([(ln["orderId"], ln["line"]) for ln, _ in todo])
        writes, markers = [], []
        for ln, sid in todo:
            if (ln["orderId"], ln["line"]) in done:
                r["duplicates"] += 1
                continue
            if ln["email"] not in members:
                members[ln["email"]] = store.member_by_email(ln["email"])
            member = members[ln["email"]]
            for one in map_targets(sid):
                if member:
                    writes.append(("put", store.ticket_credit_item(member["sub"], one, ln["orderId"], ln["line"], ln["qty"], ln["label"])))
                    writes.append(("delete", {"PK": f"MEMBER#{member['sub']}", "SK": f"CREDIT#{one}#honor#-"}))  # ticket supersedes a claim
                else:
                    writes.append(("put", store.pending_item(ln["email"], one, ln["orderId"], ln["line"], ln["qty"], ln["label"])))
            if member:
                r["credited"] += 1
                touched.add(member["sub"])
            else:
                r["held"] += 1
            r["tickets"] += ln["qty"]
            markers.append((ln["orderId"], ln["line"], member["sub"] if member else ln["email"]))
        store.write_import_block(writes, markers)
    r["members"] = len(touched)
    nxt = i if i < len(lines) else None
    print(f"orders import: start={start} next={nxt} total={len(lines)} {json.dumps(r)} in {time.monotonic() - t0:.1f}s")
    return resp(200, {"result": r, "next": nxt, "total": len(lines),
                      "unmapped": [{"label": k, "lines": v} for k, v in sorted(unmapped.items())], "problems": problems[:50]})


ROUTES = {
    ("GET", "/public/health"): (h_health, "public"),
    ("GET", "/me"): (h_me_get, "member"),
    ("PUT", "/me"): (h_me_put, "member"),
    ("POST", "/me/claims"): (h_claim, "member"),
    ("GET", "/me/private-screenings"): (h_private_screenings, "member"),
    ("POST", "/me/seen"): (h_seen, "member"),
    ("POST", "/me/rating"): (h_rating, "member"),
    ("GET", "/public/ratings"): (h_public_ratings, "public"),
    ("POST", "/me/avatar"): (h_me_avatar, "member"),
    ("POST", "/admin/member/photo"): (h_admin_member_photo, "admin"),
    ("GET", "/admin/achievements"): (h_admin_achievements_get, "admin"),
    ("PUT", "/admin/achievements"): (h_admin_achievements_put, "admin"),
    ("GET", "/admin/ping"): (h_admin_ping, "admin"),
    ("GET", "/admin/overview"): (h_admin_overview, "admin"),
    ("GET", "/admin/member"): (h_admin_member, "admin"),
    ("POST", "/admin/credits"): (h_admin_credit_add, "admin"),
    ("POST", "/admin/credits/delete"): (h_admin_credit_delete, "admin"),
    ("PUT", "/admin/badges"): (h_admin_badges, "admin"),
    ("POST", "/admin/admins"): (h_admin_admins, "admin"),
    ("GET", "/admin/product-map"): (h_admin_product_map_get, "admin"),
    ("PUT", "/admin/product-map"): (h_admin_product_map_put, "admin"),
    ("POST", "/admin/orders/preview"): (h_admin_orders_preview, "admin"),
    ("POST", "/admin/orders/import"): (h_admin_orders_import, "admin"),
}


def lambda_handler(event, context):
    method = (event.get("requestContext", {}).get("http", {}).get("method") or "GET").upper()
    path = event.get("rawPath") or "/"
    route = ROUTES.get((method, path))
    if not route:
        return resp(404, {"error": "not_found"})
    fn, level = route
    try:
        ctx = {"claims": {}, "admin": False, "body": {}}
        if level != "public":
            c = claims_of(event)
            if not c.get("sub") or not c.get("email") or c.get("token_use") not in (None, "id"):
                return resp(401, {"error": "unauthorized"})
            c = {"sub": c["sub"], "email": c["email"].strip().lower()}
            ctx["claims"] = c
            ctx["admin"] = is_admin(c["email"])
            if level == "admin" and not ctx["admin"]:
                return resp(403, {"error": "forbidden"})
        if event.get("body"):
            raw = event["body"]
            if event.get("isBase64Encoded"):
                import base64
                raw = base64.b64decode(raw).decode("utf-8", "replace")
            try:
                ctx["body"] = json.loads(raw) if raw else {}
            except ValueError:
                return resp(400, {"error": "bad_json"})
            if not isinstance(ctx["body"], dict):
                return resp(400, {"error": "bad_json"})
        return fn(event, ctx)
    except HttpError as e:
        return resp(e.status, {"error": e.code})
    except Exception:
        print("error:", path, traceback.format_exc().splitlines()[-1])
        return resp(500, {"error": "server_error"})
