"""KCS weekly newsletter on our own SES (Mailchimp cancelled 2026-12-04).

Items (single table):
  NLCONTACT / <email lowercased>   {email, status, first, last, tags, source, sub, signupAt, optinAt, token, updatedAt,
                                    unsubAt, cleanAt, mcStatus, confirmToken, confirmSentAt}
      status: subscribed | pending (asked to re-subscribe, waiting for the confirm link) | unsubscribed | cleaned |
              bounced | complained.  SUPPRESSED statuses are NEVER emailed, whatever box the person ticks later, until
              they confirm a double-opt-in link themselves (status -> subscribed).
      GSI1: NLTOKEN#<token> (unsubscribe link). confirmToken = the re-subscribe link (one partition read to find it).
  NLCAMP / <cid>                   campaign {subject, bodyEn, bodyUk, screenings, status draft|scheduled|sending|sent|
                                    cancelled, previewAt, sendAt, startedAt, finishedAt, total, sent, failed, bounces,
                                    complaints, unsubs, apiBase}
  NLSENT#<cid> / <email>           one per recipient (idempotent send) {at, messageId}; GSI1 NLMSG#<messageId>
  CONFIG / NEWSLETTER              {lastImport, suppressionSyncAt}

Sending: SES v2 raw MIME from NEWS_FROM through configuration set NEWS_CONFIG_SET, List-Unsubscribe (one-click POST)
headers, throttled below the account's max send rate. Every send goes through mailer.send_raw, so ops requests can
only reach the admin address. Nothing here sends on its own: campaigns go out only from Chad's confirmed click (or a
schedule he confirmed); confirm links only when a suppressed person ticks the box themselves.
"""
import csv
import hashlib
import html
import io
import json
import os
import re
import secrets
import time
import zipfile
import email.policy
from email.message import EmailMessage
from email.utils import formataddr, parseaddr

from boto3.dynamodb.conditions import Key

from kcs import mailer, store

PK_C, PK_CAMP = "NLCONTACT", "NLCAMP"
SUPPRESSED = ("unsubscribed", "cleaned", "bounced", "complained")
RANK = {"subscribed": 0, "pending": 1, "unsubscribed": 2, "complained": 3, "bounced": 3, "cleaned": 4}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_IMPORT_BYTES = 4 * 1024 * 1024


def norm(email):
    return (email or "").strip().lower()


def new_token():
    return secrets.token_urlsafe(18)


# ---------------- contacts ----------------

def get_contact(email):
    return store.table().get_item(Key={"PK": PK_C, "SK": norm(email)}).get("Item")


def all_contacts():
    return store._query_all(KeyConditionExpression=Key("PK").eq(PK_C))


def counts(contacts=None):
    out = {}
    for c in (all_contacts() if contacts is None else contacts):
        out[c.get("status", "")] = out.get(c.get("status", ""), 0) + 1
    return out


def subscribers(contacts=None):
    return sorted((c for c in (all_contacts() if contacts is None else contacts) if c.get("status") == "subscribed"), key=lambda c: c["SK"])


def _put_contact(item):
    item.setdefault("token", new_token())
    item["GSI1PK"], item["GSI1SK"] = f"NLTOKEN#{item['token']}", "C"
    item["updatedAt"] = store.now_iso()
    store.table().put_item(Item={k: v for k, v in item.items() if v is not None})
    return item


def subscribe(email, first="", last="", source="site", sub=""):
    """Someone ticked the box themselves. Returns the result:
    "subscribed" (added / already on the list) | "confirm" (suppressed earlier: they must confirm a double-opt-in link;
    the caller sends it) | "invalid"."""
    e = norm(email)
    if not EMAIL_RE.match(e):
        return "invalid"
    c = get_contact(e)
    if c and c.get("status") in SUPPRESSED + ("pending",):
        return "confirm"
    now = store.now_iso()
    item = dict(c or {"PK": PK_C, "SK": e, "email": e, "source": source, "signupAt": now})
    item.update(status="subscribed", optinAt=item.get("optinAt") or now)
    if first and not item.get("first"):
        item["first"] = first[:80]
    if last and not item.get("last"):
        item["last"] = last[:80]
    if sub:
        item["sub"] = sub
    _put_contact(item)
    return "subscribed"


def request_confirm(email):
    """Suppressed / pending contact asked to re-subscribe: a confirm token (at most one new email per 24 h).
    Returns the token to put in the link, or None when one was sent in the last 24 h."""
    c = get_contact(email)
    if not c:
        return None
    last = c.get("confirmSentAt", "")
    if last and time.time() - _epoch(last) < 86400:
        return None
    tok = new_token()
    store.table().update_item(Key={"PK": PK_C, "SK": c["SK"]},
                              UpdateExpression="SET confirmToken = :t, confirmSentAt = :n",
                              ExpressionAttributeValues={":t": tok, ":n": store.now_iso()})
    return tok


def confirm(token):
    """The person clicked their double-opt-in link: back on the list. Returns the email or None."""
    if not token or len(token) > 64:
        return None
    for c in all_contacts():
        if c.get("confirmToken") == token:
            item = dict(c)
            item.update(status="subscribed", resubscribedAt=store.now_iso(), optinAt=store.now_iso())
            item.pop("confirmToken", None)
            _put_contact(item)
            return item["email"]
    return None


def by_token(token):
    if not token or len(token) > 64:
        return None
    r = store._query_all(IndexName="GSI1", KeyConditionExpression=Key("GSI1PK").eq(f"NLTOKEN#{token}"))
    return r[0] if r else None


def unsubscribe(email=None, token=None, cid="", by="link"):
    """Unsubscribe link / one-click header / Profile untick. Returns the contact's email or None. Counts once per
    campaign."""
    c = by_token(token) if token else (get_contact(email) if email else None)
    if not c:
        return None
    if c.get("status") in ("cleaned", "bounced", "complained"):
        return c["email"]  # already suppressed harder
    if c.get("status") != "unsubscribed":
        store.table().update_item(Key={"PK": PK_C, "SK": c["SK"]}, UpdateExpression="SET #s = :s, unsubAt = :t, unsubBy = :b, updatedAt = :t",
                                  ExpressionAttributeNames={"#s": "status"},
                                  ExpressionAttributeValues={":s": "unsubscribed", ":t": store.now_iso(), ":b": by})
    if cid and re.match(r"^[0-9A-Za-z-]{6,40}$", cid):
        try:
            store.table().update_item(Key={"PK": f"NLSENT#{cid}", "SK": c["SK"]}, UpdateExpression="SET unsubAt = :t",
                                      ConditionExpression="attribute_exists(PK) AND attribute_not_exists(unsubAt)",
                                      ExpressionAttributeValues={":t": store.now_iso()})
            _bump(cid, "unsubs")
        except Exception as e:  # noqa: BLE001 - not sent by that campaign, or already counted
            if not store._is_conditional_fail(e):
                raise
    return c["email"]


def suppress(email, status, cid=""):
    """Hard bounce / complaint (from SES): never emailed again."""
    c = get_contact(email)
    if not c or c.get("status") == status or c.get("status") == "cleaned":
        return False
    store.table().update_item(Key={"PK": PK_C, "SK": c["SK"]}, UpdateExpression="SET #s = :s, suppressedAt = :t, updatedAt = :t",
                              ExpressionAttributeNames={"#s": "status"}, ExpressionAttributeValues={":s": status, ":t": store.now_iso()})
    if cid:
        _bump(cid, "bounces" if status == "bounced" else "complaints")
    return True


def _epoch(iso):
    from datetime import datetime, timezone
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).replace(tzinfo=timezone.utc).timestamp()
    except ValueError:
        return 0


# ---------------- Mailchimp export import ----------------

def status_from_name(name):
    n = os.path.basename(name).lower()
    if "unsubscribed" in n:
        return "unsubscribed"
    if "cleaned" in n:
        return "cleaned"
    if "nonsubscribed" in n or "non_subscribed" in n or "transactional" in n:
        return None  # never opted in: not imported
    if "subscribed" in n or "members" in n:
        return "subscribed"
    return None


def _tags(v):
    v = (v or "").strip()
    if not v:
        return []
    found = re.findall(r'"([^"]+)"', v)
    return [t.strip()[:60] for t in (found or v.split(",")) if t.strip()][:30]


def _date(v):
    v = (v or "").strip()
    return v[:19].replace(" ", "T") if re.match(r"^\d{4}-\d{2}-\d{2}", v) else ""


def parse_export(files):
    """files: [(name, bytes)] = Mailchimp's export .zip and/or its CSVs. Only email, names, tags, status and dates are
    kept (never IPs, locations or other merge fields). Returns (rows {email: row}, report)."""
    csvs, report = [], {"files": [], "skipped": 0, "invalid": 0, "duplicates": [], "ignoredFiles": []}
    for name, data in files:
        if name.lower().endswith(".zip") or data[:2] == b"PK":
            try:
                with zipfile.ZipFile(io.BytesIO(data)) as z:
                    for zi in z.infolist():
                        if zi.filename.lower().endswith(".csv") and zi.file_size <= MAX_IMPORT_BYTES * 4:
                            csvs.append((zi.filename, z.read(zi)))
            except zipfile.BadZipFile:
                report["ignoredFiles"].append(name)
        else:
            csvs.append((name, data))
    rows = {}
    for name, data in csvs:
        st = status_from_name(name)
        if not st:
            report["ignoredFiles"].append(os.path.basename(name))
            continue
        text = data.decode("utf-8-sig", "replace")
        reader = csv.DictReader(io.StringIO(text))
        n = 0
        for r in reader:
            low = {(k or "").strip().lower(): (v or "") for k, v in r.items()}
            email = norm(low.get("email address") or low.get("email"))
            if not EMAIL_RE.match(email):
                report["invalid"] += 1
                continue
            row = {"email": email, "status": st, "first": low.get("first name", "").strip()[:80], "last": low.get("last name", "").strip()[:80],
                   "tags": _tags(low.get("tags")), "optinAt": _date(low.get("confirm_time") or low.get("optin_time")),
                   "signupAt": _date(low.get("optin_time") or low.get("confirm_time")),
                   "changedAt": _date(low.get("unsub_time") or low.get("clean_time") or low.get("last_changed"))}
            prev = rows.get(email)
            if prev:
                if prev["status"] != st:
                    report["duplicates"].append({"email": email, "statuses": sorted({prev["status"], st})})
                if RANK[st] <= RANK[prev["status"]]:
                    continue  # the stronger (suppressing) status wins
            rows[email] = row
            n += 1
        report["files"].append({"name": os.path.basename(name), "status": st, "rows": n})
    return rows, report


def digest(rows):
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()[:16]


def merged_status(existing, imported):
    """Suppression always wins: our own unsubscribe / bounce / complaint is kept, and Mailchimp's unsubscribed / cleaned
    is kept even if the person ticked our box (they must confirm a double-opt-in link)."""
    if existing in SUPPRESSED:
        return existing
    if imported in SUPPRESSED:
        return imported
    return existing or imported


def commit_import(rows, member_index):
    """Write the imported contacts (batch). member_index: {email_key: sub}."""
    existing = {c["SK"]: c for c in all_contacts()}
    out = {"written": 0}
    with store.table().batch_writer() as w:
        for email, r in rows.items():
            c = dict(existing.get(email) or {"PK": PK_C, "SK": email, "email": email, "source": "mailchimp"})
            c["status"] = merged_status(c.get("status"), r["status"])
            c["mcStatus"] = r["status"]
            for k in ("first", "last"):
                if r[k] and not c.get(k):
                    c[k] = r[k]
            c["tags"] = sorted(set(c.get("tags") or []) | set(r["tags"]))
            for k in ("signupAt", "optinAt"):
                if r[k] and not c.get(k):
                    c[k] = r[k]
            if r["status"] == "unsubscribed" and r["changedAt"]:
                c.setdefault("unsubAt", r["changedAt"])
            if r["status"] == "cleaned" and r["changedAt"]:
                c.setdefault("cleanAt", r["changedAt"])
            sub = member_index.get(store.email_key(email)) or member_index.get(email)
            if sub:
                c["sub"] = sub
            c.setdefault("token", new_token())
            c["GSI1PK"], c["GSI1SK"] = f"NLTOKEN#{c['token']}", "C"
            c["updatedAt"] = store.now_iso()
            w.put_item(Item={k: v for k, v in c.items() if v not in (None, "")} | {"tags": c["tags"]})
            out["written"] += 1
    return out


def member_index():
    """{email or Gmail-normalised email_key: sub} for every member's sign-in and linked emails (one scan)."""
    out, kw = {}, {"FilterExpression": store.Attr("PK").begins_with("MEMBER#")}
    while True:
        r = store.table().scan(**kw)
        for it in r["Items"]:
            sub = it["PK"].split("#", 1)[1]
            e = it.get("email") if it["SK"] == "PROFILE" else it["SK"][6:] if it["SK"].startswith("EMAIL#") else ""
            if e:
                out.setdefault(norm(e), sub)
                out.setdefault(store.email_key(e), sub)
        if "LastEvaluatedKey" not in r:
            break
        kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
    return out


# ---------------- campaigns ----------------

def get_campaign(cid):
    return store.table().get_item(Key={"PK": PK_CAMP, "SK": cid}).get("Item")


def campaigns():
    return sorted(store._query_all(KeyConditionExpression=Key("PK").eq(PK_CAMP)), key=lambda c: c["SK"], reverse=True)


def save_campaign(cid, fields, by):
    c = get_campaign(cid) if cid else None
    if c and c.get("status") not in ("draft", "scheduled"):
        raise ValueError("not_editable")
    if not c:
        cid = time.strftime("%Y%m%d-%H%M%S", time.gmtime()) + "-" + secrets.token_hex(2)
        c = {"PK": PK_CAMP, "SK": cid, "status": "draft", "createdAt": store.now_iso(), "by": by, "sent": 0, "failed": 0,
             "bounces": 0, "complaints": 0, "unsubs": 0}
    c.update(fields)
    c["updatedAt"] = store.now_iso()
    store.table().put_item(Item=c)
    return c


def set_campaign(cid, **fields):
    names = {f"#k{i}": k for i, k in enumerate(fields)}
    vals = {f":v{i}": v for i, v in enumerate(fields.values())}
    store.table().update_item(Key={"PK": PK_CAMP, "SK": cid}, UpdateExpression="SET " + ", ".join(f"#k{i} = :v{i}" for i in range(len(fields))),
                              ExpressionAttributeNames=names, ExpressionAttributeValues=vals)


def _bump(cid, field, n=1):
    store.table().update_item(Key={"PK": PK_CAMP, "SK": cid}, UpdateExpression="ADD #f :n", ExpressionAttributeNames={"#f": field},
                              ExpressionAttributeValues={":n": n})


def sent_set(cid):
    return {it["SK"] for it in store._query_all(KeyConditionExpression=Key("PK").eq(f"NLSENT#{cid}"), ProjectionExpression="SK")}


def campaign_by_message(message_id):
    r = store._query_all(IndexName="GSI1", KeyConditionExpression=Key("GSI1PK").eq(f"NLMSG#{message_id}"))
    return r[0]["PK"].split("#", 1)[1] if r else ""


# ---------------- rendering (KCS look: header #8EB6DC, page #EAEAEE, black buttons with #8EB6DC text) ----------------

_SAFE_URL = re.compile(r"^(https://|mailto:)[^\s\"'<>]+$")


def _inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{html.escape(m.group(2))}" style="color:#0F64A0">{m.group(1)}</a>'
               if _SAFE_URL.match(html.unescape(m.group(2))) else m.group(1), s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![*\w])\*([^*\n]+)\*(?!\w)", r"<em>\1</em>", s)
    return s


def button_html(text, url):
    return (f'<p style="margin:20px 0"><a href="{html.escape(url)}" style="display:inline-block;background:#000;color:#8EB6DC;'
            f'padding:12px 22px;text-decoration:none;font-weight:600;letter-spacing:-0.02em">{html.escape(text)}</a></p>')


def md_html(md):
    """Small, email-safe Markdown: # / ## headings, paragraphs, - lists, **bold**, *italic*, [link](https://...),
    ![alt](https://image) on its own line, [[Button text|https://...]] on its own line."""
    out, para, items = [], [], []

    def flush():
        if para:
            out.append(f'<p style="margin:0 0 14px">{"<br>".join(_inline(x) for x in para)}</p>')
            para.clear()
        if items:
            out.append('<ul style="margin:0 0 14px;padding-left:20px">' + "".join(f"<li>{_inline(x)}</li>" for x in items) + "</ul>")
            items.clear()
    for line in (md or "").replace("\r\n", "\n").split("\n"):
        st = line.strip()
        m_img = re.match(r"^!\[([^\]]*)\]\(([^)\s]+)\)$", st)
        m_btn = re.match(r"^\[\[([^|\]]+)\|([^\]\s]+)\]\]$", st)
        if not st:
            flush()
        elif m_img and _SAFE_URL.match(m_img.group(2)):
            flush()
            out.append(f'<p style="margin:0 0 14px"><img src="{html.escape(m_img.group(2))}" alt="{html.escape(m_img.group(1))}" '
                       'style="display:block;max-width:100%;height:auto;border:0"></p>')
        elif m_btn and _SAFE_URL.match(m_btn.group(2)):
            flush()
            out.append(button_html(m_btn.group(1).strip(), m_btn.group(2)))
        elif st.startswith("## "):
            flush()
            out.append(f'<h2 style="font-family:Georgia,\'Times New Roman\',serif;font-size:20px;margin:22px 0 10px">{_inline(st[3:])}</h2>')
        elif st.startswith("# "):
            flush()
            out.append(f'<h1 style="font-family:Georgia,\'Times New Roman\',serif;font-size:26px;margin:6px 0 14px">{_inline(st[2:])}</h1>')
        elif st[:2] in ("- ", "* "):
            if para:
                flush()
            items.append(st[2:])
        else:
            if items:
                flush()
            para.append(st)
    flush()
    return "\n".join(out)


def md_text(md):
    t = re.sub(r"^!\[([^\]]*)\]\(([^)\s]+)\)$", r"[\1] \2", md or "", flags=re.M)
    t = re.sub(r"^\[\[([^|\]]+)\|([^\]\s]+)\]\]$", r"\1: \2", t, flags=re.M)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r"\1 (\2)", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"\1", t)
    t = re.sub(r"^#+ ", "", t, flags=re.M)
    return t.strip()


def screenings_html(items, lang):
    if not items:
        return ""
    title = "Upcoming screenings" if lang == "en" else "Найближчі покази"
    rows = "".join(
        f'<tr><td style="padding:8px 0;border-top:1px solid #d5d5dc"><strong>{html.escape(x["title"])}</strong>'
        f'{" (" + html.escape(str(x["year"])) + ")" if x.get("year") else ""}<br><span style="color:#444">{html.escape(x["when_" + lang])}</span></td>'
        f'<td style="padding:8px 0;border-top:1px solid #d5d5dc;text-align:right;white-space:nowrap"><a href="{html.escape(x["url"])}" '
        f'style="display:inline-block;background:#000;color:#8EB6DC;padding:8px 14px;text-decoration:none;font-weight:600">'
        f'{"Tickets" if x.get("tickets") and lang == "en" else "Квитки" if x.get("tickets") else "Details" if lang == "en" else "Деталі"}</a></td></tr>'
        for x in items)
    return (f'<h2 style="font-family:Georgia,\'Times New Roman\',serif;font-size:20px;margin:22px 0 6px">{title}</h2>'
            f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="border-collapse:collapse;margin:0 0 14px">{rows}</table>')


def screenings_text(items, lang):
    if not items:
        return ""
    head = "Upcoming screenings" if lang == "en" else "Найближчі покази"
    return head + "\n" + "\n".join(f"- {x['title']}: {x['when_' + lang]}  {x['url']}" for x in items)


UNSUB = "%%UNSUB%%"


def render(c, upcoming, site):
    """(html, text) with the UNSUB placeholder for the per-recipient unsubscribe link."""
    parts_h, parts_t = [], []
    for lang, body in (("en", c.get("bodyEn", "")), ("uk", c.get("bodyUk", ""))):
        if not (body or "").strip():
            continue
        h = md_html(body) + (screenings_html(upcoming, lang) if c.get("screenings") else "")
        t = md_text(body) + ("\n\n" + screenings_text(upcoming, lang) if c.get("screenings") and upcoming else "")
        parts_h.append(h)
        parts_t.append(t)
    sep_h = '<hr style="border:0;border-top:2px solid #8EB6DC;margin:28px 0">'
    foot_h = ('<p style="margin:0">You get this because you subscribed to Kyiv Cinema Society news. '
              f'<a href="{UNSUB}" style="color:#0F64A0">Unsubscribe</a>.</p>'
              '<p style="margin:6px 0 0">Ви отримуєте цей лист, бо підписалися на новини Kyiv Cinema Society. '
              f'<a href="{UNSUB}" style="color:#0F64A0">Відписатися</a>.</p>')
    body_h = (f'<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
              f'<title>{html.escape(c.get("subject", ""))}</title></head>'
              '<body style="margin:0;padding:0;background:#EAEAEE">'
              '<div style="max-width:600px;margin:0 auto;background:#ffffff">'
              f'<div style="background:#8EB6DC;padding:18px 24px"><a href="{html.escape(site)}" style="color:#000;text-decoration:none;'
              'font-family:Georgia,\'Times New Roman\',serif;font-size:22px;font-weight:600">Kyiv Cinema Society</a></div>'
              '<div style="padding:24px;font-family:\'IBM Plex Mono\',Menlo,Consolas,monospace;font-size:15px;line-height:1.55;color:#000">'
              + sep_h.join(parts_h) +
              '</div><div style="padding:16px 24px;background:#EAEAEE;font-family:Menlo,Consolas,monospace;font-size:12px;color:#444">'
              + foot_h + '</div></div></body></html>')
    body_t = ("\n\n---\n\n".join(parts_t) + f"\n\n--\nKyiv Cinema Society {site}\nUnsubscribe / Відписатися: {UNSUB}\n")
    return body_h, body_t


def build_message(c, to, html_body, text_body, unsub_page, unsub_post):
    # max_line_length 998: header URLs stay plain (never RFC 2047-encoded), as List-Unsubscribe needs
    msg = EmailMessage(policy=email.policy.SMTP.clone(max_line_length=998))
    sender = os.environ.get("NEWS_FROM", "")
    msg["Subject"] = c.get("subject", "")
    msg["From"] = sender
    msg["To"] = to
    msg["List-Unsubscribe"] = f"<{unsub_post}>"
    msg["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
    msg.set_content(text_body.replace(UNSUB, unsub_page))
    msg.add_alternative(html_body.replace(UNSUB, html.escape(unsub_page)), subtype="html")
    return msg.as_bytes()


def send_one(c, contact, html_body, text_body, site, api_base, kind="newsletter"):
    """Returns the SES message id, or "" when held / failed."""
    tok = contact.get("token") or new_token()
    cid = c["SK"]
    unsub_page = f"{site}/unsubscribe?t={tok}&c={cid}"
    unsub_post = f"{api_base}/public/newsletter/unsubscribe?t={tok}&c={cid}"
    raw = build_message(c, contact["email"], html_body, text_body, unsub_page, unsub_post)
    return mailer.send_raw(contact["email"], raw, kind, os.environ.get("NEWS_CONFIG_SET", ""))


def send_chunk(c, html_body, text_body, site, budget_s=12.0, rate=10.0):
    """Send the campaign to subscribers not yet sent (idempotent per recipient). Returns (sent_now, remaining)."""
    cid = c["SK"]
    done = sent_set(cid)
    todo = [x for x in subscribers() if x["SK"] not in done]
    t0, n, gap = time.monotonic(), 0, 1.0 / max(1.0, rate)
    for x in todo:
        if time.monotonic() - t0 > budget_s:
            break
        try:
            store.table().put_item(Item={"PK": f"NLSENT#{cid}", "SK": x["SK"], "at": store.now_iso()},
                                   ConditionExpression="attribute_not_exists(PK)")
        except Exception as e:  # noqa: BLE001 - another run already took this recipient
            if store._is_conditional_fail(e):
                continue
            raise
        t1 = time.monotonic()
        mid = send_one(c, x, html_body, text_body, site, c.get("apiBase", ""))
        if mid:
            store.table().update_item(Key={"PK": f"NLSENT#{cid}", "SK": x["SK"]}, UpdateExpression="SET messageId = :m, GSI1PK = :g, GSI1SK = :s",
                                      ExpressionAttributeValues={":m": mid, ":g": f"NLMSG#{mid}", ":s": cid})
            _bump(cid, "sent")
        else:
            store.table().update_item(Key={"PK": f"NLSENT#{cid}", "SK": x["SK"]}, UpdateExpression="SET failed = :t",
                                      ExpressionAttributeValues={":t": True})
            _bump(cid, "failed")
        n += 1
        wait = gap - (time.monotonic() - t1)
        if wait > 0:
            time.sleep(wait)
    remaining = len(todo) - n
    if remaining <= 0:
        set_campaign(cid, status="sent", finishedAt=store.now_iso())
    return n, max(0, remaining)


def lease(cid, seconds):
    """One sender at a time per campaign (the admin page's loop and the tick), so the send rate stays under quota."""
    now = time.time()
    try:
        store.table().update_item(Key={"PK": PK_CAMP, "SK": cid}, UpdateExpression="SET leaseUntil = :u",
                                  ConditionExpression="attribute_not_exists(leaseUntil) OR leaseUntil < :n",
                                  ExpressionAttributeValues={":u": int(now + seconds), ":n": int(now)})
        return True
    except Exception as e:  # noqa: BLE001
        if store._is_conditional_fail(e):
            return False
        raise


def release(cid):
    store.table().update_item(Key={"PK": PK_CAMP, "SK": cid}, UpdateExpression="REMOVE leaseUntil")


def sync_suppressions(since=""):
    """Read SES's account suppression list (hard bounces and complaints; SES adds them itself) for entries since the
    last run and suppress matching contacts, crediting the campaign whose message caused it. Returns {marked, since}."""
    import boto3
    from datetime import datetime, timedelta, timezone
    ses = boto3.client("sesv2")
    start = datetime.fromisoformat(since.replace("Z", "+00:00")) if since else datetime.now(timezone.utc) - timedelta(days=30)
    end = datetime.now(timezone.utc)
    kw, marked = {"StartDate": start, "EndDate": end, "PageSize": 100}, 0
    while True:
        r = ses.list_suppressed_destinations(**kw)
        for d in r.get("SuppressedDestinationSummaries", []):
            email = norm(d.get("EmailAddress"))
            c = get_contact(email)
            if not c or c.get("status") in ("bounced", "complained", "cleaned"):
                continue
            status = "complained" if d.get("Reason") == "COMPLAINT" else "bounced"
            cid = ""
            try:
                mid = ses.get_suppressed_destination(EmailAddress=email)["SuppressedDestination"].get("Attributes", {}).get("MessageId", "")
                cid = campaign_by_message(mid) if mid else ""
            except Exception as e:  # noqa: BLE001 - still suppress; just no campaign stat
                print("newsletter: suppression detail failed:", type(e).__name__)
            if suppress(email, status, cid):
                marked += 1
        if not r.get("NextToken"):
            break
        kw["NextToken"] = r["NextToken"]
    return {"marked": marked, "since": (end - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")}


# ---------------- auto-generated newsletter (2026-12-04): greeting + upcoming / vote / rate, all built from site data ----------------

_H2 = 'font-family:Georgia,\'Times New Roman\',serif;font-size:20px;line-height:1.25;margin:26px 0 4px'
_BTN = ('display:inline-block;background:#000;color:#8EB6DC;padding:10px 16px;text-decoration:none;font-weight:600;'
        'letter-spacing:-0.02em;margin:6px 0 0')
STATUS_LABEL = {"buy": ("Buy ticket", "Купити квиток"), "waitlist": ("Join waiting list", "Стати в чергу"),
                "soldout": ("Sold out", "Розпродано"), "info": ("Details and seats", "Деталі та місця")}


def _plain_html(s):
    """Plain text greeting -> escaped paragraphs (blank line = new paragraph, newline = <br>)."""
    paras = [p.strip() for p in re.split(r"\n\s*\n", (s or "").replace("\r\n", "\n")) if p.strip()]
    return "".join(f'<p style="margin:0 0 12px">{html.escape(p).replace(chr(10), "<br>")}</p>' for p in paras)


def _btn(label, url):
    if not url:
        return f'<span style="{_BTN};background:#d5d5dc;color:#444">{html.escape(label)}</span>'
    return f'<a href="{html.escape(url)}" style="{_BTN}">{html.escape(label)}</a>'


def _heading(en, uk):
    return f'<h2 style="{_H2}">{html.escape(en)}</h2><p style="margin:0 0 10px;color:#555;font-size:13px">{html.escape(uk)}</p>'


def _film_row(x, body):
    img = (f'<img src="{html.escape(x["poster"])}" width="84" alt="" style="display:block;width:84px;height:auto;border:0">'
           if x.get("poster") else "")
    return ('<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="border-collapse:collapse;'
            'border-top:1px solid #d5d5dc"><tr>'
            + (f'<td width="96" valign="top" style="padding:12px 12px 12px 0;width:96px">{img}</td>' if img else "") +
            f'<td valign="top" style="padding:12px 0">{body}</td></tr></table>')


def _title_line(x):
    t = f'<strong style="font-size:16px">{html.escape(x["title"])}</strong>'
    if x.get("year"):
        t += f' ({html.escape(str(x["year"]))})'
    if x.get("director"):
        t += f'<br><span style="color:#444">{html.escape(x["director"])}</span>'
    return t


def render_auto(c, d, site):
    """(html, text) for an auto campaign. d = {upcoming, poll, past} built by the Lambda (public screenings only)."""
    H, T = [], []
    g_en, g_uk, sig = (c.get("greetingEn") or "").strip(), (c.get("greetingUk") or "").strip(), (c.get("signature") or "").strip()
    if g_en:
        H.append(_plain_html(g_en))
        T.append(g_en)
    if g_uk:
        H.append(f'<div style="color:#333">{_plain_html(g_uk)}</div>')
        T.append(g_uk)
    if sig and (g_en or g_uk):
        H.append(f'<p style="margin:0 0 6px">— {html.escape(sig)}</p>')
        T.append("— " + sig)
    for lang, body in (("en", c.get("bodyEn", "")), ("uk", c.get("bodyUk", ""))):  # optional "Advanced" extra text
        if (body or "").strip():
            H.append(md_html(body))
            T.append(md_text(body))
    up = d.get("upcoming") or []
    if up:
        H.append(_heading("Upcoming screenings", "Найближчі покази"))
        T.append("UPCOMING SCREENINGS / НАЙБЛИЖЧІ ПОКАЗИ")
        for x in up:
            en, uk = STATUS_LABEL[x["status"]]
            lines = [_title_line(x), f'<span>{html.escape(x["when_en"])}</span>',
                     f'<span style="color:#555">{html.escape(x["when_uk"])}</span>']
            where = ", ".join(v for v in (x.get("venue"), x.get("address_en")) if v)
            if where:
                lines.append(html.escape(where) + (f' · <a href="{html.escape(x["mapUrl"])}" style="color:#0F64A0">Map / Мапа</a>' if x.get("mapUrl") else ""))
            if x.get("host"):
                lines.append(f'Hosted by / Веде показ: {html.escape(x["host"])}')
            btn = _btn(f"{en} · {uk}", "" if x["status"] == "soldout" else x["url"])
            H.append(_film_row(x, "<br>".join(lines) + "<br>" + btn))
            T.append(f'- {x["title"]}' + (f' ({x["year"]})' if x.get("year") else "") + f'\n  {x["when_en"]} / {x["when_uk"]}'
                     + (f"\n  {where}" if where else "") + (f'\n  Hosted by: {x["host"]}' if x.get("host") else "")
                     + f"\n  {en}: {x['url']}")
    poll = d.get("poll")
    H.append(_heading("Help choose what we watch next", "Допоможіть обрати, що дивимося далі"))
    T.append("HELP CHOOSE WHAT WE WATCH NEXT / ДОПОМОЖІТЬ ОБРАТИ, ЩО ДИВИМОСЯ ДАЛІ")
    if poll:
        opts = " · ".join(poll["options"])
        H.append(f'<p style="margin:0 0 4px">Members are voting now: <strong>{html.escape(opts)}</strong>.'
                 + (f' Voting closes {html.escape(poll["closes_en"])}.' if poll.get("closes_en") else "") + "</p>"
                 f'<p style="margin:0 0 6px;color:#555">Учасники голосують: {html.escape(opts)}.'
                 + (f' Голосування до {html.escape(poll["closes_uk"])}.' if poll.get("closes_uk") else "") + "</p>")
        T.append(f"Members are voting now: {opts}.")
    H.append('<p style="margin:0 0 4px">Heart the films you want to see on Future Films.</p>'
             '<p style="margin:0 0 6px;color:#555">Позначайте сердечком фільми, які хочете побачити, у «Майбутніх фільмах».</p>'
             + _btn("Future Films · Майбутні фільми", f"{site}/future"))
    T.append(f"Heart the films you want to see: {site}/future")
    past = d.get("past") or []
    if past:
        H.append(_heading("Rate what you've seen", "Оцініть те, що бачили"))
        T.append("RATE WHAT YOU'VE SEEN / ОЦІНІТЬ ТЕ, ЩО БАЧИЛИ")
        for x in past:
            H.append(_film_row(x, _title_line(x) + f'<br><span style="color:#555">{html.escape(x["when_en"])}</span><br>'
                               + _btn("Rate it · Оцінити", x["url"])))
            T.append(f'- {x["title"]}: {x["url"]}')
    foot_h = (f'<p style="margin:0"><a href="{html.escape(site)}" style="color:#0F64A0">members.kyivcinemasociety.org</a></p>'
              '<p style="margin:6px 0 0">You get this because you subscribed to Kyiv Cinema Society news. '
              f'<a href="{UNSUB}" style="color:#0F64A0">Unsubscribe</a>.</p>'
              '<p style="margin:6px 0 0">Ви отримуєте цей лист, бо підписалися на новини Kyiv Cinema Society. '
              f'<a href="{UNSUB}" style="color:#0F64A0">Відписатися</a>.</p>')
    body_h = ('<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
              f'<title>{html.escape(c.get("subject", ""))}</title></head>'
              '<body style="margin:0;padding:0;background:#EAEAEE;-webkit-text-size-adjust:100%">'
              '<div style="max-width:600px;margin:0 auto;background:#ffffff">'
              f'<div style="background:#8EB6DC;padding:18px 20px"><a href="{html.escape(site)}" style="color:#000;text-decoration:none;'
              'font-family:Georgia,\'Times New Roman\',serif;font-size:22px;font-weight:600">Kyiv Cinema Society</a></div>'
              '<div style="padding:20px;font-family:\'IBM Plex Mono\',Menlo,Consolas,monospace;font-size:15px;line-height:1.55;color:#000">'
              + "".join(H) +
              '</div><div style="padding:16px 20px;background:#EAEAEE;font-family:Menlo,Consolas,monospace;font-size:12px;color:#444">'
              + foot_h + '</div></div></body></html>')
    body_t = "\n\n".join(T) + f"\n\n--\nKyiv Cinema Society {site}\nUnsubscribe / Відписатися: {UNSUB}\n"
    return body_h, body_t
