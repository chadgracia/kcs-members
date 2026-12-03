"""Minimal Mailchimp Marketing API client (standard library only) for the weekly-newsletter sign-up sync.

The API key lives ONLY in AWS Secrets Manager, secret `kcs-members/mailchimp` (JSON): {"api_key": "<key>-usNN"}.
An admin pastes it in Admin -> Newsletter (write-only form; never returned, only the last 4 characters are shown).
Nothing here ever logs the key or an Authorization header.

Rules (Chad, 2026-12-03):
- Add = PUT /lists/{id}/members/{md5(lowercased email)} with status_if_new "subscribed" (no double opt-in email),
  FNAME from the display name, tag "members-site".
- An existing contact who is unsubscribed or cleaned is never touched (nobody is resubscribed).
- Remove (a member unticks the newsletter on Profile) = PATCH status "unsubscribed", only if the contact exists and is
  subscribed or pending.
"""
import base64
import hashlib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

MC_SM_NAME = "kcs-members/mailchimp"
TAG = "members-site"
KEY_RE = re.compile(r"^[0-9a-f]{32}-[a-z]{2,4}\d{1,3}$")
KEEP = ("unsubscribed", "cleaned")  # never changed by the site

_cache = {"at": -1e9, "data": None}


class MailchimpError(Exception):
    def __init__(self, status, title="", detail=""):
        super().__init__(title or str(status))
        self.status, self.title, self.detail = status, title, detail


def _sm():
    import boto3
    return boto3.client("secretsmanager")


def keys(fresh=False):
    """{api_key} from Secrets Manager (cached 5 min); {} when not set up yet."""
    if not fresh and _cache["data"] is not None and time.monotonic() - _cache["at"] < 300:
        return _cache["data"]
    try:
        data = json.loads(_sm().get_secret_value(SecretId=MC_SM_NAME)["SecretString"] or "{}")
    except Exception as e:  # noqa: BLE001 - missing secret = not configured
        if "ResourceNotFound" not in type(e).__name__ and "ResourceNotFound" not in str(e):
            print("mailchimp key: read failed:", type(e).__name__)
        data = {}
    _cache.update(at=time.monotonic(), data=data)
    return data


def save_key(api_key):
    body = json.dumps({"api_key": api_key})
    try:
        _sm().put_secret_value(SecretId=MC_SM_NAME, SecretString=body)
    except Exception as e:  # noqa: BLE001
        if "ResourceNotFound" not in type(e).__name__ and "ResourceNotFound" not in str(e):
            raise
        _sm().create_secret(Name=MC_SM_NAME, SecretString=body, Description="KCS Members: Mailchimp API key (set from Admin -> Newsletter)")
    _cache.update(at=time.monotonic(), data={"api_key": api_key})


def api_key():
    return keys().get("api_key", "")


def configured():
    return bool(api_key())


def key_end():
    k = api_key()
    return k[-4:] if k else ""


def dc(key):
    return key.rsplit("-", 1)[-1] if "-" in key else ""


def member_hash(email):
    return hashlib.md5(email.strip().lower().encode()).hexdigest()  # noqa: S324 - Mailchimp's subscriber id


def request(method, path, body=None, key=None, params=None, timeout=8):
    key = key or api_key()
    if not key:
        raise MailchimpError(0, "not_configured")
    url = f"https://{dc(key)}.api.mailchimp.com/3.0{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", "Basic " + base64.b64encode(f"kcs:{key}".encode()).decode())
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read() or b"{}")
        except ValueError:
            err = {}
        raise MailchimpError(e.code, str(err.get("title", ""))[:120], str(err.get("detail", ""))[:300]) from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise MailchimpError(0, "network", type(e).__name__) from None


def account(key=None):
    a = request("GET", "/", key=key, params={"fields": "account_name,email"})
    return {"name": a.get("account_name", "")}


def lists(key=None):
    r = request("GET", "/lists", key=key, params={"count": 100, "fields": "lists.id,lists.name,lists.stats.member_count,lists.double_optin"})
    return [{"id": x.get("id", ""), "name": x.get("name", ""), "members": (x.get("stats") or {}).get("member_count", 0),
             "doubleOptin": bool(x.get("double_optin"))} for x in r.get("lists", [])]


def active_automations(list_id):
    """Classic automations that are running on this audience (e.g. a welcome series). Customer Journeys are NOT
    available through the API, so they can't be checked here."""
    try:
        r = request("GET", "/automations", params={"count": 100, "fields": "automations.id,automations.status,automations.settings.title,"
                                                   "automations.recipients.list_id,automations.trigger_settings.workflow_type"})
    except MailchimpError:
        return None
    out = []
    for a in r.get("automations", []):
        if a.get("status") == "sending" and (a.get("recipients") or {}).get("list_id") == list_id:
            out.append({"title": (a.get("settings") or {}).get("title", ""), "type": (a.get("trigger_settings") or {}).get("workflow_type", "")})
    return out


def get_member(list_id, email):
    """{status, fname} or None when the address isn't in the audience."""
    try:
        m = request("GET", f"/lists/{list_id}/members/{member_hash(email)}", params={"fields": "status,merge_fields"}, timeout=5)
    except MailchimpError as e:
        if e.status == 404:
            return None
        raise
    return {"status": m.get("status", ""), "fname": (m.get("merge_fields") or {}).get("FNAME", "")}


def subscribe(list_id, email, fname=""):
    """Add (or keep) a contact as subscribed without any confirmation email. Returns the contact's status afterwards.
    Unsubscribed / cleaned contacts are left exactly as they are."""
    cur = get_member(list_id, email)
    if cur and cur["status"] in KEEP:
        return cur["status"]
    body = {"email_address": email.strip(), "status_if_new": "subscribed"}  # never changes an existing contact's status
    if fname and not (cur and cur.get("fname")):
        body["merge_fields"] = {"FNAME": fname[:50]}
    m = request("PUT", f"/lists/{list_id}/members/{member_hash(email)}", body, params={"skip_merge_validation": "true"})
    try:
        request("POST", f"/lists/{list_id}/members/{member_hash(email)}/tags", {"tags": [{"name": TAG, "status": "active"}]})
    except MailchimpError as e:
        print("mailchimp: tag failed:", e.status, e.title)
    return m.get("status", "subscribed")


def unsubscribe(list_id, email):
    """Set a subscribed / pending contact unsubscribed. Returns the status afterwards ("" = not in the audience)."""
    cur = get_member(list_id, email)
    if not cur:
        return ""
    if cur["status"] not in ("subscribed", "pending"):
        return cur["status"]
    m = request("PATCH", f"/lists/{list_id}/members/{member_hash(email)}", {"status": "unsubscribed"})
    return m.get("status", "unsubscribed")
