"""Live sign-in configuration check (runs in every deploy, against the REAL Cognito / API Gateway / Lambda config).

Catches the three 2026-12-03 Google sign-in failures:
  1. trigger provider casing: Cognito hands the pre-sign-up trigger a LOWERCASED username ("google_<id>"); the trigger
     must turn it back into the provider name exactly as configured in the pool, and the deployed trigger code must be
     the repo's code;
  2. API authorizer audiences: every app client in the pool (email sign-in AND Google) must be an audience of the API's
     JWT authorizer, otherwise its tokens get 401 and the site signs the member out (the redirect loop);
  3. Google attribute mapping: Google's email must never map onto the user's own `email` (Cognito re-applies mappings on
     every federated sign-in and overwrote the linked member's sign-in email); it goes to custom:google_email.
Prints names and yes/no only (no addresses, no secrets). Exit 1 on any failure.
Env: POOL, API_URL, SITE_URL.
"""
import hashlib
import io
import os
import sys
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "backend"))

FORBIDDEN_TARGETS = {"email", "email_verified"}  # user pool attributes Google must never write
REQUIRED_MAPPING = {"custom:google_email": "email", "custom:google_verified": "email_verified"}


# ---------------- pure checks (unit-tested in scripts/tests/test_check_auth_config.py) ----------------

def check_provider_casing(provider_names, providers_map):
    """Every configured provider survives the lowercase round trip the trigger does."""
    errs = []
    for name in provider_names:
        back = providers_map.get(name.lower(), name.lower())
        if back != name:
            errs.append(f"trigger maps '{name.lower()}' to '{back}', but the pool's provider is '{name}' (AdminLinkProviderForUser would fail)")
    return errs


def check_audiences(client_ids, audiences, names=None):
    names = names or {}
    return [f"app client '{names.get(c, c)}' is not an audience of the API authorizer (its tokens get 401: sign-in loop)"
            for c in client_ids if c not in audiences]


def check_mapping(mapping, custom_attrs):
    errs = [f"Google maps onto the user's own '{k}' (overwrites a linked member's sign-in email)" for k in mapping if k in FORBIDDEN_TARGETS]
    for k, v in REQUIRED_MAPPING.items():
        if mapping.get(k) != v:
            errs.append(f"Google mapping lacks {k} <- {v} (the trigger can't find the member's account)")
        if k not in custom_attrs:
            errs.append(f"pool has no custom attribute {k}")
    return errs


# ---------------- live ----------------

def main():
    import boto3
    import auth_trigger
    pool, api_url, site = os.environ["POOL"], os.environ["API_URL"].rstrip("/"), os.environ.get("SITE_URL", "").rstrip("/")
    cg, apigw, lam = boto3.client("cognito-idp"), boto3.client("apigatewayv2"), boto3.client("lambda")
    errs, ok = [], []

    # 1. trigger
    providers = [p["ProviderName"] for p in cg.list_identity_providers(UserPoolId=pool)["Providers"]]
    errs += check_provider_casing(providers, auth_trigger.PROVIDERS)
    up = cg.describe_user_pool(UserPoolId=pool)["UserPool"]
    if "kcs-members-auth-trigger" not in (up.get("LambdaConfig") or {}).get("PreSignUp", ""):
        errs.append("pre-sign-up trigger kcs-members-auth-trigger is not attached to the pool")
    fn = lam.get_function(FunctionName="kcs-members-auth-trigger")
    if "TABLE_NAME" not in ((fn["Configuration"].get("Environment") or {}).get("Variables") or {}):
        errs.append("trigger has no TABLE_NAME (can't match members by linked email)")
    try:
        with urllib.request.urlopen(fn["Code"]["Location"], timeout=30) as r:  # presigned S3 URL: never printed or logged
            deployed = zipfile.ZipFile(io.BytesIO(r.read())).read("auth_trigger.py")
    except Exception as e:  # noqa: BLE001
        deployed = None
        errs.append(f"could not read the deployed trigger code ({type(e).__name__})")
    repo = open(os.path.join(ROOT, "backend", "auth_trigger.py"), "rb").read()
    if deployed is not None and hashlib.sha256(deployed).digest() != hashlib.sha256(repo).digest():
        errs.append("deployed trigger code differs from backend/auth_trigger.py")
    ok.append(f"providers {providers}: lowercase round trip ok" if not check_provider_casing(providers, auth_trigger.PROVIDERS) else "")

    # 2. authorizer audiences = every app client of the pool
    clients, tok = [], None
    while True:
        r = cg.list_user_pool_clients(UserPoolId=pool, MaxResults=60, **({"NextToken": tok} if tok else {}))
        clients += r["UserPoolClients"]
        tok = r.get("NextToken")
        if not tok:
            break
    names = {c["ClientId"]: c["ClientName"] for c in clients}
    api = next((a for a in apigw.get_apis()["Items"] if a.get("ApiEndpoint", "").rstrip("/") == api_url), None)
    if not api:
        errs.append("API for API_URL not found")
    else:
        jwt = [z for z in apigw.get_authorizers(ApiId=api["ApiId"])["Items"] if z.get("AuthorizerType") == "JWT"]
        if not jwt:
            errs.append("API has no JWT authorizer")
        for z in jwt:
            aud = (z.get("JwtConfiguration") or {}).get("Audience") or []
            e = check_audiences(list(names), aud, names)
            errs += e
            if not e:
                ok.append(f"authorizer '{z['Name']}' accepts all {len(names)} app clients: {sorted(names.values())}")

    # 3. Google mapping + Google client wiring
    if "Google" in providers:
        mapping = cg.describe_identity_provider(UserPoolId=pool, ProviderName="Google")["IdentityProvider"].get("AttributeMapping") or {}
        mapping = {k: v for k, v in mapping.items() if k != "username"}  # Cognito's own username <- sub
        custom = {a["Name"] for a in up.get("SchemaAttributes", []) if a["Name"].startswith("custom:")}
        e = check_mapping(mapping, custom)
        errs += e
        if not e:
            ok.append(f"Google mapping {sorted(mapping)} (never the user's email)")
        g = [c for c in clients if c["ClientName"] == "kcs-members-web-google"]
        if not g:
            errs.append("Google app client kcs-members-web-google missing")
        else:
            d = cg.describe_user_pool_client(UserPoolId=pool, ClientId=g[0]["ClientId"])["UserPoolClient"]
            if "Google" not in d.get("SupportedIdentityProviders", []):
                errs.append("Google app client doesn't offer Google")
            if site and site + "/auth/callback" not in d.get("CallbackURLs", []):
                errs.append("Google app client callback URL is not <site>/auth/callback")
    else:
        ok.append("Google not configured: mapping check skipped")

    for line in filter(None, ok):
        print("ok:", line)
    for e in errs:
        print("::error::sign-in config:", e)
    if errs:
        sys.exit(1)
    print("sign-in configuration check passed")


if __name__ == "__main__":
    main()
