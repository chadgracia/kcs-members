"""DynamoDB single-table access for KCS Members.

Key design (PK / SK; GSI1PK / GSI1SK):
  MEMBER#<sub>   PROFILE                                member profile       GSI1: EMAIL#<email> / MEMBER
  MEMBER#<sub>   CREDIT#<sid>#<source>#<ref>            attendance credit    GSI1: SCREENING#<sid> / MEMBER#<sub>
                                                         missed = <iso>: "I missed it" (kept, counts for nothing)
  MEMBER#<sub>   CREDIT#~manual#<ts>                    admin adjustment (n may be negative, no screening)
  PENDING#<email> CREDIT#<orderId>#<line>               ticket credit held until that email registers
  ORDERLINE#<orderId>#<line>  META                      CSV import dedupe marker
  PRODUCTMAP     <product key>                          Squarespace product -> screening id ("-" = ignore)
  ADMINS         <email>                                extra admins (bootstrap admins = env hashes)
  CONFIG         BADGES                                 badge tiers
sid (screening id) = "<YYYY-MM-DD>_<letterboxd slug>" from data/screenings.csv.
Credit.source is one of: ticket | honor | qr | admin (screening credit added by an admin) | manual. A ticket credit for a screening replaces an honor claim.
Credits count ONCE per member per screening (credit_total), however many tickets or sources; manual items add n.
  MEMBER#<sub>   EMAIL#<email>                          extra (linked) email, admin-set   GSI1: EMAIL#<email> / MEMBER
  MEMBER#<sub>   WANT#<slug>                            "want to see" a candidate         GSI1: WANTS / <slug>#<sub>
  MEMBER#<sub>   STDAY#<date> / STEST#<slug>            Screen Test: films dealt / answer      see kcs/screentest.py
  MEMBER#<sub>   RECAP#<year>                           recap sharing {public, token}     GSI1: RECAPSHARE#<token> / RECAP
  FILMFLAG       <slug>                                 admin override of silent / bw {silent: bool, bw: bool}
  CANDIDATE      <slug>                                 Future Films admin override {added,title,year | removed | confirmed}
  POLL           <pollId>                               {options, closes, closesAt (Kyiv), target, createdAt, by, closedMailAt, screeningAdded}
  SCREENINGADD   <sid>                                  screening created from a poll winner (merged into the catalog at deploy)
  VOTE#<pollId>  <sub>                                  {slug}
  MEMBER#<sub>   CLAIMREQ#<sid>                         "Request credit" awaiting admin approval (NOT a credit)
                                                         GSI1: CLAIMREQS / <at>#<sub>#<sid>
  MEMBER#<sub>   RATING#<film slug>                     member rating, h = half-stars 1..10   GSI1: RATINGS / <slug>#<sub>
                                                         (private: only averages are ever returned)
  MEMBER#<sub>   SEEN#<film slug>                       "seen elsewhere" flag (outside KCS). Never a credit.
  MEMBER#<sub>   EDIT#<ts>#<n>                          admin edit log {by, field, old, new, at} (admin member page)
  DISCUSS#<film slug> POST#<id>                       discussion post {sub, text, parent, at, editedAt, pinned, hidden,
                                                         deleted, byAdmin}   GSI1: DISCUSSIONS / <at>#<slug>#<id>
  MEMBER#<sub>   DISCUSSRATE#<YYYYmmddHH>               discussion posts this clock hour (rate limit)
Reserved for later: VOTE#..., INTERMISSION#..., COMMENT#<sid> / <ts>#<sub>.
"""
import os
import threading
from datetime import datetime, timezone

from boto3.dynamodb.conditions import Attr, Key

from kcs import screenings

_table = None

DEFAULT_TIERS = [
    {"min": 1, "en": "Newcomer", "uk": "Новачок"},
    {"min": 5, "en": "Regular", "uk": "Завсідник"},
    {"min": 10, "en": "Cinephile", "uk": "Кінофіл"},
    {"min": 25, "en": "Patron of the Screen", "uk": "Меценат екрана"},
    {"min": 50, "en": "Founding Circle", "uk": "Коло засновників"},
]


_local = threading.local()     # .res / .table: a worker thread's own DynamoDB resource (see worker_resources)
_workers = {"for": None, "res": []}


def worker_resources(n):
    """n separate DynamoDB resources for n worker threads, created here in the calling thread and kept for later requests.
    A boto3 resource must NOT be shared between threads: its expression builder keeps state per call, so parallel queries get
    each other's placeholders ("Query condition missed key schema element")."""
    import boto3
    if _workers["for"] is not table():  # first use (or a new table object in tests)
        _workers.update({"for": table(), "res": []})
    while len(_workers["res"]) < n:
        _workers["res"].append(boto3.resource("dynamodb"))
    return _workers["res"][:n]


def use_resource(res):
    """Called inside a worker thread: every store call in this thread uses `res`."""
    _local.res, _local.table = res, res.Table(os.environ["TABLE_NAME"])


def table():
    global _table
    if getattr(_local, "table", None) is not None:
        return _local.table
    if _table is None:
        import boto3
        _table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
    return _table


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _query_all(**kw):
    items, start = [], None
    while True:
        if start:
            kw["ExclusiveStartKey"] = start
        r = table().query(**kw)
        items += r.get("Items", [])
        start = r.get("LastEvaluatedKey")
        if not start:
            return items


def _is_conditional_fail(e):
    return "ConditionalCheckFailed" in str(e)


# ---------------- profiles ----------------

def get_profile(sub):
    return table().get_item(Key={"PK": f"MEMBER#{sub}", "SK": "PROFILE"}).get("Item")


def ensure_profile(sub, email, iat=None):
    """Create the profile on first sign-in (and collect held ticket credits); returns (item, created).
    The token's email is copied to the profile, except for tokens issued before an admin changed the sign-in email
    (emailSetAt): those still carry the old address until the app refreshes them."""
    item = get_profile(sub)
    if item:
        stale = bool(item.get("emailSetAt")) and (not iat or int(iat) <= int(item["emailSetAt"]))
        if item.get("email") != email and not stale:
            table().update_item(
                Key={"PK": f"MEMBER#{sub}", "SK": "PROFILE"},
                UpdateExpression="SET email = :e, GSI1PK = :g",
                ExpressionAttributeValues={":e": email, ":g": email_gsi(email)},
            )
            item["email"] = email
        return item, False
    item = {
        "PK": f"MEMBER#{sub}", "SK": "PROFILE",
        "GSI1PK": email_gsi(email), "GSI1SK": "MEMBER",
        "sub": sub, "email": email, "name": "", "telegram": "",
        "createdAt": now_iso(),
    }
    try:
        table().put_item(Item=item, ConditionExpression="attribute_not_exists(PK)")
    except Exception as e:
        if _is_conditional_fail(e):
            return get_profile(sub), False
        raise
    claim_pending(sub, email)
    from kcs import activity  # admin activity log (lazy: activity imports store)
    activity.log(sub, "joined")
    return item, True


def set_profile_email(sub, email):
    """Admin changed the sign-in email (Cognito already updated)."""
    import time as _t
    table().update_item(Key={"PK": f"MEMBER#{sub}", "SK": "PROFILE"},
                        UpdateExpression="SET email = :e, GSI1PK = :g, emailSetAt = :t",
                        ExpressionAttributeValues={":e": email, ":g": email_gsi(email), ":t": int(_t.time())})


def add_edit_log(sub, by, changes):
    """Admin edits: MEMBER#<sub> / EDIT#<ts>#<n> {by, field, old, new, at}."""
    ts = now_iso()
    with table().batch_writer() as w:
        for i, (field, old, new) in enumerate(changes):
            w.put_item(Item={"PK": f"MEMBER#{sub}", "SK": f"EDIT#{ts}#{i:02d}", "by": by, "field": field,
                             "old": "" if old is None else str(old)[:500], "new": "" if new is None else str(new)[:500], "at": ts})


def edit_log(sub, limit=200):
    items = _query_all(KeyConditionExpression=Key("PK").eq(f"MEMBER#{sub}") & Key("SK").begins_with("EDIT#"))
    items.sort(key=lambda it: it["SK"], reverse=True)
    return [{k: it.get(k, "") for k in ("at", "by", "field", "old", "new")} for it in items[:limit]]


def update_profile(sub, fields):
    names, values, sets = {}, {}, []
    for i, (k, v) in enumerate(fields.items()):
        names[f"#k{i}"] = k
        values[f":v{i}"] = v
        sets.append(f"#k{i} = :v{i}")
    values[":u"] = now_iso()
    sets.append("updatedAt = :u")
    r = table().update_item(
        Key={"PK": f"MEMBER#{sub}", "SK": "PROFILE"},
        UpdateExpression="SET " + ", ".join(sets),
        ExpressionAttributeNames=names, ExpressionAttributeValues=values,
        ConditionExpression="attribute_exists(PK)", ReturnValues="ALL_NEW",
    )
    return r["Attributes"]


def member_by_email(email):
    """The member owning this address: their sign-in email (PROFILE) or an admin-linked email (EMAIL#...).
    An explicit admin link wins if both exist."""
    for e in dict.fromkeys([email, email_key(email)]):  # exact first, then the Gmail-normalised form
        items = _query_all(IndexName="GSI1", KeyConditionExpression=Key("GSI1PK").eq(f"EMAIL#{e}") & Key("GSI1SK").eq("MEMBER"))
        items.sort(key=lambda it: 0 if it["SK"].startswith("EMAIL#") else 1)
        if items:
            return items[0]
    return None


def email_key(email):
    """Lowercase; Gmail also ignores dots and +suffix in the local part (Chad.Gracia@gmail.com == chadgracia@gmail.com).
    Same rule as auth_trigger.email_key."""
    e = (email or "").strip().lower()
    local, _, dom = e.partition("@")
    if dom in ("gmail.com", "googlemail.com"):
        return local.split("+", 1)[0].replace(".", "") + "@gmail.com"
    return e


def email_gsi(email):
    """GSI1PK for a member's sign-in or linked address: always the Gmail-normalised form, so emmet.green@gmail.com and
    emmetgreen@gmail.com find the same member whichever spelling signed in or bought (member_by_email tries both)."""
    return f"EMAIL#{email_key(email)}"


def linked_emails(sub):
    return sorted(it["SK"][6:] for it in _query_all(KeyConditionExpression=Key("PK").eq(f"MEMBER#{sub}") & Key("SK").begins_with("EMAIL#")))


def link_email(sub, email, by):
    """Admin: attach another address to a member. Held (pending) ticket credits for it move to the member.
    Returns 'ok' | 'in_use' (the address belongs to a different member)."""
    owner = member_by_email(email)
    if owner and owner["sub"] != sub:
        return "in_use"
    table().put_item(Item={"PK": f"MEMBER#{sub}", "SK": f"EMAIL#{email}", "sub": sub, "email": email,
                           "GSI1PK": email_gsi(email), "GSI1SK": "MEMBER", "by": by, "at": now_iso()})
    claim_pending(sub, email)
    return "ok"


def unlink_email(sub, email):
    table().delete_item(Key={"PK": f"MEMBER#{sub}", "SK": f"EMAIL#{email}"})


def members_with_credits():
    """One scan: {sub: {"profile": item, "items": [credit items]}} for members with a profile."""
    out, start = {}, None
    while True:
        kw = {"FilterExpression": Attr("PK").begins_with("MEMBER#")}
        if start:
            kw["ExclusiveStartKey"] = start
        r = table().scan(**kw)
        for it in r.get("Items", []):
            e = out.setdefault(it["PK"].split("#", 1)[1], {"profile": None, "items": []})
            if it["SK"] == "PROFILE":
                e["profile"] = it
            elif it["SK"].startswith("CREDIT#"):
                e["items"].append(it)
        start = r.get("LastEvaluatedKey")
        if not start:
            break
    return {k: v for k, v in out.items() if v["profile"]}


def all_members_with_totals():
    """Scan profiles + credits (small table). Returns {sub: {profile, total}}."""
    out, start = {}, None
    while True:
        kw = {"FilterExpression": Attr("PK").begins_with("MEMBER#")}
        if start:
            kw["ExclusiveStartKey"] = start
        r = table().scan(**kw)
        for it in r.get("Items", []):
            sub = it["PK"].split("#", 1)[1]
            e = out.setdefault(sub, {"profile": None, "total": 0})
            if it["SK"] == "PROFILE":
                e["profile"] = it
            elif it["SK"].startswith("CREDIT#") and not it.get("missed"):
                e.setdefault("items", []).append(it)
        start = r.get("LastEvaluatedKey")
        if not start:
            break
    for v in out.values():
        v["total"] = credit_total(v.pop("items", []))
    return {k: v for k, v in out.items() if v["profile"]}


# ---------------- credits ----------------

def is_screening_credit(c):
    sid = c.get("screeningId") or ""
    return c.get("source") != "manual" and bool(sid) and not sid.startswith("~")


def counts_now(sid):
    """Tickets for upcoming screenings are held: they count only once the screening date has passed."""
    s = screenings.get(sid)
    return not s or s["date"] < screenings.today_kyiv()


def credit_total(items):
    """One credit per distinct screening attended (ticket, honor or qr) + manual adjustments.
    Special screenings (event = special) are listed but never counted; upcoming ones count once they pass."""
    sids = {c["screeningId"] for c in items if is_screening_credit(c) and counts_now(c["screeningId"])
            and not screenings.is_special(c["screeningId"])}
    manual = sum(int(c.get("n", 1)) for c in items if not is_screening_credit(c))
    return len(sids) + manual


def credits(sub, with_missed=False):
    """The member's credit items. Screenings they said they missed (`missed` on the item) are left out unless asked for: the
    ticket or seat stays on record, but counts for nothing."""
    items = _query_all(KeyConditionExpression=Key("PK").eq(f"MEMBER#{sub}") & Key("SK").begins_with("CREDIT#"))
    return items if with_missed else [it for it in items if not it.get("missed")]


def missed_sids(items):
    """Screenings where every credit item is marked missed."""
    return sorted({it["screeningId"] for it in items if it.get("missed")} - {it.get("screeningId") for it in items if not it.get("missed")})


def set_missed(sub, sid, missed):
    """"I missed it" on every credit item this member has for the screening. Returns how many there were."""
    items = [it for it in credits(sub, True) if is_screening_credit(it) and it["screeningId"] == sid]
    for it in items:
        key = {"PK": it["PK"], "SK": it["SK"]}
        if missed:
            table().update_item(Key=key, UpdateExpression="SET missed = :t", ExpressionAttributeValues={":t": now_iso()},
                                ConditionExpression="attribute_exists(PK)")
        else:
            table().update_item(Key=key, UpdateExpression="REMOVE missed", ConditionExpression="attribute_exists(PK)")
    return len(items)


def _credit_item(sub, sid, source, ref, n, extra=None):
    item = {"PK": f"MEMBER#{sub}", "SK": f"CREDIT#{sid}#{source}#{ref}", "source": source,
            "screeningId": sid, "n": int(n), "at": now_iso()}
    if sid and not sid.startswith("~"):
        item["GSI1PK"] = f"SCREENING#{sid}"
        item["GSI1SK"] = f"MEMBER#{sub}#{source}"
    item.update(extra or {})
    return item


def _has_source(sub, sid, source):
    return bool(_query_all(KeyConditionExpression=Key("PK").eq(f"MEMBER#{sub}") & Key("SK").begins_with(f"CREDIT#{sid}#{source}#")))


def claim_honor(sub, sid):
    """Returns 'ok' | 'exists' | 'ticket' (a ticket credit already covers this screening)."""
    if _has_source(sub, sid, "ticket"):
        return "ticket"
    try:
        table().put_item(Item=_credit_item(sub, sid, "honor", "-", 1), ConditionExpression="attribute_not_exists(PK)")
        return "ok"
    except Exception as e:
        if _is_conditional_fail(e):
            return "exists"
        raise


def has_ticket_history(sub):
    """True once any imported ticket purchase is on the member's record (any screening, past or upcoming)."""
    items = _query_all(KeyConditionExpression=Key("PK").eq(f"MEMBER#{sub}") & Key("SK").begins_with("CREDIT#"),
                       FilterExpression=Attr("source").eq("ticket"), ProjectionExpression="SK")
    return bool(items)


def add_claim_request(sub, sid):
    ts = now_iso()
    table().put_item(Item={"PK": f"MEMBER#{sub}", "SK": f"CLAIMREQ#{sid}", "screeningId": sid, "at": ts,
                           "GSI1PK": "CLAIMREQS", "GSI1SK": f"{ts}#{sub}#{sid}"})


def remove_claim_request(sub, sid):
    table().delete_item(Key={"PK": f"MEMBER#{sub}", "SK": f"CLAIMREQ#{sid}"})


def claim_requests(sub):
    return sorted(it["SK"][9:] for it in _query_all(KeyConditionExpression=Key("PK").eq(f"MEMBER#{sub}") & Key("SK").begins_with("CLAIMREQ#")))


def all_claim_requests():
    return _query_all(IndexName="GSI1", KeyConditionExpression=Key("GSI1PK").eq("CLAIMREQS"))


def unclaim_honor(sub, sid):
    table().delete_item(Key={"PK": f"MEMBER#{sub}", "SK": f"CREDIT#{sid}#honor#-"})


def add_ticket_credit(sub, sid, order_id, line, qty, product):
    # n is always 1: a screening counts once however many tickets were bought; qty is kept for reference.
    table().put_item(Item=_credit_item(sub, sid, "ticket", f"{order_id}#{line}", 1,
                                       {"orderId": order_id, "line": line, "product": product, "tickets": int(qty)}))
    unclaim_honor(sub, sid)  # the ticket supersedes an "I was there" claim
    remove_claim_request(sub, sid)


def add_admin_screening_credit(sub, sid, note, by):
    """Admin marks a member as attending a screening (e.g. Intermission, no tickets). Counts like any attendance."""
    table().put_item(Item=_credit_item(sub, sid, "admin", "-", 1, {"note": note, "by": by}))
    unclaim_honor(sub, sid)
    remove_claim_request(sub, sid)


def remove_admin_screening_credit(sub, sid):
    """Revoke admin-granted attendance only; ticket / "I was there" credits are untouched."""
    table().delete_item(Key={"PK": f"MEMBER#{sub}", "SK": f"CREDIT#{sid}#admin#-"})


def add_manual_credit(sub, n, note, by):
    ts = now_iso()
    table().put_item(Item=_credit_item(sub, "~manual", "manual", ts, n, {"note": note, "by": by, "screeningId": ""}))


def delete_credit(sub, sk):
    table().delete_item(Key={"PK": f"MEMBER#{sub}", "SK": sk})


# ---------------- seen elsewhere (not credits) ----------------

def seen_elsewhere(sub):
    items = _query_all(KeyConditionExpression=Key("PK").eq(f"MEMBER#{sub}") & Key("SK").begins_with("SEEN#"))
    return sorted(it["SK"][5:] for it in items)


def set_seen_elsewhere(sub, slug, seen):
    key = {"PK": f"MEMBER#{sub}", "SK": f"SEEN#{slug}"}
    if seen:
        table().put_item(Item=dict(key, at=now_iso()))
    else:
        table().delete_item(Key=key)


# ---------------- member ratings (private; averages only) ----------------

def my_ratings(sub):
    items = _query_all(KeyConditionExpression=Key("PK").eq(f"MEMBER#{sub}") & Key("SK").begins_with("RATING#"))
    return {it["SK"][7:]: int(it["h"]) / 2 for it in items}


def set_rating(sub, slug, halves):
    key = {"PK": f"MEMBER#{sub}", "SK": f"RATING#{slug}"}
    if halves:  # update, not put: keeps an existing one-line review
        table().update_item(Key=key, UpdateExpression="SET h = :h, #a = :a, GSI1PK = :g, GSI1SK = :s",
                            ExpressionAttributeNames={"#a": "at"},
                            ExpressionAttributeValues={":h": int(halves), ":a": now_iso(), ":g": "RATINGS", ":s": f"{slug}#{sub}"})
    else:
        table().delete_item(Key=key)


def rating_averages(min_n=3):
    """{slug: {"avg": 4.2, "n": 17}} for films with >= min_n ratings. Never individual ratings."""
    per = {}
    for it in _query_all(IndexName="GSI1", KeyConditionExpression=Key("GSI1PK").eq("RATINGS")):
        slug = it["GSI1SK"].rsplit("#", 1)[0]
        s = per.setdefault(slug, [0, 0])
        s[0] += int(it["h"])
        s[1] += 1
    return {k: {"avg": round(t / n / 2, 1), "n": n} for k, (t, n) in per.items() if n >= min_n}


# ---------------- watchlist ("want to see" candidates) ----------------

def my_wants(sub):
    return sorted(it["SK"][5:] for it in _query_all(KeyConditionExpression=Key("PK").eq(f"MEMBER#{sub}") & Key("SK").begins_with("WANT#")))


def set_want(sub, slug, want):
    key = {"PK": f"MEMBER#{sub}", "SK": f"WANT#{slug}"}
    if want:
        table().put_item(Item=dict(key, at=now_iso(), GSI1PK="WANTS", GSI1SK=f"{slug}#{sub}"))
    else:
        table().delete_item(Key=key)


def want_counts(eligible=None):
    """{slug: hearts}; with `eligible` (a set of subs) only those members' hearts count."""
    out = {}
    for it in _query_all(IndexName="GSI1", KeyConditionExpression=Key("GSI1PK").eq("WANTS")):
        slug, sub = it["GSI1SK"].rsplit("#", 1)
        if eligible is None or sub in eligible:
            out[slug] = out.get(slug, 0) + 1
    return out


def screening_counts():
    """{sub: attended screenings} for every member: distinct screening ids with a ticket / admin / honor / qr credit,
    date passed, specials excluded (manual +/- credits don't count). One scan of credit items."""
    per, kw = {}, {"FilterExpression": Attr("SK").begins_with("CREDIT#"), "ProjectionExpression": "PK, SK, #s, screeningId, missed",
                   "ExpressionAttributeNames": {"#s": "source"}}
    while True:
        r = table().scan(**kw)
        for it in r.get("Items", []):
            if it["PK"].startswith("MEMBER#") and not it.get("missed") and is_screening_credit(it) and counts_now(it["screeningId"]) \
                    and not screenings.is_special(it["screeningId"]):
                per.setdefault(it["PK"][7:], set()).add(it["screeningId"])
        if "LastEvaluatedKey" not in r:
            break
        kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
    return {k: len(v) for k, v in per.items()}


def credit_totals():
    """{sub: credit_total} for every member (badge tiers): one scan of credit items."""
    per, kw = {}, {"FilterExpression": Attr("SK").begins_with("CREDIT#"), "ProjectionExpression": "PK, SK, #s, screeningId, n, missed",
                   "ExpressionAttributeNames": {"#s": "source"}}
    while True:
        r = table().scan(**kw)
        for it in r.get("Items", []):
            if it["PK"].startswith("MEMBER#") and not it.get("missed"):
                per.setdefault(it["PK"][7:], []).append(it)
        if "LastEvaluatedKey" not in r:
            break
        kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
    return {k: credit_total(v) for k, v in per.items()}


def screenings_attended(items):
    """Same rule as screening_counts, for one member's credit items."""
    return len({c["screeningId"] for c in items if is_screening_credit(c) and counts_now(c["screeningId"])
                and not screenings.is_special(c["screeningId"])})


def wanted_slugs_all(sub):
    return [it["SK"][5:] for it in _query_all(KeyConditionExpression=Key("PK").eq(f"MEMBER#{sub}") & Key("SK").begins_with("WANT#"))]


# ---------------- silent / black-and-white admin overrides ----------------

def film_flag_overrides():
    return {it["SK"]: {k: bool(it[k]) for k in ("silent", "bw") if k in it}
            for it in _query_all(KeyConditionExpression=Key("PK").eq("FILMFLAG"))}


def set_film_flags(slug, fields, by):
    cur = table().get_item(Key={"PK": "FILMFLAG", "SK": slug}).get("Item") or {"PK": "FILMFLAG", "SK": slug}
    cur.update({k: bool(v) for k, v in fields.items()}, by=by, at=now_iso())
    table().put_item(Item=cur)


# ---------------- Future Films admin overrides ----------------

def candidate_overrides():
    return {it["SK"]: {k: v for k, v in it.items() if k not in ("PK", "SK")} for it in _query_all(KeyConditionExpression=Key("PK").eq("CANDIDATE"))}


def set_candidate_override(slug, fields, by):
    cur = table().get_item(Key={"PK": "CANDIDATE", "SK": slug}).get("Item") or {"PK": "CANDIDATE", "SK": slug}
    for k, v in fields.items():
        if v in (None, False, ""):
            cur.pop(k, None)
        else:
            cur[k] = v
    if set(cur) - {"PK", "SK", "by", "at", "title", "year"}:
        cur.update(by=by, at=now_iso())
        table().put_item(Item=cur)
    else:
        table().delete_item(Key={"PK": "CANDIDATE", "SK": slug})


def record_member_film_add(sub, slug):
    """MEMBER#<sub>/CANDADD#<iso>#<slug>: one row per Future Films film a member added (weekly limit)."""
    table().put_item(Item={"PK": f"MEMBER#{sub}", "SK": f"CANDADD#{now_iso()}#{slug}", "slug": slug, "at": now_iso()})


def member_film_adds_since(sub, since_iso):
    items = _query_all(KeyConditionExpression=Key("PK").eq(f"MEMBER#{sub}") & Key("SK").begins_with("CANDADD#"))
    return [it for it in items if it.get("at", "") >= since_iso]


# ---------------- polls ----------------

def create_poll(poll_id, options, closes, by, closes_at="", target=""):
    item = {"PK": "POLL", "SK": poll_id, "options": options, "closes": closes, "createdAt": now_iso(), "by": by}
    if closes_at:
        item["closesAt"] = closes_at
    if target:
        item["target"] = target
    table().put_item(Item=item)
    return item


def polls():
    return sorted(_query_all(KeyConditionExpression=Key("PK").eq("POLL")), key=lambda p: p["createdAt"], reverse=True)


def get_poll(poll_id):
    return table().get_item(Key={"PK": "POLL", "SK": poll_id}).get("Item")


def delete_poll(poll_id):
    table().delete_item(Key={"PK": "POLL", "SK": poll_id})


def vote(poll_id, sub, slug):
    table().put_item(Item={"PK": f"VOTE#{poll_id}", "SK": sub, "slug": slug, "at": now_iso()})


def votes(poll_id):
    return {it["SK"]: it["slug"] for it in _query_all(KeyConditionExpression=Key("PK").eq(f"VOTE#{poll_id}"))}


# ---------------- one-line reviews (on the rating item) ----------------

def set_review(sub, slug, text):
    key = {"PK": f"MEMBER#{sub}", "SK": f"RATING#{slug}"}
    if text:
        table().update_item(Key=key, UpdateExpression="SET review = :r, reviewAt = :a REMOVE #h", ExpressionAttributeNames={"#h": "hidden"},
                            ExpressionAttributeValues={":r": text, ":a": now_iso()}, ConditionExpression="attribute_exists(PK)")
    else:
        table().update_item(Key=key, UpdateExpression="REMOVE review, reviewAt, #h", ExpressionAttributeNames={"#h": "hidden"},
                            ConditionExpression="attribute_exists(PK)")


def film_reviews(slug):
    """Rating items with a review for one film (GSI1 RATINGS, SK prefix '<slug>#')."""
    items = _query_all(IndexName="GSI1", KeyConditionExpression=Key("GSI1PK").eq("RATINGS") & Key("GSI1SK").begins_with(f"{slug}#"))
    return [it for it in items if it.get("review")]


def hide_review(sub, slug, hidden):
    key = {"PK": f"MEMBER#{sub}", "SK": f"RATING#{slug}"}
    if hidden:
        table().update_item(Key=key, UpdateExpression="SET #h = :h", ExpressionAttributeNames={"#h": "hidden"},
                            ExpressionAttributeValues={":h": True}, ConditionExpression="attribute_exists(review)")
    else:
        table().update_item(Key=key, UpdateExpression="REMOVE #h", ExpressionAttributeNames={"#h": "hidden"},
                            ConditionExpression="attribute_exists(review)")


def my_reviews(sub):
    items = _query_all(KeyConditionExpression=Key("PK").eq(f"MEMBER#{sub}") & Key("SK").begins_with("RATING#"))
    return {it["SK"][7:]: {"text": it["review"], "hidden": bool(it.get("hidden"))} for it in items if it.get("review")}


# ---------------- film discussion board ----------------

def discussion_posts(slug):
    return _query_all(KeyConditionExpression=Key("PK").eq(f"DISCUSS#{slug}") & Key("SK").begins_with("POST#"))


def discussion_post(slug, pid):
    return table().get_item(Key={"PK": f"DISCUSS#{slug}", "SK": f"POST#{pid}"}).get("Item")


def add_discussion_post(slug, sub, text, parent, by_admin):
    at = now_iso()
    pid = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f") + "-" + os.urandom(3).hex()
    item = {"PK": f"DISCUSS#{slug}", "SK": f"POST#{pid}", "id": pid, "slug": slug, "sub": sub, "text": text,
            "parent": parent or "", "at": at, "byAdmin": bool(by_admin),
            "GSI1PK": "DISCUSSIONS", "GSI1SK": f"{at}#{slug}#{pid}"}
    table().put_item(Item=item)
    return item


def update_discussion_post(slug, pid, **fields):
    names, vals, sets, removes = {}, {}, [], []
    for i, (k, v) in enumerate(fields.items()):
        names[f"#f{i}"] = k
        if v is None:
            removes.append(f"#f{i}")
        else:
            vals[f":v{i}"] = v
            sets.append(f"#f{i} = :v{i}")
    expr = (("SET " + ", ".join(sets)) if sets else "") + ((" REMOVE " + ", ".join(removes)) if removes else "")
    kw = {"Key": {"PK": f"DISCUSS#{slug}", "SK": f"POST#{pid}"}, "UpdateExpression": expr.strip(),
          "ExpressionAttributeNames": names, "ConditionExpression": "attribute_exists(PK)"}
    if vals:
        kw["ExpressionAttributeValues"] = vals
    table().update_item(**kw)


def delete_discussion_post(slug, pid):
    table().delete_item(Key={"PK": f"DISCUSS#{slug}", "SK": f"POST#{pid}"})


def latest_discussion_posts(limit=50):
    r = table().query(IndexName="GSI1", KeyConditionExpression=Key("GSI1PK").eq("DISCUSSIONS"), ScanIndexForward=False, Limit=limit)
    return r.get("Items", [])


def discussion_rate_take(sub, limit):
    """Counts one post in the member's current clock hour (UTC); False when `limit` were already posted this hour."""
    hour = datetime.now(timezone.utc).strftime("%Y%m%d%H")
    try:
        table().update_item(Key={"PK": f"MEMBER#{sub}", "SK": f"DISCUSSRATE#{hour}"}, UpdateExpression="ADD n :one",
                            ConditionExpression="attribute_not_exists(n) OR n < :lim",
                            ExpressionAttributeValues={":one": 1, ":lim": limit})
        return True
    except Exception as e:
        if _is_conditional_fail(e):
            return False
        raise


def profiles(subs):
    out, subs = {}, list(dict.fromkeys(subs))
    for i in range(0, len(subs), 100):
        req = {table().name: {"Keys": [{"PK": f"MEMBER#{s}", "SK": "PROFILE"} for s in subs[i:i + 100]]}}
        while req:
            r = _resource().batch_get_item(RequestItems=req)
            for it in r["Responses"].get(table().name, []):
                out[it["sub"]] = it
            req = r.get("UnprocessedKeys") or None
    return out


# ---------------- year recap sharing ----------------

def get_recap_share(sub, year):
    return table().get_item(Key={"PK": f"MEMBER#{sub}", "SK": f"RECAP#{year}"}).get("Item")


def set_recap_share(sub, year, public):
    import secrets
    it = get_recap_share(sub, year) or {"PK": f"MEMBER#{sub}", "SK": f"RECAP#{year}", "token": secrets.token_urlsafe(12),
                                        "sub": sub, "year": year}
    it.update(public=bool(public), GSI1PK=f"RECAPSHARE#{it['token']}", GSI1SK="RECAP", at=now_iso())
    table().put_item(Item=it)
    return it


def ensure_recap_share(sub, year):
    """The member's share token for that year's recap (created on first view). Visibility no longer has its own switch:
    a recap is public exactly when the profile isn't hidden (Chad, 2026-12-03). The old `public` flag is ignored."""
    it = get_recap_share(sub, year)
    if it:
        return it
    return set_recap_share(sub, year, True)


def set_recap_image(sub, year, key):
    table().update_item(Key={"PK": f"MEMBER#{sub}", "SK": f"RECAP#{year}"}, UpdateExpression="SET imageKey = :k",
                        ConditionExpression="attribute_exists(PK)", ExpressionAttributeValues={":k": key})


def recap_by_token(token):
    items = _query_all(IndexName="GSI1", KeyConditionExpression=Key("GSI1PK").eq(f"RECAPSHARE#{token}") & Key("GSI1SK").eq("RECAP"))
    return items[0] if items else None


# ---------------- order import ----------------

def orderlines_existing(pairs):
    """Set of (orderId, line) already imported, via BatchGetItem (100 keys per call)."""
    pairs = list(dict.fromkeys(pairs))
    found, name = set(), table().name
    for i in range(0, len(pairs), 100):
        req = {name: {"Keys": [{"PK": f"ORDERLINE#{o}#{l}", "SK": "META"} for o, l in pairs[i:i + 100]],
                      "ProjectionExpression": "PK"}}
        while req:
            r = _resource().batch_get_item(RequestItems=req)
            for it in r["Responses"].get(name, []):
                o, l = it["PK"][10:].rsplit("#", 1)
                found.add((o, int(l)))
            req = r.get("UnprocessedKeys") or None
    return found


_res = None


def _resource():
    global _res
    if getattr(_local, "res", None) is not None:
        return _local.res
    if _res is None:
        import boto3
        _res = boto3.resource("dynamodb")
    return _res


def write_import_block(writes, markers):
    """One import block. Credits / pending items / honor deletes are flushed FIRST, then the ORDERLINE markers,
    so a crash can leave a credit without its marker (re-import rewrites the same key: idempotent), never a marker
    without its credit. writes: [("put", item) | ("delete", key)]; markers: [(orderId, line, assigned)]."""
    with table().batch_writer(overwrite_by_pkeys=["PK", "SK"]) as w:
        for op, x in writes:
            w.put_item(Item=x) if op == "put" else w.delete_item(Key=x)
    ts = now_iso()
    with table().batch_writer(overwrite_by_pkeys=["PK", "SK"]) as w:
        for o, l, assigned in markers:
            w.put_item(Item={"PK": f"ORDERLINE#{o}#{l}", "SK": "META", "assigned": assigned, "at": ts})


def ticket_credit_item(sub, sid, order_id, line, qty, product):
    return _credit_item(sub, sid, "ticket", f"{order_id}#{line}", 1,
                        {"orderId": order_id, "line": line, "product": product, "tickets": int(qty)})


def pending_item(email, sid, order_id, line, n, product):
    return {"PK": f"PENDING#{email_key(email)}", "SK": f"CREDIT#{order_id}#{line}#{sid}", "screeningId": sid,
            "orderId": order_id, "line": line, "n": int(n), "product": product, "at": now_iso()}


def mark_orderline(order_id, line, assigned):
    """Idempotency marker. True if this order line was not imported before."""
    try:
        table().put_item(Item={"PK": f"ORDERLINE#{order_id}#{line}", "SK": "META", "assigned": assigned, "at": now_iso()},
                         ConditionExpression="attribute_not_exists(PK)")
        return True
    except Exception as e:
        if _is_conditional_fail(e):
            return False
        raise


def orderline_exists(order_id, line):
    return "Item" in table().get_item(Key={"PK": f"ORDERLINE#{order_id}#{line}", "SK": "META"})


def add_pending(email, sid, order_id, line, n, product):
    table().put_item(Item={"PK": f"PENDING#{email_key(email)}", "SK": f"CREDIT#{order_id}#{line}#{sid}", "screeningId": sid,
                           "orderId": order_id, "line": line, "n": int(n), "product": product, "at": now_iso()})


def claim_pending(sub, email):
    """Held ticket credits for this address (exact, then Gmail-normalised: guest Stripe purchases are held under
    email_key) move to the member."""
    items = []
    for e in dict.fromkeys([email, email_key(email)]):
        items += _query_all(KeyConditionExpression=Key("PK").eq(f"PENDING#{e}"))
    for it in items:
        if it["SK"].startswith("RATING#"):  # morning-after rating given before the account existed (kcs.morning)
            slug = it["SK"][7:]
            if slug not in my_ratings(sub):
                set_rating(sub, slug, int(it["h"]))
            table().delete_item(Key={"PK": it["PK"], "SK": it["SK"]})
            continue
        if it.get("ref"):  # Stripe guest purchase: same credit key as a member purchase (refunds find it)
            table().put_item(Item=_credit_item(sub, it["screeningId"], "ticket", it["ref"], 1,
                                               {"orderId": it["orderId"], "tickets": int(it.get("tickets", 1)), "product": "Stripe"}))
            unclaim_honor(sub, it["screeningId"])
            remove_claim_request(sub, it["screeningId"])
        else:
            add_ticket_credit(sub, it["screeningId"], it["orderId"], it["line"], it.get("n", 1), it.get("product", ""))
        table().delete_item(Key={"PK": it["PK"], "SK": it["SK"]})
    return len(items)


def pending_count():
    n, start = 0, None
    while True:
        kw = {"FilterExpression": Attr("PK").begins_with("PENDING#") & ~Attr("SK").begins_with("RATING#"), "Select": "COUNT"}
        if start:
            kw["ExclusiveStartKey"] = start
        r = table().scan(**kw)
        n += r.get("Count", 0)
        start = r.get("LastEvaluatedKey")
        if not start:
            return n


def product_map():
    return {it["SK"]: it.get("screeningId", "") for it in _query_all(KeyConditionExpression=Key("PK").eq("PRODUCTMAP"))}


def set_product_map(key, sid, by):
    if sid:
        table().put_item(Item={"PK": "PRODUCTMAP", "SK": key, "screeningId": sid, "by": by, "at": now_iso()})
    else:
        table().delete_item(Key={"PK": "PRODUCTMAP", "SK": key})


# ---------------- admins + config ----------------

def is_extra_admin(email):
    return "Item" in table().get_item(Key={"PK": "ADMINS", "SK": email})


def list_admins():
    return [it["SK"] for it in _query_all(KeyConditionExpression=Key("PK").eq("ADMINS"))]


def admins_on_board():
    """Admins (Admins list) whose "Show on leaderboard" is on. Admins are off the leaderboard by default."""
    return {it["SK"] for it in _query_all(KeyConditionExpression=Key("PK").eq("ADMINS")) if it.get("onBoard")}


def set_admin_board(email, on):
    table().update_item(Key={"PK": "ADMINS", "SK": email}, UpdateExpression="SET onBoard = :v",
                        ConditionExpression="attribute_exists(PK)", ExpressionAttributeValues={":v": bool(on)})


def admin_rows():
    """Extra admins (ADMINS items) with their flags: onBoard, orderMail ("Email me new orders"), replyTo (ticket support)."""
    return _query_all(KeyConditionExpression=Key("PK").eq("ADMINS"))


def set_admin_flag(email, field, on):
    """orderMail / replyTo on one admin row. replyTo is single: turning it on clears it on every other admin."""
    if field not in ("orderMail", "replyTo"):
        raise ValueError(field)
    if field == "replyTo" and on:
        for it in admin_rows():
            if it.get("replyTo") and it["SK"] != email:
                table().update_item(Key={"PK": "ADMINS", "SK": it["SK"]}, UpdateExpression="SET replyTo = :f",
                                    ExpressionAttributeValues={":f": False})
    table().update_item(Key={"PK": "ADMINS", "SK": email}, UpdateExpression=f"SET {field} = :v",
                        ConditionExpression="attribute_exists(PK)", ExpressionAttributeValues={":v": bool(on)})


def add_admin(email, by):
    table().put_item(Item={"PK": "ADMINS", "SK": email, "by": by, "at": now_iso()})


def remove_admin(email):
    table().delete_item(Key={"PK": "ADMINS", "SK": email})


def get_tiers():
    it = table().get_item(Key={"PK": "CONFIG", "SK": "BADGES"}).get("Item")
    if not it:
        return DEFAULT_TIERS
    return [{"min": int(t["min"]), "en": t["en"], "uk": t.get("uk", "")} for t in it["tiers"]]


def get_achievement_overrides():
    it = table().get_item(Key={"PK": "CONFIG", "SK": "ACHIEVEMENTS"}).get("Item")
    return (it or {}).get("overrides", {})


def put_achievement_overrides(overrides, by):
    table().put_item(Item={"PK": "CONFIG", "SK": "ACHIEVEMENTS", "overrides": overrides, "by": by, "at": now_iso()})


def set_profile_fields(sub, set_fields, remove_fields=()):
    names, values, sets = {}, {}, []
    for i, (k, v) in enumerate(set_fields.items()):
        names[f"#s{i}"] = k
        values[f":s{i}"] = v
        sets.append(f"#s{i} = :s{i}")
    rems = []
    for i, k in enumerate(remove_fields):
        names[f"#r{i}"] = k
        rems.append(f"#r{i}")
    expr = ("SET " + ", ".join(sets) if sets else "") + (" REMOVE " + ", ".join(rems) if rems else "")
    kw = {"Key": {"PK": f"MEMBER#{sub}", "SK": "PROFILE"}, "UpdateExpression": expr.strip(),
          "ExpressionAttributeNames": names, "ConditionExpression": "attribute_exists(PK)", "ReturnValues": "ALL_NEW"}
    if values:
        kw["ExpressionAttributeValues"] = values
    return table().update_item(**kw)["Attributes"]


def put_tiers(tiers, by):
    table().put_item(Item={"PK": "CONFIG", "SK": "BADGES", "tiers": tiers, "by": by, "at": now_iso()})
