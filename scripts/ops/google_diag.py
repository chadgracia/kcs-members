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


if __name__ == "__main__":
    main()
