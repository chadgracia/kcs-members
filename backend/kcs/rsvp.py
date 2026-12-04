"""RSVPs for private (Intermission) screenings: members request a seat, an admin approves or declines.

Items (single table):
  RSVPCONF        <sid>          admin settings {seats, time "HH:MM", closes "YYYY-MM-DDTHH:MM" (Kyiv), details}
                                 details = address / arrival notes: ADMIN ONLY, used only in the approval email.
  MEMBER#<sub>    RSVP#<sid>     {screeningId, status: requested|approved|declined, note, guest (name or ""), at, decidedAt,
                                  by, noShow, guestDropped (guest name when approved without the guest)}
                                 A guest (+1, max one, no account, no credit) uses a second seat.
                                 GSI1: RSVP#<sid> / <at>#<sub>
An approved RSVP also writes an admin attendance credit (CREDIT#<sid>#admin#-, note "RSVP"), which counts only once
the screening date has passed (store.counts_now); "no-show" removes it again.
"""
from datetime import datetime, timedelta, timezone

from boto3.dynamodb.conditions import Key

from kcs import screenings, store

STATUSES = ("requested", "approved", "declined")
MAX_NOTE = 280
MAX_DETAILS = 1500
DEFAULT_CLOSE_TIME = "12:00"  # Kyiv, on the screening day


def now_kyiv():
    """'YYYY-MM-DDTHH:MM' in Europe/Kyiv."""
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("Europe/Kyiv")).strftime("%Y-%m-%dT%H:%M")
    except Exception:
        return (datetime.now(timezone.utc) + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M")


def is_rsvp_screening(sid):
    s = screenings.get(sid)
    return bool(s) and s.get("event") == "intermission"


def upcoming(sid):
    s = screenings.get(sid)
    return bool(s) and s["date"] >= screenings.today_kyiv()


# ---------------- config ----------------

def get_conf(sid, defaults=None):
    it = store.table().get_item(Key={"PK": "RSVPCONF", "SK": sid}).get("Item") or {}
    d = (defaults or {}).get(sid) or {}
    s = screenings.get(sid) or {}
    seats = it.get("seats", d.get("seats"))
    return {"seats": int(seats) if seats not in (None, "") else None,
            "time": it.get("time", d.get("time", "")) or "",
            "closes": it.get("closes") or d.get("closes") or (f"{s.get('date', sid[:10])}T{DEFAULT_CLOSE_TIME}"),
            "closesSet": bool(it.get("closes")),
            "details": it.get("details", "") or ""}


def put_conf(sid, seats, time, closes, details, by):
    item = {"PK": "RSVPCONF", "SK": sid, "time": time, "details": details, "at": store.now_iso(), "by": by}
    if seats is not None:
        item["seats"] = int(seats)
    if closes:
        item["closes"] = closes
    store.table().put_item(Item=item)


def is_open(conf):
    return now_kyiv() < conf["closes"]


# ---------------- requests ----------------

def get(sub, sid):
    return store.table().get_item(Key={"PK": f"MEMBER#{sub}", "SK": f"RSVP#{sid}"}).get("Item")


def mine(sub):
    items = store._query_all(KeyConditionExpression=Key("PK").eq(f"MEMBER#{sub}") & Key("SK").begins_with("RSVP#"))
    return {it["screeningId"]: it for it in items}


def for_screening(sid):
    return store._query_all(IndexName="GSI1", KeyConditionExpression=Key("GSI1PK").eq(f"RSVP#{sid}"))


MAX_GUEST = 80


def seats_needed(it):
    return 2 if it.get("guest") else 1


def approved_count(sid, items=None):
    """Approved members (people without guests)."""
    items = for_screening(sid) if items is None else items
    return sum(1 for it in items if it.get("status") == "approved")


def seats_taken(sid, items=None):
    """Seats used by approved requests: 1 per member + 1 per approved guest."""
    items = for_screening(sid) if items is None else items
    return sum(seats_needed(it) for it in items if it.get("status") == "approved")


def request(sub, sid, note, guest=""):
    ts = store.now_iso()
    store.table().put_item(Item={"PK": f"MEMBER#{sub}", "SK": f"RSVP#{sid}", "screeningId": sid, "status": "requested",
                                 "note": note, "guest": guest, "at": ts, "GSI1PK": f"RSVP#{sid}", "GSI1SK": f"{ts}#{sub}"})


def set_note(sub, sid, note, guest=None):
    expr, vals = "SET note = :n", {":n": note}
    if guest is not None:
        expr += ", guest = :g"
        vals[":g"] = guest
    store.table().update_item(Key={"PK": f"MEMBER#{sub}", "SK": f"RSVP#{sid}"}, UpdateExpression=expr,
                              ExpressionAttributeValues=vals)


def cancel(sub, sid, had_credit):
    store.table().delete_item(Key={"PK": f"MEMBER#{sub}", "SK": f"RSVP#{sid}"})
    if had_credit:
        store.remove_admin_screening_credit(sub, sid)


def decide(sub, sid, status, by, drop_guest=False, note=""):
    """drop_guest: approve the member without their +1 (the name is kept as guestDropped for the email / admin list).
    note: Chad's optional "Note to the member" (sent in the decision email, kept as decisionNote for Admin)."""
    expr = "SET #s = :s, decidedAt = :t, #b = :b, decisionNote = :dn"
    vals = {":s": status, ":t": store.now_iso(), ":b": by, ":dn": note}
    if drop_guest:
        it = get(sub, sid) or {}
        if it.get("guest"):
            expr += ", guest = :e, guestDropped = :g"
            vals.update({":e": "", ":g": it["guest"]})
    store.table().update_item(Key={"PK": f"MEMBER#{sub}", "SK": f"RSVP#{sid}"}, UpdateExpression=expr + " REMOVE noShow",
                              ExpressionAttributeNames={"#s": "status", "#b": "by"}, ExpressionAttributeValues=vals)
    if status == "approved":
        store.add_admin_screening_credit(sub, sid, "RSVP", by)
    else:
        store.remove_admin_screening_credit(sub, sid)


def set_no_show(sub, sid, no_show, by):
    store.table().update_item(Key={"PK": f"MEMBER#{sub}", "SK": f"RSVP#{sid}"}, UpdateExpression="SET noShow = :v",
                              ExpressionAttributeValues={":v": bool(no_show)})
    if no_show:
        store.remove_admin_screening_credit(sub, sid)
    else:
        store.add_admin_screening_credit(sub, sid, "RSVP", by)


def member_status(it, conf, taken):
    """What the member sees: requested / waitlist (requested, and the seats it needs are no longer free) / approved /
    declined. taken = seats_taken(sid)."""
    st = it.get("status", "requested")
    if st == "requested" and conf.get("seats") is not None and taken + seats_needed(it) > conf["seats"]:
        return "waitlist"
    return st
