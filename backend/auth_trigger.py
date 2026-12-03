"""Cognito pre-sign-up trigger (Lambda kcs-members-auth-trigger): "Continue with Google" lands on the member's SAME account.

On a first Google sign-in Cognito would create a separate user "Google_<id>". Instead, when Google reports the email as
VERIFIED, this links the Google identity to the member's own (email) user, creating that user first if there is none, so:
  - the tokens carry the existing user's sub -> same profile, tickets, credits, badges;
  - email-code sign-in and Google sign-in are always the same account.
After linking, Cognito must not also create the Google user, so the trigger stops the sign-up with "LINKED". The site's
/auth/callback sees that error and restarts the Google sign-in once; the second pass signs in to the linked account.
Account match: the site's member records first (sign-in email or admin-linked email), then Cognito emails, both with
Gmail normalisation (case, dots and +suffix ignored). An unverified Google email is refused (no silent duplicate
accounts). Logs carry no addresses.
"""
import os
import secrets
import string

import boto3
from boto3.dynamodb.conditions import Key

_idp = None
_table = None
TABLE = os.environ.get("TABLE_NAME", "kcs-members")
# Cognito hands the trigger the username LOWERCASED ("google_123..."), but AdminLinkProviderForUser needs the provider
# name exactly as configured in the pool ("Google"). 2026-12-03: passing "google" failed every first Google sign-in.
PROVIDERS = {"google": "Google", "facebook": "Facebook", "signinwithapple": "SignInWithApple", "loginwithamazon": "LoginWithAmazon"}


def idp():
    global _idp
    if _idp is None:
        _idp = boto3.client("cognito-idp")
    return _idp


def table():
    global _table
    if _table is None:
        _table = boto3.resource("dynamodb").Table(TABLE)
    return _table


class Linked(Exception):
    """Raised on purpose after linking: the message reaches the site as error_description and triggers a retry."""


def email_key(email):
    """Comparable form of an address: lowercase; Gmail also ignores dots and +suffix in the local part
    (Chad.Gracia@gmail.com == chadgracia@gmail.com == chadgracia+kcs@googlemail.com)."""
    e = (email or "").strip().lower()
    local, _, dom = e.partition("@")
    if dom in ("gmail.com", "googlemail.com"):
        return local.split("+", 1)[0].replace(".", "") + "@gmail.com"
    return e


def _attrs(u):
    return {a["Name"]: a["Value"] for a in u.get("Attributes", [])}


def _native_users(pool):
    out, tok = [], None
    while True:
        r = idp().list_users(UserPoolId=pool, Limit=60, **({"PaginationToken": tok} if tok else {}))
        out += [u for u in r.get("Users", []) if u.get("UserStatus") != "EXTERNAL_PROVIDER"]
        tok = r.get("PaginationToken")
        if not tok:
            return out


def _member_sub(email):
    """The member (sub) owning this address in the site's table: their sign-in email or an admin-linked email.
    An explicit admin link wins; the exact address first, then its Gmail-normalised form."""
    for e in dict.fromkeys([email, email_key(email)]):
        try:
            items = table().query(IndexName="GSI1", KeyConditionExpression=Key("GSI1PK").eq(f"EMAIL#{e}") & Key("GSI1SK").eq("MEMBER"))["Items"]
        except Exception as ex:  # table unreachable: fall back to Cognito emails only
            print("auth-trigger: member lookup failed:", type(ex).__name__)
            return None
        items.sort(key=lambda it: 0 if it["SK"].startswith("EMAIL#") else 1)
        if items:
            return items[0].get("sub") or items[0]["PK"].split("#", 1)[1]
    return None


def find_account(pool, email):
    """The member's own (email) Cognito user for this address, or None.
    1) the site's member records (sign-in email or linked email, Gmail-normalised) -> that member's Cognito user;
    2) otherwise a Cognito user whose email matches after Gmail normalisation."""
    users = _native_users(pool)
    sub = _member_sub(email)
    if sub:
        for u in users:
            if _attrs(u).get("sub") == sub:
                return u, "member record"
    key = email_key(email)
    for u in users:
        if email_key(_attrs(u).get("email")) == key:
            return u, "email"
    return None, ""


def _create_native(pool, email):
    """A confirmed email user with a random password nobody knows (members sign in with a code or Google, never a password)."""
    u = idp().admin_create_user(UserPoolId=pool, Username=email, MessageAction="SUPPRESS",
                                UserAttributes=[{"Name": "email", "Value": email}, {"Name": "email_verified", "Value": "true"}])["User"]
    pw = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(40)) + "!a1A"
    idp().admin_set_user_password(UserPoolId=pool, Username=u["Username"], Password=pw, Permanent=True)
    return u


def handler(event, context=None):
    if event.get("triggerSource") != "PreSignUp_ExternalProvider":
        return event  # email sign-up: unchanged
    pool = event["userPoolId"]
    attrs = event["request"].get("userAttributes") or {}
    # Google's address arrives in custom attributes (the IdP mapping never touches the user's own email); `email` is the
    # older mapping, still accepted.
    email = (attrs.get("custom:google_email") or attrs.get("email") or "").strip().lower()
    verified = str(attrs.get("custom:google_verified") or attrs.get("email_verified") or "").lower() == "true"
    provider, _, provider_id = event["userName"].partition("_")  # "google_1234567890" (Cognito lowercases it)
    provider = PROVIDERS.get(provider.lower(), provider)
    if not email or not verified or not provider_id:
        print("auth-trigger: refused external sign-up without a verified email")
        raise Exception("UNVERIFIED_EMAIL")
    user, how = find_account(pool, email)
    created = False
    if user is None:
        user, created = _create_native(pool, email), True
        print("auth-trigger: no existing account; created the member's email user for a first Google sign-in")
    else:
        print(f"auth-trigger: matched an existing account by {how}")
        if user.get("UserStatus") == "UNCONFIRMED":
            idp().admin_confirm_sign_up(UserPoolId=pool, Username=user["Username"])
            idp().admin_update_user_attributes(UserPoolId=pool, Username=user["Username"],
                                               UserAttributes=[{"Name": "email_verified", "Value": "true"}])
    try:
        idp().admin_link_provider_for_user(
            UserPoolId=pool,
            DestinationUser={"ProviderName": "Cognito", "ProviderAttributeValue": user["Username"]},
            SourceUser={"ProviderName": provider, "ProviderAttributeName": "Cognito_Subject", "ProviderAttributeValue": provider_id})
    except Exception:
        if created:  # never leave an empty account behind when the link fails
            idp().admin_delete_user(UserPoolId=pool, Username=user["Username"])
            print("auth-trigger: link failed; removed the user created for it")
        raise
    print(f"auth-trigger: linked a {provider} sign-in to the existing account")
    raise Linked("LINKED")
