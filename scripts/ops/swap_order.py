"""Move ONE paid ticket order from one screening to another (Chad 2026-12-16: a Metropolis buyer swapped to Ghost in the
Shell after Metropolis moved to October). Same price, no Stripe call, sends nothing.

Env: FROM, TO (screening ids), MATCH (case-insensitive text found in the order's buyer name or email; must match exactly
one paid order on FROM), APPLY=1 to write (otherwise dry run). Prints counts and masked identifiers only.

What it changes: every item that mentions FROM and the order's Checkout Session id (the TORDER row, its TPI pointer, the
attendance credit, the checkout hold) is rewritten with TO; SEATS: FROM taken/sold -qty, TO taken/sold +qty (refused when
TO would go over its capacity)."""
import os
import sys

import boto3

FROM, TO = os.environ.get("FROM", "").strip(), os.environ.get("TO", "").strip()
MATCH = os.environ.get("MATCH", "").strip().lower()
APPLY = os.environ.get("APPLY") == "1"
if not FROM or not TO or FROM == TO or len(MATCH) < 3:
    sys.exit("FROM, TO and MATCH (3+ characters) required")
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


items = scan_all()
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
