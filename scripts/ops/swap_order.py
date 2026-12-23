"""Move ONE paid ticket order from one screening to another (Chad 2026-12-16: a Metropolis buyer swapped to Ghost in the
Shell after Metropolis moved to October). Same price, no Stripe call, sends nothing.

Env: FROM, TO (screening ids), MATCH (case-insensitive text found in the order's buyer name or email; must match exactly
one paid order on FROM), APPLY=1 to write (otherwise dry run). Prints counts and masked identifiers only.

What it changes: every item that mentions FROM and the order's Checkout Session id (the TORDER row, its TPI pointer, the
attendance credit, the checkout hold) is rewritten with TO; SEATS: FROM taken/sold -qty, TO taken/sold +qty (refused when
TO would go over its capacity).

ORDER (instead of MATCH) = a Squarespace order number (e.g. 01517). Squarespace tickets have no TORDER row, only an imported
credit on FROM (MEMBER# or, with no account yet, PENDING#), and were never in SEATS: FROM. So a paid order "sqsp-<number>" is
created on TO (seat taken there, shown in Admin -> Tickets and My tickets) with its credit, and the imported credit on FROM is
deleted (so no morning-after email for a film they didn't see). There is no Stripe payment behind it: refund by hand."""
import os
import sys

import boto3

FROM, TO = os.environ.get("FROM", "").strip(), os.environ.get("TO", "").strip()
MATCH = os.environ.get("MATCH", "").strip().lower()
ORDER = os.environ.get("ORDER", "").strip().lstrip("#")
APPLY = os.environ.get("APPLY") == "1"
if not FROM or not TO or FROM == TO or (not ORDER and len(MATCH) < 3):
    sys.exit("FROM, TO and MATCH (3+ characters) or ORDER required")
t = boto3.resource("dynamodb").Table(os.environ.get("TABLE_NAME", "kcs-members"))


def mask(s):
    s = str(s or "")
    return s[:2] + "***" if s else "-"


def scan_all():
    out, kw = [], {}
    while True:
        r = t.scan(**kw)
        out += r["Items"]
        if "LastEvaluatedKey" not in r:
            return out
        kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]


def swap_squarespace(items):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "backend"))
    os.environ.setdefault("TABLE_NAME", "kcs-members")
    from kcs import store, tickets
    old = [it for it in items if it.get("screeningId") == FROM and "CREDIT#" in it["SK"] and it["PK"].startswith(("MEMBER#", "PENDING#"))
           and str(it.get("orderId", "")).lstrip("#") == ORDER and it.get("product") != "Stripe"]
    print(f"Squarespace order {ORDER}: {len(old)} imported line(s) on {FROM}")
    if len(old) != 1:
        sys.exit("need exactly one imported line: nothing changed")
    c = old[0]
    who = c["PK"].split("#", 1)[1]
    sub = who if c["PK"].startswith("MEMBER#") else ""
    prof = next((it for it in items if it["PK"] == c["PK"] and it["SK"] == "PROFILE"), {}) if sub else {}
    email = prof.get("email", "") if sub else who
    qty = int(c.get("tickets", c.get("n", 1)) or 1)
    conf = next((it for it in items if it["PK"] == "TKCONF" and it["SK"] == TO), None)
    if not conf or conf.get("capacity") is None or conf.get("price") is None:
        sys.exit("TO has no saved ticket settings: nothing changed")
    cap, sess = int(conf["capacity"]), f"sqsp-{ORDER}"
    print(f"buyer {mask(email)}, account: {'yes' if sub else 'no'}, qty {qty} | {TO}: capacity {cap}, taken {tickets.taken(TO)}")
    if tickets.get_order(TO, sess):
        sys.exit("already moved: nothing changed")
    if tickets.taken(TO) + qty > cap:
        sys.exit("not enough free seats on TO: nothing changed")
    if not APPLY:
        print("dry run: nothing written (APPLY=1 to move)")
        return
    amount, cur = int(conf["price"]) * qty, conf.get("currency", "usd")
    order = {"sub": sub, "email": email, "buyerName": prof.get("name", ""), "contact": "", "qty": qty, "guests": [], "amount": amount,
             "currency": cur, "paymentIntent": "", "code": tickets.new_code(), "time": conf.get("time", ""), "venue": conf.get("venue", ""),
             "mode": "live", "movedFrom": FROM}
    if not sub:
        order["guest"], order["guestKey"] = True, store.email_key(email)
    tickets.ensure_sold(TO)
    if not tickets._add_taken(TO, qty, cap):
        sys.exit("sold out meanwhile: nothing changed")
    if not tickets.create_order(TO, sess, order):
        tickets._add_taken(TO, -qty)
        sys.exit("already moved: nothing changed")
    tickets.add_sold(TO, qty)
    if sub:
        tickets.add_credit(sub, TO, sess, qty, amount, cur)
    else:
        tickets.add_pending_credit(order["guestKey"], TO, sess, qty)
    t.delete_item(Key={"PK": c["PK"], "SK": c["SK"]})
    print(f"moved Squarespace order {ORDER} ({qty} seat(s)) from {FROM} to {TO}; {TO} taken now {tickets.taken(TO)}")


items = scan_all()
if ORDER:
    swap_squarespace(items)
    sys.exit(0)
orders = [it for it in items if it["PK"] == f"TORDER#{FROM}"]
hits = [o for o in orders if o.get("status") == "paid"
        and (MATCH in str(o.get("buyerName", "")).lower() or MATCH in str(o.get("email", "")).lower())]
print(f"{len(orders)} orders on {FROM}; {len(hits)} paid order(s) match")
if len(hits) != 1:
    sys.exit("need exactly one matching paid order: nothing changed")
o = hits[0]
sess, qty = o["SK"], int(o.get("qty", 1))
if o.get("resale"):
    sys.exit("order is listed for resale: nothing changed")
print(f"order: buyer {mask(o.get('buyerName'))} / {mask(o.get('email'))}, qty {qty}, session {sess[:12]}...")


def mentions(v, s):
    if isinstance(v, str):
        return s in v
    if isinstance(v, list):
        return any(mentions(x, s) for x in v)
    if isinstance(v, dict):
        return any(mentions(x, s) for x in v.values())
    return False


def swap(v):
    if isinstance(v, str):
        return v.replace(FROM, TO)
    if isinstance(v, list):
        return [swap(x) for x in v]
    if isinstance(v, dict):
        return {k: swap(x) for k, x in v.items()}
    return v


related = [it for it in items if any(mentions(v, sess) for v in it.values())
           and (any(mentions(v, FROM) for v in it.values()) or it["PK"] == "TPI")]
for it in related:
    print(f"  {it['PK'].split('#')[0]}/{it['SK'].split('#')[0]}")

conf = next((it for it in items if it["PK"] == "TKCONF" and it["SK"] == TO), {})
cap = int(conf.get("capacity", 45))
seat_to = next((it for it in items if it["PK"] == "SEATS" and it["SK"] == TO), {})
taken_to = int(seat_to.get("taken", 0))
print(f"{TO}: capacity {cap}, taken {taken_to}")
if taken_to + qty > cap:
    sys.exit("not enough free seats on TO: nothing changed")
if not APPLY:
    print("dry run: nothing written (APPLY=1 to move)")
    sys.exit(0)

t.update_item(Key={"PK": "SEATS", "SK": TO}, UpdateExpression="ADD taken :n, sold :n",
              ConditionExpression="attribute_not_exists(taken) OR taken <= :max",
              ExpressionAttributeValues={":n": qty, ":max": cap - qty})
t.update_item(Key={"PK": "SEATS", "SK": FROM}, UpdateExpression="ADD taken :m, sold :m", ExpressionAttributeValues={":m": -qty})
for it in related:
    new = swap(dict(it))
    t.put_item(Item=new)
    if new["PK"] != it["PK"] or new["SK"] != it["SK"]:
        t.delete_item(Key={"PK": it["PK"], "SK": it["SK"]})
print(f"moved order ({len(related)} items) and {qty} seat(s) from {FROM} to {TO}")
