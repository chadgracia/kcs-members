"""Ticket sales (Stripe Checkout) for public screenings: settings, seat counter, holds, orders.

Items (single table):
  TKCONF          <sid>            admin settings {on, price (minor units), currency, capacity, time "HH:MM", venue, host, opens, closes
                                   ("YYYY-MM-DDTHH:MM" Kyiv; default closes = screening day at its start time, else 23:59)}
  SEATS           <sid>            {taken, sold, resale}: THE seat counter. taken = seats sold + seats held in open checkouts + seats
                                   reserved by waiting-list offers (never above capacity; free = capacity - taken).
                                   resale = released ("I can't come") seats nobody has bought yet: they are NOT in taken.
                                   sold = seats of paid, unreleased orders (decides when released seats count as resold).
  HOLD#<sid>      <holdId>         {sub, qty, sessionId, expires (epoch), status: held | completing | paid | released,
                                    offer: true when the seats belong to a waiting-list offer (the offer holds them, not the hold)}
  WAIT#<sid>      <sub>            waiting list entry {sub, qty 1-4, at (queue order), status: waiting | offered | bought | expired |
                                    left | removed, offerQty, offerAt, offerExpires (epoch), holdId (offer checkout in progress)}
  TORDER#<sid>    <sessionId>      {sub ("" = guest with no account yet: GSI1 GUESTTICKETS#<email key>), email, guest, qty, guests, amount, currency, paymentIntent, code, at, status: paid | refunded,
                                    refundedAt, refundedBy}   GSI1: MYTICKETS#<sub> / <at>
Orders released with "I can't come": resale = "listed", resaleAt, resaleSold (seats bought by others), resaleRefunded
(minor units refunded so far). Their seats leave `taken` / `sold` and join `resale`; a later purchase that puts sold + resale
over capacity consumes resale seats (oldest listing first). donated = True (every release since 2026-12-23): tickets are
non-refundable, so nobody is refunded. Older listings without it keep the promise made then: refunded per resold seat.
A paid order also writes an attendance credit CREDIT#<sid>#ticket#stripe-<sessionId> (source "ticket"), which counts only
once the screening date has passed (store.counts_now) and once per member per screening (store.credit_total).
"""
import secrets
import time
from datetime import datetime, timedelta, timezone

from boto3.dynamodb.conditions import Key

from kcs import screenings, store

HOLD_SECONDS = 15 * 60
WAIT_ACTIVE = ("waiting", "offered")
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
    host_only = bool(it) and not (set(it) - {"PK", "SK", "host", "hostSub", "hostAt", "hostBy"})  # just a "Hosted by" (film page)
    if (not it or host_only) and defaults and sellable(sid) and s.get("date", "") >= defaults.get("from", "9999"):
        it = {**{k: defaults[k] for k in ("on", "price", "currency", "capacity", "venue", "time") if k in defaults}, "host": it.get("host", ""), "hostSub": it.get("hostSub", "")}
        it["fromDefaults"] = True
    return {"on": bool(it.get("on")), "price": int(it["price"]) if it.get("price") is not None else default_price,
            "currency": it.get("currency") or default_currency or "", "capacity": int(it["capacity"]) if it.get("capacity") is not None else None,
            "time": it.get("time", ""), "venue": it.get("venue", "") or s.get("venue", ""), "opens": it.get("opens", ""),
            "closes": it.get("closes") or f"{s.get('date', sid[:10])}T{it.get('time') or '23:59'}",
            "closesSet": bool(it.get("closes")), "saved": bool(it) and not it.get("fromDefaults") and not host_only,
            "fromDefaults": bool(it.get("fromDefaults")), "host": it.get("host", ""), "hostSub": it.get("hostSub", "") if it.get("host") else "",
            "address": it.get("address", ""), "addressUk": it.get("addressUk", ""), "mapUrl": it.get("mapUrl", ""),
            "announceAt": it.get("announceAt", "")}


def set_host(sid, host, by, sub=""):
    """Only "Hosted by": the name shown and, optionally, the linked member account (any public screening, past or
    upcoming); every other saved setting is kept."""
    store.table().update_item(Key={"PK": "TKCONF", "SK": sid}, UpdateExpression="SET host = :h, hostSub = :s, hostAt = :t, hostBy = :b",
                              ExpressionAttributeValues={":h": host, ":s": sub, ":t": store.now_iso(), ":b": by})


def put_conf(sid, conf, by):
    item = {"PK": "TKCONF", "SK": sid, "on": bool(conf["on"]), "currency": conf["currency"], "opens": conf.get("opens", ""),
            "time": conf.get("time", ""), "venue": conf.get("venue", ""), "host": conf.get("host", ""), "hostSub": conf.get("hostSub", ""),
            "address": conf.get("address", ""), "addressUk": conf.get("addressUk", ""), "mapUrl": conf.get("mapUrl", ""),
            "announceAt": conf.get("announceAt", ""), "at": store.now_iso(), "by": by}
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

def seats(sid):
    it = store.table().get_item(Key={"PK": "SEATS", "SK": sid}, ConsistentRead=True).get("Item") or {}
    return {"taken": int(it.get("taken", 0)), "resale": int(it.get("resale", 0)), "sold": int(it.get("sold", 0))}


def taken(sid):
    return seats(sid)["taken"]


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


def reserve(sid, sub, qty, capacity, offer=False):
    """Hold qty seats for HOLD_SECONDS. Returns the hold id, or None when not enough seats are left.
    offer=True: the seats are already reserved by the member's waiting-list offer, so nothing is added to taken."""
    if not offer and not _add_taken(sid, qty, capacity):
        return None
    hold_id = secrets.token_hex(8)
    item = {"PK": f"HOLD#{sid}", "SK": hold_id, "sub": sub, "qty": int(qty), "status": "held",
            "expires": int(time.time()) + HOLD_SECONDS, "at": store.now_iso()}
    if offer:
        item["offer"] = True
    store.table().put_item(Item=item)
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
        if not h.get("offer"):  # an offer's seats stay with the offer until it is bought or expires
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


# ---------------- waiting list ----------------

def wait_entries(sid):
    return sorted(store._query_all(KeyConditionExpression=Key("PK").eq(f"WAIT#{sid}"), ConsistentRead=True), key=lambda w: w.get("at", ""))


def wait_get(sid, sub):
    return store.table().get_item(Key={"PK": f"WAIT#{sid}", "SK": sub}, ConsistentRead=True).get("Item")


def wait_position(sid, sub, entries=None):
    """1-based place among members still waiting (None when not waiting)."""
    q = [w for w in (entries if entries is not None else wait_entries(sid)) if w.get("status") == "waiting"]
    for i, w in enumerate(q):
        if w["SK"] == sub:
            return i + 1
    return None


def wait_join(sid, sub, qty):
    """New entry at the back of the queue (also after an earlier expired / left / removed one). False if already active."""
    try:
        store.table().put_item(Item={"PK": f"WAIT#{sid}", "SK": sub, "sub": sub, "qty": int(qty), "status": "waiting",
                                     "at": store.now_iso(), "GSI1PK": f"MYWAIT#{sub}", "GSI1SK": sid},
                               ConditionExpression="attribute_not_exists(PK) OR NOT #s IN (:w, :o)",
                               ExpressionAttributeNames={"#s": "status"}, ExpressionAttributeValues={":w": "waiting", ":o": "offered"})
        return True
    except Exception as e:
        if store._is_conditional_fail(e):
            return False
        raise


def my_waits(sub):
    return store._query_all(IndexName="GSI1", KeyConditionExpression=Key("GSI1PK").eq(f"MYWAIT#{sub}"))


def wait_set(sid, sub, from_status, **fields):
    """Conditional status move (from_status: str or tuple). Returns the NEW item, or None if the entry wasn't in from_status."""
    from_status = (from_status,) if isinstance(from_status, str) else tuple(from_status)
    names, vals, sets = {"#s": "status"}, {}, []
    for i, (k, v) in enumerate(fields.items()):
        names[f"#k{i}"], vals[f":v{i}"] = k, v
        sets.append(f"#k{i} = :v{i}")
    conds = []
    for i, st in enumerate(from_status):
        vals[f":f{i}"] = st
        conds.append(f"#s = :f{i}")
    try:
        r = store.table().update_item(Key={"PK": f"WAIT#{sid}", "SK": sub}, UpdateExpression="SET " + ", ".join(sets),
                                      ConditionExpression="attribute_exists(PK) AND (" + " OR ".join(conds) + ")",
                                      ExpressionAttributeNames=names, ExpressionAttributeValues=vals, ReturnValues="ALL_NEW")
        return r["Attributes"]
    except Exception as e:
        if store._is_conditional_fail(e):
            return None
        raise


def offer_seconds(sid, conf, now=None):
    """How long an offer holds seats: 30 min on screening day (Kyiv), 2 h within 48 h of the start, else 12 h."""
    from zoneinfo import ZoneInfo
    s = screenings.get(sid) or {}
    kyiv = ZoneInfo("Europe/Kyiv")
    now = now or datetime.now(kyiv)
    day = s.get("date", sid[:10])
    start = datetime.fromisoformat(f"{day}T{conf.get('time') or '19:00'}").replace(tzinfo=kyiv)
    if now.strftime("%Y-%m-%d") >= day:
        return 30 * 60
    if start - now <= timedelta(hours=48):
        return 2 * 3600
    return 12 * 3600


def offer_deadline(sid, conf):
    """Epoch until which a new offer holds seats, capped at the sales close."""
    from zoneinfo import ZoneInfo
    end = int(time.time()) + offer_seconds(sid, conf)
    try:
        close = int(datetime.fromisoformat(conf["closes"]).replace(tzinfo=ZoneInfo("Europe/Kyiv")).timestamp())
        end = min(end, close)
    except (KeyError, ValueError):
        pass
    return end


# ---------------- released tickets ("I can't come") ----------------

def list_resale(sid, order_id, sub):
    """paid order -> listed; its seats leave taken and join resale. Returns the order, or None (not allowed / already listed)."""
    try:
        r = store.table().update_item(Key={"PK": f"TORDER#{sid}", "SK": order_id},
                                      UpdateExpression="SET resale = :l, resaleAt = :t, resaleSold = :z, resaleRefunded = :z, donated = :d",
                                      ConditionExpression="#s = :p AND #u = :u AND attribute_not_exists(resale)",
                                      ExpressionAttributeNames={"#s": "status", "#u": "sub"},
                                      ExpressionAttributeValues={":l": "listed", ":t": store.now_iso(), ":z": 0, ":p": "paid", ":u": sub, ":d": True},
                                      ReturnValues="ALL_NEW")
    except Exception as e:
        if store._is_conditional_fail(e):
            return None
        raise
    o = r["Attributes"]
    store.table().update_item(Key={"PK": "SEATS", "SK": sid}, UpdateExpression="ADD taken :m, sold :m, resale :n",
                              ExpressionAttributeValues={":m": -int(o["qty"]), ":n": int(o["qty"])})
    return o


def ensure_sold(sid):
    """SEATS.sold (seats of paid orders that weren't released) predates nothing: counters created before the waiting
    list lack it, so it is computed once from the orders. Call BEFORE changing orders or sold."""
    st = store.table().get_item(Key={"PK": "SEATS", "SK": sid}, ConsistentRead=True).get("Item") or {}
    if "sold" in st:
        return
    n = sum(int(o.get("qty", 0)) for o in orders(sid) if o.get("status") == "paid" and not o.get("resale"))
    store.table().update_item(Key={"PK": "SEATS", "SK": sid}, UpdateExpression="SET sold = if_not_exists(sold, :n)",
                              ExpressionAttributeValues={":n": n})


def add_sold(sid, n):
    store.table().update_item(Key={"PK": "SEATS", "SK": sid}, UpdateExpression="ADD sold :n", ExpressionAttributeValues={":n": int(n)})


def take_resale(sid, capacity):
    """After a purchase: if PAID seats (sold) + released seats (resale) exceed capacity, the excess (up to resale) has
    been bought from released tickets. Holds and offers don't count: a released seat is resold only once someone PAID.
    Atomically moves those seats out of resale and returns how many (0 when the sale used genuinely free seats)."""
    for _ in range(10):
        it = store.table().get_item(Key={"PK": "SEATS", "SK": sid}, ConsistentRead=True).get("Item") or {}
        sold, res = int(it.get("sold", 0)), int(it.get("resale", 0))
        n = min(res, sold + res - int(capacity))
        if n <= 0:
            return 0
        try:
            store.table().update_item(Key={"PK": "SEATS", "SK": sid}, UpdateExpression="ADD resale :m",
                                      ConditionExpression="resale = :r AND sold = :t",
                                      ExpressionAttributeValues={":m": -n, ":r": res, ":t": sold})
            return n
        except Exception as e:
            if not store._is_conditional_fail(e):
                raise
    return 0


def allocate_resale(sid, n):
    """Give n consumed resale seats to listed orders, oldest listing first. Returns [(order_after_update, seats)]."""
    out = []
    for _ in range(50):
        if n <= 0:
            break
        listed = sorted([o for o in orders(sid) if o.get("resale") == "listed" and o.get("status") == "paid"
                         and int(o.get("resaleSold", 0)) < int(o["qty"])], key=lambda o: o.get("resaleAt", ""))
        if not listed:
            print("tickets: resale seats consumed but no listed order left", sid, n)
            break
        o = listed[0]
        sold = int(o.get("resaleSold", 0))
        k = min(n, int(o["qty"]) - sold)
        try:
            r = store.table().update_item(Key={"PK": f"TORDER#{sid}", "SK": o["SK"]}, UpdateExpression="SET resaleSold = :new",
                                          ConditionExpression="resaleSold = :old", ExpressionAttributeValues={":new": sold + k, ":old": sold},
                                          ReturnValues="ALL_NEW")
        except Exception as e:
            if store._is_conditional_fail(e):
                continue
            raise
        out.append((r["Attributes"], k))
        n -= k
    return out


def drop_resale(sid, n):
    """Unsold resale seats of an order that is refunded / cancelled another way leave the resale counter."""
    if n > 0:
        store.table().update_item(Key={"PK": "SEATS", "SK": sid}, UpdateExpression="ADD resale :m", ExpressionAttributeValues={":m": -int(n)})


# ---------------- orders ----------------

def new_code():
    return "KCS-" + "".join(secrets.choice(CODE_ALPHABET) for _ in range(4)) + "-" + "".join(secrets.choice(CODE_ALPHABET) for _ in range(4))


def create_order(sid, session_id, order):
    """Idempotent: False if this Checkout Session already produced an order."""
    item = {"PK": f"TORDER#{sid}", "SK": session_id, "screeningId": sid, "status": "paid", "at": store.now_iso(),
            "GSI1PK": f"MYTICKETS#{order['sub']}" if order["sub"] else f"GUESTTICKETS#{order['guestKey']}", "GSI1SK": store.now_iso()}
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


def add_pending_credit(email_key, sid, session_id, qty):
    """Guest purchase, no account with that email yet: held like an imported Squarespace ticket (store.claim_pending)."""
    store.table().put_item(Item={"PK": f"PENDING#{email_key}", "SK": f"CREDIT#{credit_ref(session_id)}#0#{sid}", "screeningId": sid,
                                 "orderId": session_id, "line": 0, "n": 1, "product": "Stripe", "ref": credit_ref(session_id),
                                 "tickets": int(qty), "at": store.now_iso()})


def remove_pending_credit(email_key, sid, session_id):
    if email_key:
        store.table().delete_item(Key={"PK": f"PENDING#{email_key}", "SK": f"CREDIT#{credit_ref(session_id)}#0#{sid}"})


def attach_guest_orders(email_key, sub):
    """Guest orders bought with this (normalised) email before the account existed become the member's orders."""
    for o in store._query_all(IndexName="GSI1", KeyConditionExpression=Key("GSI1PK").eq(f"GUESTTICKETS#{email_key}")):
        try:
            store.table().update_item(Key={"PK": o["PK"], "SK": o["SK"]}, UpdateExpression="SET #u = :s, GSI1PK = :g",
                                      ConditionExpression="#u = :e", ExpressionAttributeNames={"#u": "sub"},
                                      ExpressionAttributeValues={":s": sub, ":g": f"MYTICKETS#{sub}", ":e": ""})
        except Exception as e:
            if not store._is_conditional_fail(e):
                raise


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
