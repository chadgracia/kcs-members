"""Google sign-in diagnosis (workflow ops-google-diag.yml). Prints no addresses: emails become sha256 prefixes.

- CloudWatch lines from the pre-sign-up trigger and the API Lambda since SINCE (ISO UTC), emails masked.
- Cognito users that relate to Google: external-provider users, users with linked identities, and users whose email
  normalises (Gmail: lowercase, dots and +suffix ignored) to the same address as another user / linked email.
"""
import hashlib
import json
import os
import re
from datetime import datetime, timezone

import boto3

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def h(e):
    return hashlib.sha256((e or "").strip().lower().encode()).hexdigest()[:10]


def mask(s):
    return EMAIL_RE.sub(lambda m: "<email:" + h(m.group(0)) + ">", s)


def gmail_key(e):
    e = (e or "").strip().lower()
    local, _, dom = e.partition("@")
    if dom in ("gmail.com", "googlemail.com"):
        return local.split("+", 1)[0].replace(".", "") + "@gmail.com"
    return e


def logs(group, since_ms):
    cw = boto3.client("logs")
    kw = {"logGroupName": group, "startTime": since_ms, "limit": 200}
    try:
        ev = cw.filter_log_events(**kw).get("events", [])
    except cw.exceptions.ResourceNotFoundException:
        print(f"[{group}] no log group (never invoked)")
        return
    print(f"[{group}] {len(ev)} lines since start")
    for e in ev:
        t = datetime.fromtimestamp(e["timestamp"] / 1000, timezone.utc).strftime("%H:%M:%S")
        msg = e["message"].strip()
        if group.endswith("kcs-members-api") and not re.search(r"(?i)error|traceback|exception|google|auth", msg):
            continue
        print(" ", t, mask(msg)[:600])


def main():
    since = datetime.fromisoformat(os.environ.get("SINCE") or "2026-12-04T14:30:00+00:00")
    since_ms = int(since.timestamp() * 1000)
    logs("/aws/lambda/kcs-members-auth-trigger", since_ms)
    logs("/aws/lambda/kcs-members-api", since_ms)

    pool = os.environ["POOL"]
    idp = boto3.client("cognito-idp")
    users, tok = [], None
    while True:
        r = idp.list_users(UserPoolId=pool, **({"PaginationToken": tok} if tok else {}))
        users += r["Users"]
        tok = r.get("PaginationToken")
        if not tok:
            break
    print("users in pool:", len(users))
    for u in users:
        a = {x["Name"]: x["Value"] for x in u.get("Attributes", [])}
        if os.environ.get("OWNER_HASH") and h(a.get("email")) == os.environ["OWNER_HASH"]:
            full = idp.admin_get_user(UserPoolId=pool, Username=u["Username"])
            fa = {x["Name"]: x["Value"] for x in full.get("UserAttributes", [])}
            ids = json.loads(fa.get("identities") or "[]")
            print("owner", h(a.get("email")), "status", full["UserStatus"], "enabled", full["Enabled"], "email_verified", fa.get("email_verified"),
                  "identities", [(i.get("providerName"), i.get("providerType"), "user id len", len(str(i.get("userId", "")))) for i in ids])
    by_key = {}
    for u in users:
        a = {x["Name"]: x["Value"] for x in u.get("Attributes", [])}
        by_key.setdefault(gmail_key(a.get("email")), []).append(u)
    for u in users:
        a = {x["Name"]: x["Value"] for x in u.get("Attributes", [])}
        ids = a.get("identities")
        if u.get("UserStatus") == "EXTERNAL_PROVIDER" or ids or len(by_key.get(gmail_key(a.get("email")), [])) > 1:
            prov = [i.get("providerName") for i in json.loads(ids)] if ids else []
            print(" user", h(a.get("email")), "status", u.get("UserStatus"), "created", u["UserCreateDate"].strftime("%Y-%m-%d %H:%M"),
                  "identities", prov, "gmail-key", h(gmail_key(a.get("email"))))
    for e in [x.strip() for x in os.environ.get("CHECK_EMAILS", "").split(",") if x.strip()]:
        print("check", h(e), "-> users with same gmail key:", [h({x["Name"]: x["Value"] for x in u["Attributes"]}.get("email"))
                                                              for u in by_key.get(gmail_key(e), [])])

    t = boto3.resource("dynamodb").Table("kcs-members")
    for e in [x.strip() for x in os.environ.get("CHECK_EMAILS", "").split(",") if x.strip()]:
        r = t.query(IndexName="GSI1", KeyConditionExpression=boto3.dynamodb.conditions.Key("GSI1PK").eq(f"EMAIL#{e.lower()}"))
        print("linked-email rows for", h(e), ":", len(r["Items"]))


def cleanup(pool, want_hash):
    """Delete ONE stray Cognito user (email hash prefix = want_hash) left by the failed 2026-12-03 Google attempt, only if
    it has no linked identities and no member profile in the table."""
    idp = boto3.client("cognito-idp")
    t = boto3.resource("dynamodb").Table("kcs-members")
    users, tok = [], None
    while True:
        r = idp.list_users(UserPoolId=pool, **({"PaginationToken": tok} if tok else {}))
        users += r["Users"]
        tok = r.get("PaginationToken")
        if not tok:
            break
    hits = [u for u in users if h({x["Name"]: x["Value"] for x in u["Attributes"]}.get("email")) == want_hash]
    if len(hits) != 1:
        print("cleanup: expected exactly one user with that hash, found", len(hits))
        return
    u = hits[0]
    a = {x["Name"]: x["Value"] for x in u["Attributes"]}
    prof = t.get_item(Key={"PK": f"MEMBER#{a['sub']}", "SK": "PROFILE"}).get("Item")
    if a.get("identities") or prof:
        print("cleanup: refused (has identities or a member profile)", bool(a.get("identities")), bool(prof))
        return
    idp.admin_delete_user(UserPoolId=pool, Username=u["Username"])
    print("cleanup: deleted stray user", want_hash, "created", u["UserCreateDate"].strftime("%Y-%m-%d %H:%M"))


def check_match(pool, owner_hash):
    """For the member whose sign-in email hash = owner_hash: build a Google-style spelling of each linked Gmail address
    (capitals + an extra dot) and run the REAL trigger matcher on it. Prints hashes and yes/no only."""
    import sys
    sys.path.insert(0, "backend")
    import auth_trigger
    from boto3.dynamodb.conditions import Key
    idp = boto3.client("cognito-idp")
    t = boto3.resource("dynamodb").Table("kcs-members")
    owner = next((u for u in auth_trigger._native_users(pool) if h(auth_trigger._attrs(u).get("email")) == owner_hash), None)
    if not owner:
        print("match check: owner not found")
        return
    sub = auth_trigger._attrs(owner)["sub"]
    linked = [it["SK"][6:] for it in t.query(KeyConditionExpression=Key("PK").eq(f"MEMBER#{sub}") & Key("SK").begins_with("EMAIL#"))["Items"]]
    print("match check: owner", owner_hash, "linked emails", [h(e) for e in linked])
    for e in linked:
        local, _, dom = e.partition("@")
        variant = (local[:4] + "." + local[4:]).title() + "@" + dom if dom in ("gmail.com", "googlemail.com") else e.upper()
        u, how = auth_trigger.find_account(pool, variant.lower())
        print("  variant of", h(e), "->", h(auth_trigger._attrs(u).get("email")) if u else None, "by", how or "-",
              "| lands on the owner's account:", bool(u) and auth_trigger._attrs(u)["sub"] == sub)
    gp = [p["ProviderName"] for p in idp.list_identity_providers(UserPoolId=pool)["Providers"]]
    print("providers in pool:", gp, "| trigger maps google ->", auth_trigger.PROVIDERS["google"], "| configured:", auth_trigger.PROVIDERS["google"] in gp)
    cfg = boto3.client("lambda").get_function_configuration(FunctionName="kcs-members-auth-trigger")
    print("deployed trigger: TABLE_NAME set:", "TABLE_NAME" in (cfg.get("Environment") or {}).get("Variables", {}), "| code size", cfg["CodeSize"])


if __name__ == "__main__":
    if os.environ.get("OWNER_HASH"):
        check_match(os.environ["POOL"], os.environ["OWNER_HASH"])
    if os.environ.get("DELETE_HASH"):
        cleanup(os.environ["POOL"], os.environ["DELETE_HASH"])
    main()
