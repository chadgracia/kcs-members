"""Live check of the signed-in recap page with a throwaway admin (Cognito user kcs-diag-*@example.com, display name
"KCS Check", two 2026 admin attendance credits). Runs scripts/ops/recap_page_check.js in a real browser, then deletes the
Cognito user, every MEMBER#<sub> item, the temporary admin entry and any uploaded preview image.
Never clicks the recap email buttons. Prints no addresses or tokens.
Env: POOL_ID, CLIENT_ID, API_URL, SITE_ORIGIN, MEDIA_BUCKET."""
import base64
import json
import os
import secrets
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "backend"))
os.environ.update({"TABLE_NAME": "kcs-members", "CATALOG_PATH": os.path.join(ROOT, "backend", "catalog.json")})
import boto3  # noqa: E402
from boto3.dynamodb.conditions import Key  # noqa: E402
from kcs import screenings, store  # noqa: E402

POOL, CLIENT, API, SITE = (os.environ[k] for k in ("POOL_ID", "CLIENT_ID", "API_URL", "SITE_ORIGIN"))
idp = boto3.client("cognito-idp", region_name="us-east-1")


def http(method, path, tok, body=None):
    req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": "Bearer " + tok, "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        return e.code, {}


email = f"kcs-diag-{secrets.token_hex(4)}@example.com"
pw = secrets.token_urlsafe(24) + "aA1!"
sub = None
try:
    idp.admin_create_user(UserPoolId=POOL, Username=email, MessageAction="SUPPRESS",
                          UserAttributes=[{"Name": "email", "Value": email}, {"Name": "email_verified", "Value": "true"}])
    idp.admin_set_user_password(UserPoolId=POOL, Username=email, Password=pw, Permanent=True)
    ar = idp.initiate_auth(ClientId=CLIENT, AuthFlow="USER_AUTH",
                           AuthParameters={"USERNAME": email, "PREFERRED_CHALLENGE": "PASSWORD", "PASSWORD": pw})["AuthenticationResult"]
    tok = ar["IdToken"]
    claims = json.loads(base64.urlsafe_b64decode(tok.split(".")[1] + "=="))
    sub = claims["sub"]
    store.add_admin(email, "ops-recap-check")
    print("GET /me:", http("GET", "/me", tok)[0], "| PUT name:", http("PUT", "/me", tok, {"name": "KCS Check"})[0])
    today = screenings.today_kyiv()
    past = [s for s in screenings.all_screenings() if s["date"].startswith("2026") and s["date"] < today
            and not s.get("event")][:2]
    for s in past:
        store.add_admin_screening_credit(sub, s["id"], "ops recap check", "ops")
    st, rc = http("GET", "/me/recap?year=2026", tok)
    sh = rc.get("share", {})
    print("GET /me/recap:", st, "| screenings:", rc.get("recap", {}).get("screenings"), "| share public:", sh.get("public"),
          "| hidden:", sh.get("hidden"), "| token present:", bool(sh.get("token")))
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump({"email": email, "idToken": tok, "refreshToken": ar["RefreshToken"], "exp": claims["exp"]}, f)
    try:
        out = subprocess.run(["node", "scripts/ops/recap_page_check.js", f.name, SITE], capture_output=True, text=True, timeout=180)
        print(out.stdout.strip() or out.stderr[-600:])
    finally:
        os.unlink(f.name)
finally:
    n = 0
    if sub:
        items = store.table().query(KeyConditionExpression=Key("PK").eq(f"MEMBER#{sub}"))["Items"]
        for it in items:
            if it.get("imageKey"):
                boto3.client("s3").delete_object(Bucket=os.environ["MEDIA_BUCKET"], Key=it["imageKey"])
            store.table().delete_item(Key={"PK": it["PK"], "SK": it["SK"]})
            n += 1
    store.remove_admin(email)
    try:
        idp.admin_delete_user(UserPoolId=POOL, Username=email)
    except Exception as e:  # noqa: BLE001
        print("cognito cleanup:", type(e).__name__)
    print("cleanup: throwaway user deleted, member items removed:", n, "| temporary admin removed")
