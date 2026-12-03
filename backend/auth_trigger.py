"""Cognito pre-sign-up trigger (Lambda kcs-members-auth-trigger): "Continue with Google" lands on the member's SAME account.

On a first Google sign-in Cognito would create a separate user "Google_<id>". Instead, when Google reports the email as
VERIFIED, this links the Google identity to the member's own (email) user, creating that user first if there is none, so:
  - the tokens carry the existing user's sub -> same profile, tickets, credits, badges;
  - email-code sign-in and Google sign-in are always the same account.
After linking, Cognito must not also create the Google user, so the trigger stops the sign-up with "LINKED". The site's
/auth/callback sees that error and restarts the Google sign-in once; the second pass signs in to the linked account.
An unverified Google email is refused (no silent duplicate accounts). Logs carry no addresses.
"""
import secrets
import string

import boto3

_idp = None


def idp():
    global _idp
    if _idp is None:
        _idp = boto3.client("cognito-idp")
    return _idp


class Linked(Exception):
    """Raised on purpose after linking: the message reaches the site as error_description and triggers a retry."""


def _native_user(pool, email):
    """The member's own (email) user, not an external-provider user."""
    users = idp().list_users(UserPoolId=pool, Filter=f'email = "{email}"', Limit=10).get("Users", [])
    native = [u for u in users if u.get("UserStatus") != "EXTERNAL_PROVIDER"]
    return native[0] if native else None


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
    email = (attrs.get("email") or "").strip().lower()
    verified = str(attrs.get("email_verified", "")).lower() == "true"
    provider, _, provider_id = event["userName"].partition("_")  # "Google_1234567890"
    if not email or not verified or not provider_id:
        print("auth-trigger: refused external sign-up without a verified email")
        raise Exception("UNVERIFIED_EMAIL")
    user = _native_user(pool, email)
    if user is None:
        user = _create_native(pool, email)
        print("auth-trigger: created the member's email user for a first Google sign-in")
    elif user.get("UserStatus") == "UNCONFIRMED":
        idp().admin_confirm_sign_up(UserPoolId=pool, Username=user["Username"])
        idp().admin_update_user_attributes(UserPoolId=pool, Username=user["Username"],
                                           UserAttributes=[{"Name": "email_verified", "Value": "true"}])
    idp().admin_link_provider_for_user(
        UserPoolId=pool,
        DestinationUser={"ProviderName": "Cognito", "ProviderAttributeValue": user["Username"]},
        SourceUser={"ProviderName": provider, "ProviderAttributeName": "Cognito_Subject", "ProviderAttributeValue": provider_id})
    print(f"auth-trigger: linked a {provider} sign-in to the existing account")
    raise Linked("LINKED")
