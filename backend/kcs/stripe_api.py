"""Minimal Stripe client (standard library only) + webhook signature check.

Keys live ONLY in AWS Secrets Manager, secret `kcs-members/stripe` (JSON):
  {"secret_key": "sk_test_... or rk_test_...", "webhook_secret": "whsec_...", "webhook_id": "we_..."}
An admin saves the secret key from Admin -> Tickets (write-only form; never returned), and "Create webhook endpoint"
stores webhook_secret / webhook_id. Live keys (sk_live_ / rk_live_) are refused until settings.json `ticketsLive` is
true (Chad switches live). Nothing here ever logs a key, a signature or a request URL with a secret.
"""
import hashlib
import hmac
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

STRIPE_SM_NAME = "kcs-members/stripe"
API = "https://api.stripe.com/v1"
ZERO_DECIMAL = {"bif", "clp", "djf", "gnf", "jpy", "kmf", "krw", "mga", "pyg", "rwf", "ugx", "vnd", "vuv", "xaf", "xof", "xpf"}

_cache = {"at": -1e9, "data": None}


class StripeError(Exception):
    def __init__(self, status, code, message=""):
        super().__init__(code)
        self.status, self.code, self.message = status, code, message


def _sm():
    import boto3
    return boto3.client("secretsmanager")


def keys(fresh=False):
    """{secret_key, webhook_secret, webhook_id} from Secrets Manager (cached 5 min); {} if not set up yet."""
    if not fresh and _cache["data"] is not None and time.monotonic() - _cache["at"] < 300:
        return _cache["data"]
    try:
        data = json.loads(_sm().get_secret_value(SecretId=STRIPE_SM_NAME)["SecretString"] or "{}")
    except Exception as e:  # noqa: BLE001 - missing secret = not configured
        if "ResourceNotFound" not in type(e).__name__ and "ResourceNotFound" not in str(e):
            print("stripe keys: read failed:", type(e).__name__)
        data = {}
    _cache.update(at=time.monotonic(), data=data)
    return data


def save_keys(update):
    """Merge `update` into the secret (creates it on first use)."""
    data = dict(keys(fresh=True))
    data.update({k: v for k, v in update.items() if v is not None})
    body = json.dumps(data)
    try:
        _sm().put_secret_value(SecretId=STRIPE_SM_NAME, SecretString=body)
    except Exception as e:  # noqa: BLE001
        if "ResourceNotFound" not in type(e).__name__ and "ResourceNotFound" not in str(e):
            raise
        _sm().create_secret(Name=STRIPE_SM_NAME, SecretString=body, Description="KCS Members: Stripe keys (set from Admin -> Tickets)")
    _cache.update(at=time.monotonic(), data=data)
    return data


def key_mode(key):
    if not key:
        return ""
    return "live" if "_live_" in key else "test" if "_test_" in key else "unknown"


def status():
    k = keys()
    sk = k.get("secret_key", "")
    return {"configured": bool(sk), "mode": key_mode(sk), "keyType": "restricted" if sk.startswith("rk_") else "secret" if sk else "",
            "keyEnd": sk[-4:] if sk else "", "webhook": bool(k.get("webhook_secret")), "webhookId": k.get("webhook_id", "")}


def _encode(params, prefix=""):
    """Stripe form encoding: nested dicts -> a[b], lists -> a[0]."""
    out = []
    items = params.items() if isinstance(params, dict) else enumerate(params)
    for k, v in items:
        key = f"{prefix}[{k}]" if prefix else str(k)
        if isinstance(v, (dict, list)):
            out += _encode(v, key)
        elif isinstance(v, bool):
            out.append((key, "true" if v else "false"))
        elif v is not None:
            out.append((key, str(v)))
    return out


def request(method, path, params=None, idempotency_key=None, key=None):
    sk = key or keys().get("secret_key", "")
    if not sk:
        raise StripeError(503, "stripe_not_configured")
    data = None
    url = API + path
    if params and method == "GET":
        url += "?" + urllib.parse.urlencode(_encode(params))
    elif params is not None:
        data = urllib.parse.urlencode(_encode(params)).encode()
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", "Bearer " + sk)
    req.add_header("Stripe-Version", "2024-06-20")
    if idempotency_key:
        req.add_header("Idempotency-Key", idempotency_key)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read().decode()).get("error") or {}
        except ValueError:
            err = {}
        raise StripeError(e.code, err.get("code") or err.get("type") or "stripe_error", err.get("message", "")[:300])
    except urllib.error.URLError as e:
        raise StripeError(502, "stripe_unreachable", type(e.reason).__name__)


def verify_webhook(payload, header, secret, tolerance=300, now=None):
    """Stripe-Signature check: 't=<ts>,v1=<hex>[,v1=...]', HMAC-SHA256 over '<ts>.<raw body>'. Returns the event or None."""
    if not secret or not header:
        return None
    parts = {}
    for item in header.split(","):
        k, _, v = item.strip().partition("=")
        parts.setdefault(k, []).append(v)
    try:
        ts = int(parts.get("t", ["0"])[0])
    except ValueError:
        return None
    if abs((now or time.time()) - ts) > tolerance:
        return None
    raw = payload if isinstance(payload, bytes) else payload.encode()
    expected = hmac.new(secret.encode(), str(ts).encode() + b"." + raw, hashlib.sha256).hexdigest()
    if not any(hmac.compare_digest(expected, sig) for sig in parts.get("v1", [])):
        return None
    try:
        return json.loads(raw.decode())
    except ValueError:
        return None


def to_minor(amount, currency):
    """'300' / '300.50' (major units) -> integer minor units."""
    from decimal import Decimal, ROUND_HALF_UP
    d = Decimal(str(amount))
    return int(d if currency.lower() in ZERO_DECIMAL else (d * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def to_major(minor, currency):
    return minor if currency.lower() in ZERO_DECIMAL else minor / 100
