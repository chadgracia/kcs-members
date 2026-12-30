"""KCS Members API (API Gateway HTTP API, payload 2.0).

Routes under /public/* are anonymous (GET only). Everything else arrives with a Cognito
id token already verified by the API Gateway JWT authorizer; claims are in the event.
"""
import base64
import csv
import hashlib
import io
import json
import os
import re
import time
import traceback
from datetime import datetime, timedelta, timezone

from kcs import achievements, activity, badges, bring, filmsearch, mailer, mailhtml, morning, newsletter, orders, photos, rsvp, screenings, screentest, store, stripe_api, tickets

MAX_NAME = 80
MAX_CSV = 5 * 1024 * 1024  # also the image limit (kcs/photos.py)
TELEGRAM_RE = re.compile(r"^[a-z][a-z0-9_]{4,31}$")  # Telegram usernames: 5-32 chars, start with a letter
TELEGRAM_LINK = re.compile(r"^(?:https?://)?(?:www\.)?(?:t\.me|telegram\.me|telegram\.dog)/(?:s/)?@?([^/?#\s]+)", re.I)


def normalize_telegram(v):
    """'@Name', 'name', 't.me/Name', 'https://t.me/name?x' -> 'name' (lowercase, no @). None if not a valid handle."""
    v = clean_text(v, 200)
    m = TELEGRAM_LINK.match(v)
    if m:
        v = m.group(1)
    v = v.strip().lstrip("@").lower()
    return v if TELEGRAM_RE.match(v) else None


def _parse_phone(v, region=None):
    import phonenumbers  # libphonenumber (phonenumberslite), bundled into the Lambda zip by the deploy
    v = clean_text(v, 40)
    if re.sub(r"[\s\-().]", "", v).startswith("00"):
        v = "+" + re.sub(r"[\s\-().]", "", v)[2:]
    try:
        return phonenumbers.parse(v, (region or "").upper() or None)
    except phonenumbers.NumberParseException:
        return None


def normalize_whatsapp(v, region=None):
    """Phone number (international '+...', '00...', or national digits with an ISO country code) -> E.164, only if
    libphonenumber says the number is valid for its country. None if invalid."""
    import phonenumbers
    n = _parse_phone(v, region)
    if n is None or not phonenumbers.is_valid_number(n):
        return None
    return phonenumbers.format_number(n, phonenumbers.PhoneNumberFormat.E164)


def whatsapp_view(v):
    """Stored value -> (display text, invalid flag). Valid numbers use the country's international format
    (+1 703-411-9506, +380 98 395 0448); invalid ones are shown raw and flagged for the admin / the member."""
    import phonenumbers
    if not v:
        return "", False
    n = _parse_phone(v)
    if n is None or not phonenumbers.is_valid_number(n):
        return v, True
    return phonenumbers.format_number(n, phonenumbers.PhoneNumberFormat.INTERNATIONAL), False


def whatsapp_fields(p):
    disp, bad = whatsapp_view(p.get("whatsapp", ""))
    return {"whatsapp": p.get("whatsapp", ""), "whatsappDisplay": disp, "whatsappInvalid": bad}


def contact_fields(body):
    """name / telegram / whatsapp from a request body (only the keys present). Returns (fields, error code or None)."""
    fields = {}
    if "name" in body:
        fields["name"] = clean_text(body.get("name"), MAX_NAME)
        if not fields["name"]:
            return fields, "name_required"  # display name is required (any name or nickname)
    if "telegram" in body:
        raw = clean_text(body.get("telegram"), 200)
        t = normalize_telegram(raw) if raw else ""
        if t is None:
            return fields, "bad_telegram"
        fields["telegram"] = t  # canonical: lowercase, no @ (shown as @name)
    if "whatsapp" in body:
        raw = clean_text(body.get("whatsapp"), 40)
        w = normalize_whatsapp(raw, body.get("whatsappCountry")) if raw else ""
        if w is None:
            return fields, "bad_whatsapp"
        fields["whatsapp"] = w  # admin-only, like email
    return fields, None


def show_telegram(v):
    """Stored canonical handle (legacy values may carry '@' / capitals) -> '@name' for display."""
    v = (v or "").strip().lstrip("@").lower()
    return "@" + v if v else ""
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class HttpError(Exception):
    def __init__(self, status, code):
        super().__init__(code)
        self.status, self.code = status, code


def resp(status, body):
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json", "cache-control": "no-store"},
        "body": json.dumps(body, default=str),
    }


def claims_of(event):
    return (((event.get("requestContext") or {}).get("authorizer") or {}).get("jwt") or {}).get("claims") or {}


def email_hash(email):
    return hashlib.sha256(email.strip().lower().encode()).hexdigest()


def bootstrap_hashes():
    return {h.strip() for h in os.environ.get("ADMIN_EMAIL_HASHES", "").split(",") if h.strip()}


def is_admin(email):
    if not email:
        return False
    if email_hash(email) in bootstrap_hashes():
        return True
    return store.is_extra_admin(email.strip().lower())


def clean_text(v, limit):
    v = "" if v is None else str(v)
    v = re.sub(r"[\x00-\x1f\x7f]", "", v).strip()
    return v[:limit]


def public_view(profile, admin):
    return {
        "email": profile.get("email", ""),
        "name": profile.get("name", ""),
        "telegram": show_telegram(profile.get("telegram")),
        **whatsapp_fields(profile),  # the member's own /me only; admins see it in admin views
        "createdAt": profile.get("createdAt", ""),
        "isAdmin": admin,
        "isOwner": admin and is_owner(profile),
        "avatar": photos.avatar_view(profile),
        "leaderboard": profile.get("leaderboard", True) is not False,
        "profileHidden": bool(profile.get("profileHidden")),
        "twinOptIn": bool(profile.get("twinOptIn")),
        "newsEmails": not profile.get("newsOff"),
        "newsletter": profile.get("newsletter") is True,  # weekly KCS newsletter (explicit opt-in only; kcs/newsletter.py)
        "newsletterStatus": nl_member_status(profile),
        "clubEmails": club_status(profile),  # ok | off | blocked (Chad 2026-12-12: club emails are part of membership)
        "bio": profile.get("bio", ""),
        "bioUk": profile.get("bioUk", ""),
        "favourites": list(profile.get("favourites") or []),
        "pid": public_id(profile.get("sub", "")),
    }


def summarize(credit_items, tiers):
    """Badge status + attended screenings (newest first). One credit per screening; manual items add n."""
    total, by_sid, manual = store.credit_total(credit_items), {}, []
    for c in credit_items:
        if not store.is_screening_credit(c):
            manual.append({"n": int(c.get("n", 1)), "note": c.get("note", ""), "at": c.get("at", "")})
            continue
        sid = c["screeningId"]
        if not store.counts_now(sid):
            continue  # ticket for an upcoming screening: held until the date passes
        e = by_sid.setdefault(sid, {"screeningId": sid, "sources": []})
        if c["source"] not in e["sources"]:
            e["sources"].append(c["source"])
    attended = []
    for sid, e in by_sid.items():
        s = screenings.get(sid) or {}
        e.update({"date": s.get("date", sid[:10]), "slug": s.get("slug", sid[11:]), "title": s.get("title", ""),
                  "venue": s.get("venue", ""), "special": s.get("event") == "special"})
        attended.append(e)
    attended.sort(key=lambda e: e["date"], reverse=True)
    out = badges.status(total, tiers)
    out.update({"attended": attended, "manual": manual})
    return out


def films_seen(summary, elsewhere):
    """Share of archive films seen: KCS attendance (any past screening) wins over 'seen elsewhere'."""
    archive = screenings.archive_slugs()
    kcs = {a["slug"] for a in summary["attended"]} & archive
    other = (set(elsewhere) & archive) - kcs
    total = len(archive)
    seen = len(kcs) + len(other)
    return {"seen": seen, "total": total, "kcs": len(kcs), "elsewhere": len(other),
            "pct": round(100 * seen / total) if total else 0}


def member_payload(sub, items=None):
    raw = store.credits(sub, True) if items is None else items
    items = [c for c in raw if not c.get("missed")]
    tiers = store.get_tiers()
    summary = summarize(items, tiers)
    summary["missed"] = store.missed_sids(raw)
    summary["seenElsewhere"] = store.seen_elsewhere(sub)
    summary["filmsSeen"] = films_seen(summary, summary["seenElsewhere"])
    summary["myRatings"] = store.my_ratings(sub)  # the member's own ratings only
    summary["myReviews"] = store.my_reviews(sub)
    summary["myWants"] = store.my_wants(sub)
    summary["voting"] = voting_status(sub, items)
    summary["suggesting"] = voting_status(sub, items, suggest_min())
    summary["pendingClaims"] = store.claim_requests(sub)
    summary["ticketHistory"] = any(c.get("source") == "ticket" for c in raw)
    past = screenings.past_screenings_by_slug()
    # hearted on Future Films, or voted for in a poll the film won (Tastemaker), since screened
    asked = sorted({w for w in (set(store.wanted_slugs_all(sub)) | poll_wins(sub)) if w in past})
    summary["askedFor"] = asked
    lb = {slug: screenings.film(slug).get("rating") for slug in summary["myRatings"]}
    contrarian = sum(1 for slug, r in summary["myRatings"].items() if lb.get(slug) and abs(float(r) - float(lb[slug])) >= 2)
    ach = achievements.compute([a["screeningId"] for a in summary["attended"]], store.get_achievement_overrides(),
                               {"ratings": len(summary["myRatings"]), "asked": len(asked), "flags": film_flags(),
                                "reviews": len(summary["myReviews"]), "contrarian": contrarian})
    return summary, ach, tiers


def body_csv(ctx):
    text = ctx["body"].get("csv")
    if not isinstance(text, str) or not text.strip():
        raise HttpError(400, "no_csv")
    if len(text) > MAX_CSV:
        raise HttpError(413, "csv_too_large")
    return text


def valid_sid(sid):
    return isinstance(sid, str) and screenings.get(sid) is not None


# ---------------- member handlers ----------------

def h_health(event, ctx):
    return resp(200, {"ok": True})


def h_me_get(event, ctx):
    c = ctx["claims"]
    profile, created = store.ensure_profile(c["sub"], c["email"], c.get("iat"))
    summary, ach, tiers = member_payload(c["sub"])
    if created:
        _board_cache.clear()
    # last visit (admin-only): at most one write per member per hour
    now = store.now_iso()
    if (profile.get("lastSeenAt") or "")[:13] != now[:13]:
        try:
            store.table().update_item(Key={"PK": f"MEMBER#{c['sub']}", "SK": "PROFILE"}, UpdateExpression="SET lastSeenAt = :t",
                                      ExpressionAttributeValues={":t": now})
        except Exception:  # noqa: BLE001 - never fail /me over this
            pass
    return resp(200, {"member": public_view(profile, ctx["admin"]), "created": created,
                      "credits": summary, "achievements": ach, "tiers": tiers})


def profile_fields(body):
    """Validated profile fields from a request body (only keys present). Shared by the member's own PUT /me and the
    admin edit, so both follow exactly the same rules. Returns (fields, error code or None)."""
    fields, err = contact_fields(body)
    if err:
        return fields, err
    for flag in ("profileHidden", "twinOptIn"):
        if flag in body:
            fields[flag] = body.get(flag) is True  # both default OFF
            _board_cache.clear()
            _twin_cache.clear()
    for k in ("bio", "bioUk"):  # "About me" (EN, optional UK): paragraphs kept, other whitespace collapsed
        if k in body:
            bio = clean_bio(body.get(k))
            if len(bio) > MAX_BIO:
                return fields, "bio_too_long"
            fields[k] = bio
    if "favourites" in body:
        favs = body.get("favourites")
        if not isinstance(favs, list) or len(favs) > 4 or len(set(favs)) != len(favs) \
                or not all(isinstance(x, str) and (screenings.has_film(x) or cand(x) or screenings.catalog_candidate(x)) for x in favs):
            return fields, "bad_favourites"
        fields["favourites"] = favs
    if "newsletter" in body:  # weekly KCS newsletter (our list on SES; applied in h_me_put)
        fields["newsletter"] = body.get("newsletter") is True
    if "newsEmails" in body:  # screening heads-ups + recap emails (default ON); ticket / RSVP emails are always sent
        fields["newsOff"] = body.get("newsEmails") is False
    if "leaderboard" in body:
        fields["leaderboard"] = body.get("leaderboard") is not False
        _board_cache.clear()  # opting out / in applies at once
    if "avatarPreset" in body:
        preset = body.get("avatarPreset")
        if preset not in photos.PRESETS:
            return fields, "bad_preset"
        fields["avatarPreset"] = preset
    return fields, None


def h_me_put(event, ctx):
    c = ctx["claims"]
    body = ctx["body"]
    fields, err = profile_fields(body)
    if err:
        return resp(400, {"error": err})
    if not fields:
        return resp(400, {"error": "nothing_to_update"})
    old, _ = store.ensure_profile(c["sub"], c["email"], c.get("iat"))
    if "avatarPreset" in fields and old.get("avatarKey"):
        profile = store.set_profile_fields(c["sub"], fields, ["avatarKey"])
        photos.delete_avatar(old["avatarKey"])
    else:
        profile = store.update_profile(c["sub"], fields)
    if "newsletter" in fields:
        newsletter_member_change(c["sub"], old, profile)
    return resp(200, {"member": public_view(profile, ctx["admin"])})


def h_me_avatar(event, ctx):
    """POST /me/avatar {image: base64 (square, resized in the browser)} or {clear: true} -> default illustrated avatar."""
    c = ctx["claims"]
    old, _ = store.ensure_profile(c["sub"], c["email"], c.get("iat"))
    if ctx["body"].get("clear"):
        profile = store.set_profile_fields(c["sub"], {}, ["avatarKey", "avatarPreset"])
    else:
        try:
            key = photos.put_avatar(c["sub"], ctx["body"].get("image"))
        except photos.BadImage as e:
            return resp(400, {"error": str(e)})
        profile = store.set_profile_fields(c["sub"], {"avatarKey": key}, ["avatarPreset"])
    photos.delete_avatar(old.get("avatarKey"))
    return resp(200, {"member": public_view(profile, ctx["admin"])})


def h_seen(event, ctx):
    """POST /me/seen {slug, seen: bool}: 'seen elsewhere' (outside KCS). Never a credit."""
    c = ctx["claims"]
    slug = ctx["body"].get("slug")
    if not isinstance(slug, str) or not screenings.has_film(slug):
        return resp(400, {"error": "bad_film"})
    store.ensure_profile(c["sub"], c["email"], c.get("iat"))
    store.set_seen_elsewhere(c["sub"], slug, ctx["body"].get("seen", True) is not False)
    summary, ach, _ = member_payload(c["sub"])
    return resp(200, {"credits": summary, "achievements": ach})


def h_rating(event, ctx):
    """POST /me/rating {slug, rating: 0.5..5 in half steps, or null to remove}. Only for films the member has a KCS
    credit for (ticket, 'I was there', admin) on a past screening; 'seen elsewhere' does not qualify."""
    c = ctx["claims"]
    slug, val = ctx["body"].get("slug"), ctx["body"].get("rating")
    if not isinstance(slug, str) or not screenings.has_film(slug):
        return resp(400, {"error": "bad_film"})
    halves = 0
    if val is not None:
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not 0.5 <= val <= 5 or (val * 2) % 1:
            return resp(400, {"error": "bad_rating"})
        halves = int(val * 2)
    store.ensure_profile(c["sub"], c["email"], c.get("iat"))
    summary, _, _ = member_payload(c["sub"])
    if halves and slug not in {a["slug"] for a in summary["attended"]}:
        return resp(403, {"error": "not_attended"})
    store.set_rating(c["sub"], slug, halves)
    _twin_cache.clear()
    _ratings_cache["data"] = None  # this container serves the new average at once; others within 60 s
    summary, ach, _ = member_payload(c["sub"])
    return resp(200, {"credits": summary, "achievements": ach})


_ratings_cache = {"at": 0, "data": None}


def h_public_ratings(event, ctx):
    """GET /public/ratings: members' average per film, only with 3+ ratings. Individual ratings stay private."""
    if _ratings_cache["data"] is None or time.monotonic() - _ratings_cache["at"] > 60:
        _ratings_cache.update(at=time.monotonic(), data=store.rating_averages(3))
    return resp(200, {"ratings": _ratings_cache["data"]})


# ---------------- (A) linked emails ----------------

# ---------------- leaderboard ----------------

_board_cache = {}


def leaderboard_rows(period):
    """Ranked members by credited screenings (all-time or this calendar year in Kyiv). Excludes admins (Chad hosts every
    screening), members who opted out, and members with 0. Ties share a rank (1, 1, 3). Cached 60 s per period."""
    c = _board_cache.get(period)
    if c and time.monotonic() - c[0] < 60:
        return c[1]
    year = screenings.today_kyiv()[:4]
    tiers = store.get_tiers()
    rows = []
    on_board = store.admins_on_board()  # admins are off unless "Show on leaderboard" is on (Admin -> Admins)
    for sub, e in store.members_with_credits().items():
        p = e["profile"]
        em = (p.get("email") or "").strip().lower()
        if p.get("leaderboard", True) is False or (is_admin(em) and em not in on_board):
            continue
        items = e["items"]
        if period == "year":
            items = [x for x in items if store.is_screening_credit(x) and (screenings.get(x["screeningId"]) or {}).get("date", "")[:4] == year]
        n = store.screenings_attended(items)
        if n:
            rows.append({"sub": sub, "n": n, "name": (p.get("name") or "").strip() or None, "avatar": photos.avatar_view(p),
                         "pid": None if p.get("profileHidden") else public_id(sub), "pidAll": public_id(sub),
                         "tier": badges.status(store.credit_total(e["items"]), tiers)["tier"]})
    rows.sort(key=lambda r: (-r["n"], (r["name"] or "~").lower()))
    rank, prev = 0, None
    for i, r in enumerate(rows, start=1):
        if r["n"] != prev:
            rank, prev = i, r["n"]
        r["rank"] = rank
    _board_cache[period] = (time.monotonic(), rows)
    return rows


def h_leaderboard(event, ctx):
    """GET /me/leaderboard?period=all|year: top 10 (rank, avatar, first name + last initial, tier, count; never email or
    Telegram) + the viewer's own row if they're ranked but outside the top 10. Admins also get photo + internalName."""
    period = "year" if (event.get("queryStringParameters") or {}).get("period") == "year" else "all"
    rows = leaderboard_rows(period)
    me = ctx["claims"]["sub"]
    seen_by_admin = admin_faces(ctx, [r["sub"] for r in rows[:10]])
    pub = lambda r: {"rank": r["rank"], "name": r["name"], "avatar": r["avatar"], "tier": r["tier"], "n": r["n"], "me": r["sub"] == me,
                     "pid": r["pidAll"] if ctx["admin"] else r["pid"], **seen_by_admin.get(r["sub"], {})}
    top = [pub(r) for r in rows[:10]]
    mine = next((pub(r) for r in rows if r["sub"] == me), None)
    outside = mine if mine and not any(t["me"] for t in top) else None
    return resp(200, {"period": period, "top": top, "me": outside, "ranked": mine is not None, "total": len(rows)})


# ---------------- member profiles (opt-in, signed-in members only) ----------------

MAX_BIO = 600


def clean_bio(v):
    v = (v if isinstance(v, str) else "").replace("\r\n", "\n")
    lines = [clean_text(re.sub(r"[ \t\f\v]+", " ", x), MAX_BIO + 1).strip() for x in v.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
MAX_ADMIN_NOTES = 4000


def public_id(sub):
    """Opaque id for /member/<pid> (never the Cognito sub)."""
    return hashlib.sha256(f"kcs-member|{sub}".encode()).hexdigest()[:12] if sub else ""


_pid_cache = {"at": -1e9, "data": None}


def sub_for_pid(pid):
    if _pid_cache["data"] is None or pid not in _pid_cache["data"] or time.monotonic() - _pid_cache["at"] > 60:
        subs, kw = [], {"FilterExpression": store.Attr("SK").eq("PROFILE"), "ProjectionExpression": "#s", "ExpressionAttributeNames": {"#s": "sub"}}
        while True:
            r = store.table().scan(**kw)
            subs += [it["sub"] for it in r["Items"]]
            if "LastEvaluatedKey" not in r:
                break
            kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
        _pid_cache.update(at=time.monotonic(), data={public_id(s): s for s in subs})
    return _pid_cache["data"].get(pid)


# ---------------- "Hosted by" (TKCONF host = name shown; hostSub = linked member account, optional) ----------------

def host_index():
    """{sid: {"name", "sub"}} for every public screening with a host (past and upcoming)."""
    return {sid: {"name": c["host"], "sub": c.get("hostSub", "")} for sid, c in tickets.all_confs().items()
            if c.get("host") and tickets.sellable(sid)}


def host_screenings(sub, idx=None):
    """Screenings this member hosted / will host, newest first: [{id, slug, title, date}]."""
    out = []
    for sid, h in (host_index() if idx is None else idx).items():
        if h["sub"] == sub:
            sc = screenings.get(sid) or {}
            out.append({"id": sid, "slug": sc.get("slug", ""), "title": sc.get("title", ""), "date": sc.get("date", sid[:10])})
    return sorted(out, key=lambda x: x["id"], reverse=True)


def host_link(sid, conf=None):
    """Public profile path of the screening's linked host, or ""."""
    sub = (conf or ticket_conf(sid)).get("hostSub", "")
    return f"/member/{public_id(sub)}" if sub else ""


def h_host_sales(event, ctx):
    """GET /me/host-sales?sid=: for the member linked as this screening's host (and admins): how many tickets are sold and to
    whom (Chad 2026-12-28). Names only: never email, phone, Telegram, amounts, order codes or the admin-only internal name.
    Someone who released their ticket ("I can't come") is listed apart and not counted."""
    sid = (event.get("queryStringParameters") or {}).get("sid", "")
    if not valid_sid(sid) or not tickets.sellable(sid):
        return resp(404, {"error": "not_found"})
    conf = ticket_conf(sid)
    if not ctx["admin"] and (not conf.get("hostSub") or conf["hostSub"] != ctx["claims"]["sub"]):
        return resp(403, {"error": "not_host"})
    orders_ = [o for o in tickets.orders(sid) if o.get("status", "paid") == "paid"]
    if stripe_api.status()["mode"] == "live":
        orders_ = [o for o in orders_ if o.get("mode") != "test"]
    moved = {o["SK"][5:] for o in orders_ if o["SK"].startswith("sqsp-")}  # Squarespace tickets already turned into orders
    lines = [it for it in imported_lines(sid) if str(it.get("orderId") or str(it["SK"]).split("#")[1]) not in moved]
    subs = [o.get("sub") for o in orders_] + [it["PK"][7:] for it in lines if it["PK"].startswith("MEMBER#")]
    profs = store.profiles([s for s in subs if s])
    people = {}

    def add(key, sub, name, qty, guests, at, released):
        p = profs.get(sub) or {}
        e = people.setdefault((key, released), {"name": "", "pid": None, "avatar": photos.avatar_view(p) if p else None, "qty": 0, "guests": [],
                                                "at": at, "released": released})
        e["name"] = e["name"] or name or (p.get("name") or "").strip()
        e["pid"] = public_id(sub) if p and not p.get("profileHidden") else None
        e["qty"] += qty
        e["guests"] += guests
        e["at"] = min(e["at"], at)

    for o in orders_:
        add(o.get("sub") or o["SK"], o.get("sub") or "", (o.get("buyerName") or "").strip(), int(o.get("qty", 1)),
            [g for g in o.get("guests") or [] if g], o.get("at", ""), bool(o.get("resale")))
    unnamed = 0
    for it in lines:
        n = int(it.get("tickets", it.get("n", 1)) or 1)
        if it["PK"].startswith("MEMBER#"):
            add(it["PK"][7:], it["PK"][7:], "", n, [], it.get("at", ""), False)
        else:
            unnamed += n  # bought on the old site by someone with no account: only an email address, not shown
    rows = sorted(people.values(), key=lambda e: (e["released"], e["name"].lower()))
    return resp(200, {"sid": sid, "sold": sum(e["qty"] for e in rows if not e["released"]) + unnamed, "capacity": conf.get("capacity"),
                      "unnamed": unnamed, "buyers": [{k: v for k, v in e.items() if k != "at"} for e in rows]})


def h_public_host(event, ctx):
    """GET /public/host?id=<pid>: the minimal host view (anyone, signed in or not; also for hidden profiles): name, photo /
    avatar, About me and the screenings they hosted. Only for members linked as host of at least one screening."""
    pid = str((event.get("queryStringParameters") or {}).get("id") or "")
    sub = sub_for_pid(pid) if re.match(r"^[0-9a-f]{12}$", pid) else None
    idx = host_index()
    hosted = host_screenings(sub, idx) if sub else []
    p = store.get_profile(sub) if hosted else None
    if not p:
        return resp(404, {"error": "not_found"})
    name = (p.get("name") or "").strip() or idx[hosted[0]["id"]]["name"]
    return resp(200, {"host": {"pid": pid, "name": name, "avatar": photos.avatar_view(p), "bio": p.get("bio", ""), "bioUk": p.get("bioUk", ""),
                               "hosted": hosted}})


def h_admin_member_search(event, ctx):
    """GET /admin/member-search?q=: up to 10 members whose display / internal name, email or Telegram contains q."""
    q = str((event.get("queryStringParameters") or {}).get("q") or "").strip().lower().lstrip("@")
    if len(q) < 2:
        return resp(200, {"members": []})
    out = []
    for sub, v in store.all_members_with_totals().items():
        p = v["profile"]
        hay = " ".join(str(p.get(k) or "") for k in ("name", "internalName", "email", "telegram")).lower()
        if q in hay:
            out.append({"sub": sub, "pid": public_id(sub), "name": p.get("name", ""), "internalName": p.get("internalName", ""),
                        "email": p.get("email", ""), "telegram": show_telegram(p.get("telegram")), "avatar": photos.avatar_view(p)})
    return resp(200, {"members": sorted(out, key=lambda x: (x["name"] or x["internalName"] or x["email"]).lower())[:10]})


def h_member_profile(event, ctx):
    """GET /me/member?id=<pid>: a member's profile (visible to signed-in members unless they chose "Hide my profile"; the
    owner can always see their own). Name,
    avatar, tier, screening count, earned badges, bio, favourite films, Future Films hearts. Never email, Telegram,
    internal name, ratings or attendance dates."""
    pid = str((event.get("queryStringParameters") or {}).get("id") or "")
    sub = sub_for_pid(pid) if re.match(r"^[0-9a-f]{12}$", pid) else None
    p = store.get_profile(sub) if sub else None
    own = bool(p) and sub == ctx["claims"]["sub"]
    if not p or (p.get("profileHidden") and not own and not ctx["admin"]):
        return resp(404, {"error": "not_found"})
    summary, ach, _ = member_payload(sub)
    idx = cand_index()
    out = {"profile": {
        "pid": pid, "own": own, "public": not p.get("profileHidden"), "name": (p.get("name") or "").strip() or None,
        "avatar": photos.avatar_view(p), "tier": summary.get("tier"), "screenings": summary["voting"]["have"],
        "badges": [{k: a[k] for k in ("id", "icon", "en", "uk", "desc_en", "desc_uk")} for a in ach["items"] if a["earned"]],
        "bio": p.get("bio", ""), "bioUk": p.get("bioUk", ""), "favourites": list(p.get("favourites") or []),
        # the owner's hearts are the Screen Test shortlist: other members aren't told which films are his
        "hearts": [w for w in summary["myWants"] if w in idx] if own or sub not in owner_subs() else [],
        "hosted": host_screenings(sub),
        # every credited (past) screening, newest first, one poster per film; slugs only (no dates, no venues)
        "films": list(dict.fromkeys(a["slug"] for a in summary["attended"])),
    }}
    return resp(200, out)


def member_rsvp_history(sub):
    out = []
    for sid, it in sorted(rsvp.mine(sub).items(), reverse=True):
        sc = screenings.get(sid) or {}
        out.append({"screeningId": sid, "date": sc.get("date", sid[:10]), "slug": sc.get("slug", ""), "title": sc.get("title", ""),
                    "status": it.get("status", "requested"), "guest": it.get("guest", ""), "guestDropped": it.get("guestDropped", ""),
                    "note": it.get("note", ""), "at": it.get("at", ""), "noShow": bool(it.get("noShow"))})
    return out


# ---------------- Cinema Twin (opt-in on both sides) ----------------

_twin_cache = {}
TWIN_MIN = 5


def twin_ratings():
    """{sub: {slug: rating}} for members who opted in to Cinema Twin (one GSI query + profile reads, cached 60 s)."""
    c = _twin_cache.get("r")
    if c and time.monotonic() - c[0] < 60:
        return c[1]
    per = {}
    for it in store._query_all(IndexName="GSI1", KeyConditionExpression=store.Key("GSI1PK").eq("RATINGS")):
        slug, sub = it["GSI1SK"].rsplit("#", 1)
        per.setdefault(sub, {})[slug] = int(it["h"]) / 2
    profs = store.profiles(list(per))
    data = {s: r for s, r in per.items() if (profs.get(s) or {}).get("twinOptIn")}
    _twin_cache["r"] = (time.monotonic(), data, profs)
    return data


def h_twins(event, ctx):
    """GET /me/twins: top 3 Cinema Twins (both opted in, >= 5 films rated by both). Agreement = 1 - mean |a-b| / 4.5.
    Returns film slugs only (never the twin's star values). Admins also get photo + internalName."""
    me = ctx["claims"]["sub"]
    p = store.get_profile(me) or {}
    mine_n = len(store.my_ratings(me))
    out = {"optedIn": bool(p.get("twinOptIn")), "rated": mine_n, "need": TWIN_MIN, "twins": [], "enough": True}
    if not out["optedIn"]:
        return resp(200, out)
    data = twin_ratings()
    profs = _twin_cache["r"][2]
    mine = store.my_ratings(me)
    qualified = [s for s, r in data.items() if len(r) >= TWIN_MIN]
    out["enough"] = len(set(qualified) | ({me} if mine_n >= TWIN_MIN else set())) >= 2
    if mine_n < TWIN_MIN or not out["enough"]:
        return resp(200, out)
    rows = []
    for sub, theirs in data.items():
        if sub == me:
            continue
        shared = [s for s in mine if s in theirs]
        if len(shared) < TWIN_MIN:
            continue
        diffs = sorted(((abs(mine[s] - theirs[s]), -(mine[s] + theirs[s]), s) for s in shared))
        score = round(100 * (1 - sum(d[0] for d in diffs) / len(diffs) / 4.5))
        tp = profs.get(sub) or {}
        worst = max(diffs, key=lambda d: (d[0], d[2]))
        rows.append({"sub": sub, "score": score, "shared": len(shared), "name": (tp.get("name") or "").strip() or None, "avatar": photos.avatar_view(tp),
                     "pid": None if tp.get("profileHidden") else public_id(sub),
                     "agree": [d[2] for d in diffs[:3]], "disagree": worst[2] if worst[0] > 0 else None})
    rows.sort(key=lambda r: (-r["score"], -r["shared"], (r["name"] or "~").lower()))
    faces = admin_faces(ctx, [r["sub"] for r in rows[:3]])
    out["twins"] = [{**{k: v for k, v in r.items() if k != "sub"}, **faces.get(r["sub"], {})} for r in rows[:3]]
    return resp(200, out)


# ---------------- badges page ----------------

_holders_cache = {"at": -1e9, "data": None}


def badge_holders():
    """How many members hold each achievement and each tier (all member profiles, the real achievement code). Cached 5 min."""
    if _holders_cache["data"] is None or time.monotonic() - _holders_cache["at"] > 300:
        tiers = store.get_tiers()
        ach_n, tier_n, members = {}, [0] * len(tiers), 0
        for sub in store.members_with_credits():
            members += 1
            summary, ach, _ = member_payload(sub)
            for a in ach["items"]:
                if a["earned"]:
                    ach_n[a["id"]] = ach_n.get(a["id"], 0) + 1
            if summary.get("tier"):
                i = next((i for i, tr in enumerate(tiers) if tr["min"] == summary["tier"]["min"]), None)
                if i is not None:
                    tier_n[i] += 1
        _holders_cache.update(at=time.monotonic(), data={"achievements": ach_n, "tiers": tier_n, "members": members})
    return _holders_cache["data"]


def h_badges(event, ctx):
    """GET /me/badges: every badge (admin names/descriptions) with holder counts and the viewer's own progress, plus the
    tier ladder. Counts only; never who holds what."""
    sub = ctx["claims"]["sub"]
    store.ensure_profile(sub, ctx["claims"]["email"])
    summary, ach, tiers = member_payload(sub)
    h = badge_holders()
    return resp(200, {
        "achievements": [dict(a, holders=h["achievements"].get(a["id"], 0)) for a in ach["items"]],
        "tiers": [dict(tr, holders=h["tiers"][i] if i < len(h["tiers"]) else 0) for i, tr in enumerate(tiers)],
        "myTier": summary.get("tier"), "myTotal": summary.get("total", 0), "members": h["members"],
    })


def h_admin_member_profile(event, ctx):
    """POST /admin/member/profile {sub, internalName}: admin-only internal name (who this person really is). Never
    overwrites the member's own display name; never shown to the member, on public pages or the leaderboard."""
    b = ctx["body"]
    sub = str(b.get("sub") or "")
    if not store.get_profile(sub):
        return resp(404, {"error": "no_member"})
    fields = {}
    if "internalName" in b:
        fields["internalName"] = clean_text(b.get("internalName"), MAX_NAME)
    if "adminNotes" in b:  # admin-only free text (autosaved from the admin member page)
        notes = str(b.get("adminNotes") or "").replace("\r\n", "\n")
        fields["adminNotes"] = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", notes)[:MAX_ADMIN_NOTES]
    if not fields:
        return resp(400, {"error": "nothing_to_update"})
    p = store.update_profile(sub, fields)
    return resp(200, {"member": {"sub": sub, "internalName": p.get("internalName", ""), "adminNotes": p.get("adminNotes", "")}})


EDITABLE = ("name", "email", "telegram", "whatsapp", "bio", "bioUk", "favourites", "profileHidden", "leaderboard", "twinOptIn", "avatarPreset", "newsEmails")


def _cognito():
    import boto3
    return boto3.client("cognito-idp")


def cognito_set_email(sub, old_email, new_email):
    """Change the member's Cognito sign-in email (verified, so the one-time code goes to the new address).
    Returns None or an error code. The pool uses email as the username attribute; the username is looked up by sub."""
    pool = os.environ.get("USER_POOL_ID", "")
    if not pool:
        return "no_user_pool"
    cg = _cognito()
    taken = cg.list_users(UserPoolId=pool, Filter=f'email = "{new_email}"', Limit=2).get("Users", [])
    if any(next((a["Value"] for a in u.get("Attributes", []) if a["Name"] == "sub"), "") != sub for u in taken):
        return "email_in_use"
    users = cg.list_users(UserPoolId=pool, Filter=f'sub = "{sub}"', Limit=1).get("Users", [])
    if not users:
        return "no_cognito_user"
    cg.admin_update_user_attributes(UserPoolId=pool, Username=users[0]["Username"],
                                    UserAttributes=[{"Name": "email", "Value": new_email}, {"Name": "email_verified", "Value": "true"}])
    return None


def _shown(field, v):
    if isinstance(v, bool):
        return "on" if v else "off"
    if field == "whatsapp":
        return whatsapp_view(v or "")[0]
    if field == "telegram":
        return show_telegram(v)
    if isinstance(v, list):
        return ", ".join(v)
    return v


def h_admin_member_edit(event, ctx):
    """POST /admin/member/edit {sub, name?, email?, telegram?, whatsapp?, whatsappCountry?, bio?, favourites?,
    profileHidden?, leaderboard?, twinOptIn?, avatarPreset?}: an admin fixes a member's profile. Same validation as the
    member's own Profile (profile_fields); every change is logged (who, when, field, old -> new)."""
    b = ctx["body"]
    sub = str(b.get("sub") or "")
    p = store.get_profile(sub)
    if not p:
        return resp(404, {"error": "no_member"})
    body = {k: b[k] for k in EDITABLE if k in b and k != "email"}
    if "whatsapp" in body and "whatsappCountry" in b:
        body["whatsappCountry"] = b["whatsappCountry"]
    fields, err = profile_fields(body)
    if err:
        return resp(400, {"error": err})
    defaults = {"leaderboard": True, "profileHidden": False, "twinOptIn": False, "whatsapp": "", "telegram": "", "bio": "", "bioUk": "", "favourites": []}
    cur = lambda k: p.get(k, defaults.get(k)) if p.get(k) is not None else defaults.get(k)
    changes = [(k, cur(k), v) for k, v in fields.items() if cur(k) != v]
    new_email = None
    if "email" in b:
        new_email = str(b.get("email") or "").strip().lower()
        if not EMAIL_RE.match(new_email) or len(new_email) > 254:
            return resp(400, {"error": "bad_email"})
        if new_email == p.get("email"):
            new_email = None
        else:
            owner = store.member_by_email(new_email)
            if owner and owner["sub"] != sub:
                return resp(409, {"error": "email_in_use"})
            try:
                cerr = cognito_set_email(sub, p.get("email", ""), new_email)
            except Exception as e:  # noqa: BLE001
                print("cognito email change failed:", type(e).__name__)
                cerr = "cognito_failed"
            if cerr:
                return resp(409 if cerr == "email_in_use" else 502, {"error": cerr})
    by = ctx["claims"]["email"]
    if fields:
        if "avatarPreset" in fields and p.get("avatarKey"):
            store.set_profile_fields(sub, fields, ["avatarKey"])
            photos.delete_avatar(p["avatarKey"])
        else:
            store.update_profile(sub, fields)
    if new_email:
        old_email = p.get("email", "")
        store.set_profile_email(sub, new_email)
        changes.append(("email", old_email, new_email))
        # keep matching ticket imports from the old address
        if old_email and store.link_email(sub, old_email, by) == "ok":
            changes.append(("linkedEmail", "", old_email))
    if changes:
        store.add_edit_log(sub, by, [(f, _shown(f, o), _shown(f, n)) for f, o, n in changes])
        _board_cache.clear()
        _twin_cache.clear()
        _pid_cache["data"] = None
    return resp(200, {"changed": [c[0] for c in changes]})


def h_admin_member_avatar(event, ctx):
    """POST /admin/member/avatar {sub, image} (upload, same checks as the member's own) or {sub, clear: true} (default)."""
    b = ctx["body"]
    sub = str(b.get("sub") or "")
    p = store.get_profile(sub)
    if not p:
        return resp(404, {"error": "no_member"})
    if b.get("clear"):
        store.set_profile_fields(sub, {}, ["avatarKey", "avatarPreset"])
        what = "reset to default"
    else:
        try:
            key = photos.put_avatar(sub, b.get("image"))
        except photos.BadImage as e:
            return resp(400, {"error": str(e)})
        store.set_profile_fields(sub, {"avatarKey": key}, ["avatarPreset"])
        what = "new upload"
    photos.delete_avatar(p.get("avatarKey"))
    store.add_edit_log(sub, ctx["claims"]["email"], [("avatar", "upload" if p.get("avatarKey") else p.get("avatarPreset") or "default", what)])
    _board_cache.clear()
    return resp(200, {"ok": True})


def h_admin_member_emails(event, ctx):
    """POST /admin/member/emails {sub, email, action: add|remove}: link another address to a member (ticket history and
    held credits for it attach to that member)."""
    b = ctx["body"]
    sub, email = str(b.get("sub") or ""), str(b.get("email") or "").strip().lower()
    p = store.get_profile(sub) if sub else None
    if not p:
        return resp(404, {"error": "no_member"})
    if not EMAIL_RE.match(email) or len(email) > 254:
        return resp(400, {"error": "bad_email"})
    if b.get("action") == "remove":
        store.unlink_email(sub, email)
    else:
        if email == p.get("email"):
            return resp(400, {"error": "same_email"})
        if store.link_email(sub, email, ctx["claims"]["email"]) == "in_use":
            return resp(409, {"error": "email_in_use"})
    return resp(200, {"emails": store.linked_emails(sub)})


# ---------------- (B/C) candidates + watchlist ----------------

_settings = None


def settings():
    """config/settings.json (bundled as settings.json): site rules, e.g. voteMinScreenings."""
    global _settings
    if _settings is None:
        path = os.environ.get("SETTINGS_PATH") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json")
        try:
            with open(path, encoding="utf-8") as f:
                _settings = json.load(f)
        except (OSError, ValueError):
            _settings = {}
    return _settings


def vote_min():
    return int(settings().get("voteMinScreenings", 1))


def suggest_min():
    """Attended screenings needed to suggest a film (it goes straight onto the Screen Test shortlist, so more than voting)."""
    return int(settings().get("suggestMinScreenings", 3))


_flag_cache = {"at": -1e9, "data": None}


def film_flags():
    """Admin overrides of silent / bw ({slug: {silent, bw}}), cached 60 s."""
    if _flag_cache["data"] is None or time.monotonic() - _flag_cache["at"] > 60:
        _flag_cache.update(at=time.monotonic(), data=store.film_flag_overrides())
    return _flag_cache["data"]


def h_public_flags(event, ctx):
    return resp(200, {"flags": film_flags()})


def h_admin_film_flags(event, ctx):
    """POST /admin/film-flags {slug, silent?, bw?}: override the silent / black-and-white flags for a screened film or a
    Future Films candidate (badges and the Future Films filters use them)."""
    b = ctx["body"]
    slug = str(b.get("slug") or "")
    if not (screenings.has_film(slug) or cand(slug)):
        return resp(404, {"error": "no_film"})
    fields = {k: bool(b[k]) for k in ("silent", "bw") if k in b}
    if not fields:
        return resp(400, {"error": "nothing_to_set"})
    store.set_film_flags(slug, fields, ctx["claims"]["email"])
    _flag_cache["data"] = None
    return resp(200, {"flags": film_flags().get(slug, {})})


_elig_cache = {"at": -1e9, "data": None}


def eligible_voters():
    """Subs with >= voteMinScreenings attended screenings (cached 60 s; refreshed when a member's own status changes)."""
    if _elig_cache["data"] is None or time.monotonic() - _elig_cache["at"] > 60:
        need = vote_min()
        _elig_cache.update(at=time.monotonic(), data={s for s, n in store.screening_counts().items() if n >= need})
    return _elig_cache["data"]


def voting_status(sub, items=None, need=None):
    have = store.screenings_attended(store.credits(sub) if items is None else items)
    need = vote_min() if need is None else need
    return {"have": have, "need": need, "eligible": have >= need}


def eligible_want_counts():
    """Heart counts. Chad 2026-12-28: only the owner ever sees them (a visible count sways the next vote)."""
    return store.want_counts(eligible_voters())


_owner_cache = {"at": -1e9, "data": None}


def owner_subs():
    """Member ids of the site owner (the bootstrap admin, by sign-in or linked email; NOT extra admins). Cached 10 min."""
    if _owner_cache["data"] is None or time.monotonic() - _owner_cache["at"] > 600:
        hashes, out = bootstrap_hashes(), set()
        kw = {"FilterExpression": store.Attr("SK").eq("PROFILE") | store.Attr("SK").begins_with("EMAIL#"),
              "ProjectionExpression": "PK, email"}
        while True:
            r = store.table().scan(**kw)
            for it in r.get("Items", []):
                if it["PK"].startswith("MEMBER#") and it.get("email") and email_hash(it["email"]) in hashes:
                    out.add(it["PK"].split("#", 1)[1])
            if "LastEvaluatedKey" not in r:
                break
            kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
        _owner_cache.update(at=time.monotonic(), data=out)
    return _owner_cache["data"]


def is_owner(claims):
    return email_hash(claims.get("email") or "") in bootstrap_hashes() or claims.get("sub") in owner_subs()


# ---------------- Screen Test (kcs/screentest.py) ----------------

def screen_test_pool():
    """The shortlist, {slug: [reasons]}: films the owner hearted, members' suggestions, and films with 3+ other members'
    hearts. Not films already confirmed, nor new ones still waiting for their poster (they join after the next deploy)."""
    owner, elig, idx = owner_subs(), eligible_voters(), cand_index()
    ov = _cand_cache.get("overrides") or {}
    mine, others = set(), {}
    for it in store._query_all(IndexName="GSI1", KeyConditionExpression=store.Key("GSI1PK").eq("WANTS")):
        slug, sub = it["GSI1SK"].rsplit("#", 1)
        if sub in owner:
            mine.add(slug)
        elif sub in elig:
            others[slug] = others.get(slug, 0) + 1
    out = {}
    for slug, f in idx.items():
        if f.get("confirmed") or not screenings.catalog_candidate(slug):
            continue
        why = (["owner"] if slug in mine else []) + (["member"] if (ov.get(slug) or {}).get("source") == "member" else []) \
            + (["hearts"] if others.get(slug, 0) >= screentest.MIN_HEARTS else [])
        if why:
            out[slug] = why
    return out


def h_screen_test(event, ctx):
    """GET /me/screen-test: the member's ten films for today (Kyiv), dealt once a day, with their own answers. Never counts,
    never who suggested or hearted a film. A film is not dealt again once answered, nor to the member who suggested it."""
    c = ctx["claims"]
    sub, day = c["sub"], screenings.today_kyiv()
    st, owner = voting_status(sub), is_owner(c)
    out = {"voting": st, "owner": owner, "films": [], "answers": {}, "finished": False}
    if not st["eligible"]:
        return resp(200, out)
    pool, answers = screen_test_pool(), screentest.mine(sub)
    slugs = screentest.dealt(sub, day)
    if slugs is None:
        ov = _cand_cache.get("overrides") or {}
        left = [s for s in pool if s not in answers and (ov.get(s) or {}).get("addedBySub") != sub]
        n = {s: t[1] for s, t in screentest.tally(screentest.answers_all(), eligible_voters() - owner_subs()).items()}
        slugs = screentest.pick(left, n)
        if slugs:  # nothing left: don't save an empty day, a new suggestion may arrive
            slugs = screentest.deal(sub, day, slugs)
    out["finished"] = not slugs and bool(pool)
    out["films"] = [s for s in slugs if cand(s)]
    out["answers"] = {s: answers[s] for s in out["films"] if s in answers}
    return resp(200, out)


def h_screen_test_answer(event, ctx):
    """POST /me/screen-test {slug, want: true | false | null}: only for a film dealt to this member today or yesterday (a page
    left open over midnight), so nobody can look a film up and vote for it. null takes the answer back."""
    c, b = ctx["claims"], ctx["body"]
    st = voting_status(c["sub"])
    if not st["eligible"]:
        return not_eligible(st)
    want, slug = b.get("want"), b.get("slug")
    if want not in (True, False, None) or isinstance(want, int) and not isinstance(want, bool) or not isinstance(slug, str):
        return resp(400, {"error": "bad_answer"})
    today = screenings.today_kyiv()
    days = (today, (datetime.fromisoformat(today) - timedelta(days=1)).strftime("%Y-%m-%d"))
    if not any(slug in (screentest.dealt(c["sub"], d) or []) for d in days):
        return resp(409, {"error": "not_dealt"})
    if not cand(slug):
        return resp(400, {"error": "not_candidate"})
    screentest.answer(c["sub"], slug, want)
    return resp(200, {"slug": slug, "want": want})


def screen_test_ranking():
    """Owner only: the shortlist by share of yes. Counted: eligible members except the owner, whose hearts pick the list."""
    pool = screen_test_pool()
    t = screentest.tally(screentest.answers_all(), eligible_voters() - owner_subs())
    idx = cand_index()
    rows = [{"slug": s, "title": idx[s].get("title", s), "year": idx[s].get("year"), "yes": t.get(s, [0, 0])[0], "n": t.get(s, [0, 0])[1],
             "ranked": t.get(s, [0, 0])[1] >= screentest.MIN_ANSWERS, "why": why} for s, why in pool.items()]
    rows.sort(key=lambda r: (not r["ranked"], -(r["yes"] / r["n"] if r["n"] else 0) if r["ranked"] else -r["n"], -r["n"], r["title"].lower()))
    return {"films": rows, "min": screentest.MIN_ANSWERS}


_cand_cache = {"at": -1e9, "data": None}


def cand_index():
    """Live Future Films list: bundled catalog candidates + admin overrides (added / removed / confirmed), minus
    anything that has a screening. Cached 30 s per container."""
    if _cand_cache["data"] is None or time.monotonic() - _cand_cache["at"] > 30:
        ov = store.candidate_overrides()
        screened = screenings.screened_slugs()
        out = {}
        for slug, f in screenings.catalog()["candidates"].items():
            o = ov.get(slug) or {}
            if not o.get("removed") and slug not in screened:
                out[slug] = dict(f, confirmed=bool(o.get("confirmed") or f.get("confirmed")))
        for slug, o in ov.items():
            if o.get("added") and not o.get("removed") and not o.get("pending") and slug not in out and slug not in screened:
                out[slug] = {"slug": slug, "title": o.get("title") or slug, "year": int(o["year"]) if o.get("year") else None, "added": True,
                             "confirmed": bool(o.get("confirmed"))}
        _cand_cache.update(at=time.monotonic(), data=out, overrides=ov)
    return _cand_cache["data"]


def cand(slug):
    return cand_index().get(slug)


def h_public_future(event, ctx):
    """GET /public/future: what the static web/candidates.json can't know: admin overrides. No heart counts (Chad
    2026-12-28); `shortlist` = how many films are in the Screen Test."""
    idx = cand_index()
    ov = _cand_cache.get("overrides") or {}
    return resp(200, {
        "shortlist": len(screen_test_pool()),
        "voteMinScreenings": vote_min(),
        "memberFilmMinRating": member_film_rules()[0], "memberFilmsPerWeek": member_film_rules()[1],
        "flags": {k: v for k, v in film_flags().items() if k in idx},
        "removed": sorted(s for s, o in ov.items() if o.get("removed")),
        "confirmed": sorted(s for s, f in idx.items() if f.get("confirmed")),
        "added": [{"slug": s, "title": f["title"], "year": f.get("year")} for s, f in idx.items() if f.get("added")],
    })


LB_URL = re.compile(r"^(?:https?://)?(?:www\.)?letterboxd\.com/(?:[^/]+/)?film/([a-z0-9][a-z0-9-]{0,120})/?(?:[?#].*)?$", re.I)


def letterboxd_info(slug):
    """Best effort: {title, year, rating} from the Letterboxd page (og:title "Title (1999)", ld+json aggregateRating;
    rating None when the film has no rating yet). None when the page can't be reached or read (blocked, challenge page)."""
    import urllib.request
    try:
        req = urllib.request.Request(f"https://letterboxd.com/film/{slug}/", headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml", "Accept-Language": "en-US,en;q=0.9"})
        with urllib.request.urlopen(req, timeout=5) as r:
            html = r.read(400000).decode("utf-8", "replace")
    except Exception as e:
        print(f"letterboxd lookup failed for {slug}: {type(e).__name__}")
        return None
    return parse_letterboxd(html)


def parse_letterboxd(html):
    import html as h
    m = re.search(r'<meta property="og:title" content="([^"]+)"', html)
    if not m:
        return None  # not a film page (e.g. a challenge page)
    t = h.unescape(m.group(1))
    ym = re.match(r"^(.*) \((\d{4})\)$", t)
    title, year = (ym.group(1), int(ym.group(2))) if ym else (t, None)
    rating = None
    for raw in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        try:
            ld = json.loads(re.sub(r"/\*.*?\*/", "", raw, flags=re.S).strip())
        except ValueError:
            continue
        v = ((ld or {}).get("aggregateRating") or {}).get("ratingValue") if isinstance(ld, dict) else None
        if v is not None:
            rating = round(float(v), 2)
            break
    return {"title": title, "year": year, "rating": rating}


def letterboxd_title(slug):
    """Best effort: (title, year) from the Letterboxd page; None if unreachable."""
    got = letterboxd_info(slug)
    return (got["title"], got["year"]) if got else None


def h_admin_candidate_add(event, ctx):
    """POST /admin/candidates/add {url}: add a film to Future Films by its Letterboxd URL. Poster, director etc. arrive
    with the next deploy (it enriches newly added slugs)."""
    m = LB_URL.match(str(ctx["body"].get("url") or "").strip())
    if not m:
        return resp(400, {"error": "bad_url"})
    slug = m.group(1).lower()
    if slug in screenings.screened_slugs():
        return resp(409, {"error": "already_screened"})
    got = letterboxd_title(slug) if not screenings.catalog_candidate(slug) else None
    title, year = got if got else (slug.replace("-", " ").title(), None)
    store.set_candidate_override(slug, {"added": True, "removed": None, "title": title, "year": year}, ctx["claims"]["email"])
    _cand_cache["data"] = None
    return resp(200, {"slug": slug, "title": title, "year": year})


def h_admin_candidate_set(event, ctx):
    """POST /admin/candidates/set {slug, removed?, confirmed?}: remove a film from Future Films (or restore it), or
    mark it confirmed (coming up, not yet on sale)."""
    b = ctx["body"]
    slug = str(b.get("slug") or "")
    if not (screenings.catalog_candidate(slug) or (store.candidate_overrides().get(slug) or {}).get("added")):
        return resp(404, {"error": "not_candidate"})
    fields = {}
    if "removed" in b:
        fields["removed"] = bool(b["removed"])
        if b["removed"]:
            fields["confirmed"] = None
            fields["pending"] = None
        else:
            fields["rejected"] = None
            fields["pending"] = None
    if "confirmed" in b:
        fields["confirmed"] = bool(b["confirmed"])
    store.set_candidate_override(slug, fields, ctx["claims"]["email"])
    _cand_cache["data"] = None
    return resp(200, {"ok": True, "candidate": cand(slug)})


def member_film_rules():
    return float(settings().get("memberFilmMinRating", 3.5)), int(settings().get("memberFilmsPerWeek", 3))


def h_member_candidate_add(event, ctx):
    """POST /me/candidates/add {url}: a member adds a film to Future Films by its Letterboxd URL (Chad 2026-12-14).
    Members with suggestMinScreenings only; settings memberFilmsPerWeek (3) per rolling 7 days; the Letterboxd rating must
    be >= memberFilmMinRating (3.5). Rating known now -> live at once (or refused). Letterboxd unreachable from the
    Lambda -> saved as `pending` (hidden); the nightly deploy checks the rating from GitHub's runner
    (scripts/resolve_member_films.py) and shows or rejects it. Films an admin removed can't be added again. No email."""
    c = ctx["claims"]
    store.ensure_profile(c["sub"], c["email"], c.get("iat"))
    st = voting_status(c["sub"], need=suggest_min())
    if not st["eligible"]:
        return not_eligible(st)
    raw = str(ctx["body"].get("url") or "").strip()
    m = LB_URL.match(raw)
    if m:
        slug = m.group(1).lower()
    elif filmsearch.BOXD.match(raw):
        slug = filmsearch.resolve_boxd(raw)  # the Letterboxd app's Share link
        if not slug:
            return resp(400, {"error": "short_link_failed"})
    else:
        return resp(400, {"error": "bad_url"})
    if slug in screenings.screened_slugs():
        return resp(409, {"error": "already_screened"})
    o = store.candidate_overrides().get(slug) or {}
    if o.get("pending"):
        return resp(409, {"error": "already_pending"})
    if cand(slug):
        return resp(409, {"error": "already_listed"})
    if o.get("removed"):
        if o.get("rejected") in ("low_rating", "no_rating"):
            return resp(422, {"error": o["rejected"], "rating": float(o["rating"]) if o.get("rating") else None,
                              "min": member_film_rules()[0]})
        if o.get("rejected") != "lookup_failed":
            return resp(409, {"error": "not_allowed"})
    min_rating, per_week = member_film_rules()
    since = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%S")
    if len(store.member_film_adds_since(c["sub"], since)) >= per_week:
        return resp(429, {"error": "weekly_limit", "limit": per_week})
    got = letterboxd_info(slug)
    fields = {"added": True, "removed": None, "rejected": None, "source": "member", "addedBySub": c["sub"],
              "addedAt": store.now_iso()}
    if got and got.get("rating") is None:
        return resp(422, {"error": "no_rating", "min": min_rating})
    if got and got["rating"] < min_rating:
        return resp(422, {"error": "low_rating", "rating": got["rating"], "min": min_rating})
    title, year = (got["title"], got["year"]) if got else (slug.replace("-", " ").title(), None)
    fields.update(title=title, year=year, rating=f"{got['rating']:.2f}" if got else None, pending=None if got else True)
    store.set_candidate_override(slug, fields, c["email"])
    store.record_member_film_add(c["sub"], slug)
    _cand_cache["data"] = None
    return resp(200, {"slug": slug, "title": title, "year": year, "pending": not got,
                      "rating": got["rating"] if got else None})


def film_status(slug, ov=None):
    """For the title search: ok | screened | listed | pending | unavailable (an admin removed it) | low_rating | no_rating."""
    if slug in screenings.screened_slugs():
        return "screened"
    o = (ov if ov is not None else store.candidate_overrides()).get(slug) or {}
    if o.get("pending"):
        return "pending"
    if cand(slug):
        return "listed"
    if o.get("removed"):
        return o["rejected"] if o.get("rejected") in ("low_rating", "no_rating") else "ok" if o.get("rejected") else "unavailable"
    return "ok"


def h_film_search(event, ctx):
    """GET /me/film-search?q=: films by title from Wikidata (which stores each film's Letterboxd ID), each with its
    Future Films status, so a member on a phone can suggest a film without a Letterboxd link. Signed-in only."""
    q = str((event.get("queryStringParameters") or {}).get("q") or "").strip()
    if len(q) < 2:
        return resp(400, {"error": "query_too_short"})
    try:
        found = filmsearch.search(q)
    except Exception as e:
        print(f"film search failed: {type(e).__name__}")
        return resp(503, {"error": "search_failed"})
    ov = store.candidate_overrides()
    return resp(200, {"results": [dict(f, status=film_status(f["slug"], ov)) for f in found]})


def member_suggestions():
    """Member-added Future Films overrides, newest first (admin view + credits)."""
    ov = store.candidate_overrides()
    return sorted(((s, o) for s, o in ov.items() if o.get("source") == "member"), key=lambda x: x[1].get("addedAt", ""), reverse=True)


def h_future_credits(event, ctx):
    """GET /me/future-credits: {slug: {name, pid}} = who suggested each member-added film that is on Future Films now.
    Signed-in only (like profiles); hidden profiles -> no name, no link."""
    idx = cand_index()
    rows = [(s, o) for s, o in member_suggestions() if s in idx]
    profs = store.profiles([o["addedBySub"] for _, o in rows if o.get("addedBySub")])
    out = {}
    for s, o in rows:
        p = profs.get(o.get("addedBySub")) or {}
        hidden = bool(p.get("profileHidden"))
        out[s] = {"name": None if hidden else ((p.get("name") or "").strip() or None),
                  "pid": None if hidden or not o.get("addedBySub") else public_id(o["addedBySub"])}
    if is_owner(ctx["claims"]):
        return resp(200, {"credits": out, "wants": {s: n for s, n in eligible_want_counts().items() if s in idx}})
    return resp(200, {"credits": out})


def not_eligible(st):
    return resp(403, {"error": "not_eligible", "have": st["have"], "need": st["need"]})


def h_want(event, ctx):
    """POST /me/want {slug, want}: Want-to-see heart. Only members with voteMinScreenings attended screenings may heart
    (removing a heart is always allowed)."""
    c = ctx["claims"]
    slug = ctx["body"].get("slug")
    if not isinstance(slug, str) or not cand(slug):
        return resp(400, {"error": "not_candidate"})
    store.ensure_profile(c["sub"], c["email"], c.get("iat"))
    want = ctx["body"].get("want", True) is not False
    if want:
        st = voting_status(c["sub"])
        if not st["eligible"]:
            return not_eligible(st)
        if _elig_cache["data"] is not None:
            _elig_cache["data"].add(c["sub"])  # count this heart right away
    store.set_want(c["sub"], slug, want)
    out = {"myWants": store.my_wants(c["sub"])}
    if is_owner(c):
        out["count"] = eligible_want_counts().get(slug, 0)
    return resp(200, out)


def h_wanters(event, ctx):
    """GET /me/wanters?slug=: members whose Want-to-see heart counts for a Future Films film (eligible hearts only), newest
    first: display name + avatar + profile link; hidden profiles get no name and no link. Owner only (Chad 2026-12-28: a list
    of names is a count, and it names whose picks are on the shortlist)."""
    if not is_owner(ctx["claims"]):
        return resp(403, {"error": "owner_only"})
    slug = str((event.get("queryStringParameters") or {}).get("slug") or "")
    if not cand(slug):
        return resp(404, {"error": "not_candidate"})
    elig = eligible_voters()
    items = store._query_all(IndexName="GSI1", KeyConditionExpression=store.Key("GSI1PK").eq("WANTS") & store.Key("GSI1SK").begins_with(f"{slug}#"))
    items = [it for it in items if it["GSI1SK"][len(slug) + 1:] in elig]
    items.sort(key=lambda it: it.get("at", ""), reverse=True)
    profs = store.profiles([it["GSI1SK"][len(slug) + 1:] for it in items])
    out = []
    for it in items:
        sub = it["GSI1SK"][len(slug) + 1:]
        p = profs.get(sub) or {"sub": sub}
        hidden = bool(p.get("profileHidden"))
        out.append({"name": None if hidden else ((p.get("name") or "").strip() or None), "avatar": photos.avatar_view(p),
                    "pid": None if hidden else public_id(sub), "hidden": hidden, "me": sub == ctx["claims"]["sub"]})
    return resp(200, {"slug": slug, "members": out})


def film_title(slug):
    f = cand(slug) or screenings.catalog_candidate(slug) or (screenings.catalog()["raw_films"].get(slug) or {})
    if not f:
        f = (store.candidate_overrides().get(slug) or {}) if slug else {}
    return f.get("title") or slug


# ---------------- (D) polls ----------------

def poll_open(p):
    """Open until closesAt (Kyiv "YYYY-MM-DDTHH:MM"); older polls without it: through their closing date."""
    if p.get("closesAt"):
        return tickets.now_kyiv() < p["closesAt"]
    return screenings.today_kyiv() <= p["closes"]


def poll_counts(p, v=None):
    v = store.votes(p["SK"]) if v is None else v
    elig = eligible_voters()
    counts = {s: 0 for s in p["options"]}
    for sub, slug in v.items():
        if sub in elig and slug in counts:
            counts[slug] += 1
    return counts


def poll_winners(p, counts=None):
    """Closed poll: the film(s) with the most eligible votes (several on a tie; none without votes)."""
    counts = counts or poll_counts(p)
    top = max(counts.values()) if counts else 0
    return [s for s in p["options"] if top and counts[s] == top]


def poll_wins(sub):
    """Films this member voted for that won their (closed) poll: count toward Tastemaker ("asked") once screened."""
    out = set()
    for p in store.polls():
        if poll_open(p):
            continue
        v = store.votes(p["SK"])
        if v.get(sub) and v[sub] in poll_winners(p, poll_counts(p, v)):
            out.add(v[sub])
    return out


def poll_view(p, sub, admin=False):
    v = store.votes(p["SK"])
    mine = v.get(sub)
    is_open = poll_open(p)
    ca = p.get("closesAt") or f"{p['closes']}T23:59"
    out = {"id": p["SK"], "closes": p["closes"], "closesAt": ca, "closesEpoch": kyiv_epoch(ca), "target": p.get("target", ""),
           "open": is_open, "myVote": mine, "options": [{"slug": s, "title": film_title(s)} for s in p["options"]]}
    if admin or not is_open:  # results stay hidden from members until the poll closes (only eligible votes count)
        counts = poll_counts(p, v)
        out.update(results=counts, total=sum(counts.values()))
        if not is_open:
            out["winners"] = poll_winners(p, counts)
    if admin:
        out.update(closedMailAt=p.get("closedMailAt", ""), screeningAdded=p.get("screeningAdded", ""))
        elig = eligible_voters()
        profs = store.profiles([u for u in v if u in elig])
        out["voters"] = {sl: [admin_ident(u, profs.get(u) or {}) for u, x in v.items() if x == sl and u in elig] for sl in p["options"]}
    return out


def h_polls(event, ctx):
    """GET /me/polls: the open poll (results once you've voted) and the most recently closed one (results)."""
    sub = ctx["claims"]["sub"]
    ps = store.polls()
    open_p = next((p for p in ps if poll_open(p)), None)
    closed = next((p for p in ps if not poll_open(p)), None)
    return resp(200, {"open": poll_view(open_p, sub) if open_p else None, "closed": poll_view(closed, sub) if closed else None})


def h_vote(event, ctx):
    c = ctx["claims"]
    b = ctx["body"]
    p = store.get_poll(str(b.get("pollId") or ""))
    if not p:
        return resp(404, {"error": "no_poll"})
    if not poll_open(p):
        return resp(409, {"error": "poll_closed"})
    if b.get("slug") not in p["options"]:
        return resp(400, {"error": "bad_option"})
    store.ensure_profile(c["sub"], c["email"], c.get("iat"))
    st = voting_status(c["sub"])
    if not st["eligible"]:
        return not_eligible(st)
    if _elig_cache["data"] is not None:
        _elig_cache["data"].add(c["sub"])
    store.vote(p["SK"], c["sub"], b["slug"])
    return resp(200, {"poll": poll_view(p, c["sub"])})


def h_admin_candidates(event, ctx):
    """GET /admin/candidates: every Future Films film (+ confirmed flag), removed films, and every poll with results. The owner
    also gets heart counts and the Screen Test ranking; other admins get neither (they vote too), films A-Z."""
    owner = is_owner(ctx["claims"])
    counts = eligible_want_counts() if owner else {}
    cands = cand_index()
    wanted = sorted(({"slug": s, "title": f.get("title", s), "year": f.get("year"), "n": counts.get(s, 0),
                      "confirmed": bool(f.get("confirmed"))} for s, f in cands.items()),
                    key=lambda x: (-x["n"], x["title"].lower()))
    ov = _cand_cache.get("overrides") or {}
    removed = [{"slug": s, "title": film_title(s) if screenings.catalog_candidate(s) else (o.get("title") or s)}
               for s, o in sorted(ov.items()) if o.get("removed") and not o.get("rejected")]
    rows = member_suggestions()
    profs = store.profiles([o["addedBySub"] for _, o in rows if o.get("addedBySub")])
    since = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%S")
    sugg = []
    for s, o in rows:
        sub = o.get("addedBySub") or ""
        status = "rejected" if o.get("rejected") else "removed" if o.get("removed") else "pending" if o.get("pending") else "live"
        sugg.append({"slug": s, "title": o.get("title") or s, "year": int(o["year"]) if o.get("year") else None,
                     "rating": float(o["rating"]) if o.get("rating") else None, "addedAt": o.get("addedAt", ""),
                     "status": status, "rejected": o.get("rejected") or "", "recent": o.get("addedAt", "") >= since,
                     **(admin_ident(sub, profs.get(sub) or {}) if sub else {})})
    return resp(200, {"wanted": wanted, "removed": removed, "suggestions": sugg, "screenTest": screen_test_ranking() if owner else None,
                      "polls": [poll_view(p, ctx["claims"]["sub"], admin=True) for p in store.polls()]})


def h_admin_poll_create(event, ctx):
    """POST /admin/polls {options: 3-4 Future Films slugs, closesAt: "YYYY-MM-DDTHH:MM" Kyiv (or closes: date = end of
    that day), target: "YYYY-MM-DD" screening date for the winner}."""
    b = ctx["body"]
    opts = b.get("options")
    closes_at = str(b.get("closesAt") or "").strip()[:16] or (f"{b['closes']}T23:59" if b.get("closes") else "")
    target = str(b.get("target") or "").strip()
    if not isinstance(opts, list) or not 3 <= len(opts) <= 4 or len(set(opts)) != len(opts) \
            or not all(isinstance(s, str) and cand(s) for s in opts):
        return resp(400, {"error": "bad_options"})
    if not CLOSES_RE.match(closes_at) or closes_at <= tickets.now_kyiv():
        return resp(400, {"error": "bad_closes"})
    if target and (not re.match(r"^\d{4}-\d{2}-\d{2}$", target) or target < closes_at[:10]):
        return resp(400, {"error": "bad_target"})
    pid = closes_at[:10] + "-" + os.urandom(3).hex()
    store.create_poll(pid, opts, closes_at[:10], ctx["claims"]["email"], closes_at=closes_at, target=target)
    return resp(200, {"id": pid})


def poll_close_mail(p):
    """Once per poll, after it closes: totals to settings.json rsvpNotify (the admin address)."""
    try:
        store.table().update_item(Key={"PK": "POLL", "SK": p["SK"]}, UpdateExpression="SET closedMailAt = :t",
                                  ConditionExpression="attribute_not_exists(closedMailAt)", ExpressionAttributeValues={":t": store.now_iso()})
    except Exception as e:
        if store._is_conditional_fail(e):
            return False
        raise
    counts = poll_counts(p)
    win = poll_winners(p, counts)
    lines = "\n".join(f"  {film_title(s)}: {counts[s]}" for s in sorted(p["options"], key=lambda s: -counts[s]))
    head = ("Winner: " + film_title(win[0])) if len(win) == 1 else ("Tie: " + " / ".join(film_title(s) for s in win) if win else "No votes")
    site = os.environ.get("SITE_URL", "")
    mailer.send(settings().get("rsvpNotify", ""), f"Poll closed: {head}",
                f"The members' vote closed ({p.get('closesAt') or p['closes']}, Kyiv).\n\n{head}\n\nEligible votes:\n{lines}\n"
                f"Total: {sum(counts.values())}\n" + (f"Target screening date: {p['target']}\n" if p.get("target") else "")
                + f"\nCreate the screening: {site}/admin?tab=candidates\n\nKyiv Cinema Society\n", "poll-closed")
    return True


def polls_tick():
    for p in store.polls():
        if not poll_open(p) and not p.get("closedMailAt") and p.get("closesAt"):
            poll_close_mail(p)


def h_admin_poll_screening(event, ctx):
    """POST /admin/polls/screening {id, slug?, date?}: one click = a new screening of the winning film on the poll's
    target date. Stored in DynamoDB (SCREENINGADD); the next deploy (nightly, or run Deploy) adds it to the catalog."""
    b = ctx["body"]
    p = store.get_poll(str(b.get("id") or ""))
    if not p:
        return resp(404, {"error": "no_poll"})
    if poll_open(p):
        return resp(409, {"error": "poll_open"})
    win = poll_winners(p)
    slug = b.get("slug") or (win[0] if len(win) == 1 else "")
    if slug not in win:
        return resp(400, {"error": "pick_winner", "winners": win})
    date = str(b.get("date") or p.get("target") or "")
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
        return resp(400, {"error": "bad_date"})
    sid = f"{date}_{slug}"
    f = cand_index().get(slug) or screenings.film(slug) or {}
    store.table().put_item(Item={"PK": "SCREENINGADD", "SK": sid, "date": date, "slug": slug, "title": f.get("title") or film_title(slug),
                                 "year": str(f.get("year") or ""), "note": "Members' choice", "poll": p["SK"],
                                 "by": ctx["claims"]["email"], "at": store.now_iso()})
    store.table().update_item(Key={"PK": "POLL", "SK": p["SK"]}, UpdateExpression="SET screeningAdded = :s", ExpressionAttributeValues={":s": sid})
    return resp(200, {"screeningId": sid, "note": "next_deploy"})


def h_admin_poll_delete(event, ctx):
    store.delete_poll(str(ctx["body"].get("id") or ""))
    return resp(200, {"ok": True})


# ---------------- (E) one-line reviews ----------------

MAX_REVIEW = 280


def h_review(event, ctx):
    """POST /me/review {slug, text}: one line (max 280) next to your star rating; empty text deletes it."""
    c = ctx["claims"]
    slug = ctx["body"].get("slug")
    if not isinstance(slug, str) or not screenings.has_film(slug):
        return resp(400, {"error": "bad_film"})
    text = ctx["body"].get("text")
    if text is not None and not isinstance(text, str):
        return resp(400, {"error": "bad_text"})
    if text and len(text.strip()) > MAX_REVIEW:
        return resp(400, {"error": "too_long"})
    text = clean_text(re.sub(r"\s+", " ", text or ""), MAX_REVIEW)
    if not store.my_ratings(c["sub"]).get(slug):
        return resp(409, {"error": "rate_first"})
    store.set_review(c["sub"], slug, text)
    return resp(200, {"myReviews": store.my_reviews(c["sub"])})


def h_reviews(event, ctx):
    """GET /me/reviews?slug=: reviews for a film with display name + avatar (signed-in members). Star values are NOT
    included: individual ratings stay private. Hidden reviews only for admins (flagged)."""
    slug = (event.get("queryStringParameters") or {}).get("slug", "")
    items = store.film_reviews(slug) if slug else []
    admin = ctx["admin"]
    profs = store.profiles([it["PK"][7:] for it in items])
    out = []
    for it in sorted(items, key=lambda it: it.get("reviewAt", ""), reverse=True):
        sub = it["PK"][7:]
        if it.get("hidden") and not admin and sub != ctx["claims"]["sub"]:
            continue
        p = profs.get(sub) or {"sub": sub}
        r = {"name": (p.get("name") or "").strip() or None, "avatar": photos.avatar_view(p), "text": it["review"],
             "at": it.get("reviewAt", ""), "mine": sub == ctx["claims"]["sub"], "hidden": bool(it.get("hidden"))}
        if admin:
            r["sub"] = sub
        out.append(r)
    return resp(200, {"reviews": out})


def h_admin_review_hide(event, ctx):
    b = ctx["body"]
    try:
        store.hide_review(str(b.get("sub") or ""), str(b.get("slug") or ""), bool(b.get("hidden", True)))
    except Exception as e:
        if "ConditionalCheckFailed" in str(e):
            return resp(404, {"error": "no_review"})
        raise
    return resp(200, {"ok": True})


# ---------------- film discussion board ----------------
# One thread per film with a past KCS screening. Any signed-in member reads and posts (Chad 2026-12-10: open to every
# member, not only those who attended). One level of replies. Sends no email and no notifications, ever.

MAX_POST = 4000
POSTS_PER_HOUR = 10


def discussion_film(ctx):
    slug = (ctx.get("query") or {}).get("slug") or ctx["body"].get("slug")
    if not isinstance(slug, str) or slug not in screenings.archive_slugs():
        raise HttpError(400, "bad_film")
    return slug


def can_discuss(ctx, slug):
    return bool(ctx["claims"].get("sub"))  # every signed-in member


def discussion_text(v):
    if not isinstance(v, str):
        raise HttpError(400, "bad_text")
    v = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", v.replace("\r\n", "\n").replace("\r", "\n"))
    v = re.sub(r"\n{3,}", "\n\n", v).strip()
    if not v:
        raise HttpError(400, "empty")
    if len(v) > MAX_POST:
        raise HttpError(400, "too_long")
    return v


def h_discussion(event, ctx):
    """GET /me/discussion?slug=: the film's thread (pinned first, then oldest first; replies under their post) with
    display name + avatar (+ pid unless the profile is hidden). Never email, Telegram, internal name or ratings."""
    ctx["query"] = event.get("queryStringParameters") or {}
    slug = discussion_film(ctx)
    me, admin = ctx["claims"]["sub"], ctx["admin"]
    items = store.discussion_posts(slug)
    profs = store.profiles([it["sub"] for it in items])

    def view(it):
        if it.get("hidden") and not admin and it["sub"] != me:
            return None
        p = profs.get(it["sub"]) or {"sub": it["sub"]}
        gone = bool(it.get("deleted"))
        v = {"id": it["id"], "parent": it.get("parent", ""), "at": it["at"], "edited": bool(it.get("editedAt")),
             "pinned": bool(it.get("pinned")), "hidden": bool(it.get("hidden")), "deleted": gone,
             "host": bool(it.get("byAdmin")), "mine": it["sub"] == me and not gone,
             "text": "" if gone else it["text"],
             "name": None if gone else ((p.get("name") or "").strip() or None),
             "avatar": None if gone else photos.avatar_view(p),
             "pid": None if gone or p.get("profileHidden") else public_id(it["sub"])}
        if admin and not gone:
            v["sub"] = it["sub"]
        return v

    tops, replies = [], {}
    for it in sorted(items, key=lambda x: x["id"]):
        v = view(it)
        if v is None:
            continue
        if v["parent"]:
            replies.setdefault(v["parent"], []).append(v)
        else:
            tops.append(v)
    for v in tops:
        v["replies"] = replies.get(v["id"], [])
    # a deleted post with no visible replies disappears entirely
    tops = [v for v in tops if not (v["deleted"] and not v["replies"])]
    tops.sort(key=lambda v: (not v["pinned"], v["id"]))
    return resp(200, {"posts": tops, "canPost": can_discuss(ctx, slug), "max": MAX_POST})


def h_discussion_post(event, ctx):
    """POST /me/discussion {slug, text, parentId?}: a new post or a reply (one level only)."""
    slug = discussion_film(ctx)
    text = discussion_text(ctx["body"].get("text"))
    c = ctx["claims"]
    store.ensure_profile(c["sub"], c["email"], c.get("iat"))
    if not can_discuss(ctx, slug):
        return resp(403, {"error": "not_attended"})
    parent = ctx["body"].get("parentId") or ""
    if parent:
        par = store.discussion_post(slug, str(parent)) if isinstance(parent, str) else None
        if not par or par.get("parent") or par.get("deleted") or (par.get("hidden") and not ctx["admin"]):
            return resp(400, {"error": "bad_parent"})
    if not store.discussion_rate_take(c["sub"], POSTS_PER_HOUR):
        return resp(429, {"error": "rate_limited"})
    it = store.add_discussion_post(slug, c["sub"], text, parent, ctx["admin"])
    return resp(200, {"id": it["id"]})


def own_post(ctx):
    slug = discussion_film(ctx)
    pid = ctx["body"].get("id")
    it = store.discussion_post(slug, pid) if isinstance(pid, str) and pid else None
    if not it or it.get("deleted"):
        raise HttpError(404, "no_post")
    if it["sub"] != ctx["claims"]["sub"]:
        raise HttpError(403, "forbidden")
    return slug, it


def h_discussion_edit(event, ctx):
    """POST /me/discussion/edit {slug, id, text}: the author edits their own post."""
    slug, it = own_post(ctx)
    store.update_discussion_post(slug, it["id"], text=discussion_text(ctx["body"].get("text")), editedAt=store.now_iso())
    return resp(200, {"ok": True})


def remove_post(slug, it):
    """A post with replies stays as "[deleted]" (replies kept); otherwise it is removed."""
    has_replies = not it.get("parent") and any(x.get("parent") == it["id"] for x in store.discussion_posts(slug))
    if has_replies:
        store.update_discussion_post(slug, it["id"], deleted=True, text="", pinned=None)
    else:
        store.delete_discussion_post(slug, it["id"])


def h_discussion_delete(event, ctx):
    """POST /me/discussion/delete {slug, id}: the author deletes their own post."""
    slug, it = own_post(ctx)
    remove_post(slug, it)
    return resp(200, {"ok": True})


def h_admin_discussion(event, ctx):
    """POST /admin/discussion {slug, id, action: pin | hide | delete, on?}: moderation. GET = the latest 50 posts."""
    if (event.get("requestContext", {}).get("http", {}).get("method") or "GET").upper() == "GET":
        items = store.latest_discussion_posts(50)
        profs = store.profiles([it["sub"] for it in items])
        out = []
        for it in items:
            p = profs.get(it["sub"]) or {}
            f = screenings.film(it["slug"]) or {}
            out.append({"slug": it["slug"], "id": it["id"], "title": f.get("title") or it["slug"], "at": it["at"],
                        "text": "" if it.get("deleted") else it["text"][:120], "deleted": bool(it.get("deleted")),
                        "hidden": bool(it.get("hidden")), "pinned": bool(it.get("pinned")), "reply": bool(it.get("parent")),
                        "name": (p.get("name") or "").strip() or None, "internalName": p.get("internalName", ""),
                        "pid": public_id(it["sub"])})
        return resp(200, {"posts": out})
    slug = discussion_film(ctx)
    pid = ctx["body"].get("id")
    it = store.discussion_post(slug, pid) if isinstance(pid, str) and pid else None
    if not it:
        return resp(404, {"error": "no_post"})
    action, on = ctx["body"].get("action"), ctx["body"].get("on", True) is not False
    if action == "pin":
        if it.get("parent") or it.get("deleted"):
            return resp(400, {"error": "cant_pin"})
        store.update_discussion_post(slug, it["id"], pinned=True if on else None)
    elif action == "hide":
        store.update_discussion_post(slug, it["id"], hidden=True if on else None)
    elif action == "delete":
        remove_post(slug, it)
    else:
        return resp(400, {"error": "bad_action"})
    return resp(200, {"ok": True})


# ---------------- (F) year recap ----------------

def recap_data(sub, year):
    year = int(year)
    profile = store.get_profile(sub) or {"sub": sub}
    items = store.credits(sub)
    tiers = store.get_tiers()
    summary = summarize(items, tiers)
    ys, ye = f"{year}-01-01", f"{year}-12-31"
    shows = [a for a in summary["attended"] if ys <= a["date"] <= ye]
    counted = [a for a in shows if not a["special"]]
    year_all = screenings.year_screenings(year)
    ratings = store.my_ratings(sub)
    rated = [(ratings[a["slug"]], a["date"], a) for a in shows if ratings.get(a["slug"])]
    top = max(rated, key=lambda x: (x[0], x[1]))[2] if rated else None

    def upto(end, strict=False):
        return [c for c in items if (not store.is_screening_credit(c) and (c.get("at", "")[:10] < end if strict else c.get("at", "")[:10] <= end))
                or (store.is_screening_credit(c) and ((screenings.get(c["screeningId"]) or {}).get("date", "9999") < end if strict
                                                       else (screenings.get(c["screeningId"]) or {}).get("date", "9999") <= end))]
    before, through = upto(ys, strict=True), upto(ye)
    t_before = badges.status(store.credit_total(before), tiers)["tier"]
    t_end = badges.status(store.credit_total(through), tiers)["tier"]
    ov = store.get_achievement_overrides()
    sids = lambda its: [c["screeningId"] for c in its if store.is_screening_credit(c) and store.counts_now(c["screeningId"])]
    had = {a["id"] for a in achievements.compute(sids(before), ov)["items"] if a["earned"]}
    earned = [a for a in achievements.compute(sids(through), ov)["items"] if a["earned"] and a["id"] not in had]
    return {
        "year": year, "name": (profile.get("name") or "").strip(), "avatar": photos.avatar_view(profile),
        "films": [{"slug": a["slug"], "title": a["title"], "date": a["date"], "special": a["special"]} for a in shows],
        "screenings": len(counted), "yearScreenings": len(year_all),
        "pct": round(100 * len({a["screeningId"] for a in counted}) / len(year_all)) if year_all else 0,
        "topPick": {"slug": top["slug"], "title": top["title"], "rating": ratings[top["slug"]]} if top else None,
        "zubyria": sum(1 for a in counted if (screenings.get(a["screeningId"]) or {}).get("event") == "countryside"),
        "intermission": sum(1 for a in counted if (screenings.get(a["screeningId"]) or {}).get("event") == "intermission"),
        "tier": t_end, "tierBefore": t_before,
        "fromList": sorted({w for w in store.wanted_slugs_all(sub) for sc in screenings.past_screenings_by_slug().get(w, [])
                            if ys <= sc["date"] <= ye}),
        "achievements": [{k: a[k] for k in ("id", "icon", "en", "uk", "desc_en", "desc_uk")} for a in earned],
    }


def valid_year(y):
    try:
        y = int(y)
    except (TypeError, ValueError):
        return None
    return y if 2024 <= y <= int(screenings.today_kyiv()[:4]) else None


def h_recap(event, ctx):
    y = valid_year((event.get("queryStringParameters") or {}).get("year"))
    if not y:
        return resp(400, {"error": "bad_year"})
    sub = ctx["claims"]["sub"]
    store.ensure_profile(sub, ctx["claims"]["email"])
    share = store.ensure_recap_share(sub, y)
    hidden = bool((store.get_profile(sub) or {}).get("profileHidden"))
    # public whenever the profile is public (the default); "Hide my profile" makes the share link work only for the owner
    return resp(200, {"recap": recap_data(sub, y), "share": {"public": not hidden, "token": share.get("token"),
                                                             "image": bool(share.get("imageKey")), "hidden": hidden}})


def h_recap_share(event, ctx):
    y = valid_year(ctx["body"].get("year"))
    if not y:
        return resp(400, {"error": "bad_year"})
    it = store.set_recap_share(ctx["claims"]["sub"], y, ctx["body"].get("public") is True)
    return resp(200, {"share": {"public": it["public"], "token": it["token"]}})


def h_public_recap(event, ctx):
    """GET /public/recap?token=: a member's recap, unless their profile is hidden."""
    token = (event.get("queryStringParameters") or {}).get("token", "")
    it = store.recap_by_token(token) if re.match(r"^[A-Za-z0-9_-]{8,40}$", token or "") else None
    if not it or (store.get_profile(it["sub"]) or {}).get("profileHidden"):
        # hidden profile: the share link works for nobody but the owner (the SPA then shows their own signed-in view)
        return resp(404, {"error": "not_found"})
    return resp(200, {"recap": recap_data(it["sub"], it["year"])})


def h_recap_image(event, ctx):
    """POST /me/recap/image {year, image: data URL}: the link-preview image for the shared recap (Open Graph)."""
    sub, b = ctx["claims"]["sub"], ctx["body"]
    y = valid_year(b.get("year"))
    if not y or not store.get_recap_share(sub, y):
        return resp(400, {"error": "not_shared"})
    try:
        key = photos.put_recap_image(b.get("image"))
    except photos.BadImage as e:
        return resp(400, {"error": str(e)})
    store.set_recap_image(sub, y, key)
    return resp(200, {"ok": True})


_index_cache = {"at": -1e9, "html": ""}


def recap_page(event):
    """GET /recap/<year>[/<token>] via CloudFront: the SPA's index.html plus Open Graph / Twitter tags, so shared links
    show the member's recap in Telegram, WhatsApp, Instagram. Hidden profiles / private recaps get generic tags."""
    import html as _h
    if time.monotonic() - _index_cache["at"] > 300 or not _index_cache["html"]:
        try:
            _index_cache.update(at=time.monotonic(), html=photos.site_index_html())
        except Exception as e:  # noqa: BLE001
            print("recap page: index.html unavailable", type(e).__name__)
            return {"statusCode": 302, "headers": {"location": "/"}, "body": ""}
    page = _index_cache["html"]
    site = os.environ.get("SITE_URL", "")
    parts = [x for x in (event.get("rawPath") or "").split("/") if x]
    year = parts[1] if len(parts) > 1 else ""
    token = parts[2] if len(parts) > 2 else ""
    title, desc, image = "Kyiv Cinema Society: my year in film", "Screenings, badges and films seen at Kyiv Cinema Society.", f"{site}/apple-touch-icon.png"
    it = store.recap_by_token(token) if re.match(r"^[A-Za-z0-9_-]{8,40}$", token) else None
    if it and str(it.get("year")) == year and not (store.get_profile(it["sub"]) or {}).get("profileHidden"):
        r = recap_data(it["sub"], int(it["year"]))
        who = r["name"] or "A member"
        title = f"{who}'s {r['year']} at Kyiv Cinema Society"
        desc = f"{r['screenings']} screening{'s' if r['screenings'] != 1 else ''}" + (f" · {r['tier']['en']}" if r.get("tier") else "") \
            + (f" · top pick: {r['topPick']['title']}" if r.get("topPick") else "") + " · members.kyivcinemasociety.org"
        if it.get("imageKey"):
            image = f"{site}/{it['imageKey']}"
    url = site + "/" + "/".join(parts)
    tags = "".join(f'<meta property="{k}" content="{_h.escape(v)}">' for k, v in (
        ("og:type", "website"), ("og:site_name", "Kyiv Cinema Society"), ("og:title", title), ("og:description", desc),
        ("og:image", image), ("og:url", url))) + \
        f'<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{_h.escape(title)}">' \
        f'<meta name="twitter:image" content="{_h.escape(image)}">'
    page = page.replace("</head>", tags + "</head>", 1)
    return {"statusCode": 200, "headers": {"content-type": "text/html; charset=utf-8", "cache-control": "no-cache"}, "body": page}


# ---------------- recap email (Admin: preview first, then everyone) ----------------

def recap_mail_text(sub, year):
    r = recap_data(sub, year)
    site = os.environ.get("SITE_URL", "")
    if not r["screenings"]:
        return None
    films = ", ".join(a["title"] for a in r["films"][:6]) + (" …" if len(r["films"]) > 6 else "")
    en = (f"Your {year} at Kyiv Cinema Society\n\n"
          f"Screenings: {r['screenings']} ({r['pct']}% of the year's screenings)\n"
          + (f"Badge: {r['tier']['en']}\n" if r.get("tier") else "")
          + (f"Top pick: {r['topPick']['title']}\n" if r.get("topPick") else "")
          + f"Films: {films}\n\nSee your full recap, share it, or download it for Stories:\n{site}/recap/{year}\n\n")
    uk = (f"Ваш {year} у Kyiv Cinema Society\n\n"
          f"Покази: {r['screenings']} ({r['pct']}% показів року)\n"
          + (f"Значок: {r['tier'].get('uk') or r['tier']['en']}\n" if r.get("tier") else "")
          + (f"Найкращий: {r['topPick']['title']}\n" if r.get("topPick") else "")
          + f"Фільми: {films}\n\nПовний підсумок, поширення і картинка для Stories:\n{site}/recap/{year}\n\n")
    return (en + "---\n\n" + uk + f"---\nDon't want these? / Не хочете таких листів? {site}/profile\n\nKyiv Cinema Society\n")


def h_admin_recap_mail(event, ctx):
    """POST /admin/recap-mail {year, mode: "status" | "preview" | "all", start}.
    preview = one "[Preview]" copy to the clicking admin, built from their own recap. "all" works only after a preview
    of the same year and is a separate confirmed click in the UI; sends in chunks (start cursor), once per member (log)."""
    b = ctx["body"]
    y = valid_year(b.get("year"))
    if not y:
        return resp(400, {"error": "bad_year"})
    key = {"PK": "CONFIG", "SK": f"RECAPMAIL#{y}"}
    st = store.table().get_item(Key=key).get("Item") or {}
    mode = b.get("mode", "status")
    prof = {s: v["profile"] for s, v in store.all_members_with_totals().items()}
    eligible = [s for s, p in prof.items() if p.get("email") and not p.get("newsOff")]
    if mode == "status":
        return resp(200, {"previewAt": st.get("previewAt", ""), "sent": int(st.get("sent", 0)), "doneAt": st.get("doneAt", ""), "members": len(eligible)})
    if mode == "preview":
        to = ctx["claims"]["email"]
        text = recap_mail_text(ctx["claims"]["sub"], y) or "(No screenings in this recap for the preview account.)"
        mailer.send(to, f"[Preview] Your {y} at Kyiv Cinema Society / Ваш {y} у KCS", text, "recap-preview")
        store.table().update_item(Key=key, UpdateExpression="SET previewAt = :t", ExpressionAttributeValues={":t": store.now_iso()})
        return resp(200, {"previewAt": store.now_iso(), "to": to})
    if mode != "all":
        return resp(400, {"error": "bad_mode"})
    if not st.get("previewAt"):
        return resp(409, {"error": "preview_first"})
    start, deadline, sent = int(b.get("start") or 0), time.time() + 12, 0
    subs = sorted(eligible)
    i = start
    while i < len(subs) and time.time() < deadline:
        sub = subs[i]
        i += 1
        try:
            store.table().put_item(Item={"PK": f"RECAPMAILLOG#{y}", "SK": sub, "at": store.now_iso()}, ConditionExpression="attribute_not_exists(PK)")
        except Exception as e:
            if store._is_conditional_fail(e):
                continue  # already emailed
            raise
        text = recap_mail_text(sub, y)
        if text and mailer.send(prof[sub]["email"], f"Your {y} at Kyiv Cinema Society / Ваш {y} у KCS", text, "recap"):
            sent += 1
    store.table().update_item(Key=key, UpdateExpression="ADD sent :n", ExpressionAttributeValues={":n": sent})
    done = i >= len(subs)
    if done:
        store.table().update_item(Key=key, UpdateExpression="SET doneAt = :t", ExpressionAttributeValues={":t": store.now_iso()})
    return resp(200, {"next": None if done else i, "total": len(subs), "sentNow": sent})


def h_private_screenings(event, ctx):
    """Upcoming invite-only screenings the member may see (admins: all) + their RSVP view."""
    sub = ctx["claims"]["sub"]
    out = screenings.private_payload()
    if not ctx.get("admin"):
        out["screenings"] = [s for s in out["screenings"] if rsvp.can_see(s["id"], sub)]
        keep = {s["slug"] for s in out["screenings"]}
        out["films"] = {k: v for k, v in out["films"].items() if k in keep}
    out["rsvp"] = rsvp_member_view(sub)
    # VIP members get the Intermission box on Home (Chad 2026-12-15). Only this flag: the tier itself is never returned.
    out["pin"] = bool(out["rsvp"]) and rsvp.get_tier(sub) == "vip"
    return resp(200, out)


# ---------------- RSVPs (private / Intermission screenings) ----------------

TIME_RE = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")
CLOSES_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T(?:[01]\d|2[0-3]):[0-5]\d$")


def rsvp_defaults():
    return settings().get("rsvpDefaults") or {}


def rsvp_upcoming_sids():
    today = screenings.today_kyiv()
    return sorted(s["id"] for s in screenings.all_screenings() if s.get("event") == "intermission" and s["date"] >= today)


def rsvp_member_view(sub):
    """{sid: {time, closes, open, status?, note?}} for upcoming private screenings. Never the private details or counts."""
    mine = rsvp.mine(sub)
    tier = rsvp.get_tier(sub) if mine else ""
    as_guest = rsvp.guest_of_all(sub)
    out = {}
    for sid in rsvp_upcoming_sids():
        if not rsvp.can_see(sid, sub):
            continue  # invite-only and not invited: the member never learns it exists
        conf = rsvp.get_conf(sid, rsvp_defaults())
        e = {"time": conf["time"], "closes": conf["closes"], "open": rsvp.is_open(conf)}
        it = mine.get(sid)
        if it:
            e["status"] = rsvp.member_status(it, conf, rsvp.seats_taken(sid))
            if e["status"] == "requested" and tier == "hold":
                e["status"] = "waitlist"  # Hold: looks exactly like a full night
            e["note"] = it.get("note", "")
            e["guest"] = it.get("guest", "")
            e["guestLinked"] = bool(it.get("guestSub"))
            if it.get("guestToken"):
                e["guestToken"] = it["guestToken"]  # the host's own unused +1 link (only ever in their own view)
            if it.get("guestDropped"):
                e["guestDropped"] = it["guestDropped"]
            if e["status"] == "approved":
                b = bring_member_view(sub, sid)
                if b:
                    e["bring"] = b
        elif sid in as_guest:
            host = as_guest[sid]
            hit = rsvp.get(host, sid) or {}
            if hit.get("guestSub") == sub and hit.get("status") in ("requested", "approved"):
                hp = store.get_profile(host) or {}
                st = rsvp.member_status(hit, conf, rsvp.seats_taken(sid))
                if st == "requested" and rsvp.get_tier(host) == "hold":
                    st = "waitlist"
                e["guestOf"] = {"name": hp.get("name") or "A member", "status": st}
                if st == "approved":
                    b = bring_member_view(sub, sid)
                    if b:
                        e["bring"] = b
        out[sid] = e
    return out


def bring_member_view(sub, sid):
    """For an approved guest: the host's note and what is still needed (one pick per guest; taken slots disappear).
    None when the host hasn't asked for anything. Never says who brings what."""
    conf = bring.get_conf(sid)
    if not bring.active(conf):
        return None
    mine = bring.my_pick(sub, sid)
    free = bring.left(conf, bring.claims(sid))
    items = []
    cats = {c: (en, uk) for c, en, uk, _ in bring.CATALOG}
    for c, _, _, its in bring.CATALOG:
        for i, _, _ in its:
            if free.get(i, 0) > 0 or (mine and mine["item"] == i):
                items.append({"id": i, "en": bring.ITEMS[i]["en"], "uk": bring.ITEMS[i]["uk"], "catEn": cats[c][0], "catUk": cats[c][1]})
    for i, lab in conf["custom"].items():
        if free.get(i, 0) > 0 or (mine and mine["item"] == i):
            items.append({"id": i, "en": lab, "uk": lab, "catEn": "Other", "catUk": "Інше"})
    out = {"note": conf["note"], "items": items, "mine": mine["item"] if mine else ""}
    if mine:
        out["mineEn"], out["mineUk"] = bring.label(conf, mine["item"], "en"), bring.label(conf, mine["item"], "uk")
    return out


def h_bring(event, ctx):
    """POST /me/bring {screeningId, item}: an approved guest picks one thing to bring ("" = un-pick). Sends nothing."""
    c, b = ctx["claims"], ctx["body"]
    sid = b.get("screeningId")
    if not valid_sid(sid) or not rsvp.is_rsvp_screening(sid) or not rsvp.upcoming(sid):
        return resp(400, {"error": "bad_screening"})
    it = rsvp.get(c["sub"], sid)
    if (not it or it.get("status") != "approved") and not linked_guest_approved(c["sub"], sid):
        return resp(403, {"error": "not_approved"})
    conf = bring.get_conf(sid)
    item = b.get("item") or ""
    if not isinstance(item, str):
        return resp(400, {"error": "bad_item"})
    mine = bring.my_pick(c["sub"], sid)
    if item and mine and mine["item"] == item:
        return resp(200, {"rsvp": rsvp_member_view(c["sub"])})
    if item and bring.left(conf, bring.claims(sid)).get(item, 0) <= 0:
        return resp(409, {"error": "taken"})
    bring.release(c["sub"], sid)
    if item:
        err = bring.claim(c["sub"], sid, item, conf)
        if err:
            return resp(409, {"error": err})
    return resp(200, {"rsvp": rsvp_member_view(c["sub"])})


def bring_admin_view(sid):
    conf = bring.get_conf(sid)
    taken = bring.claims(sid)
    profs = store.profiles(list(set(taken.values())))
    who = []
    for (item, n), sub in sorted(taken.items()):
        p = profs.get(sub) or {}
        who.append({"item": item, "label": bring.label(conf, item), "name": p.get("name") or p.get("internalName") or "A member",
                    "internalName": p.get("internalName", ""), "pid": public_id(sub)})
    return {"items": conf["items"], "custom": conf["custom"], "note": conf["note"], "left": bring.left(conf, taken),
            "claims": who, "catalog": bring.catalog_view()}


def h_admin_rsvp_bring(event, ctx):
    """POST /admin/rsvp-bring {screeningId, items: {itemId: qty}, custom: [{id?, label, qty}], note}: what the host needs
    this time. Lowering a quantity never removes a guest's pick. Sends nothing."""
    b = ctx["body"]
    sid = b.get("screeningId")
    if not valid_sid(sid) or not rsvp.is_rsvp_screening(sid):
        return resp(400, {"error": "bad_screening"})
    raw = b.get("items") or {}
    if not isinstance(raw, dict):
        return resp(400, {"error": "bad_items"})
    items = {}
    for k, v in raw.items():
        try:
            q = int(v)
        except (TypeError, ValueError):
            return resp(400, {"error": "bad_items"})
        if k in bring.ITEMS and q > 0:
            items[k] = min(q, bring.MAX_QTY)
    custom = {}
    old = bring.get_conf(sid)["custom"]
    for x in (b.get("custom") or [])[:bring.MAX_CUSTOM]:
        if not isinstance(x, dict):
            continue
        lab = clean_text(x.get("label"), bring.MAX_LABEL)
        try:
            q = int(x.get("qty", 1))
        except (TypeError, ValueError):
            q = 1
        if not lab or q <= 0:
            continue
        cid = x.get("id") if isinstance(x.get("id"), str) and bring.CUSTOM_RE.match(x.get("id")) and x.get("id") in old else bring.new_custom_id()
        custom[cid] = lab
        items[cid] = min(q, bring.MAX_QTY)
    note = str(b.get("note") or "").replace("\r\n", "\n")
    note = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", note).strip()[:bring.MAX_NOTE]
    bring.put_conf(sid, items, custom, note, ctx["claims"]["email"])
    return resp(200, rsvp_admin_screening(sid))


def show_label(sid, conf, lang):
    s = screenings.get(sid) or {}
    from datetime import date as _d
    try:
        d = _d.fromisoformat(s.get("date", sid[:10]))
    except ValueError:
        return sid[:10]
    if lang == "uk":
        months = ["січня", "лютого", "березня", "квітня", "травня", "червня", "липня", "серпня", "вересня", "жовтня", "листопада", "грудня"]
        days = ["понеділок", "вівторок", "середа", "четвер", "пʼятниця", "субота", "неділя"]
        txt = f"{days[d.weekday()]}, {d.day} {months[d.month - 1]} {d.year}"
        return txt + (f", о {conf['time']}" if conf["time"] else "")
    txt = d.strftime("%A %-d %B %Y")
    return txt + (f", {conf['time']}" if conf["time"] else "")


def rsvp_film_line(sid):
    s = screenings.get(sid) or {}
    f = screenings.film(s.get("slug", ""))
    return f"{s.get('title') or f.get('title') or sid}" + (f" ({f['year']})" if f.get("year") else "")


def mail_new_request(sub, sid, note, profile, guest="", extra=""):
    to = settings().get("rsvpNotify", "")
    conf = rsvp.get_conf(sid, rsvp_defaults())
    items = rsvp.for_screening(sid)
    name = profile.get("name") or profile.get("internalName") or "A member"
    site = os.environ.get("SITE_URL", "")
    text = (f"New seat request for the private screening of {rsvp_film_line(sid)} on {show_label(sid, conf, 'en')}.\n\n"
            f"Member: {name}" + (f" ({profile['internalName']})" if profile.get("internalName") and profile.get("name") else "") + "\n"
            + (f"Telegram: https://t.me/{show_telegram(profile.get('telegram'))[1:]}\n" if profile.get("telegram") else "")
            + (f"WhatsApp: {whatsapp_view(profile['whatsapp'])[0]} https://wa.me/{profile['whatsapp'].lstrip('+')}"
               + (" (CHECK NUMBER: not a valid phone number)" if whatsapp_view(profile["whatsapp"])[1] else "") + "\n" if profile.get("whatsapp") else "")
            + (f"Guest (+1): {guest}\n" if guest else "")
            + (f"Note: {note}\n" if note else "")
            + (f"\n{extra}\n" if extra else "")
            + f"\nRequests: {len(items)}, seats taken: {rsvp.seats_taken(sid, items)}"
            + (f" of {conf['seats']}" if conf["seats"] is not None else "") + "\n"
            + f"\nReview: {site}/admin?tab=rsvps\n")
    mailer.send(to, f"Seat request: {rsvp_film_line(sid)} - {name}", text, "rsvp-admin")


def decision_note(text, note):
    """Chad's optional note goes in both language parts, right after the main message."""
    if not note:
        return text
    en, sep, uk = text.partition("\n\n---\n\n")
    en = en.replace("\n\nKyiv Cinema Society", f"\n\nA note from us: {note}\n\nKyiv Cinema Society", 1) if "See you there" not in en \
        else en.replace("\nSee you there,", f"\nA note from us: {note}\n\nSee you there,", 1)
    uk = uk.replace("\nДо зустрічі,", f"\nНаша примітка: {note}\n\nДо зустрічі,", 1) if "До зустрічі" in uk \
        else uk.replace("\n\nKyiv Cinema Society", f"\n\nНаша примітка: {note}\n\nKyiv Cinema Society", 1)
    return en + sep + uk


def mail_decision(sub, sid, status, note="", guest_of=None):
    """guest_of = the host's sub when sub is their linked +1 (approval only): same email, plus "you're X's guest"."""
    p = store.get_profile(sub) or {}
    to = p.get("email", "")
    conf = rsvp.get_conf(sid, rsvp_defaults())
    film = rsvp_film_line(sid)
    hi_en = f"Hi {p['name']}," if p.get("name") else "Hello,"
    hi_uk = f"Вітаємо, {p['name']}!" if p.get("name") else "Вітаємо!"
    it = {} if guest_of else (rsvp.get(sub, sid) or {})
    guest, dropped = it.get("guest", ""), it.get("guestDropped", "")
    if status == "approved":
        details = rsvp.approval_details(conf["details"], rsvp.get_default_details())
        g_en = (f"\nYour guest {guest} is confirmed too (2 seats).\n" if guest else
                f"\nUnfortunately we couldn't fit your guest, {dropped}, this time: the seat is for you only.\n" if dropped else "")
        g_uk = (f"\nВашого гостя ({guest}) теж підтверджено (2 місця).\n" if guest else
                f"\nНа жаль, цього разу ми не змогли знайти місце для вашого гостя ({dropped}): місце лише для вас.\n" if dropped else "")
        if guest_of:
            hn = (store.get_profile(guest_of) or {}).get("name") or "a member"
            g_en, g_uk = f"\nYou're coming as {hn}'s guest.\n", f"\nВи приходите як гість {hn}.\n"
        bconf = bring.get_conf(sid)
        s_ = screenings.get(sid) or {}
        blink = f"{os.environ.get('SITE_URL', '')}/film/{s_.get('slug', '')}#bring"
        b_en = (("\n" + bconf["note"] + "\n" if bconf["note"] else "")
                + f"\nCould you bring something? Pick one thing from the list (once picked, it's off the list, so nothing doubles up):\n{blink}\n"
                if bring.active(bconf) else "")
        b_uk = (("\n" + bconf["note"] + "\n" if bconf["note"] else "")
                + f"\nЧи могли б ви щось принести? Оберіть одну позицію зі списку (обране зникає зі списку, тож ніщо не повториться):\n{blink}\n"
                if bring.active(bconf) else "")
        text = (f"{hi_en}\n\nYour seat is confirmed for the private screening of {film} on {show_label(sid, conf, 'en')}.\n" + g_en
                + (f"\n{details}\n" if details else "\nWe'll send you the address and arrival details separately.\n") + b_en
                + "\nPlease keep these details to yourself. If you can no longer come, cancel your request on the film page so someone"
                  " on the waitlist can take your seat.\n\nSee you there,\nKyiv Cinema Society\n\n---\n\n"
                + f"{hi_uk}\n\nВаше місце на приватному показі фільму {film} підтверджено: {show_label(sid, conf, 'uk')}.\n" + g_uk
                + (f"\n{details}\n" if details else "\nАдресу та деталі прибуття надішлемо окремо.\n") + b_uk
                + "\nБудь ласка, не поширюйте ці деталі. Якщо не зможете прийти, скасуйте запит на сторінці фільму, щоб місце отримав"
                  " хтось зі списку очікування.\n\nДо зустрічі,\nKyiv Cinema Society\n")
        subject = f"Your seat is confirmed: {film} / Місце підтверджено"
        text = decision_note(text, note)
    else:
        text = (f"{hi_en}\n\nThank you for asking to join the private screening of {film}. Unfortunately we can't offer you a seat"
                " this time. We hope to see you at another screening soon.\n\nKyiv Cinema Society\n\n---\n\n"
                f"{hi_uk}\n\nДякуємо за запит на приватний показ фільму {film}. На жаль, цього разу ми не можемо запропонувати"
                " вам місце. Сподіваємося побачити вас на іншому показі.\n\nKyiv Cinema Society\n")
        subject = f"Private screening: {film} / Приватний показ"
        text = decision_note(text, note)
    return mailer.send(to, subject, text, "rsvp-" + status)


def rsvp_waitlist_names(sid):
    """Undecided requests, oldest first (who to approve next when a seat frees up)."""
    items = sorted((it for it in rsvp.for_screening(sid) if it.get("status") == "requested"), key=lambda x: x.get("at", ""))
    profs = store.profiles([it["PK"][7:] for it in items])
    out = []
    for it in items:
        p = profs.get(it["PK"][7:]) or {}
        out.append((p.get("name") or p.get("internalName") or "A member") + (" +1" if it.get("guest") else ""))
    return out


def mail_seat_change(sid, name, what, kind="rsvp-change"):
    """Admin address only: a confirmed member changed something (cancelled, dropped their +1, edited the note).
    Lists the seat count and who is waiting, so Chad can approve the next person with one click."""
    conf = rsvp.get_conf(sid, rsvp_defaults())
    taken = rsvp.seats_taken(sid)
    wait = rsvp_waitlist_names(sid)
    seats = f"{taken} of {conf['seats']} seats taken" if conf.get("seats") is not None else f"{taken} seats taken"
    text = (f"{name} {what}\n\n{rsvp_film_line(sid)}: {seats}.\n"
            + ("Waiting (oldest first): " + ", ".join(wait) + "\n" if wait else "Nobody is waiting.\n")
            + f"\nReview: {os.environ.get('SITE_URL', '')}/admin?tab=rsvps\n")
    mailer.send(settings().get("rsvpNotify", ""), f"Seat change: {rsvp_film_line(sid)} - {name}", text, kind)


def rsvp_new_request(sub, sid, note, profile, guest, conf):
    """A member's new seat request. VIP (Chad 2026-12-07): approved at once, with the normal approval email, when the
    seats it needs are free; otherwise it waits like anyone else. Hold: just a request (the member sees "waitlist").
    The admin address hears about every request, with the tier noted."""
    rsvp.request(sub, sid, note, guest)
    tier = rsvp.get_tier(sub)
    extra = "HOLD: this member sees \"waitlist\"; approve only if you want them." if tier == "hold" else ""
    if tier == "vip":
        it = rsvp.get(sub, sid) or {}
        taken = rsvp.seats_taken(sid) - (rsvp.seats_needed(it) if it.get("status") == "approved" else 0)
        if conf.get("seats") is None or taken + rsvp.seats_needed(it) <= conf["seats"]:
            rsvp.decide(sub, sid, "approved", "vip-auto")
            mail_decision(sub, sid, "approved", "")
            _elig_cache["data"] = None
            extra = "VIP: approved automatically (approval email sent)."
        else:
            extra = "VIP, but not enough free seats: left as a request."
    mail_new_request(sub, sid, note, profile, guest, extra)


def h_admin_rsvp_tier(event, ctx):
    """POST /admin/rsvp-tier {sub, tier: "hold" | "vip" | ""}. Admin-only member flag for private screenings; sends nothing."""
    b = ctx["body"]
    sub, tier = str(b.get("sub") or ""), str(b.get("tier") or "")
    if tier not in ("",) + rsvp.TIERS:
        return resp(400, {"error": "bad_tier"})
    if not sub or not store.get_profile(sub):
        return resp(404, {"error": "not_found"})
    rsvp.set_tier(sub, tier, ctx["claims"]["email"])
    return resp(200, {"sub": sub, "tier": tier})


def h_rsvp(event, ctx):
    """POST /me/rsvp {screeningId, note} = request a seat (or update the note); {screeningId, cancel: true} = cancel."""
    c, b = ctx["claims"], ctx["body"]
    sid = b.get("screeningId")
    if not valid_sid(sid) or not rsvp.is_rsvp_screening(sid) or not rsvp.can_see(sid, c["sub"]):
        return resp(400, {"error": "bad_screening"})
    if not rsvp.upcoming(sid):
        return resp(400, {"error": "not_upcoming"})
    profile, _ = store.ensure_profile(c["sub"], c["email"], c.get("iat"))
    conf = rsvp.get_conf(sid, rsvp_defaults())
    it = rsvp.get(c["sub"], sid)
    if b.get("cancel"):
        if it:
            rsvp.cancel(c["sub"], sid, it.get("status") == "approved")
            _elig_cache["data"] = None
            if it.get("status") == "approved":  # a confirmed seat just freed up: tell the admin
                name = profile.get("name") or profile.get("internalName") or "A member"
                n = 2 if it.get("guest") else 1
                mail_seat_change(sid, name, f"cancelled their confirmed seat ({n} seat{'s' if n > 1 else ''} freed).", "rsvp-cancel")
        return resp(200, {"rsvp": rsvp_member_view(c["sub"])})
    # Contact rule: display name AND (Telegram or WhatsApp). Fields sent with the request are saved to the profile.
    fields, err = contact_fields(b)
    if err:
        return resp(400, {"error": err})
    if fields:
        profile = store.update_profile(c["sub"], fields)
        _board_cache.clear()
    has_wa = bool(profile.get("whatsapp")) and not whatsapp_view(profile["whatsapp"])[1]  # an invalid stored number doesn't count
    if not (profile.get("name") or "").strip() or not (profile.get("telegram") or has_wa):
        return resp(400, {"error": "contact_required"})
    note = clean_text(b.get("note"), rsvp.MAX_NOTE)
    guest = None  # None = leave the guest as it is (older pages that don't send the field)
    if "guest" in b:
        guest = clean_text(b.get("guestName"), rsvp.MAX_GUEST) if b.get("guest") else ""
        # Chad 2026-12-12: a +1 must have their own account (the "+1 link"). A typed name is accepted only if it is the
        # guest already on the request (older requests keep theirs); removing a guest is always fine.
        if guest and guest != ((it or {}).get("guest") or ""):
            return resp(400, {"error": "guest_account_required"})
        if not b.get("guest") and it and it.get("status") == "requested" and (it.get("guestSub") or it.get("guestToken")):
            rsvp.unlink_guest(c["sub"], sid, it)
            it = rsvp.get(c["sub"], sid)
    if (not it or it.get("status") == "cancelled") and club_gate(profile, ctx):
        return club_gate(profile, ctx)  # a NEW seat request needs club emails on (note edits / cancels never do)
    if it and it.get("status") == "cancelled":  # Chad set them to 0; asking again = a fresh request
        if not rsvp.is_open(conf):
            return resp(400, {"error": "rsvp_closed"})
        rsvp_new_request(c["sub"], sid, note, profile, guest or "", conf)
        return resp(200, {"rsvp": rsvp_member_view(c["sub"])})
    if it:
        if it.get("status") == "declined":
            return resp(409, {"error": "declined"})
        approved = it.get("status") == "approved"
        name = profile.get("name") or profile.get("internalName") or "A member"
        if guest is not None and guest != it.get("guest", "") and it.get("status") != "requested":
            if not (approved and guest == "" and it.get("guest")):
                return resp(409, {"error": "guest_locked"})  # after approval a +1 can only be dropped, never added or renamed
            rsvp.drop_guest_self(c["sub"], sid)
            rsvp.set_note(c["sub"], sid, note)
            mail_seat_change(sid, name, f"is now coming alone: their guest {it['guest']} can't come (1 seat freed)."
                             + (f"\nTheir note: {note}" if note else ""))
            return resp(200, {"rsvp": rsvp_member_view(c["sub"])})
        rsvp.set_note(c["sub"], sid, note, guest if it.get("status") == "requested" else None)
        if approved and note != it.get("note", ""):
            mail_seat_change(sid, name, f"changed the note on their confirmed seat:\n\n{note or '(note removed)'}")
        return resp(200, {"rsvp": rsvp_member_view(c["sub"])})
    if not rsvp.is_open(conf):
        return resp(400, {"error": "rsvp_closed"})
    rsvp_new_request(c["sub"], sid, note, profile, guest or "", conf)
    return resp(200, {"rsvp": rsvp_member_view(c["sub"])})


def admin_ident(sub, p):
    """Admin views only: who this really is. The private photo Chad uploaded (signed link, 1 h) when there is one, else
    the member's public avatar; display name + internal (real) name. Never in member-facing responses."""
    return {"pid": public_id(sub) if sub else "", "name": p.get("name", ""), "internalName": p.get("internalName", ""),
            "photo": photos.private_url(sub) if sub else None, "avatar": photos.avatar_view(p) if p else None}


def admin_faces(ctx, subs):
    """Member-facing lists (leaderboard, Cinema Twin) opened BY AN ADMIN (Chad 2026-12-30): {sub: {photo, internalName}}.
    Anyone else gets {} (the keys aren't even in the response). Never put the result in a shared cache."""
    if not ctx["admin"] or not subs:
        return {}
    profs = store.profiles(subs)
    return {s: {"photo": photos.private_url(s), "internalName": (profs.get(s) or {}).get("internalName", "")} for s in subs}


def rsvp_guest_admin(gsub):
    """Admin only: who the linked +1 is (photo, names, contacts, member page)."""
    if not gsub:
        return None
    gp = store.get_profile(gsub) or {}
    return {**admin_ident(gsub, gp), "sub": gsub, "email": gp.get("email", ""), "telegram": show_telegram(gp.get("telegram")),
            **whatsapp_fields(gp)}


RSVP_ORDER = {"requested": 0, "waitlist": 1, "approved": 2, "cancelled": 3, "declined": 4}


def rsvp_admin_screening(sid):
    s = screenings.get(sid) or {}
    conf = rsvp.get_conf(sid, rsvp_defaults())
    items = rsvp.for_screening(sid)
    profs = store.profiles([it["PK"][7:] for it in items])
    approved = rsvp.approved_count(sid, items)
    taken = rsvp.seats_taken(sid, items)
    past = s.get("date", "") < screenings.today_kyiv()
    rows = []
    for it in sorted(items, key=lambda x: x.get("at", "")):
        sub = it["PK"][7:]
        p = profs.get(sub) or {}
        rows.append({**admin_ident(sub, p), "sub": sub, "status": it.get("status", "requested"), "shown": rsvp.member_status(it, conf, taken),
                     "tier": rsvp.get_tier(sub),
                     "decisionNote": it.get("decisionNote", ""),
                     "note": it.get("note", ""), "guest": it.get("guest", ""), "guestDropped": it.get("guestDropped", ""), "at": it.get("at", ""), "decidedAt": it.get("decidedAt", ""),
                     "guestMember": rsvp_guest_admin(it.get("guestSub")), "guestLinkOut": bool(it.get("guestToken")),
                     "noShow": bool(it.get("noShow")), "name": p.get("name", ""), "internalName": p.get("internalName", ""),
                     "email": p.get("email", ""), "telegram": show_telegram(p.get("telegram")), **whatsapp_fields(p),
                     "credits": store.credit_total(store.credits(sub))})
    # undecided first (oldest first), then waitlist, approved, declined
    rows.sort(key=lambda r: (RSVP_ORDER.get(r["shown"], 9), r["at"]))
    walk = [{"id": w["SK"], "name": w.get("name", ""), "seats": int(w.get("seats", 1) or 0), "email": w.get("email", ""),
             "telegram": show_telegram(w.get("telegram")), **whatsapp_fields(w)} for w in rsvp.walkins(sid)]
    return {"screeningId": sid, "date": s.get("date", sid[:10]), "slug": s.get("slug", ""), "title": s.get("title", ""),
            "past": past, "open": rsvp.is_open(conf), "conf": conf, "approved": approved, "seatsTaken": taken, "requests": rows,
            "walkins": walk, "morning": morning_view(sid, True if past else None), "bring": bring_admin_view(sid),
            **invite_admin_view(sid)}


def invite_admin_view(sid):
    """{inviteOnly, invited: [...]} for the admin RSVP box. Admin only."""
    if not rsvp.is_invite_only(sid):
        return {"inviteOnly": False, "invited": []}
    subs = rsvp.invited(sid)
    profs = store.profiles(subs)
    return {"inviteOnly": True, "inviteToken": rsvp.invite_link(sid, "auto"), "invited": [{**admin_ident(x, profs.get(x) or {}), "sub": x,
                                              "telegram": show_telegram((profs.get(x) or {}).get("telegram"))} for x in subs]}


def h_admin_rsvp_invite_link(event, ctx):
    """POST /admin/rsvp-invite-link {screeningId, reset?}: the invite-only screening's private link token (reset = new
    token, old link dead). Sends nothing."""
    b = ctx["body"]
    sid = b.get("screeningId")
    if not valid_sid(sid) or not rsvp.is_rsvp_screening(sid) or not rsvp.is_invite_only(sid):
        return resp(400, {"error": "bad_screening"})
    if b.get("name"):  # readable link name, e.g. christmas-feast-2026
        err = rsvp.set_invite_token(sid, str(b["name"]), ctx["claims"]["email"])
        if err:
            return resp(400 if err == "bad_token" else 409, {"error": err})
        cur = rsvp.invite_link(sid)
        return resp(200, {"token": cur, "name": cur})
    return resp(200, {"token": rsvp.invite_link(sid, ctx["claims"]["email"], bool(b.get("reset")))})


def h_public_invite_check(event, ctx):
    """GET /public/invite-check?t=: is this a live invite link name? Only yes / no (never which screening). Lets the
    site turn /christmas-feast-2026 into the invite flow."""
    t = (event.get("queryStringParameters") or {}).get("t", "")
    sid = rsvp.invite_token_sid(t)
    return resp(200, {"ok": bool(sid and rsvp.is_invite_only(sid) and rsvp.upcoming(sid))})


def linked_guest_approved(sub, sid):
    """True when sub is the linked +1 on an approved request for sid."""
    host = rsvp.guest_of(sub, sid)
    hit = rsvp.get(host, sid) if host else None
    return bool(hit) and hit.get("status") == "approved" and hit.get("guestSub") == sub


def h_rsvp_guest_link(event, ctx):
    """POST /me/rsvp-guest-link {screeningId, reset?}: the member's single-use +1 link (/plusone/<token>). Only while their
    request is still a request (not yet approved) and has no guest. Sends nothing: they send the link to their friend."""
    sub, b = ctx["claims"]["sub"], ctx["body"]
    sid = b.get("screeningId")
    if not valid_sid(sid) or not rsvp.is_rsvp_screening(sid) or not rsvp.upcoming(sid):
        return resp(400, {"error": "bad_screening"})
    it = rsvp.get(sub, sid)
    if not it or it.get("status") != "requested":
        return resp(409, {"error": "guest_locked"})
    if it.get("guest"):
        return resp(409, {"error": "has_guest"})
    tok = rsvp.guest_link(sub, sid, reset=bool(b.get("reset")))
    return resp(200, {"token": tok, "rsvp": rsvp_member_view(sub)})


def h_plusone(event, ctx):
    """POST /me/plusone {token}             = what the link is for (host name, film, date; nothing changes)
                        {token, accept: true, name?, telegram?, whatsapp?} = become the host's +1 (contact rule applies)
                        {screeningId, leave: true} = the linked guest drops out (host keeps their own seat).
    Sends nothing to members; an approved host's guest leaving emails the admin (seat freed)."""
    c, b = ctx["claims"], ctx["body"]
    sub = c["sub"]
    profile, _ = store.ensure_profile(sub, c["email"], c.get("iat"))
    if b.get("leave"):
        sid = b.get("screeningId")
        host = rsvp.guest_of(sub, sid) if valid_sid(sid) else None
        if not host:
            return resp(404, {"error": "not_found"})
        hit = rsvp.get(host, sid) or {}
        rsvp.unlink_guest(host, sid, hit if hit.get("guestSub") == sub else None)
        if hit.get("status") == "approved" and hit.get("guestSub") == sub:
            hp = store.get_profile(host) or {}
            mail_seat_change(sid, hp.get("name") or hp.get("internalName") or "A member",
                             f"is now coming alone: their guest {profile.get('name') or 'their +1'} dropped out (1 seat freed).")
        _elig_cache["data"] = None
        return resp(200, {"rsvp": rsvp_member_view(sub)})
    t = rsvp.guest_token(b.get("token"))
    if not t or not rsvp.upcoming(t["sid"]):
        return resp(404, {"error": "guest_link_invalid"})
    sid, host = t["sid"], t["host"]
    hit = rsvp.get(host, sid) or {}
    if hit.get("guestToken") != b.get("token") or hit.get("status") != "requested":
        return resp(404, {"error": "guest_link_invalid"})
    s = screenings.get(sid) or {}
    hp = store.get_profile(host) or {}
    info = {"screeningId": sid, "slug": s.get("slug", ""), "title": s.get("title", ""), "date": s.get("date", ""),
            "host": hp.get("name") or "A member"}
    if not b.get("accept"):
        return resp(200, info)
    fields, err = contact_fields(b)
    if err:
        return resp(400, {"error": err})
    if fields:
        profile = store.update_profile(sub, fields)
        _board_cache.clear()
    has_wa = bool(profile.get("whatsapp")) and not whatsapp_view(profile["whatsapp"])[1]
    if not (profile.get("name") or "").strip() or not (profile.get("telegram") or has_wa):
        return resp(400, {"error": "contact_required"})
    gate = club_gate(profile, ctx)
    if gate:
        return gate
    try:
        rsvp.accept_guest(b.get("token"), sub, profile["name"].strip())
    except ValueError as e:
        return resp(409 if str(e) != "guest_link_invalid" else 404, {"error": str(e)})
    return resp(200, {**info, "rsvp": rsvp_member_view(sub)})


def h_me_invite(event, ctx):
    """POST /me/invite {token}: a member opened a private invite link (/invite/<token>): put them on that screening's
    invite list. Upcoming invite-only screenings only. Sends nothing; the seat still needs a request + admin approval."""
    sid = rsvp.invite_token_sid((ctx["body"] or {}).get("token"))
    if not sid or not rsvp.is_invite_only(sid) or not rsvp.upcoming(sid):
        return resp(404, {"error": "invite_invalid"})
    sub = ctx["claims"]["sub"]
    store.ensure_profile(sub, ctx["claims"]["email"], ctx["claims"].get("iat"))
    if not rsvp.can_see(sid, sub):
        rsvp.set_invite(sid, sub, True, "link")
    return resp(200, {"screeningId": sid, "slug": (screenings.get(sid) or {}).get("slug", "")})


def h_admin_rsvp_invite(event, ctx):
    """POST /admin/rsvp-invite {screeningId, sub, invite: bool}: add / remove a member on an invite-only screening's
    invite list. Sends nothing (Chad invites people himself)."""
    b = ctx["body"]
    sid, sub = b.get("screeningId"), str(b.get("sub") or "")
    if not valid_sid(sid) or not rsvp.is_rsvp_screening(sid) or not rsvp.is_invite_only(sid):
        return resp(400, {"error": "bad_screening"})
    if not sub or not store.get_profile(sub):
        return resp(404, {"error": "not_found"})
    rsvp.set_invite(sid, sub, bool(b.get("invite", True)), ctx["claims"]["email"])
    return resp(200, invite_admin_view(sid))


def h_admin_rsvps(event, ctx):
    """GET /admin/rsvps[?sid=]: Intermission screenings (upcoming + last 60 days, or one) with settings and requests."""
    sid = (event.get("queryStringParameters") or {}).get("sid", "")
    if sid:
        if not rsvp.is_rsvp_screening(sid):
            return resp(400, {"error": "bad_screening"})
        sids = [sid]
    else:
        from datetime import date as _d, timedelta as _td
        since = (_d.fromisoformat(screenings.today_kyiv()) - _td(days=60)).isoformat()
        # Upcoming first, soonest at the top (Chad 2026-12-15); then past ones, most recent first
        all_ids = [s["id"] for s in screenings.all_screenings() if s.get("event") == "intermission" and s["date"] >= since]
        today = screenings.today_kyiv()
        sids = sorted(x for x in all_ids if x[:10] >= today) + sorted((x for x in all_ids if x[:10] < today), reverse=True)
    return resp(200, {"screenings": pmap(rsvp_admin_screening, sids), "now": rsvp.now_kyiv(),
                      "defaultDetails": rsvp.get_default_details()})


def h_admin_rsvp_default_details(event, ctx):
    """POST /admin/rsvp-default-details {details}: text added to every Intermission approval email (admin only)."""
    details = str(ctx["body"].get("details") or "").replace("\r\n", "\n")
    details = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", details).strip()
    if len(details) > rsvp.MAX_DETAILS:
        return resp(400, {"error": "too_long"})
    rsvp.put_default_details(details, ctx["claims"]["email"])
    return resp(200, {"defaultDetails": details})


def h_admin_rsvp_decide(event, ctx):
    """POST /admin/rsvps {action: approve|approve_solo|decline|noshow|attended, items: [{sub, screeningId}], email?: bool}.
    approve_solo = approve the member without their +1 guest."""
    b = ctx["body"]
    action, items = b.get("action"), b.get("items")
    if action not in ("approve", "approve_solo", "decline", "noshow", "attended") or not isinstance(items, list) or not 1 <= len(items) <= 200:
        return resp(400, {"error": "bad_request"})
    send = b.get("email", True) is not False
    note = clean_text(str(b.get("note") or "").replace("\n", " "), 600)  # optional "Note to the member" (in the email)
    done, mailed = 0, 0
    for x in items:
        sub, sid = str((x or {}).get("sub") or ""), str((x or {}).get("screeningId") or "")
        it = rsvp.get(sub, sid) if sub and sid else None
        if not it:
            continue
        if action in ("noshow", "attended"):
            if it.get("status") != "approved" or not screenings.is_past(sid):
                continue
            rsvp.set_no_show(sub, sid, action == "noshow", ctx["claims"]["email"])
        else:
            status = "declined" if action == "decline" else "approved"
            solo = action == "approve_solo" and bool(it.get("guest"))
            if it.get("status") == status and not solo:
                continue
            rsvp.decide(sub, sid, status, ctx["claims"]["email"], drop_guest=solo, note=note)
            if send and not screenings.is_past(sid) and mail_decision(sub, sid, status, note):
                mailed += 1
            g = (rsvp.get(sub, sid) or {}).get("guestSub") if status == "approved" else None
            if g and send and not screenings.is_past(sid) and mail_decision(g, sid, "approved", note, guest_of=sub):
                mailed += 1  # the linked +1 gets their own approval email (same address + details), from Chad's click
        done += 1
    _elig_cache["data"] = None
    return resp(200, {"done": done, "mailed": mailed})


def h_admin_rsvp_config(event, ctx):
    """POST /admin/rsvp-config {screeningId, seats: int|null, time: "HH:MM"|"", closes: "YYYY-MM-DDTHH:MM"|"", details}."""
    b = ctx["body"]
    sid = b.get("screeningId")
    if not valid_sid(sid) or not rsvp.is_rsvp_screening(sid):
        return resp(400, {"error": "bad_screening"})
    seats = b.get("seats")
    if seats in ("", None):
        seats = None
    else:
        try:
            seats = int(seats)
        except (TypeError, ValueError):
            return resp(400, {"error": "bad_seats"})
        if not 0 <= seats <= 500:
            return resp(400, {"error": "bad_seats"})
    time_ = str(b.get("time") or "").strip()
    if time_ and not TIME_RE.match(time_):
        return resp(400, {"error": "bad_time"})
    closes = str(b.get("closes") or "").strip()[:16]
    if closes and not CLOSES_RE.match(closes):
        return resp(400, {"error": "bad_closes"})
    details = str(b.get("details") or "").replace("\r\n", "\n")
    details = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", details).strip()[:rsvp.MAX_DETAILS]
    rsvp.put_conf(sid, seats, time_, closes, details, ctx["claims"]["email"])
    return resp(200, rsvp_admin_screening(sid))


def h_admin_rsvp_party(event, ctx):
    """POST /admin/rsvp-party {screeningId, sub, size: 0|1|2} or {screeningId, walkinId, size: 0-6 | delete: true}.
    0 = cancelled (seat freed, credit removed). NEVER emails anyone."""
    b = ctx["body"]
    sid = b.get("screeningId")
    if not valid_sid(sid) or not rsvp.is_rsvp_screening(sid):
        return resp(400, {"error": "bad_screening"})
    by = ctx["claims"]["email"]
    if b.get("walkinId"):
        wid = str(b["walkinId"])[:20]
        if b.get("delete"):
            rsvp.delete_walkin(sid, wid)
            return resp(200, rsvp_admin_screening(sid))
        try:
            size = int(b.get("size"))
        except (TypeError, ValueError):
            return resp(400, {"error": "bad_size"})
        if not 0 <= size <= 6:
            return resp(400, {"error": "bad_size"})
        try:
            rsvp.set_walkin_seats(sid, wid, size)
        except Exception:
            return resp(404, {"error": "not_found"})
        return resp(200, rsvp_admin_screening(sid))
    try:
        size = int(b.get("size"))
    except (TypeError, ValueError):
        return resp(400, {"error": "bad_size"})
    if not 0 <= size <= rsvp.MAX_PARTY:
        return resp(400, {"error": "bad_size"})
    err = rsvp.set_party(str(b.get("sub") or ""), sid, size, by)
    if err:
        return resp(404 if err == "not_found" else 400, {"error": err})
    _elig_cache["data"] = None
    return resp(200, rsvp_admin_screening(sid))


def h_admin_rsvp_add(event, ctx):
    """POST /admin/rsvp-add {screeningId, sub, guestName?} = add a member as approved;
    {screeningId, name, seats 1-6, telegram?, whatsapp? (+whatsappCountry), email?} = a walk-in who isn't a member.
    NEVER emails anyone (Chad tells them himself)."""
    b = ctx["body"]
    sid = b.get("screeningId")
    if not valid_sid(sid) or not rsvp.is_rsvp_screening(sid):
        return resp(400, {"error": "bad_screening"})
    by = ctx["claims"]["email"]
    if b.get("sub"):
        sub = str(b["sub"])
        if not store.get_profile(sub):
            return resp(404, {"error": "not_found"})
        rsvp.admin_add(sub, sid, clean_text(b.get("guestName"), rsvp.MAX_GUEST), by)
        _elig_cache["data"] = None
        return resp(200, rsvp_admin_screening(sid))
    name = clean_text(b.get("name"), MAX_NAME)
    if not name:
        return resp(400, {"error": "name_required"})
    try:
        seats = int(b.get("seats") or 1)
    except (TypeError, ValueError):
        return resp(400, {"error": "bad_size"})
    if not 1 <= seats <= 6:
        return resp(400, {"error": "bad_size"})
    fields, err = contact_fields({k: b[k] for k in ("telegram", "whatsapp", "whatsappCountry") if k in b})
    if err:
        return resp(400, {"error": err})
    email = clean_text(b.get("email"), 200).lower()
    if email and not EMAIL_RE.match(email):
        return resp(400, {"error": "bad_email"})
    rsvp.add_walkin(sid, name, seats, fields.get("telegram", ""), fields.get("whatsapp", ""), email, by)
    return resp(200, rsvp_admin_screening(sid))


RSVP_MSG_MAX = 30


def rsvp_message_recipients(sid):
    """[(email, name)] for a note to everyone coming: approved members (not no-show) + their linked +1s + walk-ins with
    seats and an email."""
    out, seen = [], set()
    items = [it for it in rsvp.for_screening(sid) if it.get("status") == "approved" and not it.get("noShow")]
    subs = [it["PK"][7:] for it in items] + [it["guestSub"] for it in items if it.get("guestSub") and it.get("guest")]  # + linked +1s
    profs = store.profiles(subs)
    for x in subs:
        p = profs.get(x) or {}
        e = (p.get("email") or "").strip().lower()
        if e and e not in seen:
            seen.add(e)
            out.append((e, p.get("name", "")))
    for w in rsvp.walkins(sid):
        e = (w.get("email") or "").strip().lower()
        if int(w.get("seats", 1) or 0) > 0 and e and e not in seen:
            seen.add(e)
            out.append((e, w.get("name", "")))
    return out


def h_admin_rsvp_message(event, ctx):
    """POST /admin/rsvp-message {screeningId, text, confirm: true, count: N, again?: bool}: Chad's own note to everyone
    coming, one email each. Only on his click + confirm with the exact recipient count (refused if it changed); upcoming
    screenings only; at most RSVP_MSG_MAX; the same text again within 10 min needs again=true."""
    import hashlib
    b = ctx["body"]
    sid = b.get("screeningId")
    if not valid_sid(sid) or not rsvp.is_rsvp_screening(sid):
        return resp(400, {"error": "bad_screening"})
    if not rsvp.upcoming(sid):
        return resp(400, {"error": "not_upcoming"})
    text = str(b.get("text") or "").replace("\r\n", "\n")
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", text).strip()[:2000]
    if not text:
        return resp(400, {"error": "text_required"})
    rcpt = rsvp_message_recipients(sid)
    if b.get("confirm") is not True or b.get("count") != len(rcpt):
        return resp(409, {"error": "confirm_count", "count": len(rcpt)})
    if len(rcpt) > RSVP_MSG_MAX:
        return resp(400, {"error": "too_many", "count": len(rcpt)})
    h = hashlib.sha256(text.encode()).hexdigest()[:16]
    key = {"PK": "RSVPMSG", "SK": f"{sid}#{h}"}
    prev = store.table().get_item(Key=key).get("Item")
    if prev and not b.get("again") and time.time() - float(prev.get("epoch", 0)) < 600:
        return resp(409, {"error": "already_sent", "at": prev.get("at", "")})
    film = rsvp_film_line(sid)
    sent = 0
    for email, name in rcpt:
        hi = f"Hi {name},\n\n" if name else ""
        if mailer.send(email, f"{film}: a note from Kyiv Cinema Society", f"{hi}{text}\n\nKyiv Cinema Society\n", "rsvp-message"):
            sent += 1
    store.table().put_item(Item={**key, "at": store.now_iso(), "epoch": int(time.time()), "n": sent, "by": ctx["claims"]["email"]})
    return resp(200, {"sent": sent, "count": len(rcpt)})


def h_claim(event, ctx):
    """POST /me/claims {screeningId, attended: true|false} - the "I was there" honor claim."""
    c = ctx["claims"]
    sid = ctx["body"].get("screeningId")
    if not valid_sid(sid):
        return resp(400, {"error": "bad_screening"})
    if not screenings.is_past(sid):
        return resp(400, {"error": "not_past"})
    store.ensure_profile(c["sub"], c["email"], c.get("iat"))
    result = "removed"
    if ctx["body"].get("attended", True):
        # Members with an imported ticket purchase on record get the instant "I was there" credit. Everyone else gets a
        # pending request: no credit (voting threshold, badges, recap, rating) until an admin approves it.
        if store.has_ticket_history(c["sub"]):
            result = store.claim_honor(c["sub"], sid)
        elif any(store.is_screening_credit(x) and x["screeningId"] == sid for x in store.credits(c["sub"])):
            result = "exists"
        else:
            store.add_claim_request(c["sub"], sid)
            result = "pending"
    else:
        store.unclaim_honor(c["sub"], sid)
        store.remove_claim_request(c["sub"], sid)
    summary, ach, _ = member_payload(c["sub"])
    return resp(200, {"result": result, "credits": summary, "achievements": ach})


def h_missed(event, ctx):
    """POST /me/missed {screeningId, missed: true|false}: "I missed it" (Chad 2026-12-28). A ticket or an approved seat counts as
    attended once the date passes; this takes it out of the member's films, credits, badges and votes. The ticket stays on
    record; false puts it back. Only for a past screening the member has a credit for."""
    c = ctx["claims"]
    sid, missed = ctx["body"].get("screeningId"), ctx["body"].get("missed", True) is not False
    if not valid_sid(sid):
        return resp(400, {"error": "bad_screening"})
    if not screenings.is_past(sid):
        return resp(400, {"error": "not_past"})
    if not store.set_missed(c["sub"], sid, missed):
        return resp(409, {"error": "not_credited"})
    rsvp.mark_missed(c["sub"], sid, missed)
    _elig_cache["data"] = None
    _board_cache.clear()
    summary, ach, _ = member_payload(c["sub"])
    return resp(200, {"missed": missed, "credits": summary, "achievements": ach})


# ---------------- "Continue with Google" (Cognito federation; email code stays the other option) ----------------

GOOGLE_SM_NAME = "kcs-members/google-oauth"
SOCIAL_CLIENT_NAME = "kcs-members-web-google"
GOOGLE_ID_RE = re.compile(r"^[0-9]+-[a-z0-9]+\.apps\.googleusercontent\.com$")
_auth_cache = {"at": -1e9, "data": None}


def site_url():
    return os.environ.get("SITE_URL", "").rstrip("/")


def google_saved():
    """{client_id, client_secret} from Secrets Manager (the copy Chad saved), or {}."""
    import boto3
    try:
        return json.loads(boto3.client("secretsmanager").get_secret_value(SecretId=GOOGLE_SM_NAME)["SecretString"] or "{}")
    except Exception:  # noqa: BLE001 - not set up yet
        return {}


def social_client_id():
    it = store.table().get_item(Key={"PK": "CONFIG", "SK": "AUTH"}).get("Item") or {}
    return it.get("googleClientId", "")


def h_public_auth(event, ctx):
    """GET /public/auth: what the sign-in page needs (no secrets): Google on/off, the app client id and the Cognito domain."""
    if _auth_cache["data"] is None or time.monotonic() - _auth_cache["at"] > 60:
        cid = social_client_id()
        _auth_cache.update(at=time.monotonic(), data={"google": bool(cid), "clientId": cid, "domain": os.environ.get("AUTH_DOMAIN", ""),
                                                      "redirectUri": site_url() + "/auth/callback"})
    return resp(200, _auth_cache["data"])


def google_setup_info():
    dom = os.environ.get("AUTH_DOMAIN", "")
    g = google_saved()
    return {"configured": bool(social_client_id()), "saved": bool(g.get("client_id")),
            "clientIdEnd": g.get("client_id", "")[-28:] if g.get("client_id") else "",
            "redirectUri": f"https://{dom}/oauth2/idpresponse" if dom else "", "origin": site_url(), "authDomain": dom}


# Google's email goes into CUSTOM attributes, never onto the user's own `email`: Cognito re-applies the mapping on every
# federated sign-in, and mapping onto `email` overwrote a linked member's sign-in email with their Gmail (2026-12-03).
# The pre-sign-up trigger reads these to find the member's account.
GOOGLE_ATTR_MAPPING = {"custom:google_email": "email", "custom:google_verified": "email_verified"}


def ensure_google_attrs(cg, pool):
    for name in ("google_email", "google_verified"):
        try:
            cg.add_custom_attributes(UserPoolId=pool, CustomAttributes=[{"Name": name, "AttributeDataType": "String", "Mutable": True,
                                                                         "StringAttributeConstraints": {"MinLength": "0", "MaxLength": "256"}}])
        except Exception as e:  # noqa: BLE001
            if "already" not in str(e).lower() and "exist" not in str(e).lower():
                raise


def h_admin_google(event, ctx):
    return resp(200, {"google": google_setup_info()})


def h_admin_google_save(event, ctx):
    """POST /admin/google {clientId, clientSecret}: saved to Secrets Manager (write-only: never returned), then applied to
    Cognito: the Google identity provider (Cognito keeps its own copy to talk to Google) and the app client that offers it."""
    b = ctx["body"]
    cid, sec = str(b.get("clientId") or "").strip(), str(b.get("clientSecret") or "").strip()
    if not GOOGLE_ID_RE.match(cid):
        return resp(400, {"error": "bad_client_id"})
    if not re.match(r"^[A-Za-z0-9_\-]{20,100}$", sec):
        return resp(400, {"error": "bad_client_secret"})
    import boto3
    sm = boto3.client("secretsmanager")
    body = json.dumps({"client_id": cid, "client_secret": sec})
    try:
        sm.put_secret_value(SecretId=GOOGLE_SM_NAME, SecretString=body)
    except Exception as e:  # noqa: BLE001
        if "ResourceNotFound" not in type(e).__name__ and "ResourceNotFound" not in str(e):
            raise
        sm.create_secret(Name=GOOGLE_SM_NAME, SecretString=body, Description="KCS Members: Google OAuth client (Admin -> Sign-in)")
    pool = os.environ.get("USER_POOL_ID", "")
    cg = _cognito()
    details = {"client_id": cid, "client_secret": sec, "authorize_scopes": "openid email profile"}
    mapping = GOOGLE_ATTR_MAPPING
    ensure_google_attrs(cg, pool)
    try:
        cg.describe_identity_provider(UserPoolId=pool, ProviderName="Google")
        cg.update_identity_provider(UserPoolId=pool, ProviderName="Google", ProviderDetails=details, AttributeMapping=mapping)
    except cg.exceptions.ResourceNotFoundException:
        cg.create_identity_provider(UserPoolId=pool, ProviderName="Google", ProviderType="Google", ProviderDetails=details, AttributeMapping=mapping)
    site = site_url()
    cfg = dict(ClientName=SOCIAL_CLIENT_NAME, ExplicitAuthFlows=["ALLOW_REFRESH_TOKEN_AUTH"], PreventUserExistenceErrors="ENABLED",
               EnableTokenRevocation=True, AllowedOAuthFlowsUserPoolClient=True, AllowedOAuthFlows=["code"],
               AllowedOAuthScopes=["openid", "email", "profile"], SupportedIdentityProviders=["Google"],
               CallbackURLs=[site + "/auth/callback"], LogoutURLs=[site + "/"],
               # same session length as email sign-in: 1 h tokens, 365-day refresh
               AccessTokenValidity=1, IdTokenValidity=1, RefreshTokenValidity=365, AuthSessionValidity=15,
               TokenValidityUnits={"AccessToken": "hours", "IdToken": "hours", "RefreshToken": "days"})
    existing = social_client_id()
    if existing:
        cg.update_user_pool_client(UserPoolId=pool, ClientId=existing, **cfg)
    else:
        existing = cg.create_user_pool_client(UserPoolId=pool, GenerateSecret=False, **cfg)["UserPoolClient"]["ClientId"]
        store.table().put_item(Item={"PK": "CONFIG", "SK": "AUTH", "googleClientId": existing, "at": store.now_iso(), "by": ctx["claims"]["email"]})
    _auth_cache["data"] = None
    return resp(200, {"google": google_setup_info()})


# ---------------- ticket sales (Stripe Checkout, test mode until settings.json ticketsLive) ----------------

CURRENCY_RE = re.compile(r"^[a-z]{3}$")
KEY_RE = re.compile(r"^(sk|rk)_(test|live)_[A-Za-z0-9]{10,}$")
WEBHOOK_EVENTS = ["checkout.session.completed", "checkout.session.async_payment_succeeded", "checkout.session.async_payment_failed",
                  "checkout.session.expired", "charge.refunded"]


def live_allowed():
    return bool(settings().get("ticketsLive"))


def ticket_defaults():
    d = dict(settings().get("ticketDefaults") or {})
    if d.get("price") is not None and d.get("currency"):
        d["price"] = stripe_api.to_minor(str(d["price"]), d["currency"])
        d["currency"] = d["currency"].lower()
        return d
    return None


def venue_defaults(venue):
    """settings.json venues: {"<venue name>": {address, addressUk, mapUrl}} (case-insensitive match), else {}."""
    v = (venue or "").strip().lower()
    for name, d in (settings().get("venues") or {}).items():
        if name.strip().lower() == v:
            return d
    return {}


def ticket_conf(sid):
    lp = tickets.last_import_price()
    conf = tickets.get_conf(sid, defaults=ticket_defaults(), default_price=int(lp["price"]) if lp.get("price") is not None else None,
                            default_currency=lp.get("currency") or settings().get("ticketCurrency", ""))
    # Venue address (public screenings only: sellable() refuses Intermission): saved fields, else the venue's defaults.
    vd = venue_defaults(conf.get("venue"))
    conf["addressDefault"] = not conf.get("address") and bool(vd.get("address"))
    for k in ("address", "addressUk", "mapUrl"):
        conf[k] = conf.get(k) or vd.get(k, "")
    conf["time"] = conf.get("time") or settings().get("screeningTime", "19:00")  # every KCS screening starts at 19:00 unless set
    return conf


def screening_times():
    """{sid: "HH:MM"} for every upcoming public screening (calendar, film pages, newsletter)."""
    today, out = screenings.today_kyiv(), {}
    confs = tickets.all_confs()
    dflt = settings().get("screeningTime", "19:00")
    for s in screenings.all_screenings():
        if s["date"] >= today and tickets.sellable(s["id"]):
            out[s["id"]] = (confs.get(s["id"]) or {}).get("time") or dflt
    return out


def short_when(sid, time_, lang):
    """'Wed 6 Jan 2027, 19:30' / 'ср, 6 січня 2027, 19:30' (time omitted when blank)."""
    s = screenings.get(sid) or {}
    from datetime import date as _d
    try:
        d = _d.fromisoformat(s.get("date", sid[:10]))
    except ValueError:
        return sid[:10]
    if lang == "uk":
        days = ["пн", "вт", "ср", "чт", "пт", "сб", "нд"]
        months = ["січня", "лютого", "березня", "квітня", "травня", "червня", "липня", "серпня", "вересня", "жовтня", "листопада", "грудня"]
        txt = f"{days[d.weekday()]}, {d.day} {months[d.month - 1]} {d.year}"
    else:
        txt = d.strftime("%a %-d %b %Y")
    return txt + (f", {time_}" if time_ else "")


def stripe_ready():
    st = stripe_api.status()
    if not st["configured"] or not st["webhook"]:
        return "stripe_not_configured"
    if st["mode"] == "live" and not live_allowed():
        return "live_not_allowed"
    return None


_support_cache = {"at": 0, "rows": None}


def admin_flag_rows():
    """ADMINS rows, cached 60 s (Reply-To and new-order emails read it on every ticket email)."""
    if _support_cache["rows"] is None or time.time() - _support_cache["at"] > 60:
        try:
            _support_cache.update(rows=store.admin_rows(), at=time.time())
        except Exception as e:  # noqa: BLE001 - emails still go, just without Reply-To
            print("admins: read failed", type(e).__name__)
            return []
    return _support_cache["rows"]


def ticket_reply_to():
    """Reply-To for ticket emails = the admin with "Ticket replies go to me" (Admin -> Admins); "" = none."""
    return next((it["SK"] for it in admin_flag_rows() if it.get("replyTo")), "")


REPLY_LINE = "Problem with your ticket? Just reply to this email.\nПроблема з квитком? Просто дайте відповідь на цей лист.\n"


def ticket_mail(to, subject, text, kind, html=None):
    """Every ticket email (confirmation, resend, refund, released / resold, sold out, waiting list, morning-after):
    Reply-To = the ticket-support admin, plus the "Problem with your ticket?" line at the bottom (only when one is set)."""
    rt = ticket_reply_to()
    if rt and html is None:
        text = text.rstrip("\n") + "\n\n" + REPLY_LINE
    return mailer.send(to, subject, text, kind, html=html, reply_to=rt)


def mail_order_notify(sid, session_id, order):
    """Short internal email per new paid order to admins with "Email me new orders" on."""
    to = [it["SK"] for it in admin_flag_rows() if it.get("orderMail")]
    if not to:
        return
    s = screenings.get(sid) or {}
    site = os.environ.get("SITE_URL", "")
    text = (f"New ticket order: {s.get('title', sid)}, {s.get('date', '')}\n\n"
            f"Buyer: {order.get('buyerName') or '-'} <{order.get('email', '')}>\n"
            f"Tickets: {order.get('qty')}" + (f" (guests: {', '.join(order.get('guests') or [])})" if order.get("guests") else "") + "\n"
            f"Amount: {money(order.get('amount', 0), order.get('currency', ''))}" + (" (TEST MODE)" if order.get("mode") == "test" else "") + "\n"
            f"Order code: {order.get('code', '')}\n" + (f"Contact: {order['contact']}\n" if order.get("contact") else "")
            + f"\nOrder in Admin: {site}/admin?tab=tickets&sid={sid}&order={session_id}\n\n"
            "You get this because \"Email me new orders\" is on for you in Admin -> Admins.\n")
    for a in to:
        mailer.send(a, f"New order: {s.get('title', sid)} - {order.get('qty')} ticket{'s' if int(order.get('qty') or 1) > 1 else ''}",
                    text, "order-notify")


def money(minor, currency):
    v = stripe_api.to_major(int(minor), currency)
    return (f"{v:,.2f}" if isinstance(v, float) else f"{v:,}") + " " + currency.upper()


def sweep_holds(sid, process=True):
    """Holds older than 15 min: expire their Checkout Session, then give the seats back. A session Stripe already
    completed keeps its seats ('completing') until the webhook arrives."""
    for h in tickets.expired_holds(sid):
        sess = h.get("sessionId")
        if sess:
            try:
                stripe_api.request("POST", f"/checkout/sessions/{sess}/expire")
            except stripe_api.StripeError:
                try:
                    st = stripe_api.request("GET", f"/checkout/sessions/{sess}").get("status")
                except stripe_api.StripeError:
                    continue  # Stripe unreachable: try again on the next sweep
                if st == "complete":
                    tickets.set_hold(sid, h["SK"], status="completing")
                    continue
                if st == "open":
                    continue
        tickets.release(sid, h["SK"], from_status=("held",))
    if process:
        process_waitlist(sid)


# ---------------- announcement heads-up (Cinephiles hear 24 h early) ----------------

HEADSUP_HOURS = 24


def cinephile_min():
    """Credits needed for the Cinephile tier (badge config; admin-editable), else the 3rd default tier."""
    tiers = store.get_tiers()
    for tr in tiers:
        if tr["en"].strip().lower() == "cinephile":
            return int(tr["min"])
    return int(store.DEFAULT_TIERS[2]["min"])


def cinephile_line(lang):
    n = cinephile_min()
    return (f"Cinephiles ({n}+ screenings) hear about new screenings 24 hours early." if lang == "en"
            else f"Кінофіли ({n}+ показів) дізнаються про нові покази на 24 години раніше.")


def cinephile_members(include_opted_out=False):
    """Profiles of members at Cinephile level or above (credit totals, same as the badge)."""
    need = cinephile_min()
    subs = [s for s, n in store.credit_totals().items() if n >= need]
    return [p for p in store.profiles(subs).values() if p.get("email") and (include_opted_out or not p.get("newsOff"))]


def headsup_state(sid):
    return store.table().get_item(Key={"PK": "HEADSUP", "SK": sid}).get("Item") or {}


def kyiv_epoch(v):
    from zoneinfo import ZoneInfo
    return int(datetime.fromisoformat(v).replace(tzinfo=ZoneInfo("Europe/Kyiv")).timestamp())


def mail_headsup(sid, conf, to):
    s = screenings.get(sid) or {}
    film = rsvp_film_line(sid)
    link = f"{os.environ.get('SITE_URL', '')}/film/{s.get('slug', '')}#tickets"
    sd = dict(s, id=sid)
    text = (f"You get first pick: {film}, {short_when(sid, conf.get('time', ''), 'en')}. Tickets are on sale now.\n\n"
            + ticket_where_lines(conf, sd, "en") + f"\nBuy: {link}\n\n"
            "As a Cinephile you hear about new screenings 24 hours before everyone else.\n\n---\n\n"
            f"Ви обираєте першими: {film}, {short_when(sid, conf.get('time', ''), 'uk')}. Квитки вже в продажу.\n\n"
            + ticket_where_lines(conf, sd, "uk") + f"\nКупити: {link}\n\n"
            "Як Кінофіл ви дізнаєтеся про нові покази на 24 години раніше за всіх.\n\n---\n"
            f"Don't want these? / Не хочете таких листів? {os.environ.get('SITE_URL', '')}/profile\n\nKyiv Cinema Society\n")
    return mailer.send(to, f"You get first pick: {film} / Ви обираєте першими", text, "headsup")


def send_headsup(sid, conf):
    """Once per screening (conditional claim), to every opted-in Cinephile+; logs each recipient."""
    try:
        store.table().update_item(Key={"PK": "HEADSUP", "SK": sid}, UpdateExpression="SET sendingAt = :t, announceAt = :a",
                                  ConditionExpression="attribute_not_exists(sentAt) AND attribute_not_exists(sendingAt)",
                                  ExpressionAttributeValues={":t": store.now_iso(), ":a": conf.get("announceAt", "")})
    except Exception as e:
        if store._is_conditional_fail(e):
            return 0
        raise
    n = 0
    for p in cinephile_members():
        if mail_headsup(sid, conf, p["email"]):
            n += 1
            store.table().put_item(Item={"PK": f"HEADSUPLOG#{sid}", "SK": p["sub"], "at": store.now_iso()})
    store.table().update_item(Key={"PK": "HEADSUP", "SK": sid}, UpdateExpression="SET sentAt = :t, sent = :n",
                              ExpressionAttributeValues={":t": store.now_iso(), ":n": n})
    print(f"heads-up: {sid} sent to {n}")
    return n


def announce_tick():
    """Send each screening's heads-up once it is within 24 h of its public announcement (and on sale)."""
    now = int(time.time())
    for sid, it in tickets.all_confs().items():
        a = it.get("announceAt")
        if not a or not tickets.sellable(sid):
            continue
        st = headsup_state(sid)
        if st.get("sentAt") or st.get("sendingAt") or st.get("skipped") == a:
            continue
        t_ann = kyiv_epoch(a)
        if now >= t_ann:
            continue  # announced already (tick missed the window): never a late "first pick"
        if now >= t_ann - HEADSUP_HOURS * 3600:
            conf = ticket_conf(sid)
            if tickets.is_open(conf, sid):
                send_headsup(sid, conf)


def h_admin_cinephiles_csv(event, ctx):
    """GET /admin/cinephiles/csv: currently eligible members' emails (for tagging in Mailchimp). All Cinephile+ members,
    with their heads-up opt-out shown."""
    import io
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Email", "Name", "Credits", "Heads-up emails"])
    totals = store.credit_totals()
    for p in sorted(cinephile_members(include_opted_out=True), key=lambda p: p["email"]):
        w.writerow([p["email"], p.get("name", ""), totals.get(p["sub"], 0), "off" if p.get("newsOff") else "on"])
    return resp(200, {"csv": buf.getvalue(), "filename": f"kcs-cinephiles-{screenings.today_kyiv()}.csv", "min": cinephile_min()})


# ---------------- waiting list (sold-out public screenings) ----------------

def kyiv_clock(epoch, lang):
    from zoneinfo import ZoneInfo
    d = datetime.fromtimestamp(int(epoch), ZoneInfo("Europe/Kyiv"))
    if lang == "uk":
        months = ["січня", "лютого", "березня", "квітня", "травня", "червня", "липня", "серпня", "вересня", "жовтня", "листопада", "грудня"]
        return f"{d.day} {months[d.month - 1]}, {d.strftime('%H:%M')} (за Києвом)"
    return d.strftime("%a %-d %b, %H:%M") + " (Kyiv time)"


def mail_offer(sid, w, conf):
    p = store.get_profile(w["sub"]) or {}
    s = screenings.get(sid) or {}
    film, n = rsvp_film_line(sid), int(w["offerQty"])
    link = f"{os.environ.get('SITE_URL', '')}/film/{s.get('slug', '')}#tickets"
    sd = dict(s, id=sid)
    text = (f"Good news: {'a seat has' if n == 1 else f'{n} seats have'} opened up for {film}.\n\n"
            + ticket_where_lines(conf, sd, "en")
            + f"\nWe're holding {'it' if n == 1 else 'them'} for you until {kyiv_clock(w['offerExpires'], 'en')}.\n"
            f"Buy here (sign in with this email address): {link}\n\n"
            "If you don't buy by then, the seats go to the next person on the waiting list. If you no longer need them, "
            "open the link and click \"I don't need them\" so the next person gets them sooner.\n\nKyiv Cinema Society\n\n---\n\n"
            f"Добра новина: на фільм {film} звільнил{'ося місце' if n == 1 else f'ося місць: {n}'}.\n\n"
            + ticket_where_lines(conf, sd, "uk")
            + f"\nМи тримаємо {'його' if n == 1 else 'їх'} для вас до {kyiv_clock(w['offerExpires'], 'uk')}.\n"
            f"Купити (увійдіть з цією адресою): {link}\n\n"
            "Якщо ви не купите до цього часу, місця перейдуть до наступної людини в черзі. Якщо вони вам більше не потрібні, "
            "відкрийте посилання й натисніть «Мені не потрібно», щоб наступна людина отримала їх швидше.\n\nKyiv Cinema Society\n")
    return ticket_mail(p.get("email", ""), f"Seats for you: {film} / Місця для вас", text, "waitlist-offer")


def make_offer(sid, w, conf):
    """Reserve the entry's seats (atomic, never above capacity) and move it waiting -> offered. True if offered."""
    qty = int(w["qty"])
    if not tickets._add_taken(sid, qty, conf["capacity"]):
        return False
    new = tickets.wait_set(sid, w["SK"], "waiting", offerQty=qty, offerAt=store.now_iso(), offerExpires=tickets.offer_deadline(sid, conf),
                           holdId="", **{"status": "offered"})
    if not new:
        tickets._add_taken(sid, -qty)  # left / removed / offered meanwhile: give the seats back
        return False
    mail_offer(sid, new, conf)
    return True


def end_offer(sid, sub, to_status, from_status=("offered",)):
    """offered -> to_status, seats back to the pool. Returns the old offer qty (0 if it wasn't offered)."""
    new = tickets.wait_set(sid, sub, from_status, endedAt=store.now_iso(), **{"status": to_status})
    if not new:
        return 0
    n = int(new.get("offerQty", 0)) if "offered" in from_status else 0
    if n:
        tickets._add_taken(sid, -n)
    return n


def offer_busy(sid, w, now):
    """An offer whose checkout is in progress keeps its seats past the deadline until that checkout ends."""
    h = tickets.get_hold(sid, w["holdId"]) if w.get("holdId") else None
    return bool(h and (h.get("status") == "completing" or (h.get("status") == "held" and int(h.get("expires", 0)) > now)))


def process_waitlist(sid, conf=None):
    """Expire overdue offers, then offer free seats to waiting members in queue order (skipping a request larger than
    what is free, so it keeps its place for the next big enough block). Returns the number of offers made."""
    if not tickets.sellable(sid):
        return 0
    conf = conf or ticket_conf(sid)
    entries = tickets.wait_entries(sid)
    if not any(w.get("status") in tickets.WAIT_ACTIVE for w in entries):
        return 0
    now = int(time.time())
    for w in entries:
        if w.get("status") == "offered" and int(w.get("offerExpires", 0)) <= now and not offer_busy(sid, w, now):
            end_offer(sid, w["SK"], "expired")
    if conf.get("capacity") is None or not tickets.is_open(conf, sid):
        return 0
    made = 0
    # A concurrent run that loses the race for an entry holds its seats for a moment before giving them back, so this
    # pass can see the pool as full and skip the next member. Whoever hit contention passes again after its own seats
    # are back, so a freed seat is never left unoffered until the next tick.
    for _ in range(5):
        lost = False
        for w in tickets.wait_entries(sid):
            if w.get("status") != "waiting":
                continue
            free = int(conf["capacity"]) - tickets.taken(sid)
            if free <= 0:
                break
            if int(w["qty"]) <= free:
                if make_offer(sid, w, conf):
                    made += 1
                else:
                    lost = True
        if not lost:
            break
    return made


def tickets_tick(event=None):
    """Every 5 min from .github/workflows/ticket-tick.yml (aws lambda invoke {"kcsTick": true}) and at most once a minute
    per container on page loads (maybe_tick): end abandoned checkouts, expire offers, pass seats on. Safe any time."""
    today = screenings.today_kyiv()
    confs = tickets.all_confs()
    dflt = ticket_defaults()
    sids = set(confs) | ({x["id"] for x in screenings.all_screenings() if x["date"] >= dflt.get("from", "9999")} if dflt else set())
    n = 0
    for sid in sorted(sids):
        s = screenings.get(sid)
        if not s or s["date"] < today or not tickets.sellable(sid):
            continue
        try:
            sweep_holds(sid)
            n += process_waitlist(sid)
        except Exception as e:  # noqa: BLE001 - one screening's problem must not stop the others
            print("tickets tick:", sid, type(e).__name__, str(e)[:200])
    try:
        polls_tick()
        announce_tick()
    except Exception as e:  # noqa: BLE001
        print("tick (polls / heads-up):", type(e).__name__, str(e)[:200])
    try:
        newsletter_tick()
    except Exception as e:  # noqa: BLE001
        print("tick (newsletter):", type(e).__name__, str(e)[:200])
    try:
        morning_tick()
    except Exception as e:  # noqa: BLE001
        print("tick (morning-after):", type(e).__name__, str(e)[:200])
    try:
        activity_digest_tick()
    except Exception as e:  # noqa: BLE001
        print("tick (activity digest):", type(e).__name__, str(e)[:200])
    if n:
        print("tickets tick: offers made", n)
    return {"ok": True, "offers": n}


def wait_view(sid, w, entries=None):
    s = screenings.get(sid) or {}
    out = {"screeningId": sid, "title": s.get("title", ""), "slug": s.get("slug", ""), "date": s.get("date", sid[:10]),
           "qty": int(w.get("qty", 1)), "status": w.get("status", ""), "at": w.get("at", "")}
    if w.get("status") == "waiting":
        out["position"] = tickets.wait_position(sid, w["SK"], entries)
    if w.get("status") == "offered":
        out.update({"offerQty": int(w.get("offerQty", 0)), "offerExpires": int(w.get("offerExpires", 0))})
    return out


def h_ticket_waitlist(event, ctx):
    """POST /me/tickets/waitlist {screeningId, qty 1-4} join | {screeningId, leave: true} leave (also declines an offer)."""
    c, b = ctx["claims"], ctx["body"]
    sid = b.get("screeningId")
    if not valid_sid(sid) or not tickets.sellable(sid):
        return resp(400, {"error": "bad_screening"})
    conf = ticket_conf(sid)
    if b.get("leave"):
        n = end_offer(sid, c["sub"], "left")
        if not n:
            tickets.wait_set(sid, c["sub"], "waiting", endedAt=store.now_iso(), **{"status": "left"})
        process_waitlist(sid, conf)
        return resp(200, {"waitlist": None})
    if not conf["on"] or not tickets.is_open(conf, sid):
        return resp(400, {"error": "sales_closed"})
    if stripe_api.status()["mode"] != "live" and not ctx["admin"]:
        return resp(403, {"error": "test_mode_admin_only"})
    gate = club_gate(store.ensure_profile(c["sub"], c["email"], c.get("iat"))[0], ctx)
    if gate:
        return gate
    try:
        qty = int(b.get("qty", 1))
    except (TypeError, ValueError):
        return resp(400, {"error": "bad_qty"})
    if not 1 <= qty <= tickets.MAX_QTY:
        return resp(400, {"error": "bad_qty"})
    sweep_holds(sid)
    process_waitlist(sid, conf)
    left = tickets.seats_left(sid, conf)
    if left is None or left >= qty:
        return resp(409, {"error": "not_sold_out", "left": left})  # seats are free: buy them instead
    store.ensure_profile(c["sub"], c["email"], c.get("iat"))
    if not tickets.wait_join(sid, c["sub"], qty):
        return resp(409, {"error": "already_waiting"})
    process_waitlist(sid, conf)  # seats may have freed up in between
    w = tickets.wait_get(sid, c["sub"])
    return resp(200, {"waitlist": wait_view(sid, w)})


def resale_refund(sid, o, k, conf):
    """k seats of listed order o (already updated: resaleSold includes them) were bought by someone else. Donated (every
    release since 2026-12-23, tickets are non-refundable): no refund, no email; once all its seats are taken the attendance
    credit goes. Older listings were promised a refund per resold seat: refund them."""
    if o.get("donated"):
        if int(o.get("resaleSold", 0)) >= int(o["qty"]):
            if not any(x["SK"] != o["SK"] and x.get("sub") == o["sub"] and x.get("status") == "paid" and not x.get("donated")
                       for x in tickets.orders(sid)):
                tickets.remove_credit(o["sub"], sid, o["SK"])
            _elig_cache["data"] = None
        return
    qty, amount = int(o["qty"]), int(o.get("amount", 0))
    sold, done = int(o.get("resaleSold", 0)), int(o.get("resaleRefunded", 0))
    final = sold >= qty
    refund = amount - done if final else (amount // qty) * k
    film = rsvp_film_line(sid)
    if final:
        tickets.mark_refunded(sid, o["SK"], "resale")  # first, so Stripe's charge.refunded event changes no seats
        if not any(x["SK"] != o["SK"] and x.get("sub") == o["sub"] and x.get("status") == "paid" for x in tickets.orders(sid)):
            tickets.remove_credit(o["sub"], sid, o["SK"])
        _elig_cache["data"] = None
    err = ""
    if refund > 0:
        try:
            stripe_api.request("POST", "/refunds", {"payment_intent": o["paymentIntent"], "amount": refund},
                               idempotency_key=f"resale-{o['SK']}-{sold}")
        except stripe_api.StripeError as e:
            err = e.code or "stripe_error"
            print("tickets: resale refund failed:", err)
    store.table().update_item(Key={"PK": f"TORDER#{sid}", "SK": o["SK"]}, UpdateExpression="SET resaleRefunded = :r, resaleError = :e",
                              ExpressionAttributeValues={":r": done + (0 if err else refund), ":e": err})
    m = money(refund, o.get("currency", ""))
    if final:
        en = f"Someone on the waiting list bought your released ticket{'s' if qty > 1 else ''} for {film}, so we've refunded you: {m}."
        uk = f"Хтось із черги купив ваш{'і' if qty > 1 else ''} звільнен{'і квитки' if qty > 1 else 'ий квиток'} на {film}, тож ми повернули кошти: {m}."
    else:
        en = f"Someone bought {k} of your {qty} released seats for {film}, so we've refunded {m}. Your other {qty - sold} seat{'s are' if qty - sold > 1 else ' is'} still on offer; until someone buys {'them' if qty - sold > 1 else 'it'}, {'they stay' if qty - sold > 1 else 'it stays'} yours."
        uk = f"Хтось купив {k} з ваших {qty} звільнених місць на {film}, тож ми повернули {m}. Решта ({qty - sold}) ще пропонується черзі; доки їх не куплять, вони залишаються вашими."
    ticket_mail(o.get("email", ""), f"Refund: {film} / Повернення коштів",
                en + " It can take a few days to reach your card.\n\n" + uk + " Кошти надійдуть на картку протягом кількох днів.\n\nKyiv Cinema Society\n",
                "ticket-resold")


def settle_resale(sid, conf):
    n = tickets.take_resale(sid, conf["capacity"]) if conf.get("capacity") is not None else 0
    for o, k in tickets.allocate_resale(sid, n):
        resale_refund(sid, o, k, conf)


def h_ticket_cant_come(event, ctx):
    """POST /me/tickets/cant-come {screeningId, orderId}: the buyer donates a paid ticket (non-refundable, Chad 2026-12-23):
    its seats are offered to someone else and nothing is refunded."""
    c, b = ctx["claims"], ctx["body"]
    sid, oid = str(b.get("screeningId") or ""), str(b.get("orderId") or "")
    o = tickets.get_order(sid, oid) if valid_sid(sid) and tickets.sellable(sid) else None
    if not o or o.get("sub") != c["sub"]:
        return resp(404, {"error": "not_found"})
    conf = ticket_conf(sid)
    if o.get("status") != "paid" or o.get("resale"):
        return resp(409, {"error": "not_releasable"})
    if (screenings.get(sid) or {}).get("date", "") < screenings.today_kyiv() or tickets.now_kyiv() >= conf["closes"]:
        return resp(400, {"error": "sales_closed"})
    tickets.ensure_sold(sid)
    o = tickets.list_resale(sid, oid, c["sub"])
    if not o:
        return resp(409, {"error": "not_releasable"})
    qty, film = int(o["qty"]), rsvp_film_line(sid)
    ticket_mail(o.get("email", ""), f"Ticket donated: {film} / Квиток подаровано",
                f"Thank you for letting us know you can't come to {film}. You've donated your {f'{qty} tickets' if qty > 1 else 'ticket'}, "
                f"so {'your seats' if qty > 1 else 'your seat'} can go to someone else. Tickets are non-refundable, so there's no refund.\n\n"
                "We hope to see you at the next one.\n\n"
                f"Дякуємо, що повідомили, що не зможете прийти на {film}. Ви подарували {f'свої квитки ({qty})' if qty > 1 else 'свій квиток'}, "
                f"тож {'ваші місця можуть' if qty > 1 else 'ваше місце може'} дістатися комусь іншому. Квитки не підлягають поверненню, тож кошти не повертаються.\n\n"
                "Сподіваємося побачити вас наступного разу.\n\nKyiv Cinema Society\n",
                "ticket-released")
    process_waitlist(sid, conf)
    return resp(200, {"ticket": ticket_order_view(o)})


def h_admin_ticket_waitlist(event, ctx):
    """POST /admin/tickets/waitlist {screeningId, sub, action: offer | remove}."""
    b = ctx["body"]
    sid, sub, act = str(b.get("screeningId") or ""), str(b.get("sub") or ""), b.get("action")
    if not valid_sid(sid) or not tickets.sellable(sid):
        return resp(400, {"error": "bad_screening"})
    w = tickets.wait_get(sid, sub)
    if not w:
        return resp(404, {"error": "not_found"})
    conf = ticket_conf(sid)
    if act == "remove":
        if not end_offer(sid, sub, "removed"):
            if not tickets.wait_set(sid, sub, "waiting", endedAt=store.now_iso(), **{"status": "removed"}):
                return resp(409, {"error": "not_active"})
        process_waitlist(sid, conf)
        return resp(200, {"ok": True})
    if act == "offer":
        if w.get("status") != "waiting":
            return resp(409, {"error": "not_waiting"})
        sweep_holds(sid, process=False)  # free abandoned seats, but let the admin's choice take them
        if not make_offer(sid, w, conf):
            return resp(409, {"error": "not_enough_free", "free": tickets.seats_left(sid, conf)})
        return resp(200, {"ok": True})
    return resp(400, {"error": "bad_action"})


def ticket_public_view(sid, conf):
    left = tickets.seats_left(sid, conf)
    return {"price": conf["price"], "currency": conf["currency"], "time": conf.get("time", ""), "venue": conf.get("venue", ""),
            "address": conf.get("address", ""), "addressUk": conf.get("addressUk", ""), "mapUrl": conf.get("mapUrl", ""),
            "open": tickets.is_open(conf, sid), "left": left, "soldOut": left == 0, "closes": conf["closes"]}


_tick_state = {"at": 0.0}


def maybe_tick():
    """Run the waiting-list tick at most once a minute per container (page loads keep offers moving between the
    scheduled GitHub runs)."""
    if time.time() - _tick_state["at"] < 60:
        return
    _tick_state["at"] = time.time()
    try:
        tickets_tick()
    except Exception as e:  # noqa: BLE001
        print("tickets tick (page load):", type(e).__name__, str(e)[:200])


def h_public_tickets(event, ctx):
    """GET /public/tickets: screenings selling tickets now (price, seats left, open). Buying needs sign-in."""
    maybe_tick()
    out = {}
    today = screenings.today_kyiv()
    lp = tickets.last_import_price()
    confs = tickets.all_confs()
    dflt = ticket_defaults()
    cands = set(confs) | ({x["id"] for x in screenings.all_screenings() if x["date"] >= dflt.get("from", "9999")} if dflt else set())
    for sid in cands:
        s = screenings.get(sid)
        if not s or s["date"] < today or not tickets.sellable(sid):
            continue
        conf = ticket_conf(sid)
        if conf["on"]:
            out[sid] = ticket_public_view(sid, conf)
    # hosts: {sid: name} for every public screening with a host set (past too, whether or not tickets are on sale)
    hi = host_index()
    hosts = {sid: h["name"] for sid, h in hi.items()}
    host_pids = {sid: public_id(h["sub"]) for sid, h in hi.items() if h["sub"]}  # name links to /member/<pid>
    # testMode: Stripe isn't live, so the site shows Buy ticket to admins only (and checkout refuses everyone else)
    return resp(200, {"tickets": out, "hosts": hosts, "hostPids": host_pids, "testMode": stripe_api.status()["mode"] != "live", "cinephileMin": cinephile_min(),
                      "times": screening_times()})


def h_ticket_checkout(event, ctx):
    """POST /me/tickets/checkout {screeningId, qty 1-4, guests: [name, ...]} -> {url} (Stripe Checkout, hosted).
    Seats are held for 15 minutes; the webhook turns a paid session into tickets."""
    c, b = ctx["claims"], ctx["body"]
    sid = b.get("screeningId")
    if not valid_sid(sid) or not tickets.sellable(sid):
        return resp(400, {"error": "bad_screening"})
    conf = ticket_conf(sid)
    if not tickets.is_open(conf, sid):
        return resp(400, {"error": "sales_closed"})
    try:
        qty = int(b.get("qty", 1))
    except (TypeError, ValueError):
        return resp(400, {"error": "bad_qty"})
    if not 1 <= qty <= tickets.MAX_QTY:
        return resp(400, {"error": "bad_qty"})
    guests = b.get("guests") or []
    if not isinstance(guests, list) or len(guests) > qty - 1:
        return resp(400, {"error": "bad_guests"})
    guests = [g for g in (clean_text(x, 80) for x in guests) if g]
    err = stripe_ready()
    if err:
        return resp(503, {"error": err})
    if stripe_api.status()["mode"] != "live" and not ctx["admin"]:
        return resp(403, {"error": "test_mode_admin_only"})  # members must never pay with a real card on a test checkout
    profile, _ = store.ensure_profile(c["sub"], c["email"], c.get("iat"))
    gate = club_gate(profile, ctx)
    if gate:
        return gate  # members' club: club emails on before buying (Chad 2026-12-12)
    # Step 1 of 2 on OUR page: name on the ticket (required; becomes the display name if the account has none), optional
    # Telegram / WhatsApp saved to the profile (same validation as Profile / RSVP). The email is the account's own.
    fields, ferr = contact_fields({k: b[k] for k in ("telegram", "whatsapp", "whatsappCountry") if k in b})
    if ferr:
        return resp(400, {"error": ferr})
    buyer_name = clean_text(b.get("buyerName"), 80) or profile.get("name", "")
    if not buyer_name:
        return resp(400, {"error": "name_required"})
    if not (profile.get("name") or "").strip():
        fields["name"] = buyer_name
    if fields:
        profile = store.update_profile(c["sub"], fields)
    buyer_email = profile.get("email") or c["email"]
    contact = show_telegram(profile.get("telegram", "")) or profile.get("whatsapp", "")
    sweep_holds(sid)
    offer = None
    if b.get("offer"):
        # waiting-list offer: the offer already holds the seats; buy up to the offered number
        offer = tickets.wait_get(sid, c["sub"])
        if not offer or offer.get("status") != "offered":
            return resp(409, {"error": "offer_gone"})
        if qty > int(offer["offerQty"]):
            return resp(400, {"error": "bad_qty"})
    hold = tickets.reserve(sid, c["sub"], qty, conf["capacity"], offer=bool(offer))
    if not hold:
        return resp(409, {"error": "sold_out", "left": tickets.seats_left(sid, conf)})
    if offer:
        tickets.wait_set(sid, c["sub"], "offered", holdId=hold)
    s = screenings.get(sid)
    site = os.environ.get("SITE_URL", "")
    when = rsvp_label_date(sid, conf.get("time", ""), "en")
    meta = {"sid": sid, "sub": c["sub"], "hold": hold, "qty": str(qty), "guests": json.dumps(guests, ensure_ascii=False)[:480]}
    if buyer_name:
        meta["buyerName"] = buyer_name
    if contact:
        meta["contact"] = contact
    if "newsletter" in b:  # the buyer's newsletter choice next to Buy; acted on only once they've paid
        meta["newsletter"] = "1" if b.get("newsletter") is True else "0"
    if offer:
        meta["offer"] = "1"
    try:
        sess = stripe_api.request("POST", "/checkout/sessions", {
            "mode": "payment", "locale": "auto", "customer_email": buyer_email,  # shown locked on Stripe
            "client_reference_id": hold, "metadata": meta, "payment_intent_data": {"metadata": {"sid": sid, "hold": hold}},
            "line_items": [{"quantity": qty, "price_data": {"currency": conf["currency"], "unit_amount": conf["price"],
                                                            "product_data": {"name": f"{s['title']} - {when}"[:250]}}}],
            "success_url": f"{site}/film/{s['slug']}?ticket=paid&session={{CHECKOUT_SESSION_ID}}#tickets",
            "cancel_url": f"{site}/film/{s['slug']}?ticket=cancelled&hold={hold}#tickets",
            "expires_at": int(time.time()) + 31 * 60,  # Stripe's minimum is 30 min; our hold sweep expires it at 15
        }, idempotency_key=f"checkout-{hold}")
    except stripe_api.StripeError as e:
        tickets.release(sid, hold)
        print("stripe checkout failed:", e.status, e.code)
        return resp(502, {"error": "stripe_error"})
    tickets.set_hold(sid, hold, sessionId=sess["id"])
    return resp(200, {"url": sess["url"]})


def h_public_ticket_checkout(event, ctx):
    """POST /public/tickets/checkout: guest checkout is OFF (Chad 2026-12-04: members club, sign in to buy). Old cached pages
    get a clear answer. Guest orders bought earlier keep working and attach to accounts by email (attach_guest_orders)."""
    return resp(401, {"error": "sign_in_required"})


def h_public_ticket_release(event, ctx):
    """POST /public/tickets/release {screeningId, hold}: a signed-out buyer back from Checkout without paying.
    Only guest holds (no member); the 16-hex hold id from the cancel URL is the capability."""
    return h_ticket_release(event, dict(ctx, claims={"sub": ""}))


def h_ticket_release(event, ctx):
    """POST /me/tickets/release {screeningId, hold}: back from Checkout without paying -> seats go back at once."""
    c, b = ctx["claims"], ctx["body"]
    sid, hold = str(b.get("screeningId") or ""), str(b.get("hold") or "")
    h = tickets.get_hold(sid, hold) if valid_sid(sid) and re.match(r"^[0-9a-f]{16}$", hold) else None
    if not h or h.get("sub") != c["sub"]:
        return resp(404, {"error": "not_found"})
    if h.get("status") == "held":
        if h.get("sessionId"):
            try:
                stripe_api.request("POST", f"/checkout/sessions/{h['sessionId']}/expire")
            except stripe_api.StripeError:
                return resp(200, {"released": False})  # already paid or Stripe unreachable: the webhook / sweep decide
        tickets.release(sid, hold, from_status=("held",))
        return resp(200, {"released": True})
    return resp(200, {"released": False})


def ticket_order_view(o, admin=False):
    s = screenings.get(o["screeningId"]) or {}
    out = {"screeningId": o["screeningId"], "orderId": o["SK"], "title": s.get("title", ""), "slug": s.get("slug", ""),
           "date": s.get("date", o["screeningId"][:10]), "qty": int(o.get("qty", 1)), "guests": list(o.get("guests") or []),
           "amount": int(o.get("amount", 0)), "currency": o.get("currency", ""),
           "status": o.get("status", "paid"), "at": o.get("at", ""), "time": o.get("time", ""), "venue": o.get("venue", "")}
    if o.get("resale"):
        out.update({"resale": o["resale"], "resaleSold": int(o.get("resaleSold", 0)), "resaleRefunded": int(o.get("resaleRefunded", 0)), "donated": bool(o.get("donated"))})
    # current screening settings win (time / venue / address may be set or corrected after the purchase)
    if tickets.sellable(o["screeningId"]):
        cf = ticket_conf(o["screeningId"])
        out["canRelease"] = (out["status"] == "paid" and not o.get("resale") and out["date"] >= screenings.today_kyiv()
                             and tickets.now_kyiv() < cf["closes"])
        out.update({"time": cf.get("time") or out["time"], "venue": cf.get("venue") or out["venue"], "address": cf.get("address", ""),
                    "addressUk": cf.get("addressUk", ""), "mapUrl": cf.get("mapUrl", "")})
    if admin:
        pi = o.get("paymentIntent", "")
        out.update({"code": o.get("code", ""), "sub": o.get("sub", ""), "email": o.get("email", ""), "buyerName": o.get("buyerName", ""), "contact": o.get("contact", ""),
                    "emailWas": list(o.get("emailWas") or []), "resentAt": o.get("resentAt", ""), "paymentIntent": pi, "refundedAt": o.get("refundedAt", ""),
                    "refundedBy": o.get("refundedBy", ""), "mode": o.get("mode", ""),
                    "stripeUrl": f"https://dashboard.stripe.com/{'test/' if o.get('mode') != 'live' else ''}payments/{pi}" if pi else ""})
    return out


def h_my_tickets(event, ctx):
    sub = ctx["claims"]["sub"]
    maybe_tick()
    p = store.get_profile(sub) or {}
    for e in {store.email_key(x) for x in [p.get("email") or ctx["claims"]["email"], *store.linked_emails(sub)] if x}:
        tickets.attach_guest_orders(e, sub)
    items = sorted(tickets.my_orders(sub), key=lambda o: o.get("at", ""), reverse=True)
    today, waits = screenings.today_kyiv(), []
    for w in tickets.my_waits(sub):
        sid = w["PK"].split("#", 1)[1]
        if w.get("status") in tickets.WAIT_ACTIVE and sid >= today:
            waits.append(wait_view(sid, tickets.wait_get(sid, sub) or w))
    return resp(200, {"tickets": [ticket_order_view(o) for o in items], "waitlist": sorted(waits, key=lambda x: x["date"])})


def rsvp_label_date(sid, time_, lang):
    return show_label(sid, {"time": time_}, lang)


def ticket_where_lines(conf, s, lang):
    """When / Where / Map block for the ticket email (address includes the venue name; else just the venue)."""
    venue = conf.get("venue") or s.get("venue") or ""
    addr = (conf.get("addressUk") if lang == "uk" else "") or conf.get("address") or venue
    lab = {"en": ("When", "Where", "Map"), "uk": ("Коли", "Де", "Мапа")}[lang]
    return (f"{lab[0]}: {short_when(s.get('id', ''), conf.get('time', ''), lang)}\n" + (f"{lab[1]}: {addr}\n" if addr else "")
            + (f"{lab[2]}: {conf['mapUrl']}\n" if conf.get("mapUrl") else ""))


def time_fix_orders(email):
    """Real (live), paid, unrefunded orders bought by `email` whose ticket email showed 19:30 (order snapshot time)."""
    out, kw = [], {"FilterExpression": "begins_with(PK, :p) AND email = :e", "ExpressionAttributeValues": {":p": "TORDER#", ":e": email}}
    while True:
        r = store.table().scan(**kw)
        out += [o for o in r["Items"] if o.get("status") == "paid" and o.get("mode") == "live" and o.get("time") == "19:30"
                and not o.get("refundedAt")]
        if "LastEvaluatedKey" not in r:
            return out
        kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]


def h_admin_time_correction(event, ctx):
    """POST /admin/tickets/time-correction {email, send}: the one-off "screenings start at 19:00" correction (approved by
    Chad 2026-12-05) to ONE buyer, listing each of their screenings. Once per address (TIMEFIX/<email>). Never to a
    bootstrap admin (Chad) or the admin notify address. send false = what would be sent."""
    b = ctx["body"]
    email = clean_text(b.get("email"), 254).lower()
    if not EMAIL_RE.match(email):
        return resp(400, {"error": "bad_email"})
    if email_hash(email) in bootstrap_hashes() or email == settings().get("rsvpNotify", "").lower():
        return resp(200, {"skipped": "admin"})
    orders = time_fix_orders(email)
    sids = sorted({o["PK"].split("#", 1)[1] for o in orders})
    if not sids:
        return resp(200, {"skipped": "no_orders"})
    name = next((str(o.get("buyerName") or "").split()[0] for o in orders if str(o.get("buyerName") or "").strip()), "")
    lines_en = "\n".join(f"{rsvp_film_line(x)}, {short_when(x, '', 'en')} starts at 19:00, not 19:30." for x in sids)
    lines_uk = "\n".join(f"{rsvp_film_line(x)}, {short_when(x, '', 'uk')}: початок о 19:00, а не о 19:30." for x in sids)
    text = (f"Hi {name or 'there'}, a quick correction to your ticket email:\n\n{lines_en}\n\nYour ticket is unchanged. See you there!\n\n"
            "Kyiv Cinema Society\n\n---\n\n"
            f"Вітаємо{', ' + name if name else ''}! Невелике уточнення до листа з квитком:\n\n{lines_uk}\n\n"
            "Ваш квиток не змінюється. До зустрічі!\n\nKyiv Cinema Society\n")
    if b.get("send") is not True:
        return resp(200, {"wouldSend": True, "screenings": sids})
    try:
        store.table().put_item(Item={"PK": "TIMEFIX", "SK": email, "at": store.now_iso(), "by": ctx["claims"].get("email", ""),
                                     "screenings": sids}, ConditionExpression="attribute_not_exists(PK)")
    except store.table().meta.client.exceptions.ConditionalCheckFailedException:
        return resp(200, {"skipped": "already_sent"})
    ok = ticket_mail(email, "Small correction: screenings start at 19:00 / Початок показів о 19:00", text, "time-correction")
    if not ok:
        store.table().delete_item(Key={"PK": "TIMEFIX", "SK": email})
    return resp(200, {"sent": bool(ok), "screenings": sids})


def mail_ticket(order, sid, conf, to=None, prefix=""):
    """Ticket email (plain text). to / prefix: [Preview] copy to the clicking admin."""
    s = dict(screenings.get(sid) or {}, id=sid)
    film = rsvp_film_line(sid)
    qty = int(order["qty"])
    g = order.get("guests") or []
    paid = money(order["amount"], order["currency"])
    site = os.environ.get("SITE_URL", "")
    host_en = (f"Hosted by {conf['host']}" + (f" ({site}{host_link(sid, conf)})" if conf.get("hostSub") else "") + "\n" if conf.get("host") else "")
    host_uk = (f"Веде показ: {conf['host']}" + (f" ({site}{host_link(sid, conf)})" if conf.get("hostSub") else "") + "\n" if conf.get("host") else "")
    tg = settings().get("contactTelegram", "")  # KCS Telegram contact link (none on the site yet: Chad to provide)
    sent_en = (f"Ticket for {order['buyerName']}, sent to {to or order['email']}.\n" if order.get("buyerName") else f"Sent to {to or order['email']}.\n") \
        + (f"Wrong email or name? Message us on Telegram: {tg}\n" if tg else "")
    sent_uk = (f"Квиток для {order['buyerName']}, надіслано на {to or order['email']}.\n" if order.get("buyerName") else f"Надіслано на {to or order['email']}.\n") \
        + (f"Неправильний email чи імʼя? Напишіть нам у Telegram: {tg}\n" if tg else "")
    en = (f"Thank you! Your ticket{'s' if qty > 1 else ''} for {film}.\n\n"
          + ticket_where_lines(conf, s, "en") + host_en
          + f"\nTickets: {qty}" + (f" (guests: {', '.join(g)})" if g else "") + f"\nPaid: {paid}\n\n"
          "Your attendance credit appears in your profile after the screening.\n\n"
          f"My tickets: {site}/profile#tickets\n" + cinephile_line("en") + "\n\n" + sent_en)
    uk = (f"Дякуємо! Ваш{'і' if qty > 1 else ''} квит{'ки' if qty > 1 else 'ок'} на фільм {film}.\n\n"
          + ticket_where_lines(conf, s, "uk") + host_uk
          + f"\nКвитків: {qty}" + (f" (гості: {', '.join(g)})" if g else "") + f"\nСплачено: {paid}\n\n"
          "Зарахування відвідування зʼявиться у профілі після показу.\n" + cinephile_line("uk") + "\n\n" + sent_uk)
    subject = f"{prefix}Your ticket{'s' if qty > 1 else ''}: {film} / Ваш квиток"
    return ticket_mail(to or order["email"], subject, en + "\nKyiv Cinema Society\n\n---\n\n" + uk + "\nKyiv Cinema Society\n", "ticket")


def checkout_name(sess):
    """The required "Full name" custom field of the Checkout Session (else the card / billing name Stripe collected)."""
    for f in sess.get("custom_fields") or []:
        if f.get("key") == "fullname":
            v = clean_text(((f.get("text") or {}).get("value") or ""), 80)
            if v:
                return v
    return clean_text((sess.get("customer_details") or {}).get("name") or "", 80)


def fulfil_session(sess):
    """Paid Checkout Session -> order, attendance credit (counts after the date), ticket email. Idempotent."""
    meta = sess.get("metadata") or {}
    sid, sub, hold = meta.get("sid", ""), meta.get("sub", ""), meta.get("hold", "")
    guest = meta.get("guest") == "1"
    if not valid_sid(sid) or not (sub or guest):
        print("stripe webhook: session without our metadata")
        return
    buyer_email = ((sess.get("customer_details") or {}).get("email") or "").strip().lower()
    if guest:
        m = store.member_by_email(buyer_email) if buyer_email else None
        sub = m["sub"] if m else ""
    if tickets.get_order(sid, sess["id"]):
        return
    conf = ticket_conf(sid)
    qty = int(meta.get("qty") or 1)
    tickets.ensure_sold(sid)
    state = tickets.mark_paid(sid, hold) if hold else "missing"
    oversold, extra = False, 0
    if meta.get("offer") and sub:
        # waiting-list purchase: the offer holds the seats (whatever the 15-min checkout hold did)
        w = tickets.wait_set(sid, sub, "offered", boughtAt=store.now_iso(), boughtQty=qty, **{"status": "bought"})
        if w:
            extra = max(0, int(w.get("offerQty", qty)) - qty)  # offered more than bought: the rest goes back
        else:
            oversold = not tickets._add_taken(sid, qty, conf["capacity"])  # the offer had expired: seats again, or refund
    elif state != "paid":
        # the hold had already been released (paid after the 15 min): take the seats again, or refund
        oversold = not tickets._add_taken(sid, qty, conf["capacity"])
    try:
        guests = json.loads(meta.get("guests") or "[]")
    except ValueError:
        guests = []
    p = (store.get_profile(sub) or {}) if sub else {}
    order = {"sub": sub, "email": buyer_email or p.get("email", ""), "buyerName": clean_text(meta.get("buyerName"), 80) or checkout_name(sess),
             "contact": clean_text(meta.get("contact"), 60), "qty": qty, "guests": guests,
             "amount": int(sess.get("amount_total") or 0), "currency": sess.get("currency", ""), "paymentIntent": sess.get("payment_intent") or "",
             "code": tickets.new_code(), "time": conf.get("time", ""), "venue": conf.get("venue", ""),
             "mode": "live" if sess.get("livemode") else "test"}
    if meta.get("newsletter") in ("0", "1"):
        order["newsletter"] = meta["newsletter"] == "1"
    if guest:
        order["guest"] = True
        if not sub:  # no account yet: "My tickets" finds it by email once they sign in
            order["guestKey"] = store.email_key(order["email"])
    if not tickets.create_order(sid, sess["id"], order):
        return
    store.table().put_item(Item={"PK": "TPI", "SK": order["paymentIntent"] or sess["id"], "sid": sid, "session": sess["id"]})
    if order.get("newsletter"):
        newsletter_from_order(sid, sess["id"], sub, order["email"])
    if oversold:
        print("tickets: paid after the hold expired and the screening is full -> refunding")
        try:
            stripe_api.request("POST", "/refunds", {"payment_intent": order["paymentIntent"]}, idempotency_key=f"refund-{sess['id']}")
        except stripe_api.StripeError as e:
            print("tickets: oversold refund failed:", e.code)
        tickets.mark_refunded(sid, sess["id"], "system: sold out")
        ticket_mail(order["email"], f"Sorry, sold out: {rsvp_film_line(sid)} / Квитки розпродано",
                    "Sorry: the screening sold out while your payment was being completed, so we've refunded you in full.\n\n"
                    "Вибачте: поки ви оплачували, квитки на цей показ закінчилися, тому ми повністю повернули кошти.\n\nKyiv Cinema Society\n", "ticket-soldout")
        return
    tickets.add_sold(sid, qty)
    activity.log(sub, "ticket", sid=sid, n=str(qty), buyerName=order.get("buyerName") or "", extra="test" if order.get("mode") == "test" else "")
    if sub:
        tickets.add_credit(sub, sid, sess["id"], qty, order["amount"], order["currency"])
    elif order["email"]:
        tickets.add_pending_credit(order["guestKey"], sid, sess["id"], qty)  # attaches when that email signs up
    _elig_cache["data"] = None
    mail_ticket(order, sid, conf)
    mail_order_notify(sid, sess["id"], order)
    # a member who bought normally no longer waits
    if sub and not meta.get("offer"):
        tickets.wait_set(sid, sub, "waiting", endedAt=store.now_iso(), **{"status": "bought"})
    settle_resale(sid, conf)  # released seats bought by someone: refund their owners
    if extra:
        tickets._add_taken(sid, -extra)
    process_waitlist(sid, conf)


def refund_bookkeeping(sid, session_id, by):
    """After Stripe refunded: order -> refunded, seats back, credit removed (unless another paid order covers it)."""
    tickets.ensure_sold(sid)
    o = tickets.mark_refunded(sid, session_id, by)
    if not o:
        return None
    if o.get("resale") == "listed":
        tickets.drop_resale(sid, int(o.get("qty", 0)) - int(o.get("resaleSold", 0)))  # its seats already left taken / sold
    else:
        tickets._add_taken(sid, -int(o.get("qty", 0)))
        tickets.add_sold(sid, -int(o.get("qty", 0)))
    if not o.get("sub"):
        tickets.remove_pending_credit(o.get("guestKey", ""), sid, session_id)
    elif not any(x["SK"] != session_id and x.get("sub") == o["sub"] and x.get("status") == "paid" for x in tickets.orders(sid)):
        tickets.remove_credit(o["sub"], sid, session_id)
    _elig_cache["data"] = None
    ticket_mail(o.get("email", ""), f"Refund: {rsvp_film_line(sid)} / Повернення коштів",
                f"Your ticket for {rsvp_film_line(sid)} has been refunded: {money(o['amount'], o['currency'])}. "
                "It can take a few days to reach your card.\n\n"
                f"Ваш квиток на {rsvp_film_line(sid)} скасовано, кошти повернуто: {money(o['amount'], o['currency'])}. "
                "Вони надійдуть на картку протягом кількох днів.\n\nKyiv Cinema Society\n", "ticket-refund")
    process_waitlist(sid)
    return o


def h_stripe_webhook(event, ctx):
    """POST /public/stripe/webhook (no sign-in; Stripe-Signature verified with the endpoint secret)."""
    hdrs = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    ev = stripe_api.verify_webhook(ctx.get("raw", ""), hdrs.get("stripe-signature", ""), stripe_api.keys().get("webhook_secret", ""))
    if not ev:
        return resp(400, {"error": "bad_signature"})
    if ev.get("livemode") and not live_allowed():
        print("stripe webhook: live event ignored (ticketsLive is off)")
        return resp(200, {"ignored": True})
    typ, obj = ev.get("type", ""), (ev.get("data") or {}).get("object") or {}
    if typ in ("checkout.session.completed", "checkout.session.async_payment_succeeded"):
        if obj.get("payment_status") == "paid":
            fulfil_session(obj)
        else:
            m = obj.get("metadata") or {}
            if valid_sid(m.get("sid", "")) and m.get("hold"):
                tickets.set_hold(m["sid"], m["hold"], status="completing")  # async method: wait for the result
    elif typ in ("checkout.session.expired", "checkout.session.async_payment_failed"):
        m = obj.get("metadata") or {}
        if valid_sid(m.get("sid", "")) and m.get("hold"):
            tickets.release(m["sid"], m["hold"])
    elif typ == "charge.refunded":
        if obj.get("refunded") and obj.get("payment_intent"):  # full refunds only (e.g. made in the Stripe Dashboard)
            ptr = store.table().get_item(Key={"PK": "TPI", "SK": obj["payment_intent"]}).get("Item")
            if ptr:
                refund_bookkeeping(ptr["sid"], ptr["session"], "stripe")
    return resp(200, {"received": True})


# ---------------- ticket admin ----------------

def h_admin_tickets(event, ctx):
    """GET /admin/tickets[?sid=]: Stripe status, defaults, and per screening: settings, seats, sales, totals."""
    q = event.get("queryStringParameters") or {}
    host = (event.get("requestContext") or {}).get("domainName", "")
    base = {"stripe": dict(stripe_api.status(), liveAllowed=live_allowed(),
                           webhookUrl=f"https://{host}/public/stripe/webhook" if host else ""),
            "defaults": {k: (int(v) if k == "price" else v) for k, v in tickets.last_import_price().items()
                         if k in ("price", "currency", "paidAt", "product")},
            "morningOff": bool(morning.conf().get("off")), "previewTo": ctx["claims"].get("email", "")}
    if q.get("part") == "settings":  # Admin -> Payments: no screenings needed
        return resp(200, dict(base, screenings=[]))
    today = screenings.today_kyiv()
    from datetime import date as _d, timedelta as _td
    since = (_d.fromisoformat(today) - _td(days=60)).isoformat()
    confs = tickets.all_confs()
    if q.get("sid"):
        if not tickets.sellable(q["sid"]):
            return resp(400, {"error": "bad_screening"})
        sids = [q["sid"]]
    else:
        sids = sorted({s["id"] for s in screenings.all_screenings() if tickets.sellable(s["id"]) and s["date"] >= today}
                      | {sid for sid in confs if screenings.get(sid) and screenings.get(sid)["date"] >= since})

    def one(sid):
        s = screenings.get(sid)
        conf = ticket_conf(sid)
        if confs.get(sid) or conf.get("fromDefaults"):
            sweep_holds(sid)
        orders_ = sorted(tickets.orders(sid), key=lambda o: o.get("at", ""), reverse=True)
        profs = store.profiles([o["sub"] for o in orders_])
        rows = []
        for o in orders_:
            r = ticket_order_view(o, admin=True)
            p = profs.get(o["sub"]) or {}
            r.update({**admin_ident(o.get("sub", ""), p), "guest": bool(o.get("guest")), "email": o.get("email", "")})
            rows.append(r)
        paid = [r for r in rows if r["status"] == "paid"]
        wl = tickets.wait_entries(sid)
        wprofs = store.profiles([w["SK"] for w in wl])
        wrows = []
        for w in wl:
            p = wprofs.get(w["SK"]) or {}
            v = wait_view(sid, w, wl)
            v.update({**admin_ident(w["SK"], p), "sub": w["SK"], "email": p.get("email", ""), "boughtQty": int(w.get("boughtQty", 0)), "endedAt": w.get("endedAt", "") or w.get("boughtAt", "")})
            wrows.append(v)
        st = tickets.seats(sid)
        return ({"screeningId": sid, "date": s["date"], "title": s["title"], "slug": s["slug"], "venue": s.get("venue", ""),
                    "past": s["date"] < today, "conf": conf, "open": tickets.is_open(conf, sid), "taken": tickets.taken(sid),
                    "left": tickets.seats_left(sid, conf), "held": sum(int(h.get("qty", 0)) for h in tickets.holds(sid) if h.get("status") in ("held", "completing")),
                    "orders": rows, "waitlist": wrows, "headsUp": headsup_view(sid), "resale": st["resale"], "sold": st["sold"],
                    "morning": morning_view(sid, paid if s["date"] >= since else None),
                    "imported": imported_tickets(sid),
                    "offered": sum(int(w.get("offerQty", 0)) for w in wl if w.get("status") == "offered"), "totals": {"tickets": sum(r["qty"] for r in paid), "orders": len(paid),
                                               "amount": sum(r["amount"] for r in paid), "refunded": len(rows) - len(paid)}})

    return resp(200, dict(base, screenings=pmap(one, sids)))


def h_admin_ticket_preview(event, ctx):
    """POST /admin/tickets/preview-email {screeningId}: a "[Preview]" ticket email (sample order) to the clicking admin only."""
    b = ctx["body"]
    sid = b.get("screeningId")
    if not valid_sid(sid) or not tickets.sellable(sid):
        return resp(400, {"error": "bad_screening"})
    conf = ticket_conf(sid)
    order = {"qty": 2, "guests": ["Guest Name"], "amount": int(conf.get("price") or 500) * 2, "currency": conf.get("currency") or "usd",
             "email": ctx["claims"]["email"], "sub": ctx["claims"]["sub"], "buyerName": "Sample Buyer"}
    to = ctx["claims"]["email"]
    if not mail_ticket(order, sid, conf, to=to, prefix="[Preview] "):
        return resp(502, {"error": "send_failed"})
    return resp(200, {"to": to})


# ---------------- morning-after email ("How was <film>?") ----------------
# APPROVED BY CHAD (2026-12-04) to send automatically: 10:00 Kyiv the day after EVERY screening (public: ticket holders;
# Intermission: approved seats), once per person per screening. Admin -> Tickets has a global off switch and a per-screening
# "skip"; a manual "Send now" exists after a [Preview] to the clicking admin.

def imported_lines(sid):
    """Squarespace-imported ticket lines for a screening: members' ticket credits whose ref is a Squarespace order line, plus
    tickets held for an address with no account yet (PK PENDING#)."""
    from boto3.dynamodb.conditions import Attr
    lines = [it for it in store._query_all(IndexName="GSI1", KeyConditionExpression=store.Key("GSI1PK").eq(f"SCREENING#{sid}"))
             if it.get("source") == "ticket" and it.get("orderId") and not str(it["SK"]).split("#", 3)[-1].startswith("stripe-")]
    kw = {}
    while True:
        r = store.table().scan(FilterExpression=Attr("PK").begins_with("PENDING#") & Attr("screeningId").eq(sid)
                               & Attr("SK").begins_with("CREDIT#"), **kw)
        for it in r["Items"]:
            if it.get("orderId") or not str(it.get("ref", "")).startswith("stripe-"):
                if not str(it["SK"]).split("#", 2)[1].startswith("stripe-"):
                    lines.append(it)
        if not r.get("LastEvaluatedKey"):
            break
        kw = {"ExclusiveStartKey": r["LastEvaluatedKey"]}
    return lines


def imported_tickets(sid):
    """{orders, tickets, holders, orderIds} of imported_lines. Info only: never changes capacity."""
    lines = imported_lines(sid)
    holders = {it["PK"] for it in lines}
    oids = sorted({str(it.get("orderId") or str(it["SK"]).split("#")[1]) for it in lines})
    return {"orders": len(oids), "tickets": sum(int(it.get("tickets", it.get("n", 1)) or 1) for it in lines),
            "holders": len(holders), "orderIds": oids}


def morning_recipients(sid, paid=None):
    """[(email, sub)] one per address. Public screening: members with a ticket credit (Stripe or Squarespace import),
    guest Stripe buyers with no account, and imported tickets still held for an address. Intermission: approved seats
    (not marked no-show). Excluded: newsletter unsubscribed / suppressed addresses and members with KCS news off."""
    from boto3.dynamodb.conditions import Attr
    subs, emails = [], []
    if rsvp.is_rsvp_screening(sid):
        appr = [it for it in rsvp.for_screening(sid) if it.get("status") == "approved" and not it.get("noShow")]
        subs = [it["PK"].split("#", 1)[1] for it in appr] + [it["guestSub"] for it in appr if it.get("guestSub") and it.get("guest")]
    else:
        subs = [it["PK"].split("#", 1)[1] for it in store._query_all(IndexName="GSI1", KeyConditionExpression=store.Key("GSI1PK").eq(f"SCREENING#{sid}"))
                if it.get("source") == "ticket" and not it.get("missed")]
        emails = [o["email"] for o in tickets.orders(sid) if o.get("status") == "paid" and not o.get("sub") and o.get("email")]
        kw = {}
        while True:  # imported (Squarespace) tickets held for an address that has no account yet
            r = store.table().scan(FilterExpression=Attr("PK").begins_with("PENDING#") & Attr("screeningId").eq(sid)
                                   & Attr("SK").begins_with("CREDIT#"), **kw)
            emails += [it["PK"].split("#", 1)[1] for it in r["Items"] if "@" in it["PK"]]
            if not r.get("LastEvaluatedKey"):
                break
            kw = {"ExclusiveStartKey": r["LastEvaluatedKey"]}
    profs = store.profiles(subs)
    cand = [((profs.get(x) or {}).get("email", ""), x) for x in dict.fromkeys(subs)]
    for e in emails:
        m = store.member_by_email(e)
        if m:
            cand.append(((store.get_profile(m["sub"]) or {}).get("email", "") or e, m["sub"]))
        else:
            cand.append((e, ""))
    out = {}
    for email, sub in cand:
        if not email or (sub and (profs.get(sub) or store.get_profile(sub) or {}).get("newsOff")):
            continue
        c = newsletter.get_contact(email)
        if c and c.get("status") in newsletter.SUPPRESSED:
            continue
        out.setdefault(store.email_key(email), (email, sub))
    return list(out.values())


def morning_view(sid, paid_rows=None):
    s = screenings.get(sid) or {}
    st = morning.state(sid)
    v = {"past": screenings.is_past(sid), "previewAt": st.get("previewAt", ""), "sentAt": st.get("sentAt", ""),
         "sent": int(st.get("sent", 0)), "mode": st.get("mode", ""), "skip": bool(st.get("skip"))}
    if v["past"] and paid_rows is not None:
        v["recipients"] = len(morning_recipients(sid))
    v["date"] = s.get("date", "")
    return v


def open_poll():
    return next((p for p in store.polls() if poll_open(p)), None)


def morning_mail(sid, email, sub, poll=None, preview=False):
    s = screenings.get(sid) or {}
    site = os.environ.get("SITE_URL", "")
    title = s.get("title", "")
    private = rsvp.is_rsvp_screening(sid)  # Intermission: only ever "Private screening" (no host, place or area)
    tok = morning.new_token(sid, s.get("slug", ""), sub, email, preview)
    stars = lambda: "".join(
        f'<a href="{mailhtml.esc(f"{site}/rate?t={tok}&s={n}")}" style="display:inline-block;width:44px;height:44px;line-height:44px;'
        f'text-align:center;margin:0 4px 6px 0;background:#2f481b;color:#ffffff;border-radius:50px;text-decoration:none;font-family:Arial,Helvetica,sans-serif;font-size:18px;font-weight:bold"'
        f' title="{n}">{n}★</a>' for n in range(1, 6))
    poll_line = {"en": "", "uk": ""}
    if poll:
        names = " · ".join(film_title(x) for x in poll["options"])
        poll_line = {"en": f"There's an open poll: {names}. Your vote counts.", "uk": f"Зараз триває голосування: {names}. Ваш голос важливий."}
    T = {"en": (f"How was {title}?", "Tap a star to rate it. One tap, no sign-in needed.",
                "Help choose what we watch next", "Ten films audition for our screen every day. Tell us which ones you'd come to see.", "Open Future Films",
                "Thank you for coming to the private screening!" if private else "Thank you for coming!"),
         "uk": (f"Як вам «{title}»?", "Торкніться зірки, щоб оцінити. Один дотик, без входу.",
                "Допоможіть обрати, що дивимося далі", "Щодня десять фільмів проходять кінопроби. Скажіть, на які з них ви б прийшли.",
                "Відкрити «Майбутні фільми»", "Дякуємо, що прийшли на приватний показ!" if private else "Дякуємо, що прийшли!")}
    # film page discussion (notes, links, members' comments): signed-in members read it; the page asks others to sign in
    talk_url = f"{site}/film/{s.get('slug', '')}#discussion"
    TALK = {"en": "Read more about the film, including members' comments:", "uk": "Більше про фільм, зокрема коментарі учасників:"}
    TALK_LINK = {"en": "Film page and discussion", "uk": "Сторінка фільму та обговорення"}
    parts, texts = [], []
    for lang in ("en", "uk"):
        q, help_, h2, hearts, btn, thanks = T[lang]
        parts.append(f'<p style="margin:0 0 4px;font-size:20px;font-weight:700">{mailhtml.esc(q)}</p>'
                     f'<p style="margin:0 0 10px">{mailhtml.esc(thanks)} {mailhtml.esc(help_)}</p>' + stars()
                     + f'<p style="margin:10px 0">{mailhtml.esc(TALK[lang])} {mailhtml.text_link(TALK_LINK[lang], talk_url)}</p>'
                     + mailhtml.box(f'<p style="margin:0 0 4px;font-weight:700">{mailhtml.esc(h2)}</p>'
                                    f'<p style="margin:0 0 8px">{mailhtml.esc(hearts)}' + (f" {mailhtml.esc(poll_line[lang])}" if poll else "") + "</p>"
                                    + mailhtml.button(btn, f"{site}/future")))
        texts.append(f"{q}\n{thanks} {help_}\n" + "".join(f"{n}★ {site}/rate?t={tok}&s={n}\n" for n in range(1, 6))
                     + f"\n{TALK[lang]}\n{talk_url}\n"
                     + f"\n{h2}\n{hearts}" + (f" {poll_line[lang]}" if poll else "") + f"\n{site}/future\n")
    subject = f"{'[Preview] ' if preview else ''}How was {title}? / Як вам «{title}»?"
    foot = ("You get this because you had a seat at this private screening. / Ви отримали цей лист, бо мали місце на цьому приватному показі."
            if private else "You get this because you had a ticket for this screening. / Ви отримали цей лист, бо мали квиток на цей показ.")
    if len(parts) > 1:  # Ukrainian: smaller and grey, like every KCS email
        parts[1] = f'<div style="font-size:14px;color:{mailhtml.GREY}">{parts[1]}</div>'
    h = mailhtml.shell(subject, parts, site, footer_html=f'<p style="margin:0 0 6px">{mailhtml.esc(foot)}</p>' + mailhtml.footer(site))
    rt = ticket_reply_to()
    if rt:  # ticket support (Anya): replies reach her
        parts.append(f'<p style="margin:0">{mailhtml.esc(REPLY_LINE.split(chr(10))[0])}</p>'
                     f'<p style="margin:0;font-size:14px;color:{mailhtml.GREY}">{mailhtml.esc(REPLY_LINE.split(chr(10))[1])}</p>')
        h = mailhtml.shell(subject, parts, site, footer_html=f'<p style="margin:0 0 6px">{mailhtml.esc(foot)}</p>' + mailhtml.footer(site))
    text = "\n---\n\n".join(texts) + ("\n" + REPLY_LINE if rt else "") + f"\n--\nKyiv Cinema Society {site}\n{foot}\n"
    return mailer.send(email, subject, text, "morning-preview" if preview else "morning", html=h, reply_to=rt)


def morning_send(sid, by, mode):
    """Once per address per screening (MASENT claim). Returns the number sent."""
    poll = open_poll()
    elig = eligible_voters() if poll else set()
    n = 0
    for email, sub in morning_recipients(sid):
        if not morning.claim_send(sid, email):
            continue
        if morning_mail(sid, email, sub, poll=poll if sub and sub in elig else None):
            n += 1
        else:
            morning.unclaim_send(sid, email)
    if n or mode != "auto":
        morning.set_state(sid, add_sent=n, sentAt=store.now_iso(), sentBy=by, mode=mode)
    return n


def morning_screening(sid):
    return tickets.sellable(sid) or rsvp.is_rsvp_screening(sid)


def morning_tick():
    """ON unless Admin's global switch is off: from 10:00 Kyiv the day after each screening (public or Intermission), not
    skipped. Re-checked at most hourly for 3 days so tickets imported late still get one; once per person (MASENT)."""
    if morning.conf().get("off"):
        return
    now = tickets.now_kyiv()
    from datetime import date as _d
    today = _d.fromisoformat(now[:10])
    for s in screenings.all_screenings():
        try:
            d = _d.fromisoformat(s["date"])
        except ValueError:
            continue
        age = (today - d).days
        if not 1 <= age <= 3 or (age == 1 and now[11:16] < "10:00") or not morning_screening(s["id"]):
            continue
        st = morning.state(s["id"])
        if st.get("skip") or time.time() - float(st.get("checkedEpoch", 0)) < 3600:
            continue
        morning.set_state(s["id"], checkedEpoch=int(time.time()))
        morning_send(s["id"], "auto", "auto")


def h_admin_morning(event, ctx):
    """POST /admin/morning {off: bool} (global) | {screeningId, skip: bool} | {screeningId, action: "preview"} |
    {screeningId, action: "send", confirm: true, count: N}.
    preview = one "[Preview]" to the clicking admin; send = only after a preview, past screening, N = recipients confirmed."""
    b = ctx["body"]
    by = ctx["claims"]["email"]
    if "off" in b:
        morning.set_off(b.get("off") is True, by)
        return resp(200, {"off": b.get("off") is True})
    sid = b.get("screeningId")
    if not valid_sid(sid) or not morning_screening(sid):
        return resp(400, {"error": "bad_screening"})
    if "skip" in b:
        morning.set_state(sid, skip=b.get("skip") is True, skipBy=by)
        return resp(200, {"morning": morning_view(sid, True)})
    if b.get("action") == "preview":
        if not morning_mail(sid, by, ctx["claims"]["sub"], poll=open_poll(), preview=True):
            return resp(502, {"error": "send_failed"})
        morning.set_state(sid, previewAt=store.now_iso(), previewBy=by)
        return resp(200, {"to": by, "morning": morning_view(sid, True)})
    if b.get("action") != "send" or b.get("confirm") is not True:
        return resp(400, {"error": "bad_request"})
    st = morning.state(sid)
    if not screenings.is_past(sid):
        return resp(409, {"error": "not_past"})
    if not st.get("previewAt"):
        return resp(409, {"error": "preview_first"})
    if st.get("sentAt"):
        return resp(409, {"error": "already_sent"})
    if b.get("count") != len(morning_recipients(sid)):
        return resp(409, {"error": "count_changed"})
    n = morning_send(sid, by, "manual")
    return resp(200, {"sent": n, "morning": morning_view(sid, True)})


def h_public_rate(event, ctx):
    """POST /public/rate {t, stars 1-5, text?}: one-tap rating from the morning-after email (no sign-in). Member (token sub, or an
    account registered with that email since) -> their rating; otherwise held for that address until it registers."""
    b = ctx["body"]
    tok = morning.get_token(str(b.get("t") or ""))
    if not tok:
        return resp(404, {"error": "link_expired"})
    try:
        n = int(b.get("stars"))
    except (TypeError, ValueError):
        return resp(400, {"error": "bad_rating"})
    if not 1 <= n <= 5:
        return resp(400, {"error": "bad_rating"})
    sc = screenings.get(tok["sid"]) or {}
    out = {"title": sc.get("title", ""), "slug": tok["slug"], "stars": n, "preview": bool(tok.get("preview"))}
    if tok.get("preview"):
        return resp(200, out)
    sub = tok.get("sub") or ((store.member_by_email(tok["email"]) or {}).get("sub", ""))
    if sub:
        slug, line = tok["slug"], b.get("text")
        changed = store.my_ratings(sub).get(slug) != n
        store.set_rating(sub, slug, n * 2)
        _twin_cache.clear()
        _ratings_cache["data"] = None
        # optional one line (same rules as POST /me/review): the email link proves who it is, like the stars
        line = clean_text(re.sub(r"\s+", " ", line), MAX_REVIEW) if isinstance(line, str) and len(line.strip()) <= MAX_REVIEW else ""
        if line:
            store.set_review(sub, slug, line)
        out["hasLine"] = bool(line or store.my_reviews(sub).get(slug))
        if changed:  # Admin -> Activity (2026-12-24: ratings from the email were missing there)
            activity.log(sub, "rate", slug=slug, n=str(n))
        if line:
            activity.log(sub, "review", slug=slug, text=line)
    else:
        morning.pending_rating(tok["email"], tok["slug"], tok["sid"], n * 2)
    out["member"] = bool(sub)
    return resp(200, out)


def h_admin_screening_host(event, ctx):
    """POST /admin/screening-host {screeningId, host}: "Hosted by" for any public screening, past or upcoming (the admin
    box on the film page). Blank clears. Ticket settings are untouched; sends nothing."""
    b = ctx["body"]
    sid = b.get("screeningId")
    if not valid_sid(sid) or not tickets.sellable(sid):
        return resp(400, {"error": "bad_screening"})
    host, sub = clean_text(b.get("host"), 80), str(b.get("sub") or "")
    cur = ticket_conf(sid)
    if not sub and not b.get("unlink") and host and host == cur.get("host"):
        sub = cur.get("hostSub", "")  # same name saved again: keep the link (renaming or Unlink drops it)
    if sub:
        p = store.get_profile(sub)
        if not p:
            return resp(400, {"error": "bad_member"})
        host = host or (p.get("name") or "").strip()  # never the internal (admin-only) name
        if not host:
            return resp(400, {"error": "host_name_required"})
    tickets.set_host(sid, host, ctx["claims"]["email"], sub if host else "")
    return resp(200, {"screeningId": sid, "host": host, "pid": public_id(sub) if sub and host else ""})


def h_admin_ticket_config(event, ctx):
    """POST /admin/tickets/config {screeningId, on, price ("300" or "300.50", major units), currency, capacity, time, opens, closes, venue, host,
    address, addressUk, mapUrl}."""
    b = ctx["body"]
    sid = b.get("screeningId")
    if not valid_sid(sid) or not tickets.sellable(sid):
        return resp(400, {"error": "bad_screening"})
    cur = str(b.get("currency") or "").strip().lower()
    if not CURRENCY_RE.match(cur):
        return resp(400, {"error": "bad_currency"})
    try:
        price = stripe_api.to_minor(str(b.get("price")).strip().replace(",", "."), cur)
    except Exception:  # noqa: BLE001
        return resp(400, {"error": "bad_price"})
    if price <= 0 or price > 100_000_000:
        return resp(400, {"error": "bad_price"})
    try:
        cap = int(b.get("capacity"))
    except (TypeError, ValueError):
        return resp(400, {"error": "bad_capacity"})
    if not 1 <= cap <= 5000:
        return resp(400, {"error": "bad_capacity"})
    if cap < tickets.taken(sid):
        return resp(400, {"error": "capacity_below_sold", "taken": tickets.taken(sid)})
    time_, opens, closes = str(b.get("time") or "").strip(), str(b.get("opens") or "").strip()[:16], str(b.get("closes") or "").strip()[:16]
    if time_ and not TIME_RE.match(time_):
        return resp(400, {"error": "bad_time"})
    for v in (opens, closes):
        if v and not CLOSES_RE.match(v):
            return resp(400, {"error": "bad_window"})
    # host: "Hosted by <name>" on the film page, calendar and ticket email (public screenings only; sellable() refuses
    # Intermission). A save without the field (old cached admin page) keeps the stored host.
    host = clean_text(b.get("host"), 80) if "host" in b else ticket_conf(sid).get("host", "")
    host_sub = ticket_conf(sid).get("hostSub", "") if host == ticket_conf(sid).get("host", "") else ""  # renamed = unlinked
    # Venue address EN / UK + map link (https only); blank = the venue's default from settings.json venues.
    # Fields missing from the body (old cached admin page) keep the stored values.
    saved = tickets.get_conf(sid)
    addr = {k: clean_text(b.get(k), 200) if k in b else saved.get(k, "") for k in ("address", "addressUk")}
    map_url = str(b.get("mapUrl") or "").strip()[:500] if "mapUrl" in b else saved.get("mapUrl", "")
    if map_url and (not map_url.startswith("https://") or any(ch in map_url for ch in ' "<>')):
        return resp(400, {"error": "bad_map_url"})
    # Public announcement (Kyiv): Cinephiles get the heads-up email 24 h before. Less than 24 h away when saved = no send.
    announce = str(b.get("announceAt") or "").strip()[:16] if "announceAt" in b else saved.get("announceAt", "")
    if announce and not CLOSES_RE.match(announce):
        return resp(400, {"error": "bad_announce"})
    warning = ""
    hs = headsup_state(sid)
    if announce and announce != saved.get("announceAt") and not hs.get("sentAt") and not hs.get("sendingAt"):
        if kyiv_epoch(announce) - int(time.time()) < HEADSUP_HOURS * 3600:
            warning = "headsup_too_late"
            store.table().put_item(Item={"PK": "HEADSUP", "SK": sid, "skipped": announce, "at": store.now_iso()})
    tickets.put_conf(sid, {"on": b.get("on") is True, "price": price, "currency": cur, "capacity": cap, "time": time_,
                           "opens": opens, "closes": closes, "venue": clean_text(b.get("venue"), 120), "host": host, "hostSub": host_sub,
                           "mapUrl": map_url, "announceAt": announce, **addr}, ctx["claims"]["email"])
    conf = ticket_conf(sid)
    process_waitlist(sid, conf)  # more capacity (or sales reopened): offer the new seats to the waiting list
    return resp(200, {"conf": conf, "warning": warning, "headsUp": headsup_view(sid)})


def headsup_view(sid):
    st = headsup_state(sid)
    return {"sentAt": st.get("sentAt", ""), "sent": int(st.get("sent", 0)), "skipped": st.get("skipped", ""), "sending": bool(st.get("sendingAt")) and not st.get("sentAt")}


def h_admin_ticket_refund(event, ctx):
    """POST /admin/tickets/refund {screeningId, orderId}: full Stripe refund, seats back, credit removed, email."""
    b = ctx["body"]
    sid, oid = str(b.get("screeningId") or ""), str(b.get("orderId") or "")
    o = tickets.get_order(sid, oid) if valid_sid(sid) else None
    if not o:
        return resp(404, {"error": "not_found"})
    if o.get("status") != "paid":
        return resp(409, {"error": "not_paid"})
    try:
        stripe_api.request("POST", "/refunds", {"payment_intent": o["paymentIntent"]}, idempotency_key=f"refund-{oid}")
    except stripe_api.StripeError as e:
        if e.code != "charge_already_refunded":
            return resp(502, {"error": "stripe_error", "code": e.code})
    refund_bookkeeping(sid, oid, ctx["claims"]["email"])
    return resp(200, {"ok": True})


def h_admin_ticket_order(event, ctx):
    """POST /admin/tickets/order {screeningId, orderId, buyerName?, email?, sub?}: correct a buyer's name / email (typos).
    A guest order moves to the new address (held credit too) or, when an account has that email (or `sub` is given),
    becomes that member's order + attendance credit. Also updates the Stripe customer's email when there is one.
    Sends nothing (Resend is a separate click)."""
    b = ctx["body"]
    sid, oid = str(b.get("screeningId") or ""), str(b.get("orderId") or "")
    o = tickets.get_order(sid, oid) if valid_sid(sid) else None
    if not o:
        return resp(404, {"error": "not_found"})
    upd = {}
    if "buyerName" in b:
        upd["buyerName"] = clean_text(b.get("buyerName"), 80)
    if "email" in b:
        e = clean_text(b.get("email"), 254).lower()
        if not EMAIL_RE.match(e):
            return resp(400, {"error": "bad_email"})
        if e != o.get("email", ""):
            upd["email"] = e
            upd["emailWas"] = list(o.get("emailWas") or []) + [o.get("email", "")]
    link = str(b.get("sub") or "")
    if link and not store.get_profile(link):
        return resp(400, {"error": "bad_member"})
    if o.get("sub"):
        if link and link != o["sub"]:
            return resp(409, {"error": "already_linked"})
        link = ""
    elif not link and upd.get("email"):
        m = store.member_by_email(upd["email"])
        link = m["sub"] if m else ""
    paid = o.get("status") == "paid"
    if not o.get("sub"):
        oldk = o.get("guestKey", "")
        if link:
            upd.update({"sub": link, "GSI1PK": f"MYTICKETS#{link}"})
            if paid:
                tickets.remove_pending_credit(oldk, sid, oid)
                tickets.add_credit(link, sid, oid, int(o.get("qty", 1)), int(o.get("amount", 0)), o.get("currency", ""))
                _elig_cache["data"] = None
        elif upd.get("email"):
            newk = store.email_key(upd["email"])
            upd.update({"guestKey": newk, "GSI1PK": f"GUESTTICKETS#{newk}"})
            if paid and newk != oldk:
                tickets.remove_pending_credit(oldk, sid, oid)
                tickets.add_pending_credit(newk, sid, oid, int(o.get("qty", 1)))
    if not upd:
        return resp(200, {"order": ticket_order_view(o, admin=True), "linked": False, "stripe": ""})
    upd.update({"editedAt": store.now_iso(), "editedBy": ctx["claims"]["email"]})
    names = {f"#k{i}": k for i, k in enumerate(upd)}
    store.table().update_item(Key={"PK": o["PK"], "SK": o["SK"]},
                              UpdateExpression="SET " + ", ".join(f"#k{i} = :v{i}" for i in range(len(upd))),
                              ExpressionAttributeNames=names, ExpressionAttributeValues={f":v{i}": v for i, v in enumerate(upd.values())})
    stripe_note = ""
    if upd.get("email") and o.get("paymentIntent"):
        try:  # receipts: only a real Stripe Customer carries an email we can change without Stripe emailing anyone
            pi = stripe_api.request("GET", f"/payment_intents/{o['paymentIntent']}")
            cust = pi.get("customer") or ""
            if cust:
                stripe_api.request("POST", f"/customers/{cust}", {"email": upd["email"]})
                stripe_note = "customer_updated"
            else:
                stripe_note = "no_customer"
        except stripe_api.StripeError as e:
            stripe_note = "stripe_error:" + e.code
    return resp(200, {"order": ticket_order_view(tickets.get_order(sid, oid), admin=True), "linked": bool(link), "stripe": stripe_note})


def h_admin_ticket_resend(event, ctx):
    """POST /admin/tickets/resend {screeningId, orderId}: the ticket email again, ONLY to the order's current email, on
    Chad's click."""
    b = ctx["body"]
    sid, oid = str(b.get("screeningId") or ""), str(b.get("orderId") or "")
    o = tickets.get_order(sid, oid) if valid_sid(sid) else None
    if not o:
        return resp(404, {"error": "not_found"})
    if o.get("status") != "paid" or not o.get("email"):
        return resp(409, {"error": "not_paid"})
    order = dict(o, qty=int(o.get("qty", 1)), amount=int(o.get("amount", 0)), guests=list(o.get("guests") or []))
    if not mail_ticket(order, sid, ticket_conf(sid)):
        return resp(502, {"error": "send_failed"})
    store.table().update_item(Key={"PK": o["PK"], "SK": o["SK"]}, UpdateExpression="SET resentAt = :t, resentBy = :b",
                              ExpressionAttributeValues={":t": store.now_iso(), ":b": ctx["claims"]["email"]})
    return resp(200, {"to": o["email"]})


def h_admin_ticket_csv(event, ctx):
    sid = (event.get("queryStringParameters") or {}).get("sid", "")
    if not valid_sid(sid):
        return resp(400, {"error": "bad_screening"})
    import io
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Order", "Code", "Status", "Buyer", "Internal name", "Email", "Tickets", "Guests", "Amount", "Currency", "Paid at", "Refunded at", "Stripe payment"])
    profs = store.profiles([o["sub"] for o in tickets.orders(sid)])
    for o in sorted(tickets.orders(sid), key=lambda o: o.get("at", "")):
        p = profs.get(o["sub"]) or {}
        w.writerow([o["SK"], o.get("code", ""), o.get("status", ""), p.get("name", ""), p.get("internalName", ""), o.get("email", ""),
                    o.get("qty", 1), "; ".join(o.get("guests") or []), stripe_api.to_major(int(o.get("amount", 0)), o.get("currency", "")),
                    o.get("currency", "").upper(), o.get("at", ""), o.get("refundedAt", ""), o.get("paymentIntent", "")])
    return resp(200, {"csv": buf.getvalue(), "filename": f"tickets-{sid}.csv"})


def h_admin_stripe_key(event, ctx):
    """POST /admin/stripe/key {secretKey}: checked against Stripe, then saved to Secrets Manager only (never returned)."""
    key = str(ctx["body"].get("secretKey") or "").strip()
    if not KEY_RE.match(key):
        return resp(400, {"error": "bad_key"})
    mode = stripe_api.key_mode(key)
    if mode == "live" and not live_allowed():
        return resp(400, {"error": "live_not_allowed"})
    try:
        stripe_api.request("GET", "/checkout/sessions", {"limit": 1}, key=key)
    except stripe_api.StripeError as e:
        return resp(400, {"error": "key_rejected", "code": e.code})
    old = stripe_api.keys(fresh=True)
    upd = {"secret_key": key}
    if stripe_api.key_mode(old.get("secret_key", "")) != mode:
        upd.update(webhook_secret="", webhook_id="")  # test and live have separate webhook endpoints
    stripe_api.save_keys(upd)
    return resp(200, {"stripe": stripe_api.status()})


def h_admin_stripe_webhook(event, ctx):
    """POST /admin/stripe/webhook: (re)create the Stripe webhook endpoint for this API and store its signing secret."""
    host = (event.get("requestContext") or {}).get("domainName", "")
    if not host:
        return resp(400, {"error": "no_host"})
    k = stripe_api.keys(fresh=True)
    if not k.get("secret_key"):
        return resp(400, {"error": "stripe_not_configured"})
    if k.get("webhook_id"):
        try:
            stripe_api.request("DELETE", f"/webhook_endpoints/{k['webhook_id']}")
        except stripe_api.StripeError:
            pass
    try:
        we = stripe_api.request("POST", "/webhook_endpoints", {"url": f"https://{host}/public/stripe/webhook", "enabled_events": WEBHOOK_EVENTS,
                                                               "description": "KCS Members ticket sales"})
    except stripe_api.StripeError as e:
        return resp(502, {"error": "stripe_error", "code": e.code})
    stripe_api.save_keys({"webhook_secret": we["secret"], "webhook_id": we["id"]})
    return resp(200, {"stripe": stripe_api.status()})


# ---------------- admin handlers ----------------

def h_admin_ping(event, ctx):
    return resp(200, {"ok": True})


def h_admin_overview(event, ctx):
    tiers = store.get_tiers()
    members = []
    for sub, e in store.all_members_with_totals().items():
        p = e["profile"]
        st = badges.status(e["total"], tiers)
        members.append({"sub": sub, "pid": public_id(sub), "whatsappInvalid": whatsapp_view(p.get("whatsapp", ""))[1], "name": p.get("name", ""), "internalName": p.get("internalName", ""), "email": p.get("email", ""),
                        "telegram": show_telegram(p.get("telegram")),
                        "createdAt": p.get("createdAt", ""), "total": e["total"], "tier": st["tier"],
                        "avatar": photos.avatar_view(p), "photo": photos.private_url(sub)})
    members.sort(key=lambda m: (-m["total"], m["name"].lower() or m["email"]))
    return resp(200, {"members": members, "pending": store.pending_count(), "tiers": tiers,
                      "admins": dict(admins_view(), bootstrapCount=len(bootstrap_hashes()))})


def h_admin_member(event, ctx):
    q = event.get("queryStringParameters") or {}
    sub = q.get("sub", "")
    if not sub and re.match(r"^[0-9a-f]{12}$", q.get("pid", "")):
        sub = sub_for_pid(q["pid"]) or ""
    p = store.get_profile(sub) if sub else None
    if not p:
        return resp(404, {"error": "no_member"})
    items = store.credits(sub, True)
    rows = []
    for c in sorted(items, key=lambda c: c.get("at", ""), reverse=True):
        s = screenings.get(c.get("screeningId") or "") or {}
        rows.append({"sk": c["SK"], "source": c.get("source"), "n": int(c.get("n", 1)), "screeningId": c.get("screeningId", ""),
                     "date": s.get("date", ""), "title": s.get("title", ""), "note": c.get("note", ""), "by": c.get("by", ""),
                     "orderId": c.get("orderId", ""), "at": c.get("at", ""), "missed": bool(c.get("missed"))})
    summary, ach, _ = member_payload(sub, items)
    ratings, reviews = summary["myRatings"], summary["myReviews"]
    idx = cand_index()
    return resp(200, {"member": {"sub": sub, "pid": public_id(sub), "name": p.get("name", ""), "internalName": p.get("internalName", ""),
                                 "adminNotes": p.get("adminNotes", ""), "lastSeenAt": p.get("lastSeenAt", ""), "tier": rsvp.get_tier(sub),
                                 "bio": p.get("bio", ""), "bioUk": p.get("bioUk", ""), "favourites": list(p.get("favourites") or []),
                                 "profileHidden": bool(p.get("profileHidden")), "hearts": [w for w in summary["myWants"] if w in idx],
                                 "email": p.get("email", ""), "telegram": show_telegram(p.get("telegram")),
                                 **whatsapp_fields(p), "createdAt": p.get("createdAt", ""), "avatar": photos.avatar_view(p),
                                 "photo": photos.private_url(sub)},
                      "emails": store.linked_emails(sub),
                      "pendingClaims": store.claim_requests(sub),
                      "privatePhoto": photos.get_private(sub),
                      "rsvps": member_rsvp_history(sub),
                      "edits": store.edit_log(sub),
                      "newsletter": admin_newsletter_view(p),
                      "settings": {"leaderboard": p.get("leaderboard", True) is not False, "twinOptIn": bool(p.get("twinOptIn")),
                                   "telegramRaw": show_telegram(p.get("telegram"))},
                      "ratings": [{"slug": k, "rating": v, "review": (reviews.get(k) or {}).get("text", ""), "hidden": (reviews.get(k) or {}).get("hidden", False)}
                                  for k, v in sorted(ratings.items())],
                      "credits": rows, "summary": summary, "achievements": ach})


def h_admin_member_photo(event, ctx):
    """POST /admin/member/photo {sub, image} or {sub, clear: true}: admin-only private photo (private bucket)."""
    b = ctx["body"]
    sub = b.get("sub", "")
    if not sub or not store.get_profile(sub):
        return resp(404, {"error": "no_member"})
    photos.forget_private_cache()  # admin lists show the new photo at once
    if b.get("clear"):
        photos.delete_private(sub)
        return resp(200, {"privatePhoto": None})
    try:
        photos.put_private(sub, b.get("image"))
    except photos.BadImage as e:
        return resp(400, {"error": str(e)})
    return resp(200, {"privatePhoto": photos.get_private(sub)})


def h_admin_achievements_get(event, ctx):
    return resp(200, {"achievements": achievements.with_overrides(store.get_achievement_overrides())})


def h_admin_achievements_put(event, ctx):
    items = ctx["body"].get("items")
    if not isinstance(items, list):
        return resp(400, {"error": "bad_items"})
    ids = {r["id"] for r in achievements.rules()}
    overrides = {}
    for it in items:
        if not isinstance(it, dict) or it.get("id") not in ids:
            return resp(400, {"error": "bad_id"})
        en, uk = clean_text(it.get("en"), 40), clean_text(it.get("uk"), 40)
        if not en:
            return resp(400, {"error": "name_required"})
        overrides[it["id"]] = {"en": en, "uk": uk, "enabled": it.get("enabled", True) is not False,
                               "desc_en": clean_text(it.get("desc_en"), 160), "desc_uk": clean_text(it.get("desc_uk"), 160)}
    _holders_cache["data"] = None
    store.put_achievement_overrides(overrides, ctx["claims"]["email"])
    return resp(200, {"achievements": achievements.with_overrides(overrides)})


def h_admin_attendance(event, ctx):
    """POST /admin/attendance {sub, grant: [sid], revoke: [sid], note}: admin-granted attendance per screening (hosts,
    guests, comps). Stored as source=admin credits (CREDIT#<sid>#admin#-), separate from tickets, so ticket re-imports
    never touch them. Revoke removes only the admin credit. Past screenings only."""
    b = ctx["body"]
    sub = str(b.get("sub") or "")
    if not store.get_profile(sub):
        return resp(404, {"error": "no_member"})
    grant, revoke = b.get("grant") or [], b.get("revoke") or []
    if not isinstance(grant, list) or not isinstance(revoke, list) or len(grant) + len(revoke) > 500:
        return resp(400, {"error": "bad_list"})
    for sid in grant + revoke:
        if not isinstance(sid, str) or not valid_sid(sid) or not screenings.is_past(sid):
            return resp(400, {"error": "bad_screening", "screeningId": str(sid)[:40]})
    note = clean_text(b.get("note"), 200)
    for sid in grant:
        store.add_admin_screening_credit(sub, sid, note, ctx["claims"]["email"])
    for sid in revoke:
        store.remove_admin_screening_credit(sub, sid)
    summary, ach, _ = member_payload(sub)
    return resp(200, {"granted": len(grant), "revoked": len(revoke), "summary": summary})


def h_admin_claims(event, ctx):
    """GET /admin/claims: pending "Request credit" items (oldest first) with member + screening. Requests already covered
    by a credit (ticket imported / admin granted since) are cleaned up here."""
    reqs = store.all_claim_requests()
    profs = store.profiles([r["PK"][7:] for r in reqs])
    out = []
    for r in sorted(reqs, key=lambda r: r.get("at", "")):
        sub, sid = r["PK"][7:], r["screeningId"]
        s = screenings.get(sid) or {}
        p = profs.get(sub) or {}
        out.append({**admin_ident(sub, p), "sub": sub, "screeningId": sid, "at": r.get("at", ""), "email": p.get("email", ""),
                    "date": s.get("date", sid[:10]), "title": s.get("title", "")})
    return resp(200, {"claims": out})


def h_admin_claims_decide(event, ctx):
    """POST /admin/claims {action: approve|reject, items: [{sub, screeningId}]}: approve = "I was there" credit."""
    b = ctx["body"]
    items = b.get("items")
    if b.get("action") not in ("approve", "reject") or not isinstance(items, list) or not 1 <= len(items) <= 500:
        return resp(400, {"error": "bad_request"})
    done = 0
    for it in items:
        sub, sid = str((it or {}).get("sub") or ""), str((it or {}).get("screeningId") or "")
        if sid not in store.claim_requests(sub):
            continue
        if b["action"] == "approve":
            store.claim_honor(sub, sid)
        store.remove_claim_request(sub, sid)
        done += 1
    _elig_cache["data"] = None
    return resp(200, {"done": done})


def h_admin_credit_add(event, ctx):
    b = ctx["body"]
    sub = b.get("sub", "")
    if b.get("screeningId"):
        sid = b["screeningId"]
        if not valid_sid(sid):
            return resp(400, {"error": "bad_screening"})
        if not store.get_profile(sub):
            return resp(404, {"error": "no_member"})
        store.add_admin_screening_credit(sub, sid, clean_text(b.get("note"), 200), ctx["claims"]["email"])
        return resp(200, {"ok": True})
    try:
        n = int(b.get("n"))
    except (TypeError, ValueError):
        return resp(400, {"error": "bad_n"})
    if n == 0 or abs(n) > 100:
        return resp(400, {"error": "bad_n"})
    if not store.get_profile(sub):
        return resp(404, {"error": "no_member"})
    store.add_manual_credit(sub, n, clean_text(b.get("note"), 200), ctx["claims"]["email"])
    return resp(200, {"ok": True})


def h_admin_credit_delete(event, ctx):
    b = ctx["body"]
    sub, sk = b.get("sub", ""), b.get("sk", "")
    if not sub or not isinstance(sk, str) or not sk.startswith("CREDIT#"):
        return resp(400, {"error": "bad_credit"})
    store.delete_credit(sub, sk)
    return resp(200, {"ok": True})


def h_admin_badges(event, ctx):
    tiers, err = badges.validate(ctx["body"].get("tiers"))
    if err:
        return resp(400, {"error": err})
    store.put_tiers(tiers, ctx["claims"]["email"])
    return resp(200, {"tiers": tiers})


def h_admin_admins(event, ctx):
    b = ctx["body"]
    email = clean_text(b.get("email"), 254).lower()
    if not EMAIL_RE.match(email):
        return resp(400, {"error": "bad_email"})
    if b.get("action") == "remove":
        if email == ctx["claims"]["email"]:
            return resp(400, {"error": "cannot_remove_self"})
        store.remove_admin(email)
    elif b.get("action") == "board":
        if email not in store.list_admins():
            return resp(404, {"error": "not_admin"})
        store.set_admin_board(email, b.get("on") is True)
    elif b.get("action") in ("orderMail", "replyTo"):
        if email not in store.list_admins():
            return resp(404, {"error": "not_admin"})
        store.set_admin_flag(email, b["action"], b.get("on") is True)
    else:
        store.add_admin(email, ctx["claims"]["email"])
    _board_cache.clear()
    _support_cache["rows"] = None
    return resp(200, admins_view())


def admins_view():
    rows = store.admin_rows()
    return {"extra": sorted(it["SK"] for it in rows), "board": sorted(it["SK"] for it in rows if it.get("onBoard")),
            "orderMail": sorted(it["SK"] for it in rows if it.get("orderMail")),
            "replyTo": next((it["SK"] for it in rows if it.get("replyTo")), "")}


_seed_cache = None


def seed_product_map():
    """data/product_map.csv (bundled as product_map.csv): exact Lineitem name -> screening date or IGNORE.
    A date with one screening maps to that sid; several (LOTR marathon) -> "date:<d>" = every screening that day."""
    global _seed_cache
    if _seed_cache is None:
        path = os.environ.get("PRODUCT_MAP_PATH") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "product_map.csv")
        out = {}
        try:
            with open(path, encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    d = (row.get("screening_date") or "").strip()
                    if d.upper() == "IGNORE":
                        v = "-"
                    else:
                        sids = screenings.on_date(d)
                        v = sids[0] if len(sids) == 1 else (f"date:{d}" if sids else "")
                    if v:
                        out[orders.product_key(row.get("lineitem_name"))] = v
        except FileNotFoundError:
            pass
        _seed_cache = out
    return _seed_cache


def product_map():
    """Effective mapping: the seed file, overridden by anything saved in the admin Ticket import tab."""
    m = dict(seed_product_map())
    m.update(store.product_map())
    return m


def map_targets(v):
    """Mapping value -> screening ids ([] = unmapped / ignored)."""
    if v.startswith("date:"):
        return screenings.on_date(v[5:])
    return [v] if v and v != "-" else []


def h_admin_product_map_get(event, ctx):
    return resp(200, {"map": product_map()})


def h_admin_product_map_put(event, ctx):
    items = ctx["body"].get("items")
    if not isinstance(items, list) or len(items) > 500:
        return resp(400, {"error": "bad_items"})
    for it in items:
        key, sid = str(it.get("key") or ""), str(it.get("screeningId") or "")
        if not key.startswith(("sku:", "name:")) or len(key) > 300:
            return resp(400, {"error": "bad_key"})
        if sid not in ("", "-") and not (valid_sid(sid) or (sid.startswith("date:") and screenings.on_date(sid[5:]))):
            return resp(400, {"error": "bad_screening"})
    for it in items:
        store.set_product_map(it["key"], it.get("screeningId") or "", ctx["claims"]["email"])
    return resp(200, {"map": product_map()})


IMPORT_BLOCK = 100          # order lines per batch (one BatchGet + batched writes)
IMPORT_BUDGET_S = 12.0      # stop and hand back `next` well inside the 29 s API Gateway / Lambda limit


def h_admin_orders_preview(event, ctx):
    lines, problems = orders.parse(body_csv(ctx))
    pmap = product_map()
    products, counts = {}, {"lines": len(lines), "new": 0, "already": 0, "refunded": 0, "no_email": 0}
    done = store.orderlines_existing([(ln["orderId"], ln["line"]) for ln in lines if not ln["skipped"]])
    for ln in lines:
        p = products.setdefault(ln["key"], {"key": ln["key"], "label": ln["label"], "lines": 0, "tickets": 0, "new": 0,
                                            "screeningId": pmap.get(ln["key"], "")})
        p["lines"] += 1
        p["tickets"] += ln["qty"]
        if ln["skipped"] in ("refunded", "no_email"):
            counts[ln["skipped"]] += 1
            continue
        if ln["skipped"] or p["screeningId"] == "-":
            continue
        if (ln["orderId"], ln["line"]) in done:
            counts["already"] += 1
        else:
            counts["new"] += 1
            p["new"] += 1
    return resp(200, {"products": sorted(products.values(), key=lambda p: p["label"].lower()), "counts": counts,
                      "problems": problems[:50]})


def remember_ticket_price(lines, pmap):
    """Most recent paid screening ticket in the Squarespace export (price + currency) = default for Stripe ticket sales.
    Re-uploading an already imported export updates it (its lines are still skipped as duplicates)."""
    best = None
    for ln in lines:
        target = pmap.get(ln["key"], "")
        if ln["skipped"] or not target or target == "-" or not ln.get("price") or not CURRENCY_RE.match(ln.get("currency") or ""):
            continue
        if best is None or ln.get("paidAt", "") > best.get("paidAt", ""):
            best = ln
    if best:
        try:
            tickets.save_import_price(stripe_api.to_minor(best["price"].replace(",", ""), best["currency"]), best["currency"],
                                      best.get("paidAt", ""), best.get("label", ""))
        except Exception as e:  # noqa: BLE001 - never block an import over this
            print("ticket price default not saved:", type(e).__name__)


def h_admin_orders_import(event, ctx):
    """POST {csv, start}: imports parsed lines from index `start` in blocks until the time budget is used, then returns
    `next` (index to continue from, or null when finished). The browser calls again with start=next until done.
    Idempotent: lines already marked (ORDERLINE#) are skipped, and every write uses a deterministic key."""
    t0 = time.monotonic()
    lines, problems = orders.parse(body_csv(ctx))
    start = ctx["body"].get("start", 0)
    if not isinstance(start, int) or start < 0:
        return resp(400, {"error": "bad_start"})
    pmap = product_map()
    if start == 0:
        remember_ticket_price(lines, pmap)
    r = {"credited": 0, "held": 0, "tickets": 0, "duplicates": 0, "unmapped": 0, "ignored": 0, "refunded": 0, "no_email": 0,
         "members": 0}
    touched, unmapped, members = set(), {}, {}
    i = start
    while i < len(lines) and (i == start or time.monotonic() - t0 < IMPORT_BUDGET_S):  # always at least one block
        block = lines[i:i + IMPORT_BLOCK]
        i += len(block)
        todo = []
        for ln in block:
            if ln["skipped"] in ("refunded", "no_email"):
                r[ln["skipped"]] += 1
            elif ln["skipped"]:
                continue
            else:
                sid = pmap.get(ln["key"], "")
                if not sid:
                    r["unmapped"] += 1
                    unmapped[ln["label"]] = unmapped.get(ln["label"], 0) + 1
                elif sid == "-":
                    r["ignored"] += 1
                else:
                    todo.append((ln, sid))
        done = store.orderlines_existing([(ln["orderId"], ln["line"]) for ln, _ in todo])
        writes, markers = [], []
        for ln, sid in todo:
            if (ln["orderId"], ln["line"]) in done:
                r["duplicates"] += 1
                continue
            if ln["email"] not in members:
                members[ln["email"]] = store.member_by_email(ln["email"])
            member = members[ln["email"]]
            for one in map_targets(sid):
                if member:
                    writes.append(("put", store.ticket_credit_item(member["sub"], one, ln["orderId"], ln["line"], ln["qty"], ln["label"])))
                    writes.append(("delete", {"PK": f"MEMBER#{member['sub']}", "SK": f"CREDIT#{one}#honor#-"}))  # ticket supersedes a claim
                    writes.append(("delete", {"PK": f"MEMBER#{member['sub']}", "SK": f"CLAIMREQ#{one}"}))  # ...and a pending request
                else:
                    writes.append(("put", store.pending_item(ln["email"], one, ln["orderId"], ln["line"], ln["qty"], ln["label"])))
            if member:
                r["credited"] += 1
                touched.add(member["sub"])
            else:
                r["held"] += 1
            r["tickets"] += ln["qty"]
            markers.append((ln["orderId"], ln["line"], member["sub"] if member else ln["email"]))
        store.write_import_block(writes, markers)
    r["members"] = len(touched)
    nxt = i if i < len(lines) else None
    print(f"orders import: start={start} next={nxt} total={len(lines)} {json.dumps(r)} in {time.monotonic() - t0:.1f}s")
    return resp(200, {"result": r, "next": nxt, "total": len(lines),
                      "unmapped": [{"label": k, "lines": v} for k, v in sorted(unmapped.items())], "problems": problems[:50]})


# ---------------- weekly newsletter (our own list on SES; Mailchimp cancelled 2026-12-04) ----------------
# kcs/newsletter.py has the data model. Opt-in is explicit (the box on the name prompt, Profile, or next to Buy and then
# paid). A suppressed address (Mailchimp unsubscribed / cleaned, our unsubscribe, bounce, complaint) is never emailed;
# ticking the box again only sends that person a double-opt-in confirm link (their own action, at most once a day).
# Campaigns go out ONLY from Chad's click in Admin -> Newsletter: Preview to rsvpNotify first, then "Send to N" with N
# confirmed (or a scheduled time he confirmed the same way).
NL_CONF = {"PK": "CONFIG", "SK": "NEWSLETTER"}


def nl_conf():
    return store.table().get_item(Key=NL_CONF).get("Item") or {}


def nl_set_conf(**fields):
    store.table().update_item(Key=NL_CONF, UpdateExpression="SET " + ", ".join(f"#k{i} = :v{i}" for i in range(len(fields))),
                              ExpressionAttributeNames={f"#k{i}": k for i, k in enumerate(fields)},
                              ExpressionAttributeValues={f":v{i}": v for i, v in enumerate(fields.values())})


def mail_newsletter_confirm(email, token):
    """Double-opt-in link for an address that was unsubscribed / cleaned / bounced and ticked the box again (their own
    action). Plain text EN + UK from MAIL_FROM."""
    link = f"{os.environ.get('SITE_URL', '')}/newsletter/confirm?t={token}"
    mailer.send(email, "Confirm: Kyiv Cinema Society newsletter / Підтвердіть підписку",
                "You asked to get the Kyiv Cinema Society newsletter again. Please confirm by opening this link:\n"
                f"{link}\n\nIf it wasn't you, ignore this email: nothing changes.\n\n"
                "Ви попросили знову отримувати розсилку Kyiv Cinema Society. Підтвердіть, будь ласка, за посиланням:\n"
                f"{link}\n\nЯкщо це були не ви, просто проігноруйте цей лист.\n\nKyiv Cinema Society\n", "newsletter-confirm")


def nl_join(email, first="", sub="", source="site"):
    """Someone ticked the box: subscribe, or (suppressed earlier) send them the confirm link. Returns the contact status
    as the member sees it: subscribed | pending | invalid. Never raises."""
    try:
        r = newsletter.subscribe(email, first=first, source=source, sub=sub)
        if r == "confirm":
            tok = newsletter.request_confirm(email)
            if tok:
                mail_newsletter_confirm(newsletter.norm(email), tok)
            return "pending"
        return r
    except Exception as e:  # noqa: BLE001 - never fail a profile save or a fulfilment over the newsletter
        print("newsletter: join failed:", type(e).__name__)
        return "error"


def club_status(profile):
    """Club emails (Chad 2026-12-12): membership includes them. ok = on our list; blocked = the address bounced / complained /
    was cleaned (they must change their email); off = unsubscribed / never joined / waiting for a confirm click."""
    st = nl_member_status(profile)
    if st == "subscribed":
        return "ok"
    return "blocked" if st in ("cleaned", "bounced", "complained") else "off"


def club_gate(profile, ctx):
    """None, or the 409 that asks the member to turn club emails back on before requesting a seat, joining as a +1, buying
    a ticket or joining a waiting list. Admins are never gated."""
    if ctx.get("admin"):
        return None
    st = club_status(profile)
    if st == "ok":
        return None
    return resp(409, {"error": "club_email_blocked" if st == "blocked" else "club_emails_required"})


def h_club_emails(event, ctx):
    """POST /me/club-emails {on: bool}: the ONE club-emails switch (newsletter + KCS news). on = back on the list at once
    (signed in = address proven; bounced / complained -> 409 club_email_blocked). off = unsubscribed + news off: that is
    leaving the club (seat requests and tickets then ask them to turn it back on). Sends nothing."""
    c, b = ctx["claims"], ctx["body"]
    profile, _ = store.ensure_profile(c["sub"], c["email"], c.get("iat"))
    email = profile.get("email", "")
    if not email:
        return resp(400, {"error": "no_email"})
    if b.get("on") is True:
        r = newsletter.member_rejoin(email, first=(profile.get("name") or "").split(" ")[0], sub=c["sub"])
        if r == "blocked":
            return resp(409, {"error": "club_email_blocked"})
        if r != "subscribed":
            return resp(400, {"error": "bad_email"})
        profile = store.update_profile(c["sub"], {"newsletter": True, "newsOff": False})
    elif b.get("on") is False:
        if newsletter.get_contact(email):
            newsletter.unsubscribe(email=email, by="profile")
        profile = store.update_profile(c["sub"], {"newsletter": False, "newsOff": True})
    else:
        return resp(400, {"error": "bad_request"})
    return resp(200, {"member": public_view(profile, ctx["admin"])})


def nl_member_status(profile):
    c = newsletter.get_contact(profile.get("email", "")) if profile.get("email") else None
    return (c or {}).get("status", "")


def newsletter_member_change(sub, old, profile):
    """After PUT /me with `newsletter`: ticked -> our list (or the confirm link); unticked -> unsubscribed."""
    want = profile.get("newsletter") is True
    email = profile.get("email", "")
    if not email:
        return
    if want:
        nl_join(email, first=(profile.get("name") or "").split(" ")[0], sub=sub)
    elif old.get("newsletter") is True or nl_member_status(profile) in ("subscribed", "pending"):
        try:
            newsletter.unsubscribe(email=email, by="profile")
        except Exception as e:  # noqa: BLE001
            print("newsletter: unsubscribe failed:", type(e).__name__)


def newsletter_from_order(sid, session_id, sub, email):
    """A paid order whose buyer ticked the newsletter box: a member opts in on their profile too; a guest's address goes
    on the list (or gets the confirm link if it was suppressed)."""
    if sub:
        p = store.get_profile(sub) or {}
        if p.get("newsletter") is not True:
            store.update_profile(sub, {"newsletter": True})
        email = p.get("email") or email
    nl_join(email, sub=sub, source="ticket")


def nl_upcoming():
    """Next public screenings (not Intermission / special) for the optional block, with ticket links where on sale."""
    today, site, out = screenings.today_kyiv(), os.environ.get("SITE_URL", ""), []
    for s in sorted(screenings.all_screenings(), key=lambda x: x["id"]):
        if s["date"] < today or not tickets.sellable(s["id"]):
            continue
        conf = ticket_conf(s["id"])
        on = bool(conf.get("on")) and stripe_api.status()["mode"] == "live"
        out.append({"title": s.get("title", ""), "year": s.get("year", ""), "tickets": on,
                    "url": f"{site}/film/{s['slug']}" + ("#tickets" if on else ""),
                    "when_en": short_when(s["id"], conf.get("time", ""), "en"), "when_uk": short_when(s["id"], conf.get("time", ""), "uk")})
        if len(out) >= 6:
            break
    return out


def nl_auto_data():
    """Data for the auto newsletter: upcoming PUBLIC screenings (never Intermission / special), the open poll, the last
    3 past public screenings. Links go to the site (buying needs sign-in)."""
    today, site = screenings.today_kyiv(), os.environ.get("SITE_URL", "")
    live = stripe_api.status()["mode"] == "live"
    # absolute https on our own domain (relative / third-party images don't show in Apple Mail / Gmail)
    # emailPoster, never poster: only pictures checked for email (no racy or disturbing posters; build_catalog.email_posters)
    poster = lambda f: (site + f["emailPoster"]) if (f.get("emailPoster") or "").startswith("/") and site.startswith("https://") else ""
    pub = sorted((s for s in screenings.all_screenings() if not rsvp.is_rsvp_screening(s["id"]) and not screenings.is_special(s["id"])),
                 key=lambda x: x["id"])
    up, past = [], []
    for s in pub:
        f = screenings.film(s["slug"])
        raw = screenings.catalog()["raw_films"].get(s["slug"]) or {}
        dirs = [d.get("n") or "" for d in (raw.get("crew") or {}).get("director", [])]
        base = {"title": s.get("title") or f.get("title") or "", "year": s.get("year") or f.get("year") or "",
                "director": ", ".join(d for d in dirs if d) or s.get("director", ""), "poster": poster(f),
                "synopsis": raw.get("synopsis", "")}
        if s["date"] >= today and len(up) < 8:
            conf = ticket_conf(s["id"]) if tickets.sellable(s["id"]) else {}
            status, url = "info", f"{site}/film/{s['slug']}"
            if conf.get("on") and live:
                left = tickets.seats_left(s["id"], conf)
                status = ("buy" if left > 0 else "waitlist") if tickets.is_open(conf, s["id"]) else ("soldout" if left == 0 else "info")
                url += "#tickets"
            # Sold out = Squarespace CSV sold_out, or a Stripe screening with no seats left (sales open = waiting list).
            sold = bool(s.get("soldOut")) or (conf.get("on") and live and tickets.seats_left(s["id"], conf) == 0)
            if s.get("soldOut") and status == "info":
                status = "soldout"
            up.append({**base, "status": status, "url": url, "soldOut": bool(sold), "host": conf.get("host", ""), "venue": "" if (conf.get("venue") or "-") in conf.get("address", "") else conf.get("venue", "") or s.get("venue", ""),
                       "address_en": conf.get("address", ""), "mapUrl": conf.get("mapUrl", ""),
                       "when_en": short_when(s["id"], conf.get("time", ""), "en"), "when_uk": short_when(s["id"], conf.get("time", ""), "uk")})
        elif s["date"] < today:
            past.append({**base, "url": f"{site}/film/{s['slug']}", "when_en": short_when(s["id"], "", "en")})
    p = open_poll()
    poll = None
    if p:
        closes = p.get("closesAt") or p.get("closes") or ""
        poll = {"options": [film_title(x) for x in p.get("options", [])], "closes_en": closes.replace("T", " ") + (" Kyiv" if "T" in closes else ""),
                "closes_uk": closes.replace("T", " ") + (" (Київ)" if "T" in closes else "")}
    return {"upcoming": up, "poll": poll, "past": list(reversed(past[-3:]))}


def nl_api_base(event):
    host = (event.get("requestContext") or {}).get("domainName", "")
    return f"https://{host}" if host else ""


_quota = {"at": -1e9, "data": None}


def ses_account():
    """SES production status + quota (cached 5 min)."""
    if _quota["data"] is not None and time.monotonic() - _quota["at"] < 300:
        return _quota["data"]
    try:
        import boto3
        a = boto3.client("sesv2").get_account()
        q = a.get("SendQuota") or {}
        data = {"production": bool(a.get("ProductionAccessEnabled")), "sending": bool(a.get("SendingEnabled")),
                "max24h": int(q.get("Max24HourSend", 0)), "rate": float(q.get("MaxSendRate", 0)), "sent24h": int(q.get("SentLast24Hours", 0)),
                "status": a.get("EnforcementStatus", "")}
    except Exception as e:  # noqa: BLE001
        print("newsletter: SES account read failed:", type(e).__name__)
        data = {}
    _quota.update(at=time.monotonic(), data=data)
    return data


def nl_rate():
    r = (ses_account() or {}).get("rate") or 1.0
    return max(1.0, min(10.0, r * 0.7))


def plain(v):
    """DynamoDB numbers (Decimal) -> int / float for JSON, recursively."""
    from decimal import Decimal
    if isinstance(v, Decimal):
        return int(v) if v == v.to_integral_value() else float(v)
    if isinstance(v, dict):
        return {k: plain(x) for k, x in v.items()}
    if isinstance(v, list):
        return [plain(x) for x in v]
    return v


def nl_campaign_view(c):
    keys = ("kind", "subject", "greetingEn", "greetingUk", "signature", "bodyEn", "bodyUk", "screenings", "status", "previewAt", "sendAt", "startedAt", "finishedAt", "createdAt", "updatedAt",
            "total", "sent", "failed", "bounces", "complaints", "unsubs", "scheduledBy", "sentBy")
    return plain({"id": c["SK"], **{k: c.get(k) for k in keys if c.get(k) is not None}})


def h_admin_newsletter(event, ctx):
    """GET /admin/newsletter: list counts, campaigns with stats, SES status / quota, last import."""
    contacts = newsletter.all_contacts()
    return resp(200, {"counts": newsletter.counts(contacts), "subscribers": sum(1 for c in contacts if c.get("status") == "subscribed"),
                      "campaigns": [nl_campaign_view(c) for c in newsletter.campaigns()], "ses": ses_account(),
                      "sender": os.environ.get("NEWS_FROM", ""), "conf": plain({k: v for k, v in nl_conf().items() if k not in ("PK", "SK")}),
                      "previewTo": ctx["claims"].get("email", "")})


def nl_files(b):
    files = []
    for f in (b.get("files") or [])[:12]:
        if not isinstance(f, dict) or not isinstance(f.get("data"), str):
            continue
        data = f["data"].split(",", 1)[-1] if f["data"].startswith("data:") else f["data"]
        if len(data) > newsletter.MAX_IMPORT_BYTES * 4 // 3 + 16:
            raise HttpError(413, "too_large")
        try:
            files.append((str(f.get("name") or "export.csv")[:200], base64.b64decode(data, validate=True)))
        except ValueError:
            raise HttpError(400, "bad_file")
    if not files:
        raise HttpError(400, "no_files")
    return files


def nl_site_optins(rows):
    """Members who ticked the box on the site before the switch, and guest ticket buyers who did: emails to add."""
    out = {}
    for sub, v in store.all_members_with_totals().items():
        p = v["profile"]
        if p.get("newsletter") is True and p.get("email"):
            out[newsletter.norm(p["email"])] = {"sub": sub, "first": (p.get("name") or "").split(" ")[0]}
    kw = {"FilterExpression": store.Attr("PK").begins_with("TORDER#") & store.Attr("newsletter").eq(True)}
    while True:
        r = store.table().scan(**kw)
        for o in r["Items"]:
            if o.get("email") and o.get("status") == "paid":
                out.setdefault(newsletter.norm(o["email"]), {"sub": o.get("sub", ""), "first": ""})
        if "LastEvaluatedKey" not in r:
            break
        kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
    return out


def h_admin_newsletter_import(event, ctx):
    """POST /admin/newsletter/import {files: [{name, data base64}], mode: preview | commit, digest, confirm}.
    preview = dry run (counts per status, member matches, conflicts, digest). commit needs confirm: true and the same
    digest (the files Chad saw in the preview). Sends nothing."""
    b = ctx["body"]
    rows, report = newsletter.parse_export(nl_files(b))
    if not rows:
        return resp(400, {"error": "no_contacts", "report": report})
    dg = newsletter.digest(rows)
    idx = newsletter.member_index()
    existing = {c["SK"]: c for c in newsletter.all_contacts()}
    optins = nl_site_optins(rows)
    per = {}
    for r in rows.values():
        per[r["status"]] = per.get(r["status"], 0) + 1
    matched = {}
    for e, r in rows.items():
        if idx.get(e) or idx.get(store.email_key(e)):
            matched[r["status"]] = matched.get(r["status"], 0) + 1
    conflicts = []
    for e, r in rows.items():
        cur = existing.get(e, {}).get("status")
        if r["status"] in newsletter.SUPPRESSED and (optins.get(e) or cur == "subscribed"):
            conflicts.append({"email": e, "mailchimp": r["status"], "site": cur or "ticked the box", "result": r["status"]})
        elif r["status"] == "subscribed" and cur in newsletter.SUPPRESSED:
            conflicts.append({"email": e, "mailchimp": "subscribed", "site": cur, "result": cur})
    for d in report["duplicates"]:
        conflicts.append({"email": d["email"], "mailchimp": " + ".join(d["statuses"]), "site": "", "result": rows[d["email"]]["status"]})
    new_optins = [e for e in optins if e not in rows and e not in existing]
    summary = {"digest": dg, "total": len(rows), "perStatus": per, "matchedMembers": matched, "matchedTotal": sum(matched.values()),
               "conflicts": conflicts[:200], "conflictCount": len(conflicts), "files": report["files"], "ignoredFiles": report["ignoredFiles"],
               "invalid": report["invalid"], "alreadyOnList": sum(1 for e in rows if e in existing), "siteOptins": len(new_optins)}
    if b.get("mode") != "commit":
        return resp(200, summary)
    if b.get("confirm") is not True or b.get("digest") != dg:
        return resp(409, {"error": "preview_first", **summary})
    out = newsletter.commit_import(rows, idx)
    added = 0
    for e in new_optins:  # site sign-ups from before the switch (their own opt-in), unless now suppressed
        if newsletter.subscribe(e, first=optins[e]["first"], source="site", sub=optins[e]["sub"]) == "subscribed":
            added += 1
    nl_set_conf(lastImport={"at": store.now_iso(), "by": ctx["claims"]["email"], "total": len(rows), "perStatus": per, "siteOptins": added})
    print(f"newsletter import: {len(rows)} contacts {json.dumps(per)} site opt-ins added {added}")
    return resp(200, {**summary, "written": out["written"], "siteOptinsAdded": added, "counts": newsletter.counts()})


def nl_clean_body(v, n=20000):
    return str(v or "").replace("\r\n", "\n")[:n]


def h_admin_newsletter_campaign(event, ctx):
    """POST /admin/newsletter/campaign {id?, subject, bodyEn, bodyUk, screenings} -> saves a draft (any edit clears the
    preview, so the final text is always previewed). {id, action: "delete"} removes a draft; {id, action: "unschedule"}."""
    b = ctx["body"]
    cid = str(b.get("id") or "")
    if b.get("action") in ("delete", "unschedule"):
        c = newsletter.get_campaign(cid)
        if not c or c.get("status") not in ("draft", "scheduled"):
            return resp(409, {"error": "not_editable"})
        if b["action"] == "delete":
            store.table().delete_item(Key={"PK": newsletter.PK_CAMP, "SK": cid})
            return resp(200, {"deleted": cid})
        newsletter.set_campaign(cid, status="draft", sendAt="")
        return resp(200, {"campaign": nl_campaign_view(newsletter.get_campaign(cid))})
    fields = nl_campaign_fields(b, ctx)
    cur = newsletter.get_campaign(cid) if cid else None
    if not cur or any(str(cur.get(k) or "") != str(v or "") for k, v in fields.items()):
        fields["previewAt"] = ""  # content changed: send a test again before sending to everyone
    try:
        c = newsletter.save_campaign(cid, {**fields, "status": "draft", "sendAt": ""}, ctx["claims"]["email"])
    except ValueError:
        return resp(409, {"error": "not_editable"})
    return resp(200, {"campaign": nl_campaign_view(c)})


NL_AUTO_SUBJECT = "Kyiv Cinema Society: upcoming screenings"


def nl_campaign_fields(b, ctx):
    """Validated campaign content. kind "auto" (default) = greeting + generated sections; "free" = the old Markdown composer."""
    en, uk = nl_clean_body(b.get("bodyEn")), nl_clean_body(b.get("bodyUk"))
    if b.get("kind", "auto") == "auto":
        sig = clean_text(str(b.get("signature") or ""), 80)
        if not sig and "signature" not in b:
            sig = ((store.get_profile(ctx["claims"]["sub"]) or {}).get("name") or "").strip()
        return {"kind": "auto", "subject": clean_text(str(b.get("subject") or ""), 200) or NL_AUTO_SUBJECT,
                "greetingEn": nl_clean_body(b.get("greetingEn"), 600).strip(), "greetingUk": nl_clean_body(b.get("greetingUk"), 600).strip(),
                "signature": sig, "bodyEn": en, "bodyUk": uk, "screenings": False}
    subject = clean_text(str(b.get("subject") or ""), 200)
    if not subject:
        raise HttpError(400, "subject_required")
    if not en.strip() and not uk.strip():
        raise HttpError(400, "body_required")
    return {"kind": "free", "subject": subject, "bodyEn": en, "bodyUk": uk, "screenings": b.get("screenings") is True}


def h_admin_newsletter_render(event, ctx):
    """POST /admin/newsletter/render {campaign fields}: the email as it would look now (live preview). Saves and sends nothing."""
    h, _ = nl_render(nl_campaign_fields(ctx["body"], ctx))
    return resp(200, {"html": h.replace(newsletter.UNSUB, "#"), "noPicture": [x["title"] for x in nl_auto_data()["upcoming"] if not x["poster"]]})


def nl_render(c):
    if c.get("kind") == "auto":
        return newsletter.render_auto(c, nl_auto_data(), os.environ.get("SITE_URL", ""))
    return newsletter.render(c, nl_upcoming() if c.get("screenings") else [], os.environ.get("SITE_URL", ""))


def h_admin_newsletter_preview(event, ctx):
    """POST /admin/newsletter/preview {id}: one "[Preview]" copy to the clicking admin only. Also returns the HTML so the
    page can show it."""
    c = newsletter.get_campaign(str(ctx["body"].get("id") or ""))
    if not c:
        return resp(404, {"error": "not_found"})
    to = ctx["claims"]["email"]
    h, t = nl_render(c)
    pc = dict(c, subject="[Test] " + c.get("subject", ""), apiBase=nl_api_base(event))
    mid = newsletter.send_one(pc, {"email": to, "token": "preview"}, h, t, os.environ.get("SITE_URL", ""), nl_api_base(event), "newsletter-preview")
    if not mid:
        return resp(502, {"error": "send_failed"})
    if c.get("status") == "draft":
        newsletter.set_campaign(c["SK"], previewAt=store.now_iso())
    return resp(200, {"to": to, "html": h.replace(newsletter.UNSUB, "#")})


def h_admin_newsletter_send(event, ctx):
    """POST /admin/newsletter/send {id, confirm: true, count: N} (N = the subscriber count Chad confirmed; refused if it
    changed) -> starts sending and sends one chunk; then {id, action: "continue"} per chunk until remaining = 0.
    {id, confirm: true, count: N, sendAt: "YYYY-MM-DDTHH:MM" Kyiv} schedules it instead (the tick sends it)."""
    b = ctx["body"]
    c = newsletter.get_campaign(str(b.get("id") or ""))
    if not c:
        return resp(404, {"error": "not_found"})
    if b.get("action") == "continue":
        if c.get("status") != "sending":
            return resp(200, {"campaign": nl_campaign_view(c), "remaining": 0})
        return nl_send_step(c, 12.0)
    if c.get("status") not in ("draft", "scheduled"):
        return resp(409, {"error": "not_editable"})
    if not c.get("previewAt"):
        return resp(409, {"error": "preview_first"})
    n = len(newsletter.subscribers())
    if b.get("confirm") is not True or str(b.get("count")) != str(n):
        return resp(409, {"error": "confirm_count", "count": n})
    if n == 0:
        return resp(409, {"error": "no_subscribers"})
    fields = {"total": n, "apiBase": nl_api_base(event)}
    if b.get("sendAt"):
        if not CLOSES_RE.match(str(b["sendAt"])):
            return resp(400, {"error": "bad_time"})
        at = kyiv_to_utc_iso(b["sendAt"])
        if at <= store.now_iso():
            return resp(400, {"error": "time_past"})
        newsletter.set_campaign(c["SK"], status="scheduled", sendAt=at, scheduledBy=ctx["claims"]["email"], **fields)
        return resp(200, {"campaign": nl_campaign_view(newsletter.get_campaign(c["SK"]))})
    newsletter.set_campaign(c["SK"], status="sending", startedAt=store.now_iso(), sentBy=ctx["claims"]["email"], **fields)
    print(f"newsletter: campaign {c['SK']} sending to {n}")
    return nl_send_step(newsletter.get_campaign(c["SK"]), 12.0)


def nl_send_step(c, budget):
    if not newsletter.lease(c["SK"], budget + 8):
        return resp(200, {"campaign": nl_campaign_view(c), "remaining": max(0, int(c.get("total", 0)) - int(c.get("sent", 0))), "busy": True})
    h, t = nl_render(c)
    done, remaining = newsletter.send_chunk(c, h, t, os.environ.get("SITE_URL", ""), budget, nl_rate())
    newsletter.release(c["SK"])
    return resp(200, {"campaign": nl_campaign_view(newsletter.get_campaign(c["SK"])), "sentNow": done, "remaining": remaining})


def h_admin_newsletter_image(event, ctx):
    """POST /admin/newsletter/image {image: base64 jpeg/png} -> {url} (public, site bucket media/news/)."""
    try:
        raw, ctype, ext = photos.decode(ctx["body"].get("image"))
    except photos.BadImage as e:
        return resp(400, {"error": str(e)})
    if ext == "webp":
        return resp(400, {"error": "bad_type"})  # Outlook can't show webp: the page converts to JPEG first
    key = f"media/news/{hashlib.sha256(os.urandom(16)).hexdigest()[:24]}.{ext}"
    photos.s3().put_object(Bucket=os.environ["MEDIA_BUCKET"], Key=key, Body=raw, ContentType=ctype, CacheControl="public, max-age=31536000, immutable")
    return resp(200, {"url": f"{os.environ.get('SITE_URL', '')}/{key}"})


def h_admin_newsletter_csv(event, ctx):
    """GET /admin/newsletter/csv: every contact (email, status, names, tags, dates, member yes/no)."""
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["email", "status", "first_name", "last_name", "tags", "source", "member", "signup", "optin", "updated"])
    for c in sorted(newsletter.all_contacts(), key=lambda c: c["SK"]):
        w.writerow([c["SK"], c.get("status", ""), c.get("first", ""), c.get("last", ""), ";".join(c.get("tags") or []), c.get("source", ""),
                    "yes" if c.get("sub") else "", c.get("signupAt", ""), c.get("optinAt", ""), c.get("updatedAt", "")])
    return resp(200, {"csv": buf.getvalue(), "filename": "kcs-newsletter-contacts.csv"})


def kyiv_to_utc_iso(v):
    from datetime import timezone
    return datetime.fromtimestamp(kyiv_epoch(v), timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000000Z")


def nl_query(event):
    return event.get("queryStringParameters") or {}


def h_newsletter_unsubscribe(event, ctx):
    """POST /public/newsletter/unsubscribe?t=<token>&c=<campaign> (the page's button, or a mail client's one-click
    List-Unsubscribe-Post). Always 200 so tokens can't be probed."""
    q = nl_query(event)
    tok = str(q.get("t") or ctx["body"].get("t") or "")[:64]
    cid = str(q.get("c") or ctx["body"].get("c") or "")[:40]
    email = newsletter.unsubscribe(token=tok, cid=cid, by="link") if tok and tok != "preview" else None
    if email:  # one club-emails switch: a member who unsubscribes also has KCS news off
        try:
            m = store.member_by_email(email)
            if m:
                store.update_profile(m["sub"], {"newsletter": False, "newsOff": True})
        except Exception as e:  # noqa: BLE001 - the unsubscribe itself already happened
            print("newsletter: member sync failed:", type(e).__name__)
    return resp(200, {"ok": bool(email)})


def h_newsletter_confirm(event, ctx):
    """POST /public/newsletter/confirm {t}: the person's own double-opt-in click: back on the list."""
    email = newsletter.confirm(str(ctx["body"].get("t") or "")[:64])
    if email:
        c = newsletter.get_contact(email) or {}
        if c.get("sub"):
            store.update_profile(c["sub"], {"newsletter": True, "newsOff": False})
    return resp(200, {"ok": bool(email)})


def newsletter_tick():
    """Scheduled campaigns that are due, campaigns whose sending page was closed, and the SES suppression list."""
    now = store.now_iso()
    for c in newsletter.campaigns():
        if c.get("status") == "scheduled" and c.get("sendAt") and c["sendAt"] <= now:
            newsletter.set_campaign(c["SK"], status="sending", startedAt=now, total=len(newsletter.subscribers()))
            c = newsletter.get_campaign(c["SK"])
            print(f"newsletter: scheduled campaign {c['SK']} started")
        if c.get("status") == "sending":
            nl_send_step(c, 10.0)
            break
    conf = nl_conf()
    if time.time() - newsletter._epoch(conf.get("suppressionSyncAt") or "1970-01-01T00:00:00Z") > 600:
        try:
            n = newsletter.sync_suppressions(conf.get("suppressionSince", ""))
            nl_set_conf(suppressionSyncAt=now, suppressionSince=n["since"])
            if n["marked"]:
                print("newsletter: suppressed from SES", n["marked"])
        except Exception as e:  # noqa: BLE001
            print("newsletter: suppression sync failed:", type(e).__name__)


def admin_newsletter_view(p):
    c = newsletter.get_contact(p.get("email", "")) if p.get("email") else None
    return {"optIn": p.get("newsletter") if isinstance(p.get("newsletter"), bool) else None,
            "status": (c or {}).get("status", ""), "source": (c or {}).get("source", ""), "mcStatus": (c or {}).get("mcStatus", ""),
            "updatedAt": (c or {}).get("updatedAt", "")}



# ---------------- member activity (admin only; Chad 2026-12-14) ----------------
# Which member requests are logged (after a 2xx answer; admins' own actions are not). See kcs/activity.py.
ACTIVITY_ROUTES = {"/me/want", "/me/vote", "/me/rating", "/me/review", "/me/discussion", "/me/seen", "/me/claims", "/me/missed", "/me/rsvp",
                   "/me/candidates/add", "/me/tickets/waitlist", "/me/tickets/cant-come", "/me/bring", "/me/plusone",
                   "/me/club-emails", "/me/invite"}


def activity_before(path, ctx):
    """State needed to describe the action that is only visible before it runs (a new seat request vs a note edit)."""
    if path == "/me/rsvp":
        sid = ctx["body"].get("screeningId")
        try:
            return {"had": bool(valid_sid(sid) and rsvp.get(ctx["claims"]["sub"], sid))}
        except Exception:  # noqa: BLE001
            return {}
    return {}


def activity_after(path, ctx, res, before):
    """Log one successful member action. Never raises."""
    try:
        b, sub = ctx["body"], ctx["claims"]["sub"]
        try:
            out = json.loads(res.get("body") or "{}")
        except ValueError:
            out = {}
        slug = b.get("slug") if isinstance(b.get("slug"), str) else ""
        sid = b.get("screeningId") if isinstance(b.get("screeningId"), str) else ""
        if path == "/me/want":
            activity.log(sub, "heart" if b.get("want", True) is not False else "unheart", slug=slug)
        elif path == "/me/vote":
            activity.log(sub, "vote", slug=slug)
        elif path == "/me/rating":
            r = b.get("rating")
            activity.log(sub, "rate" if r is not None else "unrate", slug=slug, n=str(r) if r is not None else None)
        elif path == "/me/review":
            t = (b.get("text") or "").strip() if isinstance(b.get("text"), str) else ""
            activity.log(sub, "review" if t else "review_del", slug=slug, text=t)
        elif path == "/me/discussion":
            t = (b.get("text") or "").strip() if isinstance(b.get("text"), str) else ""
            activity.log(sub, "reply" if b.get("parentId") else "post", slug=slug, text=t)
        elif path == "/me/seen":
            activity.log(sub, "seen" if b.get("seen", True) is not False else "unseen", slug=slug)
        elif path == "/me/missed":
            activity.log(sub, "missed" if out.get("missed") else "unmissed", sid=sid)
        elif path == "/me/claims":
            if b.get("attended", True) is False:
                activity.log(sub, "unclaim", sid=sid)
            else:
                activity.log(sub, "claim_pending" if out.get("result") == "pending" else "claim", sid=sid)
        elif path == "/me/rsvp":
            if b.get("cancel"):
                activity.log(sub, "rsvp_cancel", sid=sid)
            else:
                activity.log(sub, "rsvp_update" if before.get("had") else "rsvp", sid=sid,
                             text=(b.get("note") or "").strip() if isinstance(b.get("note"), str) else "")
        elif path == "/me/candidates/add":
            activity.log(sub, "suggest", slug=out.get("slug") or "", text=out.get("title") or "",
                         extra="pending" if out.get("pending") else "")
        elif path == "/me/tickets/waitlist":
            if b.get("leave"):
                activity.log(sub, "wait_leave", sid=sid)
            else:
                activity.log(sub, "wait_join", sid=sid, n=str(b.get("qty") or 1))
        elif path == "/me/tickets/cant-come":
            activity.log(sub, "cant_come", sid=sid)
        elif path == "/me/bring":
            item = b.get("item") if isinstance(b.get("item"), str) else ""
            label = bring.label(bring.get_conf(sid) or {"custom": {}}, item) if item else ""
            activity.log(sub, "bring" if item else "bring_drop", sid=sid, text=label or item)
        elif path == "/me/plusone":
            if b.get("leave"):
                activity.log(sub, "plusone_leave", sid=sid)
            elif b.get("accept"):
                activity.log(sub, "plusone", sid=out.get("screeningId") or sid)
        elif path == "/me/club-emails":
            activity.log(sub, "club_on" if b.get("on") else "club_off")
        elif path == "/me/invite":
            activity.log(sub, "invite", sid=out.get("screeningId") or "")
    except Exception as e:  # noqa: BLE001
        print("activity:", path, type(e).__name__, str(e)[:160])


def _act_screening(sid):
    s = screenings.get(sid) or {}
    if not s:
        return sid or ""
    priv = s.get("event") == "intermission"
    return f"{s.get('title') or film_title(s.get('slug', ''))}, {s.get('date', '')}" + (" (private screening)" if priv else "")


ACT_TEXT = {
    "joined": "joined the site", "heart": "hearted {film}", "unheart": "removed their heart from {film}", "vote": "voted for {film}",
    "rate": "rated {film} {n} stars", "unrate": "removed their rating of {film}", "review": "wrote a one-liner on {film}: \"{text}\"",
    "review_del": "deleted their one-liner on {film}", "post": "posted on {film}: \"{text}\"", "reply": "replied on {film}: \"{text}\"",
    "seen": "marked {film} seen elsewhere", "unseen": "unmarked {film} as seen", "claim": "said I was there: {scr}",
    "claim_pending": "requested credit (pending your approval): {scr}", "unclaim": "withdrew I was there: {scr}",
    "missed": "said they missed it: {scr}", "unmissed": "said they were there after all: {scr}",
    "rsvp": "requested a seat: {scr}", "rsvp_update": "updated their seat request: {scr}", "rsvp_cancel": "cancelled their seat request: {scr}",
    "suggest": "suggested {film} for Future Films", "wait_join": "joined the waiting list ({n}): {scr}",
    "wait_leave": "left the waiting list: {scr}", "cant_come": "can't come, released their ticket: {scr}",
    "bring": "will bring {text}: {scr}", "bring_drop": "dropped their what-to-bring pick: {scr}",
    "plusone": "accepted a +1 invitation: {scr}", "plusone_leave": "dropped out as a +1: {scr}",
    "club_on": "turned club emails on", "club_off": "turned club emails off (left the club list)",
    "invite": "opened a private invite link: {scr}", "ticket": "bought {n} ticket(s): {scr}",
}

ACT_GROUP = {"joined": "members", "club_on": "members", "club_off": "members", "heart": "future", "unheart": "future",
             "vote": "future", "suggest": "future", "rate": "films", "unrate": "films", "review": "films", "review_del": "films",
             "post": "films", "reply": "films", "seen": "films", "unseen": "films", "claim": "attendance",
             "claim_pending": "attendance", "unclaim": "attendance", "missed": "attendance", "unmissed": "attendance", "rsvp": "seats", "rsvp_update": "seats",
             "rsvp_cancel": "seats", "bring": "seats", "bring_drop": "seats", "plusone": "seats", "plusone_leave": "seats",
             "invite": "seats", "wait_join": "tickets", "wait_leave": "tickets", "cant_come": "tickets", "ticket": "tickets"}


def activity_text(it):
    t = ACT_TEXT.get(it.get("kind"), it.get("kind", ""))
    film = film_title(it["slug"]) if it.get("slug") else ""
    if it.get("kind") == "suggest" and it.get("text"):
        film = it["text"]
    n = it.get("n", "")
    if it.get("kind") == "rate" and n:
        n = n[:-2] if n.endswith(".0") else n
    line = t.format(film=film, scr=_act_screening(it.get("sid", "")), n=n, text=it.get("text", ""))
    if it.get("kind") == "suggest" and it.get("extra") == "pending":
        line += " (waiting for the nightly Letterboxd check)"
    return line


def activity_rows(items):
    """Admin view of log items: who (admin identity), what (EN sentence), links."""
    profs = store.profiles([it["sub"] for it in items if it.get("sub")])
    rows = []
    for it in items:
        sub = it.get("sub") or ""
        p = profs.get(sub) or {}
        sid = it.get("sid", "")
        rows.append({"at": it["at"], "kind": it.get("kind", ""), "group": ACT_GROUP.get(it.get("kind"), "other"),
                     "text": activity_text(it), "slug": it.get("slug") or (screenings.get(sid) or {}).get("slug", ""),
                     **(admin_ident(sub, p) if sub else {"pid": "", "name": it.get("buyerName") or "", "internalName": "",
                                                          "photo": None, "avatar": None}),
                     "who": (p.get("name") or "").strip() or p.get("internalName", "") or it.get("buyerName") or "a member"})
    return rows


def h_admin_activity(event, ctx):
    """GET /admin/activity?days=1..30 = member actions per Kyiv day (newest first) + daily email state.
    POST {digest: true|false} = daily summary email to the admin address on / off."""
    if (event.get("requestContext", {}).get("http", {}).get("method") or "GET").upper() == "POST":
        b = ctx["body"]
        if "backfill" in b:
            try:
                n = max(1, min(90, int(b["backfill"])))
            except (TypeError, ValueError):
                return resp(400, {"error": "bad_days"})
            cur = b.get("cursor") if isinstance(b.get("cursor"), dict) else None
            written, nxt = activity_backfill(n, cur)
            return resp(200, {"written": written, "cursor": nxt})
        if "digest" in b:
            activity.set_digest_off(b.get("digest") is False)
    qs = event.get("queryStringParameters") or {}
    try:
        days = max(1, min(30, int(qs.get("days") or 7)))
    except ValueError:
        days = 7
    out = [{"day": d, "rows": activity_rows(items)} for d, items in activity.recent(days)]
    last = activity.last_digest() or {}
    return resp(200, {"days": out, "digest": not activity.digest_off(), "digestTo": settings().get("rsvpNotify", ""),
                      "digestHour": ACT_DIGEST_HOUR, "lastDigest": {"day": last.get("SK", ""), "n": int(last.get("n", 0) or 0),
                                                                    "sentAt": last.get("sentAt", "")} if last else None})


ACT_LIVE_SINCE = "2026-12-14T12:47:00"  # UTC: live activity logging deployed (commit "Admin Activity tab ...")


def activity_from_item(it, since, until):
    """Backfill: the activity entries one stored item stands for (with its own timestamp), or []."""
    pk, sk = it.get("PK", ""), it.get("SK", "")
    key = f"{pk}|{sk}"
    ok = lambda at: isinstance(at, str) and since <= at < until
    out = []
    if pk.startswith("MEMBER#"):
        sub = pk[7:]
        at = it.get("at", "")
        if sk == "PROFILE" and ok(it.get("createdAt")):
            out.append((it["createdAt"], sub, "joined", {}))
        elif sk.startswith("WANT#") and ok(at):
            out.append((at, sub, "heart", {"slug": sk[5:]}))
        elif sk.startswith("SEEN#") and ok(at):
            out.append((at, sub, "seen", {"slug": sk[5:]}))
        elif sk.startswith("RATING#"):
            if ok(at) and it.get("h"):
                h = int(it["h"])
                out.append((at, sub, "rate", {"slug": sk[7:], "n": str(h / 2)}))
            if ok(it.get("reviewAt")) and it.get("review"):
                out.append((it["reviewAt"], sub, "review", {"slug": sk[7:], "text": it["review"]}))
        elif sk.startswith("CREDIT#") and "#honor#" in sk and ok(at):
            out.append((at, sub, "claim", {"sid": it.get("screeningId") or sk.split("#")[1]}))
        elif sk.startswith("CLAIMREQ#") and ok(at):
            out.append((at, sub, "claim_pending", {"sid": sk[9:]}))
        elif sk.startswith("RSVP#") and ok(at):
            out.append((at, sub, "rsvp", {"sid": sk[5:], "text": it.get("note") or ""}))
        elif sk.startswith("BRING#") and ok(at):
            sid = sk[6:]
            out.append((at, sub, "bring", {"sid": sid, "text": bring.label(bring.get_conf(sid) or {"custom": {}}, it.get("item", ""))}))
        elif sk.startswith("RSVPGUEST#") and ok(at):
            out.append((at, sub, "plusone", {"sid": sk[10:]}))
        elif sk.startswith("CANDADD#"):
            parts = sk.split("#", 2)
            if len(parts) == 3 and ok(parts[1]):
                out.append((parts[1], sub, "suggest", {"slug": parts[2], "text": film_title(parts[2])}))
    elif pk.startswith("VOTE#") and ok(it.get("at")):
        out.append((it["at"], sk, "vote", {"slug": it.get("slug", "")}))
    elif pk.startswith("DISCUSS#") and sk.startswith("POST#") and ok(it.get("at")) and not it.get("byAdmin"):
        out.append((it["at"], it.get("sub", ""), "reply" if it.get("parent") else "post", {"slug": pk[8:], "text": it.get("text", "")}))
    elif pk.startswith("TORDER#") and ok(it.get("at")) and it.get("mode") != "test":
        out.append((it["at"], it.get("sub", ""), "ticket", {"sid": pk[7:], "n": str(it.get("qty") or 1), "buyerName": it.get("buyerName") or ""}))
    elif pk.startswith("WAIT#") and ok(it.get("at")):
        out.append((it["at"], sk, "wait_join", {"sid": pk[5:], "n": str(it.get("qty") or 1)}))
    return [(key, *x) for x in out]


def activity_backfill(days, cursor=None, budget=10.0):
    """Admin: fill the Activity log from timestamps already stored (sign-ups, hearts, ratings, reviews, claims, seat
    requests, suggestions, votes, posts, tickets, waiting list). Admins' own actions skipped. Idempotent (fixed keys);
    stops at ACT_LIVE_SINCE (live logging from then on) so nothing is counted twice. Chunked: returns the scan cursor or None."""
    t0 = time.monotonic()
    now = datetime.now(timezone.utc)
    since = (now - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S")
    until = min(ACT_LIVE_SINCE, now.strftime("%Y-%m-%dT%H:%M:%S.%fZ"))  # live logging covers everything after
    admin_cache, written = {}, 0
    kw = {"ExclusiveStartKey": cursor} if cursor else {}
    while True:
        r = store.table().scan(**kw)
        rows = [x for it in r.get("Items", []) if not it.get("PK", "").startswith("ACTIVITY#") for x in activity_from_item(it, since, until)]
        need = [x[2] for x in rows if x[2] and x[2] not in admin_cache]
        for sub, p in store.profiles(need).items():
            admin_cache[sub] = is_admin(p.get("email", ""))
        with store.table().batch_writer(overwrite_by_pkeys=["PK", "SK"]) as w:
            for key, at, sub, kind, data in rows:
                if sub and admin_cache.get(sub):
                    continue
                w.put_item(Item=activity.put_at(at, key, sub, kind, **data))
                written += 1
        if not r.get("LastEvaluatedKey"):
            return written, None
        kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
        if time.monotonic() - t0 > budget:
            return written, r["LastEvaluatedKey"]


ACT_DIGEST_HOUR = 8  # Kyiv: yesterday's summary goes out with the first tick after 08:00


def activity_digest_tick():
    """Once a day after 08:00 Kyiv: yesterday's member activity to the admin address (settings rsvpNotify) only.
    Nothing to report = no email. Off switch in Admin -> Activity."""
    now = activity._kyiv()
    if now.hour < ACT_DIGEST_HOUR or activity.digest_off():
        return
    d = (now - timedelta(days=1)).strftime("%Y-%m-%d")
    to = settings().get("rsvpNotify", "")
    if not to or not activity.claim_digest(d):
        return
    items = list(reversed(activity.day(d)))  # oldest first
    if items:
        activity_digest_mail(to, d, items)
    activity.digest_sent(d, len(items))


ACT_GROUP_NAMES = [("tickets", "Tickets"), ("seats", "Private screenings"), ("future", "Future Films"), ("films", "Ratings, reviews, posts"),
                   ("attendance", "I was there"), ("members", "Members"), ("other", "Other")]


def activity_digest_mail(to, d, items):
    rows = activity_rows(items)
    site = os.environ.get("SITE_URL", "")
    counts = {}
    for r in rows:
        counts[r["group"]] = counts.get(r["group"], 0) + 1
    lines = [f"Member activity on {d} (Kyiv): {len(rows)} action{'s' if len(rows) != 1 else ''}.", ""]
    lines.append(", ".join(f"{name}: {counts[g]}" for g, name in ACT_GROUP_NAMES if counts.get(g)))
    for g, name in ACT_GROUP_NAMES:
        grp = [r for r in rows if r["group"] == g]
        if not grp:
            continue
        lines += ["", "---", name.upper(), ""]
        for r in grp:
            real = f" ({r['internalName']})" if r.get("internalName") and r["internalName"] != r["who"] else ""
            lines.append(f"{activity._kyiv(datetime.strptime(r['at'][:19], '%Y-%m-%dT%H:%M:%S').replace(tzinfo=timezone.utc)).strftime('%H:%M')}  "
                         f"{r['who']}{real} {r['text']}")
    lines += ["", "---", f"Everything, with links: {site}/admin?tab=activity",
              "You get this because the daily activity email is on in Admin -> Activity."]
    mailer.send(to, f"KCS member activity {d}: {len(rows)} action{'s' if len(rows) != 1 else ''}", "\n".join(lines), "activity-digest")


ROUTES = {
    ("GET", "/public/health"): (h_health, "public"),
    ("GET", "/me"): (h_me_get, "member"),
    ("PUT", "/me"): (h_me_put, "member"),
    ("POST", "/me/claims"): (h_claim, "member"),
    ("POST", "/me/missed"): (h_missed, "member"),
    ("POST", "/me/rsvp"): (h_rsvp, "member"),
    ("POST", "/me/bring"): (h_bring, "member"),
    ("POST", "/admin/rsvp-bring"): (h_admin_rsvp_bring, "admin"),
    ("GET", "/public/tickets"): (h_public_tickets, "public"),
    ("GET", "/public/auth"): (h_public_auth, "public"),
    ("GET", "/admin/google"): (h_admin_google, "admin"),
    ("POST", "/admin/google"): (h_admin_google_save, "admin"),
    ("POST", "/public/stripe/webhook"): (h_stripe_webhook, "public"),
    ("POST", "/me/tickets/checkout"): (h_ticket_checkout, "member"),
    ("POST", "/public/tickets/checkout"): (h_public_ticket_checkout, "public"),
    ("POST", "/public/tickets/release"): (h_public_ticket_release, "public"),
    ("POST", "/me/tickets/release"): (h_ticket_release, "member"),
    ("GET", "/me/tickets"): (h_my_tickets, "member"),
    ("POST", "/me/tickets/waitlist"): (h_ticket_waitlist, "member"),
    ("POST", "/me/tickets/cant-come"): (h_ticket_cant_come, "member"),
    ("POST", "/admin/tickets/waitlist"): (h_admin_ticket_waitlist, "admin"),
    ("POST", "/admin/polls/screening"): (h_admin_poll_screening, "admin"),
    ("GET", "/admin/cinephiles/csv"): (h_admin_cinephiles_csv, "admin"),
    ("POST", "/admin/recap-mail"): (h_admin_recap_mail, "admin"),
    ("POST", "/me/recap/image"): (h_recap_image, "member"),
    ("GET", "/admin/newsletter"): (h_admin_newsletter, "admin"),
    ("POST", "/admin/newsletter/import"): (h_admin_newsletter_import, "admin"),
    ("POST", "/admin/newsletter/campaign"): (h_admin_newsletter_campaign, "admin"),
    ("POST", "/admin/newsletter/preview"): (h_admin_newsletter_preview, "admin"),
    ("POST", "/admin/newsletter/render"): (h_admin_newsletter_render, "admin"),
    ("POST", "/admin/newsletter/send"): (h_admin_newsletter_send, "admin"),
    ("POST", "/admin/newsletter/image"): (h_admin_newsletter_image, "admin"),
    ("GET", "/admin/newsletter/csv"): (h_admin_newsletter_csv, "admin"),
    ("POST", "/public/newsletter/unsubscribe"): (h_newsletter_unsubscribe, "public"),
    ("POST", "/public/newsletter/confirm"): (h_newsletter_confirm, "public"),
    ("POST", "/public/rate"): (h_public_rate, "public"),
    ("POST", "/admin/tickets/preview-email"): (h_admin_ticket_preview, "admin"),
    ("POST", "/admin/morning"): (h_admin_morning, "admin"),
    ("GET", "/admin/tickets"): (h_admin_tickets, "admin"),
    ("POST", "/admin/screening-host"): (h_admin_screening_host, "admin"),
    ("GET", "/admin/member-search"): (h_admin_member_search, "admin"),
    ("GET", "/public/host"): (h_public_host, "public"),
    ("POST", "/admin/tickets/config"): (h_admin_ticket_config, "admin"),
    ("POST", "/admin/tickets/refund"): (h_admin_ticket_refund, "admin"),
    ("POST", "/admin/tickets/order"): (h_admin_ticket_order, "admin"),
    ("POST", "/admin/tickets/resend"): (h_admin_ticket_resend, "admin"),
    ("GET", "/admin/tickets/csv"): (h_admin_ticket_csv, "admin"),
    ("POST", "/admin/stripe/key"): (h_admin_stripe_key, "admin"),
    ("POST", "/admin/stripe/webhook"): (h_admin_stripe_webhook, "admin"),
    ("GET", "/admin/rsvps"): (h_admin_rsvps, "admin"),
    ("POST", "/admin/rsvps"): (h_admin_rsvp_decide, "admin"),
    ("POST", "/admin/rsvp-config"): (h_admin_rsvp_config, "admin"),
    ("POST", "/admin/rsvp-default-details"): (h_admin_rsvp_default_details, "admin"),
    ("POST", "/admin/rsvp-party"): (h_admin_rsvp_party, "admin"),
    ("POST", "/admin/rsvp-tier"): (h_admin_rsvp_tier, "admin"),
    ("POST", "/admin/rsvp-invite"): (h_admin_rsvp_invite, "admin"),
    ("POST", "/admin/rsvp-invite-link"): (h_admin_rsvp_invite_link, "admin"),
    ("POST", "/me/invite"): (h_me_invite, "member"),
    ("POST", "/me/rsvp-guest-link"): (h_rsvp_guest_link, "member"),
    ("POST", "/me/plusone"): (h_plusone, "member"),
    ("POST", "/me/club-emails"): (h_club_emails, "member"),
    ("GET", "/public/invite-check"): (h_public_invite_check, "public"),
    ("POST", "/admin/rsvp-add"): (h_admin_rsvp_add, "admin"),
    ("POST", "/admin/rsvp-message"): (h_admin_rsvp_message, "admin"),
    ("GET", "/me/private-screenings"): (h_private_screenings, "member"),
    ("POST", "/me/seen"): (h_seen, "member"),
    ("POST", "/me/rating"): (h_rating, "member"),
    ("POST", "/me/review"): (h_review, "member"),
    ("GET", "/me/reviews"): (h_reviews, "member"),
    ("GET", "/me/discussion"): (h_discussion, "member"),
    ("POST", "/me/discussion"): (h_discussion_post, "member"),
    ("POST", "/me/discussion/edit"): (h_discussion_edit, "member"),
    ("POST", "/me/discussion/delete"): (h_discussion_delete, "member"),
    ("GET", "/admin/discussion"): (h_admin_discussion, "admin"),
    ("GET", "/admin/activity"): (h_admin_activity, "admin"),
    ("POST", "/admin/activity"): (h_admin_activity, "admin"),
    ("POST", "/admin/discussion"): (h_admin_discussion, "admin"),
    ("POST", "/me/want"): (h_want, "member"),
    ("GET", "/me/polls"): (h_polls, "member"),
    ("POST", "/me/vote"): (h_vote, "member"),
    ("GET", "/me/recap"): (h_recap, "member"),
    ("POST", "/me/recap/share"): (h_recap_share, "member"),
    ("GET", "/me/screen-test"): (h_screen_test, "member"),
    ("POST", "/me/screen-test"): (h_screen_test_answer, "member"),
    ("GET", "/public/future"): (h_public_future, "public"),
    ("POST", "/admin/candidates/add"): (h_admin_candidate_add, "admin"),
    ("POST", "/me/candidates/add"): (h_member_candidate_add, "member"),
    ("GET", "/me/future-credits"): (h_future_credits, "member"),
    ("GET", "/me/film-search"): (h_film_search, "member"),
    ("POST", "/admin/attendance"): (h_admin_attendance, "admin"),
    ("POST", "/admin/member/profile"): (h_admin_member_profile, "admin"),
    ("POST", "/admin/member/edit"): (h_admin_member_edit, "admin"),
    ("POST", "/admin/member/avatar"): (h_admin_member_avatar, "admin"),
    ("GET", "/me/leaderboard"): (h_leaderboard, "member"),
    ("GET", "/me/member"): (h_member_profile, "member"),
    ("GET", "/me/twins"): (h_twins, "member"),
    ("GET", "/me/badges"): (h_badges, "member"),
    ("GET", "/me/wanters"): (h_wanters, "member"),
    ("GET", "/me/host-sales"): (h_host_sales, "member"),
    ("POST", "/admin/film-flags"): (h_admin_film_flags, "admin"),
    ("GET", "/public/flags"): (h_public_flags, "public"),
    ("GET", "/admin/claims"): (h_admin_claims, "admin"),
    ("POST", "/admin/claims"): (h_admin_claims_decide, "admin"),
    ("POST", "/admin/candidates/set"): (h_admin_candidate_set, "admin"),
    ("GET", "/public/recap"): (h_public_recap, "public"),
    ("POST", "/admin/member/emails"): (h_admin_member_emails, "admin"),
    ("GET", "/admin/candidates"): (h_admin_candidates, "admin"),
    ("POST", "/admin/polls"): (h_admin_poll_create, "admin"),
    ("POST", "/admin/polls/delete"): (h_admin_poll_delete, "admin"),
    ("POST", "/admin/reviews/hide"): (h_admin_review_hide, "admin"),
    ("GET", "/public/ratings"): (h_public_ratings, "public"),
    ("POST", "/me/avatar"): (h_me_avatar, "member"),
    ("POST", "/admin/member/photo"): (h_admin_member_photo, "admin"),
    ("GET", "/admin/achievements"): (h_admin_achievements_get, "admin"),
    ("PUT", "/admin/achievements"): (h_admin_achievements_put, "admin"),
    ("GET", "/admin/ping"): (h_admin_ping, "admin"),
    ("GET", "/admin/overview"): (h_admin_overview, "admin"),
    ("GET", "/admin/member"): (h_admin_member, "admin"),
    ("POST", "/admin/credits"): (h_admin_credit_add, "admin"),
    ("POST", "/admin/credits/delete"): (h_admin_credit_delete, "admin"),
    ("PUT", "/admin/badges"): (h_admin_badges, "admin"),
    ("POST", "/admin/admins"): (h_admin_admins, "admin"),
    ("POST", "/admin/tickets/time-correction"): (h_admin_time_correction, "admin"),
    ("GET", "/admin/product-map"): (h_admin_product_map_get, "admin"),
    ("PUT", "/admin/product-map"): (h_admin_product_map_put, "admin"),
    ("POST", "/admin/orders/preview"): (h_admin_orders_preview, "admin"),
    ("POST", "/admin/orders/import"): (h_admin_orders_import, "admin"),
}


def ops_mail_only():
    """Recipients an ops request / ops script may email: the admin address (settings rsvpNotify) and the SES simulator."""
    return [settings().get("rsvpNotify", ""), mailer.SIMULATOR]


def lambda_handler(event, context):
    # Ops invocations (scripts/ops/ticket_ops.py etc. via `aws lambda invoke`) add top-level "kcsQuiet": true. The HTTP API
    # never produces that key, so members' own requests are unaffected. Quiet = no email to anyone but the admin address.
    quiet = isinstance(event, dict) and event.get("kcsQuiet") is True
    if quiet or os.environ.get("KCS_OPS") == "1":
        # kcsAllow: ONE extra address Chad approved for this ops request (e.g. resending a ticket after a typo fix);
        # only a direct invoke can carry it (the HTTP API never produces top-level keys)
        allow = event.get("kcsAllow") if quiet and isinstance(event.get("kcsAllow"), list) and len(event["kcsAllow"]) <= 1 else []
        mailer.restrict(ops_mail_only() + [str(x) for x in allow])
    try:
        return _handle(event, context)
    finally:
        if quiet and os.environ.get("KCS_OPS") != "1":
            mailer.restrict(None)


SLOW_MS = 1500


def pmap(fn, items):
    """fn over items in parallel, results in order (admin lists: many small independent DynamoDB reads per screening).
    Each thread gets its own DynamoDB resource; the shared S3 clients are created here, before the threads start."""
    items = list(items)
    if len(items) < 2:
        return [fn(x) for x in items]
    photos.warm()
    from concurrent.futures import ThreadPoolExecutor
    from queue import SimpleQueue
    n, free = min(6, len(items)), SimpleQueue()
    for res in store.worker_resources(n):
        free.put(res)
    with ThreadPoolExecutor(max_workers=n, initializer=lambda: store.use_resource(free.get())) as ex:
        return list(ex.map(fn, items))


def _handle(event, context):
    t0 = time.monotonic()
    try:
        return _route(event, context)
    finally:
        ms = int((time.monotonic() - t0) * 1000)
        if ms >= SLOW_MS and isinstance(event, dict) and event.get("rawPath"):  # read by ops-api-health.yml; path only
            method = ((event.get("requestContext") or {}).get("http") or {}).get("method", "GET")
            print(f"slow: {method} {event['rawPath']} {ms} ms")


def _route(event, context):
    if isinstance(event, dict) and event.get("kcsTick") is True and "requestContext" not in event:
        return tickets_tick(event)  # direct invoke by ticket-tick.yml (never reachable through the HTTP API: no requestContext)
    method = (event.get("requestContext", {}).get("http", {}).get("method") or "GET").upper()
    path = event.get("rawPath") or "/"
    if method in ("GET", "HEAD") and path.startswith("/recap/"):
        try:
            return recap_page(event)
        except Exception:  # noqa: BLE001 - never break the page: plain SPA
            print("recap page error:", traceback.format_exc()[-600:])
            return {"statusCode": 302, "headers": {"location": "/"}, "body": ""}
    route = ROUTES.get((method, path))
    if not route:
        return resp(404, {"error": "not_found"})
    fn, level = route
    try:
        ctx = {"claims": {}, "admin": False, "body": {}}
        if level != "public":
            c = claims_of(event)
            if not c.get("sub") or not c.get("email") or c.get("token_use") not in (None, "id"):
                return resp(401, {"error": "unauthorized"})
            c = {"sub": c["sub"], "email": c["email"].strip().lower(), "iat": c.get("iat")}
            ctx["claims"] = c
            ctx["admin"] = is_admin(c["email"])
            if level == "admin" and not ctx["admin"]:
                return resp(403, {"error": "forbidden"})
        if event.get("body"):
            raw = event["body"]
            if event.get("isBase64Encoded"):
                import base64
                raw = base64.b64decode(raw).decode("utf-8", "replace")
            ctx["raw"] = raw
            try:
                ctx["body"] = json.loads(raw) if raw else {}
            except ValueError:
                if path != "/public/newsletter/unsubscribe":  # mail clients POST "List-Unsubscribe=One-Click" (form-encoded)
                    return resp(400, {"error": "bad_json"})
                ctx["body"] = {}
            if not isinstance(ctx["body"], dict):
                return resp(400, {"error": "bad_json"})
        logged = level == "member" and method == "POST" and path in ACTIVITY_ROUTES and not ctx["admin"]
        before = activity_before(path, ctx) if logged else {}
        res = fn(event, ctx)
        if logged and isinstance(res, dict) and 200 <= int(res.get("statusCode") or 0) < 300:
            activity_after(path, ctx, res, before)
        return res
    except HttpError as e:
        return resp(e.status, {"error": e.code})
    except Exception:
        print("error:", path, traceback.format_exc().splitlines()[-1])
        return resp(500, {"error": "server_error"})


if os.environ.get("KCS_OPS") == "1":  # ops scripts that import this module: admin-only email for the whole run
    mailer.restrict(ops_mail_only())
