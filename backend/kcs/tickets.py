"""Ticket sales (Stripe Checkout) for public screenings: settings, seat counter, holds, orders.

Items (single table):
  TKCONF          <sid>            admin settings {on, price (minor units), currency, capacity, time "HH:MM", venue, host, opens, closes
                                   ("YYYY-MM-DDTHH:MM" Kyiv; default closes = screening day at its start time, else 23:59)}
  SEATS           <sid>            {taken}: seats sold + seats held in open checkouts (never above capacity)
  HOLD#<sid>      <holdId>         {sub, qty, sessionId, expires (epoch), status: held | completing | paid | released}
  TORDER#<sid>    <sessionId>      {sub, email, qty, guests, amount, currency, paymentIntent, code, at, status: paid | refunded,
                                    refundedAt, refundedBy}   GSI1: MYTICKETS#<sub> / <at>
A paid order also writes an attendance credit CREDIT#<sid>#ticket#stripe-<sessionId> (source "ticket"), which counts only
once the screening date has passed (store.counts_now) and once per member per screening (store.credit_total).
"""
import secrets
import time
from datetime import datetime, timedelta, timezone

from boto3.dynamodb.conditions import Key

from kcs import screenings, store

HOLD_SECONDS = 15 * 60
MAX_QTY = 4
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I


def now_kyiv():
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("Europe/Kyiv")).strftime("%Y-%m-%dT%H:%M")
    except Exception:
        return (datetime.now(timezone.utc) + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M")


def sellable(sid):
    """Public (not Intermission / special), screening exists."""
    s = screenings.get(sid)
    return bool(s) and s.get("event") not in ("intermission", "special") and not s.get("invitation")


# ---------------- settings ----------------

def get_conf(sid, default_price=None, default_currency=None, defaults=None):
    """Saved settings, else `defaults` (settings.json ticketDefaults, already converted: price in minor units) for public
    screenings dated on/after defaults['from'], else unsaved and off."""
    it = store.table().get_item(Key={"PK": "TKCONF", "SK": sid}).get("Item") or {}
    s = screenings.get(sid) or {}
    if not it and defaults and sellable(sid) and s.get("date", "") >= defaults.get("from", "9999"):
        it = {k: defaults[k] for k in ("on", "price", "currency", "capacity", "venue", "time") if k in defaults}
        it["fromDefaults"] = True
    return {"on": bool(it.get("on")), "price": int(it["price"]) if it.get("price") is not None else default_price,
            "currency": it.get("currency") or default_currency or "", "capacity": int(it["capacity"]) if it.get("capacity") is not None else None,
            "time": it.get("time", ""), "venue": it.get("venue", "") or s.get("venue", ""), "opens": it.get("opens", ""),
            "closes": it.get("closes") or f"{s.get('date', sid[:10])}T{it.get('time') or '23:59'}",
            "closesSet": bool(it.get("closes")), "saved": bool(it) and not it.get("fromDefaults"),
            "fromDefaults": bool(it.get("fromDefaults")), "host": it.get("host", ""),
            "address": it.get("address", ""), "addressUk": it.get("addressUk", ""), "mapUrl": it.get("mapUrl", "")}


def put_conf(sid, conf, by):
    item = {"PK": "TKCONF", "SK": sid, "on": bool(conf["on"]), "currency": conf["currency"], "opens": conf.get("opens", ""),
            "time": conf.get("time", ""), "venue": conf.get("venue", ""), "host": conf.get("host", ""),
            "address": conf.get("address", ""), "addressUk": conf.get("addressUk", ""), "mapUrl": conf.get("mapUrl", ""),
            "at": store.now_iso(), "by": by}
    for k in ("price", "capacity"):
        if conf.get(k) is not None:
            item[k] = int(conf[k])
    if conf.get("closes"):
        item["closes"] = conf["closes"]
    store.table().put_item(Item=item)


def all_confs():
    return {it["SK"]: it for it in store._query_all(KeyConditionExpression=Key("PK").eq("TKCONF"))}


def is_open(conf, sid):
    s = screenings.get(sid) or {}
    now = now_kyiv()
    return bool(conf["on"] and conf.get("price") and conf.get("currency") and conf.get("capacity") is not None
                and s.get("date", "") >= screenings.today_kyiv() and (not conf.get("opens") or now >= conf["opens"]) and now < conf["closes"])


# ---------------- seats + holds ----------------

def taken(sid):
    return int((store.table().get_item(Key={"PK": "SEATS", "SK": sid}).get("Item") or {}).get("taken", 0))


def _add_taken(sid, n, capacity=None):
    """Atomic. With capacity: only if the result stays <= capacity (returns False when sold out)."""
    kw = {"Key": {"PK": "SEATS", "SK": sid}, "UpdateExpression": "ADD taken :n", "ExpressionAttributeValues": {":n": int(n)}}
    if capacity is not None:
        kw["ConditionExpression"] = "attribute_not_exists(taken) OR taken <= :max"
        kw["ExpressionAttributeValues"][":max"] = int(capacity) - int(n)
        if int(capacity) - int(n) < 0:
            return False
    try:
        store.table().update_item(**kw)
        return True
    except Exception as e:
        if store._is_conditional_fail(e):
            return False
        raise


def holds(sid):
    return store._query_all(KeyConditionExpression=Key("PK").eq(f"HOLD#{sid}"))


def reserve(sid, sub, qty, capacity):
    """Hold qty seats for HOLD_SECONDS. Returns the hold id, or None when not enough seats are left."""
    if not _add_taken(sid, qty, capacity):
        return None
    hold_id = secrets.token_hex(8)
    store.table().put_item(Item={"PK": f"HOLD#{sid}", "SK": hold_id, "sub": sub, "qty": int(qty), "status": "held",
                                 "expires": int(time.time()) + HOLD_SECONDS, "at": store.now_iso()})
    return hold_id


def get_hold(sid, hold_id):
    return store.table().get_item(Key={"PK": f"HOLD#{sid}", "SK": hold_id}).get("Item")


def set_hold(sid, hold_id, **fields):
    names, vals, sets = {}, {}, []
    for i, (k, v) in enumerate(fields.items()):
        names[f"#k{i}"], vals[f":v{i}"] = k, v
        sets.append(f"#k{i} = :v{i}")
    store.table().update_item(Key={"PK": f"HOLD#{sid}", "SK": hold_id}, UpdateExpression="SET " + ", ".join(sets),
                              ExpressionAttributeNames=names, ExpressionAttributeValues=vals)


def release(sid, hold_id, from_status=("held", "completing")):
    """held/completing -> released and give the seats back (once: conditional on the current status)."""
    for st in from_status:
        try:
            store.table().update_item(Key={"PK": f"HOLD#{sid}", "SK": hold_id}, UpdateExpression="SET #s = :r",
                                      ConditionExpression="#s = :st", ExpressionAttributeNames={"#s": "status"},
                                      ExpressionAttributeValues={":r": "released", ":st": st})
        except Exception as e:
            if store._is_conditional_fail(e):
                continue
            raise
        h = get_hold(sid, hold_id) or {}
        _add_taken(sid, -int(h.get("qty", 0)))
        return True
    return False


def mark_paid(sid, hold_id):
    """held/completing -> paid (seats stay taken). Returns 'paid' or the status it was in (e.g. 'released')."""
    for st in ("held", "completing"):
        try:
            store.table().update_item(Key={"PK": f"HOLD#{sid}", "SK": hold_id}, UpdateExpression="SET #s = :p",
                                      ConditionExpression="#s = :st", ExpressionAttributeNames={"#s": "status"},
                                      ExpressionAttributeValues={":p": "paid", ":st": st})
            return "paid"
        except Exception as e:
            if not store._is_conditional_fail(e):
                raise
    return (get_hold(sid, hold_id) or {}).get("status", "missing")


def expired_holds(sid):
    now = int(time.time())
    return [h for h in holds(sid) if h.get("status") == "held" and int(h.get("expires", 0)) <= now]


def seats_left(sid, conf):
    if conf.get("capacity") is None:
        return None
    return max(0, int(conf["capacity"]) - taken(sid))


# ---------------- orders ----------------

def new_code():
    return "KCS-" + "".join(secrets.choice(CODE_ALPHABET) for _ in range(4)) + "-" + "".join(secrets.choice(CODE_ALPHABET) for _ in range(4))


def create_order(sid, session_id, order):
    """Idempotent: False if this Checkout Session already produced an order."""
    item = {"PK": f"TORDER#{sid}", "SK": session_id, "screeningId": sid, "status": "paid", "at": store.now_iso(),
            "GSI1PK": f"MYTICKETS#{order['sub']}", "GSI1SK": store.now_iso()}
    item.update(order)
    try:
        store.table().put_item(Item=item, ConditionExpression="attribute_not_exists(PK)")
        return True
    except Exception as e:
        if store._is_conditional_fail(e):
            return False
        raise


def get_order(sid, session_id):
    return store.table().get_item(Key={"PK": f"TORDER#{sid}", "SK": session_id}).get("Item")


def orders(sid):
    return store._query_all(KeyConditionExpression=Key("PK").eq(f"TORDER#{sid}"))


def my_orders(sub):
    return store._query_all(IndexName="GSI1", KeyConditionExpression=Key("GSI1PK").eq(f"MYTICKETS#{sub}"))


def mark_refunded(sid, session_id, by):
    """paid -> refunded (once). Returns the order if this call did it, else None."""
    try:
        r = store.table().update_item(Key={"PK": f"TORDER#{sid}", "SK": session_id},
                                      UpdateExpression="SET #s = :r, refundedAt = :t, refundedBy = :b",
                                      ConditionExpression="#s = :p", ExpressionAttributeNames={"#s": "status"},
                                      ExpressionAttributeValues={":r": "refunded", ":p": "paid", ":t": store.now_iso(), ":b": by},
                                      ReturnValues="ALL_NEW")
        return r["Attributes"]
    except Exception as e:
        if store._is_conditional_fail(e):
            return None
        raise


def credit_ref(session_id):
    return f"stripe-{session_id}"


def add_credit(sub, sid, session_id, qty, amount, currency):
    store.table().put_item(Item=store._credit_item(sub, sid, "ticket", credit_ref(session_id), 1,
                                                   {"orderId": session_id, "tickets": int(qty), "product": "Stripe",
                                                    "amount": int(amount), "currency": currency}))
    store.unclaim_honor(sub, sid)
    store.remove_claim_request(sub, sid)


def remove_credit(sub, sid, session_id):
    store.table().delete_item(Key={"PK": f"MEMBER#{sub}", "SK": f"CREDIT#{sid}#ticket#{credit_ref(session_id)}"})


# ---------------- last Squarespace ticket price (default for new screenings) ----------------

def last_import_price():
    return store.table().get_item(Key={"PK": "CONFIG", "SK": "LASTTICKETPRICE"}).get("Item") or {}


def save_import_price(price_minor, currency, paid_at, product):
    cur = last_import_price()
    if cur.get("paidAt", "") > paid_at:
        return
    store.table().put_item(Item={"PK": "CONFIG", "SK": "LASTTICKETPRICE", "price": int(price_minor), "currency": currency.lower(),
                                 "paidAt": paid_at, "product": product[:200], "at": store.now_iso()})
