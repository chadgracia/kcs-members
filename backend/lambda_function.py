"""KCS Members API (API Gateway HTTP API, payload 2.0).

Routes under /public/* are anonymous (GET only). Everything else arrives with a Cognito
id token already verified by the API Gateway JWT authorizer; claims are in the event.
"""
import hashlib
import json
import os
import re
import traceback

from kcs import badges, orders, screenings, store

MAX_NAME = 80
MAX_CSV = 5 * 1024 * 1024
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
    }


def summarize(credit_items, tiers):
    """Badge status + attended screenings (newest first) from a member's credit items."""
    total, by_sid, manual = 0, {}, []
    for c in credit_items:
        n = int(c.get("n", 1))
        total += n
        sid = c.get("screeningId") or ""
        if c.get("source") == "manual" or not sid or sid.startswith("~"):
            manual.append({"n": n, "note": c.get("note", ""), "at": c.get("at", "")})
            continue
        e = by_sid.setdefault(sid, {"screeningId": sid, "sources": [], "n": 0})
        e["n"] += n
        if c["source"] not in e["sources"]:
            e["sources"].append(c["source"])
    attended = []
    for sid, e in by_sid.items():
        s = screenings.get(sid) or {}
        e.update({"date": s.get("date", sid[:10]), "slug": s.get("slug", sid[11:]), "title": s.get("title", "")})
        attended.append(e)
    attended.sort(key=lambda e: e["date"], reverse=True)
    out = badges.status(total, tiers)
    out.update({"attended": attended, "manual": manual})
    return out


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
    tiers = store.get_tiers()
    return resp(200, {"member": public_view(profile, ctx["admin"]), "created": created,
                      "credits": summarize(store.credits(c["sub"]), tiers), "tiers": tiers})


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
    if not fields:
        return resp(400, {"error": "nothing_to_update"})
    store.ensure_profile(c["sub"], c["email"])
    profile = store.update_profile(c["sub"], fields)
    return resp(200, {"member": public_view(profile, ctx["admin"])})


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
    tiers = store.get_tiers()
    return resp(200, {"result": result, "credits": summarize(store.credits(c["sub"]), tiers)})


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
                        "createdAt": p.get("createdAt", ""), "total": e["total"], "tier": st["tier"]})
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
    return resp(200, {"member": {"sub": sub, "name": p.get("name", ""), "email": p.get("email", ""), "telegram": p.get("telegram", ""),
                                 "createdAt": p.get("createdAt", "")},
                      "credits": rows, "summary": summarize(items, store.get_tiers())})


def h_admin_credit_add(event, ctx):
    b = ctx["body"]
    sub = b.get("sub", "")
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


def h_admin_product_map_get(event, ctx):
    return resp(200, {"map": store.product_map()})


def h_admin_product_map_put(event, ctx):
    items = ctx["body"].get("items")
    if not isinstance(items, list) or len(items) > 500:
        return resp(400, {"error": "bad_items"})
    for it in items:
        key, sid = str(it.get("key") or ""), str(it.get("screeningId") or "")
        if not key.startswith(("sku:", "name:")) or len(key) > 300:
            return resp(400, {"error": "bad_key"})
        if sid not in ("", "-") and not valid_sid(sid):
            return resp(400, {"error": "bad_screening"})
    for it in items:
        store.set_product_map(it["key"], it.get("screeningId") or "", ctx["claims"]["email"])
    return resp(200, {"map": store.product_map()})


def h_admin_orders_preview(event, ctx):
    lines, problems = orders.parse(body_csv(ctx))
    pmap = store.product_map()
    products, counts = {}, {"lines": len(lines), "new": 0, "already": 0, "refunded": 0, "no_email": 0}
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
        if store.orderline_exists(ln["orderId"], ln["line"]):
            counts["already"] += 1
        else:
            counts["new"] += 1
            p["new"] += 1
    return resp(200, {"products": sorted(products.values(), key=lambda p: p["label"].lower()), "counts": counts,
                      "problems": problems[:50]})


def h_admin_orders_import(event, ctx):
    lines, problems = orders.parse(body_csv(ctx))
    pmap = store.product_map()
    r = {"credited": 0, "held": 0, "tickets": 0, "duplicates": 0, "unmapped": 0, "ignored": 0, "refunded": 0, "no_email": 0,
         "members": 0}
    touched, unmapped = set(), {}
    for ln in lines:
        if ln["skipped"] in ("refunded", "no_email"):
            r[ln["skipped"]] += 1
            continue
        if ln["skipped"]:
            continue
        sid = pmap.get(ln["key"], "")
        if not sid:
            r["unmapped"] += 1
            unmapped[ln["label"]] = unmapped.get(ln["label"], 0) + 1
            continue
        if sid == "-":
            r["ignored"] += 1
            continue
        if store.orderline_exists(ln["orderId"], ln["line"]):
            r["duplicates"] += 1
            continue
        member = store.member_by_email(ln["email"])
        if member:
            store.add_ticket_credit(member["sub"], sid, ln["orderId"], ln["line"], ln["qty"], ln["label"])
            r["credited"] += 1
            touched.add(member["sub"])
        else:
            store.add_pending(ln["email"], sid, ln["orderId"], ln["line"], ln["qty"], ln["label"])
            r["held"] += 1
        r["tickets"] += ln["qty"]
        store.mark_orderline(ln["orderId"], ln["line"], member["sub"] if member else ln["email"])
    r["members"] = len(touched)
    print(f"orders import: {json.dumps(r)}")
    return resp(200, {"result": r, "unmapped": [{"label": k, "lines": v} for k, v in sorted(unmapped.items())],
                      "problems": problems[:50]})


ROUTES = {
    ("GET", "/public/health"): (h_health, "public"),
    ("GET", "/me"): (h_me_get, "member"),
    ("PUT", "/me"): (h_me_put, "member"),
    ("POST", "/me/claims"): (h_claim, "member"),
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
