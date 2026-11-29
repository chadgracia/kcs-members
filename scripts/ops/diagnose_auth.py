#!/usr/bin/env python3
"""Sign-in diagnostics against the LIVE pool + API (run from GitHub Actions; output is public, so no addresses,
tokens or passwords are ever printed).

1. Pool / client settings that matter for passwordless sign-in.
2. Users by status (counts + timestamps only).
3. Recent API Lambda errors (emails redacted).
4. End-to-end: throwaway user (example.com, no email sent) -> USER_AUTH with a random password -> id token ->
   GET /me from the site's Origin, exactly like the browser. Prints status codes and CORS headers. User deleted after.
"""
import json
import os
import re
import secrets
import sys
import time
import urllib.error
import urllib.request

import boto3

REGION = "us-east-1"
POOL, CLIENT, API, SITE = (os.environ[k] for k in ("POOL_ID", "CLIENT_ID", "API_URL", "SITE_ORIGIN"))
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
red = lambda s: EMAIL_RE.sub("<email>", str(s))
idp = boto3.client("cognito-idp", region_name=REGION)


def section(t):
    print(f"\n===== {t} =====", flush=True)


section("pool + client")
pool = idp.describe_user_pool(UserPoolId=POOL)["UserPool"]
print("tier:", pool.get("UserPoolTier"))
print("sign-in policy:", json.dumps(pool.get("Policies", {}).get("SignInPolicy")))
print("email sending:", (pool.get("EmailConfiguration") or {}).get("EmailSendingAccount"))
print("username attrs:", pool.get("UsernameAttributes"), "auto-verified:", pool.get("AutoVerifiedAttributes"))
cl = idp.describe_user_pool_client(UserPoolId=POOL, ClientId=CLIENT)["UserPoolClient"]
print("client flows:", cl.get("ExplicitAuthFlows"), "| prevent existence errors:", cl.get("PreventUserExistenceErrors"))
print("token validity:", cl.get("IdTokenValidity"), cl.get("TokenValidityUnits"))

section("users by status (no addresses)")
users, token = [], None
while True:
    kw = {"UserPoolId": POOL, "Limit": 60}
    if token:
        kw["PaginationToken"] = token
    r = idp.list_users(**kw)
    users += r["Users"]
    token = r.get("PaginationToken")
    if not token:
        break
for u in sorted(users, key=lambda u: u["UserCreateDate"]):
    attrs = {a["Name"]: a["Value"] for a in u.get("Attributes", [])}
    print(f"status={u['UserStatus']:<22} email_verified={attrs.get('email_verified')} created={u['UserCreateDate']:%Y-%m-%d %H:%M} modified={u['UserLastModifiedDate']:%Y-%m-%d %H:%M}")
print("total:", len(users))

section("API Lambda log lines (last 36h, errors/notable, redacted)")
logs = boto3.client("logs", region_name=REGION)
try:
    start = int((time.time() - 36 * 3600) * 1000)
    n_start, shown = 0, 0
    for page in logs.get_paginator("filter_log_events").paginate(logGroupName="/aws/lambda/kcs-members-api", startTime=start):
        for ev in page["events"]:
            m = ev["message"]
            if m.startswith("START "):
                n_start += 1
            elif not m.startswith(("END ", "REPORT ", "INIT_START")) and shown < 40:
                print(time.strftime("%m-%d %H:%M", time.gmtime(ev["timestamp"] / 1000)), red(m.strip())[:300])
                shown += 1
    print("invocations:", n_start)
except Exception as e:
    print("logs unavailable:", type(e).__name__, red(e))


def http(method, url, headers=None, body=None):
    req = urllib.request.Request(url, method=method, headers=headers or {}, data=body)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, dict(r.headers), r.read().decode()[:400]
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode()[:400]


table = boto3.resource("dynamodb", region_name=REGION).Table("kcs-members")


def delete_diag_profiles():
    """Remove member records created by earlier diagnostic runs (throwaway kcs-diag-*@example.com users)."""
    from boto3.dynamodb.conditions import Attr
    n, start = 0, None
    while True:
        kw = {"FilterExpression": Attr("GSI1PK").begins_with("EMAIL#kcs-diag-")}
        if start:
            kw["ExclusiveStartKey"] = start
        r = table.scan(**kw)
        for it in r.get("Items", []):
            table.delete_item(Key={"PK": it["PK"], "SK": it["SK"]})
            n += 1
        start = r.get("LastEvaluatedKey")
        if not start:
            return n


section("end-to-end with a throwaway user")
test_email = f"kcs-diag-{secrets.token_hex(4)}@example.com"
password = secrets.token_urlsafe(24) + "aA1!"
try:
    idp.admin_create_user(UserPoolId=POOL, Username=test_email, MessageAction="SUPPRESS",
                          UserAttributes=[{"Name": "email", "Value": test_email}, {"Name": "email_verified", "Value": "true"}])
    idp.admin_set_user_password(UserPoolId=POOL, Username=test_email, Password=password, Permanent=True)
    r = idp.initiate_auth(ClientId=CLIENT, AuthFlow="USER_AUTH",
                          AuthParameters={"USERNAME": test_email, "PREFERRED_CHALLENGE": "PASSWORD", "PASSWORD": password})
    if "AuthenticationResult" not in r:
        print("USER_AUTH returned challenge instead of tokens:", r.get("ChallengeName"))
        sys.exit(0)
    tok = r["AuthenticationResult"]["IdToken"]
    claims = json.loads(__import__("base64").urlsafe_b64decode(tok.split(".")[1] + "=="))
    print("id token claims present:", sorted(k for k in claims if k in ("aud", "iss", "token_use", "email", "sub", "client_id")),
          "| iss matches pool:", claims.get("iss", "").endswith(POOL), "| aud matches client:", claims.get("aud") == CLIENT)
    s, h, b = http("OPTIONS", API + "/me", {"Origin": SITE, "Access-Control-Request-Method": "GET",
                                             "Access-Control-Request-Headers": "authorization,content-type"})
    print("preflight /me:", s, "| allow-origin:", h.get("access-control-allow-origin"), "| allow-headers:", h.get("access-control-allow-headers"))
    s, h, b = http("GET", API + "/me", {"Origin": SITE, "Authorization": "Bearer " + tok, "content-type": "application/json"})
    print("GET /me:", s, "| allow-origin:", h.get("access-control-allow-origin"), "| body:", red(b))
    s, h, b = http("GET", API + "/me", {"Origin": SITE, "Authorization": tok})
    print("GET /me without 'Bearer ':", s, "| body:", red(b)[:120])
    if os.environ.get("BROWSER_CHECK"):
        import subprocess, tempfile
        ar = r["AuthenticationResult"]
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump({"email": test_email, "idToken": ar["IdToken"], "refreshToken": ar["RefreshToken"],
                       "exp": claims["exp"]}, f)
        try:
            out = subprocess.run(["node", "scripts/ops/browser_check.js", f.name, SITE], capture_output=True, text=True, timeout=120)
            print(red(out.stdout).strip() or red(out.stderr)[-400:])
        finally:
            os.unlink(f.name)
finally:
    try:
        idp.admin_delete_user(UserPoolId=POOL, Username=test_email)
        print("throwaway user deleted; diagnostic member records removed:", delete_diag_profiles())
    except Exception as e:
        print("cleanup failed:", type(e).__name__)
