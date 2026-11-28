"""KCS Members API (API Gateway HTTP API, payload 2.0).

Routes under /public/* are anonymous (GET only). Everything else arrives with a Cognito
id token already verified by the API Gateway JWT authorizer; claims are in the event.
"""
import hashlib
import json
import os
import re
import traceback

from kcs import store

MAX_NAME = 80
TELEGRAM_RE = re.compile(r"^@?[A-Za-z0-9_]{5,32}$")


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


def is_admin(email):
    if not email:
        return False
    hashes = {h.strip() for h in os.environ.get("ADMIN_EMAIL_HASHES", "").split(",") if h.strip()}
    if email_hash(email) in hashes:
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


# ---------------- handlers ----------------

def h_health(event, ctx):
    return resp(200, {"ok": True})


def h_me_get(event, ctx):
    c = ctx["claims"]
    profile, created = store.ensure_profile(c["sub"], c["email"])
    return resp(200, {"member": public_view(profile, ctx["admin"]), "created": created})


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


def h_admin_ping(event, ctx):
    return resp(200, {"ok": True})


ROUTES = {
    ("GET", "/public/health"): (h_health, "public"),
    ("GET", "/me"): (h_me_get, "member"),
    ("PUT", "/me"): (h_me_put, "member"),
    ("GET", "/admin/ping"): (h_admin_ping, "admin"),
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
    except Exception:
        print("error:", path, traceback.format_exc().splitlines()[-1])
        return resp(500, {"error": "server_error"})
