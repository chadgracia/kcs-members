"""Morning-after email ("How was <film>?", 10:00 Kyiv the day after a ticketed screening). Items:
  CONFIG / MORNING                     {off: bool, by, at}  global switch: ON unless off (approved by Chad 2026-12-04)
  MORNING / <sid>                      {previewAt, previewBy, sentAt, sentBy, mode: manual|auto, sent: n, skip, checkedEpoch}
  MASENT#<sid> / <email_key>           once per recipient per screening (conditional put)
  MATOKEN / <token>                    one-tap rating link (no sign-in): {sid, slug, sub, email, preview, at, exp}
  PENDING#<email_key> / RATING#<slug>  {h, sid, at}: rating from an address with no account yet; store.claim_pending moves
                                       it to the member when that address registers (never overwrites their own rating).
"""
import secrets
import time

from . import store

TOKEN_DAYS = 45


def conf():
    return store.table().get_item(Key={"PK": "CONFIG", "SK": "MORNING"}).get("Item") or {}


def set_off(off, by):
    store.table().put_item(Item={"PK": "CONFIG", "SK": "MORNING", "off": bool(off), "by": by, "at": store.now_iso()})


def state(sid):
    return store.table().get_item(Key={"PK": "MORNING", "SK": sid}).get("Item") or {}


def set_state(sid, add_sent=0, **fields):
    expr, names, vals = [], {}, {}
    for i, (k, v) in enumerate(fields.items()):
        names[f"#f{i}"], vals[f":v{i}"] = k, v
        expr.append(f"#f{i} = :v{i}")
    upd = ("SET " + ", ".join(expr)) if expr else ""
    if add_sent:
        upd += " ADD sent :n"
        vals[":n"] = int(add_sent)
    kw = {"ExpressionAttributeValues": vals}
    if names:
        kw["ExpressionAttributeNames"] = names
    store.table().update_item(Key={"PK": "MORNING", "SK": sid}, UpdateExpression=upd.strip(), **kw)


def claim_send(sid, email):
    try:
        store.table().put_item(Item={"PK": f"MASENT#{sid}", "SK": store.email_key(email), "at": store.now_iso()},
                               ConditionExpression="attribute_not_exists(PK)")
        return True
    except Exception as e:
        if store._is_conditional_fail(e):
            return False
        raise


def unclaim_send(sid, email):
    store.table().delete_item(Key={"PK": f"MASENT#{sid}", "SK": store.email_key(email)})


def new_token(sid, slug, sub, email, preview=False):
    tok = secrets.token_urlsafe(18)
    store.table().put_item(Item={"PK": "MATOKEN", "SK": tok, "sid": sid, "slug": slug, "sub": sub or "", "email": email,
                                 "preview": bool(preview), "at": store.now_iso(), "exp": int(time.time()) + TOKEN_DAYS * 86400})
    return tok


def get_token(tok):
    if not tok or len(tok) > 64:
        return None
    it = store.table().get_item(Key={"PK": "MATOKEN", "SK": tok}).get("Item")
    if not it or int(it.get("exp", 0)) < time.time():
        return None
    return it


def pending_rating(email, slug, sid, halves):
    store.table().put_item(Item={"PK": f"PENDING#{store.email_key(email)}", "SK": f"RATING#{slug}", "h": int(halves),
                                 "screeningId": sid, "at": store.now_iso()})
