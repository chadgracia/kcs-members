"""Member activity log for admins (Chad 2026-12-14): one place to see what members did (suggested a film, hearted,
voted, rated, reviewed, posted, asked for a seat, bought tickets, joined...). Admin -> Activity tab + an optional daily
summary email to the admin address (settings rsvpNotify) only. Never shown to members, never emails members.

Items (single table), one partition per Kyiv day so a day reads with one Query:
  ACTIVITY#<YYYY-MM-DD Kyiv>   <UTC iso>#<6 hex>   {sub, kind, at, slug?, sid?, n?, text?, extra?}
  ACTDIGEST                    <YYYY-MM-DD>        daily email for that Kyiv day claimed / sent {at, n}
  CONFIG                       ACTDIGEST           {off: true} = no daily email
Logging is best effort: it never raises and never blocks the member's request.
"""
import secrets
from datetime import datetime, timedelta, timezone

from boto3.dynamodb.conditions import Key

from kcs import store

MAX_TEXT = 200


def _kyiv(dt=None):
    dt = dt or datetime.now(timezone.utc)
    try:
        from zoneinfo import ZoneInfo
        return dt.astimezone(ZoneInfo("Europe/Kyiv"))
    except Exception:  # no tz database: winter offset
        return dt.astimezone(timezone(timedelta(hours=2)))


def kyiv_day(dt=None):
    return _kyiv(dt).strftime("%Y-%m-%d")


def log(sub, kind, **data):
    """Record one action. Empty / None fields are dropped. Never raises."""
    try:
        now = datetime.now(timezone.utc)
        at = now.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        item = {"PK": f"ACTIVITY#{kyiv_day(now)}", "SK": f"{at}#{secrets.token_hex(3)}", "sub": sub or "", "kind": kind, "at": at}
        for k, v in data.items():
            if v is None or v == "":
                continue
            item[k] = v[:MAX_TEXT] if isinstance(v, str) else v
        store.table().put_item(Item=item)
    except Exception as e:  # noqa: BLE001 - the member's action already succeeded
        print("activity log:", kind, type(e).__name__, str(e)[:160])


def put_at(at, key, sub, kind, **data):
    """Backfill: an item at a past time `at` (UTC iso). `key` = the source item's PK|SK, so re-runs overwrite, never duplicate."""
    import hashlib
    dt = datetime.strptime(at[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
    item = {"PK": f"ACTIVITY#{kyiv_day(dt)}", "SK": f"{at}#bf{hashlib.sha256((key + kind).encode()).hexdigest()[:8]}",
            "sub": sub or "", "kind": kind, "at": at, "backfill": True}
    for k, v in data.items():
        if v is None or v == "":
            continue
        item[k] = v[:MAX_TEXT] if isinstance(v, str) else v
    return item


def day(d):
    """Every item of one Kyiv day (YYYY-MM-DD), newest first."""
    out, kw = [], {"KeyConditionExpression": Key("PK").eq(f"ACTIVITY#{d}"), "ScanIndexForward": False}
    while True:
        r = store.table().query(**kw)
        out += r.get("Items", [])
        if not r.get("LastEvaluatedKey"):
            return out
        kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]


def recent(days=7):
    """[(day, items)] for the last `days` Kyiv days, today first."""
    today = _kyiv()
    return [(d, day(d)) for d in ((today - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(days))]


def digest_off():
    it = store.table().get_item(Key={"PK": "CONFIG", "SK": "ACTDIGEST"}).get("Item") or {}
    return bool(it.get("off"))


def set_digest_off(off):
    store.table().put_item(Item={"PK": "CONFIG", "SK": "ACTDIGEST", "off": bool(off), "at": store.now_iso()})


def claim_digest(d):
    """True once per Kyiv day: the caller may send that day's summary."""
    try:
        store.table().put_item(Item={"PK": "ACTDIGEST", "SK": d, "at": store.now_iso()},
                               ConditionExpression="attribute_not_exists(PK)")
        return True
    except Exception as e:  # noqa: BLE001
        if store._is_conditional_fail(e):
            return False
        raise


def digest_sent(d, n):
    store.table().update_item(Key={"PK": "ACTDIGEST", "SK": d}, UpdateExpression="SET n = :n, sentAt = :t",
                              ExpressionAttributeValues={":n": n, ":t": store.now_iso()})


def last_digest():
    r = store.table().query(KeyConditionExpression=Key("PK").eq("ACTDIGEST"), ScanIndexForward=False, Limit=1)
    return (r.get("Items") or [None])[0]
