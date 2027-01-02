"""RSVPs for private (Intermission) screenings: members request a seat, an admin approves or declines.

Items (single table):
  RSVPCONF        <sid>          admin settings {seats, time "HH:MM", closes "YYYY-MM-DDTHH:MM" (Kyiv), details}
                                 details = address / arrival notes: ADMIN ONLY, used only in the approval email.
  MEMBER#<sub>    RSVP#<sid>     {screeningId, status: requested|approved|declined|cancelled, note, guest (name or ""), at,
                                  decidedAt, by, noShow, guestDropped (guest name when approved without the guest), addedBy}
                                 cancelled = Chad set the party to 0 (dropped out by text etc.): no seat, no credit, NO email.
  RSVPWALKIN#<sid> <id>          admin-added walk-in who is not a member {name, seats (0 = cancelled), telegram, whatsapp,
                                 email, at, by}. Counts seats only: no account, no credit, never in the morning-after email.
                                 A guest (+1, max one, no account, no credit) uses a second seat.
                                 GSI1: RSVP#<sid> / <at>#<sub>
  RSVPINVITE#<sid> <sub>         invite list of an INVITE-ONLY screening (CSV invite_only = 1) {at, by}. Only invited
                                 members (or anyone with an RSVP item for it, e.g. added by the admin) can see the
                                 screening or request a seat; everyone else gets nothing (not in the public catalog,
                                 /me/private-screenings or the RSVP view). Adding / removing an invite sends no email.
  RSVPINVLINK     <sid>          {token, at, by}: the screening's private invite link (/invite/<token>). Opening it signed
  RSVPINVTOKEN    <token>        {sid}        in puts the member on the invite list (they still request a seat and the
                                 admin still approves). Reset = new token; the old one stops working.
  RSVPGUESTTOKEN  <token>        {sid, host, at}: a member's single-use "+1" link (/plusone/<token>; Chad 2026-12-12).
                                 The guest must have their OWN account: opening the link signed in (with name + Telegram /
                                 WhatsApp) attaches them to the host's request as its +1 (host RSVP item: guest = their
                                 display name, guestSub = their sub, guestToken removed) and the token is deleted.
  MEMBER#<guest>  RSVPGUEST#<sid> {host, at}: pointer from the linked guest to the host's request (their view, can_see).
                                 Approving the host with the guest also credits the guest (admin credit "RSVP guest") and
                                 sends them the same approval email. Typed-in guest names are no longer accepted (old ones stay).
An approved RSVP also writes an admin attendance credit (CREDIT#<sid>#admin#-, note "RSVP"), which counts only once
the screening date has passed (store.counts_now); "no-show" removes it again.
"""
from datetime import datetime, timedelta, timezone

from boto3.dynamodb.conditions import Key

from kcs import bring, screenings, store

STATUSES = ("requested", "approved", "declined", "cancelled")
MAX_PARTY = 2  # member + one guest
MAX_NOTE = 280
MAX_DETAILS = 1500
DEFAULT_START_TIME = "19:00"  # every KCS screening starts at 19:00 unless set
CLOSE_BEFORE_MIN = 60  # default: requests close 1 hour before the start (Chad 2026-12-10)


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
    time = it.get("time", d.get("time", "")) or ""
    return {"seats": int(seats) if seats not in (None, "") else None,
            "time": time,
            "closes": it.get("closes") or d.get("closes") or default_closes(s.get("date", sid[:10]), time),
            "closesSet": bool(it.get("closes")),
            "details": it.get("details", "") or ""}


def default_closes(date, time=""):
    """Requests close CLOSE_BEFORE_MIN minutes before the start (start = saved time, else 19:00), Kyiv."""
    start = datetime.strptime(f"{date}T{time or DEFAULT_START_TIME}", "%Y-%m-%dT%H:%M")
    return (start - timedelta(minutes=CLOSE_BEFORE_MIN)).strftime("%Y-%m-%dT%H:%M")


def put_conf(sid, seats, time, closes, details, by):
    item = {"PK": "RSVPCONF", "SK": sid, "time": time, "details": details, "at": store.now_iso(), "by": by}
    if seats is not None:
        item["seats"] = int(seats)
    if closes:
        item["closes"] = closes
    store.table().put_item(Item=item)


def get_default_details():
    """CONFIG/RSVPDETAILS: text Chad adds to EVERY approval email (e.g. his address link), after the screening's own
    details. Admin-only, like RSVPCONF details: never in the repo, catalog, member responses or the site."""
    it = store.table().get_item(Key={"PK": "CONFIG", "SK": "RSVPDETAILS"}).get("Item") or {}
    return it.get("text", "") or ""


def put_default_details(text, by):
    store.table().put_item(Item={"PK": "CONFIG", "SK": "RSVPDETAILS", "text": text, "at": store.now_iso(), "by": by})


def approval_details(saved, default):
    """Saved per-screening details, then the default text unless the saved details already contain it."""
    saved, default = (saved or "").strip(), (default or "").strip()
    if default and default not in saved:
        return (saved + "\n\n" + default).strip()
    return saved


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
    """Seats used by approved requests (1 per member + 1 per approved guest) plus admin-added walk-ins."""
    items = for_screening(sid) if items is None else items
    return sum(seats_needed(it) for it in items if it.get("status") == "approved") + walkin_seats(sid)


# ---------------- admin seat changes (never email) ----------------

def set_party(sub, sid, size, by):
    """Admin: 0 = cancelled (no seat, credit removed), 1 = member only (guest kept as guestDropped), 2 = member + guest
    (restores guestDropped). Returns an error code or None. Sends nothing."""
    it = get(sub, sid)
    if not it:
        return "not_found"
    guest = it.get("guest") or it.get("guestDropped") or ""
    if size == 2 and not guest:
        return "no_guest"
    t = store.now_iso()
    names = {"#s": "status", "#b": "by"}
    if size < 2 and it.get("guestSub"):
        unlink_guest(sub, sid, it, keep_name_as_dropped=True)  # a linked +1 removed by Chad: their credit goes too
        it = get(sub, sid) or {}
    if size == 0:
        store.table().update_item(Key={"PK": f"MEMBER#{sub}", "SK": f"RSVP#{sid}"},
                                  UpdateExpression="SET #s = :s, decidedAt = :t, #b = :b REMOVE noShow",
                                  ExpressionAttributeNames=names, ExpressionAttributeValues={":s": "cancelled", ":t": t, ":b": by})
        store.remove_admin_screening_credit(sub, sid)
        bring.release(sub, sid)
        return None
    g, dropped = (guest, "") if size == 2 else ("", guest)
    store.table().update_item(Key={"PK": f"MEMBER#{sub}", "SK": f"RSVP#{sid}"},
                              UpdateExpression="SET #s = :s, decidedAt = :t, #b = :b, guest = :g, guestDropped = :d REMOVE noShow",
                              ExpressionAttributeNames=names,
                              ExpressionAttributeValues={":s": "approved", ":t": t, ":b": by, ":g": g, ":d": dropped})
    store.add_admin_screening_credit(sub, sid, "RSVP", by)
    return None


# ---------------- member tier for private screenings (admin-only; 2026-12-06) ----------------
# MEMBER#<sub> / RSVPTIER  {tier: "hold" | "vip", by, at}. Never returned to the member.
#   hold = their requests are never approved automatically and they always SEE "waitlist" (no decline, no email).
#   vip  = a new request is approved at once (with the normal approval email) when the seats it needs are free.
TIERS = ("hold", "vip")


def is_invite_only(sid):
    s = screenings.get(sid)
    return bool(s) and bool(s.get("inviteOnly"))


def invited(sid):
    """Subs on the invite list (oldest first)."""
    items, kw = [], {"KeyConditionExpression": Key("PK").eq(f"RSVPINVITE#{sid}")}
    while True:
        r = store.table().query(**kw)
        items += r.get("Items", [])
        if not r.get("LastEvaluatedKey"):
            break
        kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
    return [it["SK"] for it in sorted(items, key=lambda x: x.get("at", ""))]


def set_invite(sid, sub, on, by):
    if on:
        store.table().put_item(Item={"PK": f"RSVPINVITE#{sid}", "SK": sub, "at": store.now_iso(), "by": by})
    else:
        store.table().delete_item(Key={"PK": f"RSVPINVITE#{sid}", "SK": sub})


def invite_link(sid, by="", reset=False):
    """The screening's invite token (created on first use; reset = a new one, the old one is deleted)."""
    import secrets
    cur = store.table().get_item(Key={"PK": "RSVPINVLINK", "SK": sid}).get("Item") or {}
    if cur.get("token") and not reset:
        return cur["token"]
    if cur.get("token"):
        store.table().delete_item(Key={"PK": "RSVPINVTOKEN", "SK": cur["token"]})
    tok = secrets.token_urlsafe(12)
    store.table().put_item(Item={"PK": "RSVPINVTOKEN", "SK": tok, "sid": sid, "at": store.now_iso()})
    store.table().put_item(Item={"PK": "RSVPINVLINK", "SK": sid, "token": tok, "at": store.now_iso(), "by": by})
    return tok


VANITY_RE = r"^[a-z0-9][a-z0-9-]{3,39}$"
RESERVED = {"film", "auth", "recap", "member", "unsubscribe", "rate", "newsletter", "tag", "tags", "candidates", "calendar",
            "archive", "profile", "admin", "signin", "signout", "future", "badges", "intermission", "privacy", "terms",
            "invite", "join", "poster", "media", "vendor", "avatars", "index", "public", "me"}


def set_invite_token(sid, token, by):
    """A readable link name (e.g. christmas-feast-2026) instead of the random token. Returns an error code or ""."""
    import re
    token = (token or "").strip().lower()
    if not re.match(VANITY_RE, token) or token in RESERVED:
        return "bad_token"
    other = invite_token_sid(token)
    if other and other != sid:
        return "token_taken"
    cur = store.table().get_item(Key={"PK": "RSVPINVLINK", "SK": sid}).get("Item") or {}
    if cur.get("token") and cur["token"] != token:
        store.table().delete_item(Key={"PK": "RSVPINVTOKEN", "SK": cur["token"]})
    store.table().put_item(Item={"PK": "RSVPINVTOKEN", "SK": token, "sid": sid, "at": store.now_iso()})
    store.table().put_item(Item={"PK": "RSVPINVLINK", "SK": sid, "token": token, "at": store.now_iso(), "by": by})
    return ""


def invite_token_sid(token):
    if not token or not isinstance(token, str) or len(token) > 64:
        return None
    it = store.table().get_item(Key={"PK": "RSVPINVTOKEN", "SK": token}).get("Item")
    return it.get("sid") if it else None


def can_see(sid, sub):
    """Invite-only screenings: invited members, or members with an RSVP item for it. Other screenings: everyone."""
    if not is_invite_only(sid):
        return True
    if not sub:
        return False
    if store.table().get_item(Key={"PK": f"RSVPINVITE#{sid}", "SK": sub}).get("Item"):
        return True
    return bool(get(sub, sid)) or bool(guest_of(sub, sid))


def get_tier(sub):
    it = store.table().get_item(Key={"PK": f"MEMBER#{sub}", "SK": "RSVPTIER"}).get("Item") or {}
    return it.get("tier", "") if it.get("tier") in TIERS else ""


def set_tier(sub, tier, by):
    if tier in TIERS:
        store.table().put_item(Item={"PK": f"MEMBER#{sub}", "SK": "RSVPTIER", "tier": tier, "by": by, "at": store.now_iso()})
    else:
        store.table().delete_item(Key={"PK": f"MEMBER#{sub}", "SK": "RSVPTIER"})


def drop_guest_self(sub, sid):
    """The member's own "my guest can't come" after approval: one seat freed. Not guestDropped (that means Chad couldn't
    fit the guest), so the admin can't restore a guest the member removed."""
    it = get(sub, sid) or {}
    if it.get("guestSub") or it.get("guestToken"):
        unlink_guest(sub, sid, it)
        return
    store.table().update_item(Key={"PK": f"MEMBER#{sub}", "SK": f"RSVP#{sid}"}, UpdateExpression="SET guest = :e",
                              ExpressionAttributeValues={":e": ""})


def admin_add(sub, sid, guest, by):
    """Admin adds a member straight in as approved (no request, no email). An existing request is approved instead."""
    t = store.now_iso()
    if get(sub, sid):
        store.table().update_item(Key={"PK": f"MEMBER#{sub}", "SK": f"RSVP#{sid}"},
                                  UpdateExpression="SET #s = :s, decidedAt = :t, #b = :b, guest = :g, guestDropped = :e REMOVE noShow",
                                  ExpressionAttributeNames={"#s": "status", "#b": "by"},
                                  ExpressionAttributeValues={":s": "approved", ":t": t, ":b": by, ":g": guest, ":e": ""})
    else:
        store.table().put_item(Item={"PK": f"MEMBER#{sub}", "SK": f"RSVP#{sid}", "screeningId": sid, "status": "approved",
                                     "note": "", "guest": guest, "at": t, "decidedAt": t, "by": by, "addedBy": by,
                                     "GSI1PK": f"RSVP#{sid}", "GSI1SK": f"{t}#{sub}"})
    store.add_admin_screening_credit(sub, sid, "RSVP", by)


def walkins(sid):
    items = store._query_all(KeyConditionExpression=Key("PK").eq(f"RSVPWALKIN#{sid}"))
    return sorted(items, key=lambda x: x.get("at", ""))


def walkin_seats(sid):
    return sum(int(w.get("seats", 1) or 0) for w in walkins(sid))


def add_walkin(sid, name, seats, telegram, whatsapp, email, by):
    import secrets
    wid = secrets.token_hex(6)
    store.table().put_item(Item={"PK": f"RSVPWALKIN#{sid}", "SK": wid, "name": name, "seats": int(seats), "telegram": telegram,
                                 "whatsapp": whatsapp, "email": email, "at": store.now_iso(), "by": by})
    return wid


def set_walkin_seats(sid, wid, seats):
    store.table().update_item(Key={"PK": f"RSVPWALKIN#{sid}", "SK": wid}, UpdateExpression="SET seats = :n",
                              ConditionExpression="attribute_exists(PK)", ExpressionAttributeValues={":n": int(seats)})


def delete_walkin(sid, wid):
    store.table().delete_item(Key={"PK": f"RSVPWALKIN#{sid}", "SK": wid})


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
    it = get(sub, sid) or {}
    if it.get("guestSub") or it.get("guestToken"):
        unlink_guest(sub, sid, it)  # the host's +1 goes with them
    store.table().delete_item(Key={"PK": f"MEMBER#{sub}", "SK": f"RSVP#{sid}"})
    bring.release(sub, sid)  # their "what to bring" pick goes back on the list
    if had_credit:
        store.remove_admin_screening_credit(sub, sid)


def decide(sub, sid, status, by, drop_guest=False, note=""):
    """drop_guest: approve the member without their +1 (the name is kept as guestDropped for the email / admin list).
    note: Chad's optional "Note to the member" (sent in the decision email, kept as decisionNote for Admin)."""
    expr = "SET #s = :s, decidedAt = :t, #b = :b, decisionNote = :dn"
    vals = {":s": status, ":t": store.now_iso(), ":b": by, ":dn": note}
    if drop_guest:
        it = get(sub, sid) or {}
        if it.get("guestSub"):
            unlink_guest(sub, sid, it, keep_name_as_dropped=True)
        elif it.get("guest"):
            expr += ", guest = :e, guestDropped = :g"
            vals.update({":e": "", ":g": it["guest"]})
    store.table().update_item(Key={"PK": f"MEMBER#{sub}", "SK": f"RSVP#{sid}"}, UpdateExpression=expr + " REMOVE noShow",
                              ExpressionAttributeNames={"#s": "status", "#b": "by"}, ExpressionAttributeValues=vals)
    g = (get(sub, sid) or {}).get("guestSub")
    if status == "approved":
        store.add_admin_screening_credit(sub, sid, "RSVP", by)
        credit_guest(sub, sid, by)
    else:
        store.remove_admin_screening_credit(sub, sid)
        bring.release(sub, sid)
        if g:
            store.remove_admin_screening_credit(g, sid)
            bring.release(g, sid)


def set_no_show(sub, sid, no_show, by):
    store.table().update_item(Key={"PK": f"MEMBER#{sub}", "SK": f"RSVP#{sid}"}, UpdateExpression="SET noShow = :v",
                              ExpressionAttributeValues={":v": bool(no_show)})
    if no_show:
        store.remove_admin_screening_credit(sub, sid)
    else:
        store.add_admin_screening_credit(sub, sid, "RSVP", by)


def mark_missed(sub, sid, missed):
    """The member said they missed it (or undid that): the admin's "Attended" box follows. The credit itself is store.set_missed."""
    try:
        store.table().update_item(Key={"PK": f"MEMBER#{sub}", "SK": f"RSVP#{sid}"}, UpdateExpression="SET noShow = :v",
                                  ConditionExpression="attribute_exists(PK)", ExpressionAttributeValues={":v": bool(missed)})
    except Exception as e:
        if not store._is_conditional_fail(e):
            raise


def member_status(it, conf, taken):
    """What the member sees: requested / waitlist (requested, and the seats it needs are no longer free) / approved /
    declined. taken = seats_taken(sid)."""
    st = it.get("status", "requested")
    if st == "requested" and conf.get("seats") is not None and taken + seats_needed(it) > conf["seats"]:
        return "waitlist"
    return st


# ---------------- account-linked +1 (Chad 2026-12-12) ----------------

def guest_link(host, sid, reset=False):
    """The host's single-use +1 link token (created on first ask). Only for a request with no linked guest yet."""
    import secrets
    it = get(host, sid) or {}
    tok = it.get("guestToken")
    if tok and not reset:
        return tok
    if tok:
        store.table().delete_item(Key={"PK": "RSVPGUESTTOKEN", "SK": tok})
    tok = secrets.token_urlsafe(9)
    store.table().put_item(Item={"PK": "RSVPGUESTTOKEN", "SK": tok, "sid": sid, "host": host, "at": store.now_iso()})
    store.table().update_item(Key={"PK": f"MEMBER#{host}", "SK": f"RSVP#{sid}"}, UpdateExpression="SET guestToken = :t",
                              ExpressionAttributeValues={":t": tok})
    return tok


def guest_token(tok):
    if not isinstance(tok, str) or not 6 <= len(tok) <= 40:
        return None
    return store.table().get_item(Key={"PK": "RSVPGUESTTOKEN", "SK": tok}).get("Item")


def guest_of(gsub, sid):
    """Host sub when gsub is the linked +1 on someone's request for sid, else None."""
    it = store.table().get_item(Key={"PK": f"MEMBER#{gsub}", "SK": f"RSVPGUEST#{sid}"}).get("Item")
    return it.get("host") if it else None


def guest_of_all(gsub):
    """{sid: host} for every request this member is the linked +1 on."""
    items = store._query_all(KeyConditionExpression=Key("PK").eq(f"MEMBER#{gsub}") & Key("SK").begins_with("RSVPGUEST#"))
    return {it["SK"][10:]: it.get("host") for it in items}


def accept_guest(tok, gsub, name):
    """Attach gsub as the +1 on the token's request. Returns (sid, host) or raises ValueError(code)."""
    t = guest_token(tok)
    if not t:
        raise ValueError("guest_link_invalid")
    sid, host = t["sid"], t["host"]
    if host == gsub:
        raise ValueError("own_link")
    it = get(host, sid)
    if not it or it.get("guestToken") != tok or it.get("status") not in ("requested",):
        raise ValueError("guest_link_invalid")
    mine = get(gsub, sid)
    if mine and mine.get("status") in ("requested", "approved"):
        raise ValueError("has_own_request")
    if guest_of(gsub, sid):
        raise ValueError("already_guest")
    from botocore.exceptions import ClientError
    try:
        store.table().update_item(Key={"PK": f"MEMBER#{host}", "SK": f"RSVP#{sid}"},
                                  UpdateExpression="SET guest = :g, guestSub = :s REMOVE guestToken",
                                  ConditionExpression="guestToken = :t",
                                  ExpressionAttributeValues={":g": name, ":s": gsub, ":t": tok})
    except ClientError:
        raise ValueError("guest_link_invalid")
    store.table().delete_item(Key={"PK": "RSVPGUESTTOKEN", "SK": tok})
    store.table().put_item(Item={"PK": f"MEMBER#{gsub}", "SK": f"RSVPGUEST#{sid}", "host": host, "at": store.now_iso()})
    return sid, host


def unlink_guest(host, sid, it=None, keep_name_as_dropped=False):
    """Remove the linked +1 from the host's request: pointer, credit and (unless kept as guestDropped) the name.
    Also kills an unused +1 link. Sends nothing."""
    it = it if it is not None else (get(host, sid) or {})
    g = it.get("guestSub")
    if it.get("guestToken"):
        store.table().delete_item(Key={"PK": "RSVPGUESTTOKEN", "SK": it["guestToken"]})
    if g:
        store.table().delete_item(Key={"PK": f"MEMBER#{g}", "SK": f"RSVPGUEST#{sid}"})
        store.remove_admin_screening_credit(g, sid)
        bring.release(g, sid)
    if not it:
        return
    expr = "REMOVE guestSub, guestToken"
    vals = {}
    if keep_name_as_dropped and it.get("guest"):
        expr = "SET guest = :e, guestDropped = :d " + expr
        vals = {":e": "", ":d": it["guest"]}
    elif not keep_name_as_dropped:
        expr = "SET guest = :e " + expr
        vals = {":e": ""}
    store.table().update_item(Key={"PK": f"MEMBER#{host}", "SK": f"RSVP#{sid}"}, UpdateExpression=expr,
                              **({"ExpressionAttributeValues": vals} if vals else {}))


def credit_guest(host, sid, by):
    """Host approved with their linked +1: the guest gets their own attendance credit (counts after the date)."""
    it = get(host, sid) or {}
    if it.get("guestSub") and it.get("guest"):
        store.add_admin_screening_credit(it["guestSub"], sid, "RSVP guest", by)
        return it["guestSub"]
    return None
