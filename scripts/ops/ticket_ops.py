"""Ticket ops through the REAL Lambda (workflow ops-ticket-setup.yml). Prints no secrets and no member addresses.

MODE=read     stored ticket settings (TKCONF), Stripe status flags, default Squarespace price.
MODE=setup    apply ticket settings to SIDS (comma list) as a temporary extra admin (removed afterwards):
              PRICE, CURRENCY, CAPACITY, TIME (HH:MM, per-sid override TIME_<yyyymmdd>), VENUE, ON (true/false), sales open now.
MODE=host     set "Hosted by" on SID to HOST, keeping the other settings.
MODE=address  save the venue address (EN / UK / map link; the venue's default when blank) on every Kino42 screening
              from 2027-01-01 to 2027-02-28, keeping the other settings.
MODE=newsletter  Admin -> Newsletter status through the real Lambda (list counts, SES status / quota, campaigns; counts
              only, no addresses). Read-only: sends nothing.
MODE=hostfind  search members for SIDS (comma list of search terms) through /admin/member-search; prints display name, sub
              and which field matched (never the email, Telegram or internal name itself).
MODE=hosts    HOST = "sid|name|sub;sid|name|" ("Hosted by" name, optionally linked to a member sub); sends nothing.
MODE=rsvpseats  set the seat count of Intermission SID to CAPACITY (RSVPCONF.seats only; time, closing time and private
              details untouched). Approves nobody and sends nothing: Chad approves waitlisted requests himself.
MODE=invitelink  readable private link name for invite-only SID (HOST = e.g. christmas-feast-2026), then prints the screening's
              admin settings. Invites nobody and sends nothing.
MODE=rsvpaudit  READ-ONLY audit of the RSVPs of SID (HOST = sub prefix of the member to focus on): status, request /
              decision times, decision-note fingerprint per row, the admin attendance credit, Lambda "mail:" log lines and
              SES send counts around the focus member's decision. Changes nothing, sends nothing, prints no addresses.
MODE=previews  [Preview] emails to the admin address (settings rsvpNotify) ONLY, as that admin through the real Lambda:
              the guest ticket email for SID and the morning-after email for each of SIDS. Sends to nobody else.
MODE=orderfix  fix a buyer's mistyped email on one order of SID and resend the ticket, WITHOUT any address or name in the
              logs: HOST = "oldhash|newhash|namehash|tghash" (sha256 prefixes, 12 hex, of the lowercased typo email, the
              right email, the full name and the Telegram handle). The right address is looked up in our own data (member
              sign-in / linked emails, newsletter contacts); the name among the order / member / Stripe billing names. The
              order is linked to the member found by that email or Telegram. The resend goes ONLY to the new address
              (one-address kcsAllow on this invoke). Prints statuses only.
MODE=support  extra admin named HASH -> Reply-To on ticket emails + new-order emails (SIDS=apply); address encrypted.
MODE=timefixsend  the 19:00 correction (Chad 2026-12-05) to 19:30 ticket buyers (SIDS=send; else dry run); list encrypted.
MODE=buyercheck  READ-ONLY: everything about one buyer (HASH = sha256 prefix, 12+ hex, of their lowercased email) and SID:
              profile, orders, holds, waiting list, credits, activity, plus SID's holds and buyers (a second account?);
              SIDS=logs adds the Lambda's ticket log lines (slow). The log shows counts only; the details are printed encrypted (PUBKEY).
MODE=purchase end-to-end test-mode purchase of SID by a temporary admin buyer (SES mailbox simulator address), card 4242
              in a real browser on Stripe Checkout, wait for the webhook, check order + email + admin list, then refund
              and verify; everything the test created is deleted afterwards.
"""
import json
import re
import os
import subprocess
import sys
import time

import boto3
from boto3.dynamodb.conditions import Key

T = boto3.resource("dynamodb").Table("kcs-members")
ADMIN = "success@simulator.amazonses.com"  # SES mailbox simulator: accepted and "delivered" without a real inbox
BUYER_SUB = "ops-ticket-buyer"


def call(claims, method, path, body=None, query=None):
    ev = {"kcsQuiet": True,  # live Lambda emails only the admin address / SES simulator for this request
          **({"kcsAllow": ALLOW[:1]} if ALLOW else {}),  # + one address approved for this one request (orderfix resend)
          "rawPath": path, "requestContext": {"http": {"method": method}, "domainName": os.environ.get("API_HOST", ""),
                                              "authorizer": {"jwt": {"claims": claims}}}}
    if body is not None:
        ev["body"] = json.dumps(body)
    if query:
        ev["queryStringParameters"] = query
    with open("/tmp/ev.json", "w") as f:
        f.write(json.dumps(ev))
    cmd = "aws lambda invoke --function-name kcs-members-api --cli-binary-format raw-in-base64-out --payload file:///tmp/ev.json /tmp/out.json > /dev/null"
    subprocess.run(cmd, shell=True, check=True)
    r = json.load(open("/tmp/out.json"))
    return r["statusCode"], json.loads(r["body"])


CL = {"sub": BUYER_SUB, "email": ADMIN, "token_use": "id", "iat": int(time.time())}


def with_admin(fn):
    T.put_item(Item={"PK": "ADMINS", "SK": ADMIN, "by": "ops-ticket", "at": "now"})
    try:
        return fn()
    finally:
        T.delete_item(Key={"PK": "ADMINS", "SK": ADMIN})
        print("temporary admin removed")


def read():
    for it in T.query(KeyConditionExpression=Key("PK").eq("TKCONF"))["Items"]:
        print("TKCONF", it["SK"], {k: (int(v) if hasattr(v, "is_integer") else v) for k, v in it.items() if k in ("on", "price", "currency", "capacity", "time", "venue", "opens", "closes")})
    lp = T.get_item(Key={"PK": "CONFIG", "SK": "LASTTICKETPRICE"}).get("Item") or {}
    print("default from Squarespace import:", {k: (int(v) if k == "price" else v) for k, v in lp.items() if k in ("price", "currency", "paidAt")})
    for it in T.query(KeyConditionExpression=Key("PK").eq("RSVPCONF"))["Items"]:
        print("RSVPCONF time", it["SK"], it.get("time", ""))
    s, b = with_admin(lambda: call(CL, "GET", "/admin/tickets"))
    st = b.get("stripe", {})
    print("stripe:", {k: st.get(k) for k in ("configured", "mode", "keyType", "webhook", "liveAllowed")})


def setup():
    def go():
        for sid in [x.strip() for x in os.environ["SIDS"].split(",") if x.strip()]:
            tm = os.environ.get("TIME_" + sid[:10].replace("-", ""), os.environ.get("TIME", ""))
            body = {"screeningId": sid, "on": os.environ.get("ON", "true") == "true", "price": os.environ["PRICE"], "currency": os.environ["CURRENCY"],
                    "capacity": int(os.environ["CAPACITY"]), "time": tm, "venue": os.environ.get("VENUE", ""), "opens": "", "closes": ""}
            s, b = call(CL, "POST", "/admin/tickets/config", body)
            c = b.get("conf", {})
            print("config", sid, s, b.get("error", ""), {k: c.get(k) for k in ("on", "price", "currency", "capacity", "time", "venue", "closes")})
        s, b = call(CL, "GET", "/public/tickets")
        print("public tickets:", {k: {x: v[x] for x in ("open", "left", "price", "currency")} for k, v in b["tickets"].items()}, "testMode:", b.get("testMode"))
    with_admin(go)


def set_address():
    """MODE=address: re-save each Kino42 screening dated 2027-01-01..2027-02-28 with its address fields (defaults filled)."""
    def go():
        s, b = call(CL, "GET", "/admin/tickets")
        rows = [r for r in b.get("screenings", []) if "2027-01-01" <= r["date"] <= "2027-02-28"]
        print("screenings Jan/Feb 2027:", len(rows), "| status", s)
        for r in rows:
            c = r["conf"]
            if (c.get("venue") or "").strip().lower() != "kino42":
                print("skip (venue not Kino42):", r["screeningId"], c.get("venue"))
                continue
            body = {"screeningId": r["screeningId"], "on": bool(c["on"]), "price": f"{int(c['price']) / 100:.2f}", "currency": c["currency"],
                    "capacity": c["capacity"], "time": c.get("time", ""), "venue": c.get("venue", ""), "opens": c.get("opens", ""),
                    "closes": c["closes"] if c.get("closesSet") else "", "host": c.get("host", ""),
                    "address": c.get("address", ""), "addressUk": c.get("addressUk", ""), "mapUrl": c.get("mapUrl", "")}
            s2, b2 = call(CL, "POST", "/admin/tickets/config", body)
            nc = b2.get("conf", {})
            keep = all(nc.get(k) == c.get(k) for k in ("on", "price", "currency", "capacity", "time", "venue", "host"))
            print(r["screeningId"], s2, b2.get("error", ""), "| other settings unchanged:", keep, "| saved:", nc.get("saved"),
                  "| default:", nc.get("addressDefault"), "|", nc.get("address"), "|", nc.get("addressUk"), "|", nc.get("mapUrl"))
        s, b = call(CL, "GET", "/public/tickets")
        for sid, v in sorted(b.get("tickets", {}).items()):
            if "2027-01-01" <= sid[:10] <= "2027-02-28":
                print("public:", sid, v.get("time"), "|", v.get("address"), "|", v.get("mapUrl"))
    with_admin(go)


def set_host():
    """MODE=host: set "Hosted by" on SID to HOST (blank clears), keeping every other saved / default ticket setting."""
    sid, host = os.environ["SID"], os.environ.get("HOST", "")

    def go():
        s, b = call(CL, "GET", "/admin/tickets", query={"sid": sid})
        x = [r for r in b.get("screenings", []) if r["screeningId"] == sid]
        if not x:
            print("host: screening not in the admin ticket list", s, b.get("error", ""))
            return
        c = x[0]["conf"]
        body = {"screeningId": sid, "on": bool(c["on"]), "price": f"{int(c['price']) / 100:.2f}", "currency": c["currency"],
                "capacity": c["capacity"], "time": c.get("time", ""), "venue": c.get("venue", ""), "opens": c.get("opens", ""),
                "closes": c["closes"] if c.get("closesSet") else "", "host": host}
        s, b = call(CL, "POST", "/admin/tickets/config", body)
        nc = b.get("conf", {})
        print("host:", s, b.get("error", ""), {k: nc.get(k) for k in ("on", "price", "currency", "capacity", "time", "venue", "closes", "host")})
        print("before:", {k: c.get(k) for k in ("on", "price", "currency", "capacity", "time", "venue", "closes", "host")})
        s, b = call(CL, "GET", "/public/tickets")
        print("public hosts:", b.get("hosts"), "| on sale:", sid in b.get("tickets", {}))
    with_admin(go)


def purchase():
    sid = os.environ["SID"]

    def go():
        call(CL, "GET", "/me")
        call(CL, "PUT", "/me", {"name": "Ops test buyer"})
        s, b = call(CL, "POST", "/me/tickets/checkout", {"screeningId": sid, "qty": 2, "guests": ["Test guest"]})
        print("checkout:", s, b.get("error", ""), "url:", "checkout.stripe.com" in b.get("url", ""))
        if s != 200:
            return False
        with open("/tmp/checkout_url", "w") as f:
            f.write(b["url"])
        r = subprocess.run(["node", "scripts/ops/stripe_checkout_pay.js"], capture_output=True, text=True, timeout=240)
        print(r.stdout.strip()[-1500:])
        if r.returncode != 0:
            print("browser step failed:", r.stderr.strip()[-800:])
        order = None
        for _ in range(30):  # wait for the webhook
            s, b = call(CL, "GET", "/me/tickets")
            mine = [o for o in b.get("tickets", []) if o["screeningId"] == sid]
            if mine:
                order = mine[0]
                break
            time.sleep(4)
        if not order:
            print("no order after 2 min: the webhook did not arrive or failed")
            return False
        print("order:", {k: order[k] for k in ("qty", "amount", "currency", "status", "guests")}, "code hidden from member:", "code" not in order)
        s, b = call(CL, "GET", "/admin/tickets", query={"sid": sid})
        a = b["screenings"][0]
        print("admin list:", {"totals": a["totals"], "left": a["left"], "code": a["orders"][0]["code"].startswith("KCS-"), "stripeUrl": a["orders"][0]["stripeUrl"].startswith("https://dashboard.stripe.com/test/payments/pi_")})
        s, b = call(CL, "POST", "/admin/tickets/refund", {"screeningId": sid, "orderId": a["orders"][0]["orderId"]})
        print("refund:", s, b)
        s, b = call(CL, "GET", "/me/tickets")
        print("after refund status:", [o["status"] for o in b["tickets"] if o["screeningId"] == sid])
        s, b = call(CL, "GET", "/admin/tickets", query={"sid": sid})
        print("seats left after refund:", b["screenings"][0]["left"], "| totals:", b["screenings"][0]["totals"])
        return order

    t0 = int(time.time() * 1000)
    try:
        with_admin(go)
    finally:
        time.sleep(5)
        logs = subprocess.run(["aws", "logs", "filter-log-events", "--log-group-name", "/aws/lambda/kcs-members-api",
                               "--start-time", str(t0), "--filter-pattern", "?\"mail:\" ?\"stripe\" ?\"tickets:\" ?error", "--output", "json"],
                              capture_output=True, text=True).stdout
        lines = [e["message"].strip()[:160] for e in json.loads(logs or "{}").get("events", [])]
        print("lambda log lines (mail/stripe/errors):", lines or "none (emails sent OK, no errors)")
        # clean up everything the test created (orders, holds, pointers, member items)
        n = 0
        for pk in (f"TORDER#{sid}", f"HOLD#{sid}"):
            for it in T.query(KeyConditionExpression=Key("PK").eq(pk))["Items"]:
                if it.get("sub") == BUYER_SUB:
                    if it.get("paymentIntent"):
                        T.delete_item(Key={"PK": "TPI", "SK": it["paymentIntent"]})
                    T.delete_item(Key={"PK": it["PK"], "SK": it["SK"]})
                    n += 1
        for it in T.query(KeyConditionExpression=Key("PK").eq(f"MEMBER#{BUYER_SUB}"))["Items"]:
            T.delete_item(Key={"PK": it["PK"], "SK": it["SK"]})
            n += 1
        print("cleaned up test items:", n)
        reconcile(sid)


def newsletter():
    def run():
        s, b = call(CL, "GET", "/admin/newsletter")
        print("GET /admin/newsletter:", s, {"counts": b.get("counts"), "subscribers": b.get("subscribers"), "ses": b.get("ses"),
                                            "campaigns": [{k: c.get(k) for k in ("status", "sent", "bounces", "complaints", "unsubs")} for c in b.get("campaigns", [])]})
        s, m = call(CL, "GET", "/me")
        print("/me newsletter fields present:", s, "newsletter" in m.get("member", {}), "newsletterStatus" in m.get("member", {}))
    with_admin(run)
    T.delete_item(Key={"PK": f"MEMBER#{BUYER_SUB}", "SK": "PROFILE"})


def host_find():
    terms = [x.strip() for x in os.environ.get("SIDS", "").split(",") if x.strip()]

    def run():
        for q in terms:
            s, b = call(CL, "GET", "/admin/member-search", query={"q": q})
            print(f"search {q!r}:", s, len(b.get("members", [])), "match(es)")
            for m in b.get("members", []):
                fields = [k for k in ("name", "internalName", "email", "telegram") if q.lower().lstrip("@") in str(m.get(k) or "").lower()]
                print("   ", {"display name": m.get("name") or "(none)", "sub": m["sub"], "pid": m["pid"], "matched on": fields})
    with_admin(run)
    T.delete_item(Key={"PK": f"MEMBER#{BUYER_SUB}", "SK": "PROFILE"})


def set_hosts():
    items = [x.split("|") for x in os.environ.get("HOST", "").split(";") if x.strip()]

    def run():
        for it in items:
            sid, name, sub = (it + ["", ""])[:3]
            body = {"screeningId": sid.strip(), "host": name.strip()}
            if sub.strip():
                body["sub"] = sub.strip()
            s, b = call(CL, "POST", "/admin/screening-host", body)
            print("host", sid, s, b.get("error", ""), {"host": b.get("host"), "linked": bool(b.get("pid")), "pid": b.get("pid", "")})
        s, b = call(CL, "GET", "/public/tickets")
        print("public hosts:", b.get("hosts"), "linked:", sorted((b.get("hostPids") or {}).keys()))
    with_admin(run)
    T.delete_item(Key={"PK": f"MEMBER#{BUYER_SUB}", "SK": "PROFILE"})


def rsvp_seats():
    sid, n = os.environ["SID"], int(os.environ["CAPACITY"])
    assert re.match(r"^\d{4}-\d{2}-\d{2}_[a-z0-9-]+$", sid) and 1 <= n <= 500, sid
    old = (T.get_item(Key={"PK": "RSVPCONF", "SK": sid}).get("Item") or {}).get("seats")
    T.update_item(Key={"PK": "RSVPCONF", "SK": sid}, UpdateExpression="SET seats = :n", ExpressionAttributeValues={":n": n})
    print(f"RSVPCONF {sid} seats: {old} -> {n}")


def invite_link_name():
    """MODE=invitelink: name the private link of an invite-only screening (SID, HOST). Sends nothing."""
    sid, name = os.environ["SID"], os.environ["HOST"].strip()

    def go():
        s, b = call(CL, "POST", "/admin/rsvp-invite-link", {"screeningId": sid, "name": name})
        assert s == 200, (s, b.get("error"))
        s2, chk = call(CL, "GET", "/public/invite-check", query={"t": name})
        s3, a = call(CL, "GET", "/admin/rsvps", query={"sid": sid})
        row = next((r for r in a.get("screenings", []) if r["screeningId"] == sid), {})
        print("invite link", sid, s, "| live:", chk.get("ok"), "|", {k: row.get(k) for k in ("title", "inviteOnly", "open")}, {k: str((row.get("conf") or {}).get(k)) for k in ("seats", "time", "closes")})
    with_admin(go)


def admin_board():
    """MODE=board: "Show on leaderboard" for the Admins-list entry whose sha256(email) starts with HASH (8+ chars); ON=true/false."""
    import hashlib
    pre = os.environ.get("HASH", "").strip().lower()
    assert len(pre) >= 8, "HASH (8+ chars) required"
    hits = [it for it in T.query(KeyConditionExpression=Key("PK").eq("ADMINS"))["Items"] if hashlib.sha256(it["SK"].encode()).hexdigest().startswith(pre)]
    assert len(hits) == 1, f"{len(hits)} admins match"
    on = os.environ.get("ON", "true") == "true"
    T.update_item(Key={"PK": "ADMINS", "SK": hits[0]["SK"]}, UpdateExpression="SET onBoard = :v", ExpressionAttributeValues={":v": on})
    print("admin", pre, "onBoard =", on, "| admins on the leaderboard:", sum(1 for it in T.query(KeyConditionExpression=Key("PK").eq("ADMINS"))["Items"] if it.get("onBoard")))


def ses_status():
    """MODE=ses: SES account status for the newsletter (no secrets, no addresses)."""
    v2 = boto3.client("sesv2")
    a = v2.get_account()
    q = a.get("SendQuota", {})
    print("SES production access:", a.get("ProductionAccessEnabled"), "| sending enabled:", a.get("SendingEnabled"),
          "| enforcement:", a.get("EnforcementStatus"))
    print("quota: max 24h", q.get("Max24HourSend"), "| max rate/s", q.get("MaxSendRate"), "| sent last 24h", q.get("SentLast24Hours"))
    print("account suppression reasons:", (a.get("SuppressionAttributes") or {}).get("SuppressedReasons"))
    d = (a.get("Details") or {})
    print("details: mail type", d.get("MailType"), "| review", (d.get("ReviewDetails") or {}).get("Status"))
    ident = v2.get_email_identity(EmailIdentity="kyivcinemasociety.org")
    print("domain identity verified:", ident.get("VerifiedForSendingStatus"), "| DKIM:", (ident.get("DkimAttributes") or {}).get("Status"),
          "| MAIL FROM:", (ident.get("MailFromAttributes") or {}).get("MailFromDomainStatus"))
    print("configuration sets:", [c for c in v2.list_configuration_sets().get("ConfigurationSets", [])])


def reconcile(sid):
    """SEATS.taken = paid orders + open holds (fixes the counter if a test left seats taken)."""
    paid = sum(int(o.get("qty", 0)) for o in T.query(KeyConditionExpression=Key("PK").eq(f"TORDER#{sid}"))["Items"] if o.get("status") == "paid")
    held = sum(int(h.get("qty", 0)) for h in T.query(KeyConditionExpression=Key("PK").eq(f"HOLD#{sid}"))["Items"] if h.get("status") in ("held", "completing"))
    old = int((T.get_item(Key={"PK": "SEATS", "SK": sid}).get("Item") or {}).get("taken", 0))
    T.put_item(Item={"PK": "SEATS", "SK": sid, "taken": paid + held})
    print(f"seats reconciled for {sid}: taken {old} -> {paid + held} (paid {paid}, held {held})")


def previews():
    """MODE=previews (see the docstring). The ops request is kcsQuiet, so the Lambda can only email rsvpNotify anyway."""
    to = json.load(open(os.path.join(os.path.dirname(__file__), "..", "..", "config", "settings.json")))["rsvpNotify"]
    cl = {"sub": "ops-preview", "email": to, "token_use": "id", "iat": int(time.time())}
    print("ticket email (guest):", call(cl, "POST", "/admin/tickets/preview-email", {"screeningId": os.environ["SID"], "guest": True})[0])
    for sid in [x.strip() for x in os.environ.get("SIDS", "").split(",") if x.strip()]:
        code, b = call(cl, "POST", "/admin/morning", {"screeningId": sid, "action": "preview"})
        print("morning-after", sid, code, b.get("error", "sent"))


def order_fix():
    import hashlib
    h = lambda v: hashlib.sha256((v or "").strip().lower().encode()).hexdigest()[:12]
    sid = os.environ["SID"]
    old, new, nameh, tgh = (os.environ["HOST"].split("|") + ["", "", "", ""])[:4]
    orders = T.query(KeyConditionExpression=Key("PK").eq(f"TORDER#{sid}"))["Items"]
    o = next((x for x in orders if h(x.get("email")) == old), None) or next((x for x in orders if h(x.get("email")) == new), None)
    print("order found:", bool(o), "| already on the new email:", bool(o and h(o.get("email")) == new))
    if not o:
        return
    def scan_all(**a):
        out, kw = [], {}
        while True:
            r = T.scan(**a, **kw)
            out += r["Items"]
            if "LastEvaluatedKey" not in r:
                return out
            kw = {"ExclusiveStartKey": r["LastEvaluatedKey"]}
    profiles = scan_all(FilterExpression="SK = :p", ExpressionAttributeValues={":p": "PROFILE"})
    by_mail = [p for p in profiles if h(p.get("email")) == new]
    by_tg = [p for p in profiles if tgh and h((p.get("telegram") or "").lstrip("@")) == tgh]
    linked = [x for x in scan_all(FilterExpression="begins_with(SK, :e) AND begins_with(PK, :m)",
                                  ExpressionAttributeValues={":e": "EMAIL#", ":m": "MEMBER#"}) if h(x.get("email")) == new]
    contacts = [x for x in T.query(KeyConditionExpression=Key("PK").eq("NLCONTACT"))["Items"] if h(x["SK"]) == new]
    print(f"member with that sign-in email: {len(by_mail)} | linked email: {len(linked)} | Telegram match: {len(by_tg)} | newsletter contact: {len(contacts)}")
    email = (by_mail[0]["email"] if by_mail else linked[0]["email"] if linked else contacts[0]["SK"] if contacts else "")
    if not email or h(email) != new:
        print("new address not found in our data: nothing changed (use Admin -> Tickets -> Edit buyer name/email)")
        return
    member = by_mail[0] if by_mail else None
    if not member and linked:
        member = next((p for p in profiles if p["PK"] == "MEMBER#" + linked[0]["sub"]), None)
    if not member and len(by_tg) == 1:
        member = by_tg[0]
    names = [o.get("buyerName"), (member or {}).get("name"), (member or {}).get("internalName")]
    try:
        import urllib.request as _u
        stripe_conf = json.loads(boto3.client("secretsmanager").get_secret_value(SecretId=STRIPE_CONF_ID)["SecretString"])
        req = _u.Request(f"https://api.stripe.com/v1/payment_intents/{o['paymentIntent']}?expand[]=latest_charge",
                         headers={"Authorization": "Bearer " + stripe_conf["secret_key"]})
        pi = json.loads(_u.urlopen(req, timeout=20).read().decode())
        names.append(((pi.get("latest_charge") or {}).get("billing_details") or {}).get("name"))
    except Exception as e:  # noqa: BLE001
        print("stripe lookup:", type(e).__name__)
    name = next((n for n in names if n and h(n) == nameh), "")
    print("name matched:", bool(name), "| member to link:", bool(member))
    body = {"screeningId": sid, "orderId": o["SK"], "email": email}
    if name:
        body["buyerName"] = name
    if member and not o.get("sub"):
        body["sub"] = member["PK"].split("#", 1)[1]
    with_admin(lambda: fix_and_resend(body, email))


def fix_and_resend(body, email):
    code, r = call(CL, "POST", "/admin/tickets/order", body)
    print("edit:", code, r.get("error", ""), "| linked:", r.get("linked"), "| stripe:", r.get("stripe"))
    if code != 200:
        return
    global ALLOW
    ALLOW = [email]
    try:
        code, r = call(CL, "POST", "/admin/tickets/resend", {"screeningId": body["screeningId"], "orderId": body["orderId"]})
    finally:
        ALLOW = []
    print("resend:", code, r.get("error", "sent to the new address only" if code == 200 else ""))


ALLOW = []
STRIPE_CONF_ID = "kcs-members/stripe"  # Secrets Manager entry name (the value is never printed)


def nl_test():
    """MODE=nltest: auto newsletter draft + checks + ONE test to settings rsvpNotify (a bootstrap admin, as in MODE=previews;
    kcsQuiet, so the Lambda can email nobody else on this request). Saves the rendered HTML to /tmp/newsletter.html for the
    screenshot step, and checks every image URL answers 200 with an image type (posters missing = why)."""
    import urllib.request
    to = json.load(open(os.path.join(os.path.dirname(__file__), "..", "..", "config", "settings.json")))["rsvpNotify"]
    cl = {"sub": "ops-preview", "email": to, "token_use": "id", "iat": int(time.time())}
    body = {"kind": "auto", "signature": "Chad", "greetingEn": "Thanks for making 2026 a great one, happy holidays and see you in 2027!"}
    code, r = call(cl, "POST", "/admin/newsletter/render", body)
    h = r.get("html", "")
    open("/tmp/newsletter.html", "w").write(h)
    imgs = re.findall(r'<img src="([^"]+)"', h)
    print("render:", code, "| images:", len(imgs), "| monospace:", "monospace" in h, "| times shown:", len(re.findall(r"\b\d\d:\d\d\b", h)))
    for u in imgs[:12]:
        try:
            with urllib.request.urlopen(urllib.request.Request(u, method="HEAD"), timeout=15) as x:
                print("  img", u[-60:], x.status, x.headers.get("Content-Type"), x.headers.get("Content-Length"))
        except Exception as e:  # noqa: BLE001
            print("  img", u[-60:], "FAILED", type(e).__name__, getattr(e, "code", ""))
    code, r = call(cl, "POST", "/admin/newsletter/campaign", body)
    print("draft:", code, r.get("error", ""))
    if code == 200 and os.environ.get("HOST") != "nosend":
        code, r = call(cl, "POST", "/admin/newsletter/preview", {"id": r["campaign"]["id"]})
        print("test send:", code, r.get("error", "accepted by SES for the admin address only" if code == 200 else ""))


def time_fix():
    """MODE=timefix: every upcoming public screening starts at 19:00 Kyiv. Prints saved start times, sets 19:00 where a saved
    TKCONF says otherwise (APPLY=1 via HOST=apply), and counts the emails that already showed another time: ticket
    confirmations (order snapshot `time` = the time in that email; resends used the setting at resend time), waiting-list
    offers and Cinephile heads-ups. Counts only; never emails anyone."""
    today = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 2 * 3600))
    apply = os.environ.get("HOST", "") == "apply"
    for it in T.query(KeyConditionExpression=Key("PK").eq("TKCONF"))["Items"]:
        sid = it["SK"]
        if sid[:10] < today:
            continue
        t = it.get("time", "")
        print(f"TKCONF {sid}: time={t or '(none: default)'}")
        if t and t != "19:00" and apply:
            T.update_item(Key={"PK": "TKCONF", "SK": sid}, UpdateExpression="SET #t = :t", ExpressionAttributeNames={"#t": "time"},
                          ExpressionAttributeValues={":t": "19:00"})
            print("  -> set to 19:00")
    for it in T.query(KeyConditionExpression=Key("PK").eq("RSVPCONF"))["Items"]:
        if it["SK"][:10] >= today:
            print(f"RSVPCONF (private screening, read only) {it['SK']}: time={it.get('time') or '(blank)'}")
    orders, kw = [], {"FilterExpression": "begins_with(PK, :p)", "ExpressionAttributeValues": {":p": "TORDER#"}}
    while True:
        r = T.scan(**kw)
        orders += r["Items"]
        if "LastEvaluatedKey" not in r:
            break
        kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
    per = {}
    for o in orders:
        sid = o["PK"].split("#", 1)[1]
        if sid[:10] < today:
            continue
        d = per.setdefault(sid, {"emails_1930": 0, "emails_other": 0, "test_mode": 0, "resent_1930": 0, "by_status": {}})
        d["by_status"][o.get("status", "?")] = d["by_status"].get(o.get("status", "?"), 0) + 1
        if o.get("status") not in ("paid", "refunded"):
            continue  # unpaid sessions never got a ticket email
        if o.get("mode") == "test" or o.get("test"):
            d["test_mode"] += 1  # test purchases (ops smoke test to the SES simulator): not counted below
            continue
        d["emails_1930" if o.get("time") == "19:30" else "emails_other"] += 1
        if o.get("resentAt"):
            d["resent_1930"] += 1  # every resend so far happened before this fix, with the 19:30 setting
    for sid, d in sorted(per.items()):
        print(f"ORDERS {sid}: ticket emails showing 19:30 = {d['emails_1930']} (+{d['resent_1930']} resend), other time = {d['emails_other']}, test-mode orders excluded = {d['test_mode']}, orders by status {d['by_status']}")
    for pk in ("HEADSUPLOG#",):
        n = {}
        kw = {"FilterExpression": "begins_with(PK, :p)", "ExpressionAttributeValues": {":p": pk}}
        while True:
            r = T.scan(**kw)
            for x in r["Items"]:
                n[x["PK"].split("#", 1)[1]] = n.get(x["PK"].split("#", 1)[1], 0) + 1
            if "LastEvaluatedKey" not in r:
                break
            kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
        print("Cinephile heads-up emails sent per screening:", n or "none")
    offers = T.scan(FilterExpression="begins_with(PK, :p) AND attribute_exists(offeredAt)", ExpressionAttributeValues={":p": "WAIT#"})["Items"]
    print("waiting-list offer emails:", len(offers))


def ses_diag():
    """MODE=sesdiag: why the admin address (settings rsvpNotify) got nothing. Prints yes/no facts only, never the address."""
    to = json.load(open(os.path.join(os.path.dirname(__file__), "..", "..", "config", "settings.json")))["rsvpNotify"]
    dom = "kyivcinemasociety.org"
    v2 = boto3.client("sesv2")
    try:
        sd = v2.get_suppressed_destination(EmailAddress=to)["SuppressedDestination"]
        print("admin address on the SES account suppression list: YES, reason", sd.get("Reason"), "since", sd.get("LastUpdateTime"))
    except v2.exceptions.NotFoundException:
        print("admin address on the SES account suppression list: no")
    a = v2.get_account()
    print("account:", {k: a.get(k) for k in ("ProductionAccessEnabled", "SendingEnabled", "EnforcementStatus")}, "suppression", a.get("SuppressionAttributes"))
    i = v2.get_email_identity(EmailIdentity=dom)
    print("identity:", {"verified": i.get("VerifiedForSendingStatus"), "dkim": (i.get("DkimAttributes") or {}).get("Status"),
                        "dkimSigning": (i.get("DkimAttributes") or {}).get("SigningEnabled"), "mailFrom": i.get("MailFromAttributes"),
                        "configSet": i.get("ConfigurationSetName")})
    toks = (i.get("DkimAttributes") or {}).get("Tokens") or []
    for cs in v2.list_configuration_sets().get("ConfigurationSets", []):
        c = v2.get_configuration_set(ConfigurationSetName=cs)
        ev = v2.get_configuration_set_event_destinations(ConfigurationSetName=cs).get("EventDestinations", [])
        print("config set", cs, {"sending": (c.get("SendingOptions") or {}).get("SendingEnabled"), "suppression": c.get("SuppressionOptions"),
                                 "reputation": c.get("ReputationOptions"), "events": [e.get("Name") for e in ev]})
    try:
        ids = boto3.client("ses").list_identities()["Identities"]
        print("SES identities:", [x for x in ids if "@" not in x], "+", sum(1 for x in ids if "@" in x), "address identities")
        for x in ids:  # address identities on our domain override the domain's settings: show their local part + settings
            if x.lower().endswith("@" + dom):
                a2 = v2.get_email_identity(EmailIdentity=x)
                print(f"  address identity {x.split('@')[0]}@{dom}: verified={a2.get('VerifiedForSendingStatus')} "
                      f"dkim={(a2.get('DkimAttributes') or {}).get('Status')} mailFrom={(a2.get('MailFromAttributes') or {}).get('MailFromDomain') or '(domain default)'}")
    except Exception as e:  # noqa: BLE001
        print("identities:", type(e).__name__)
    st = boto3.client("ses").get_send_statistics()["SendDataPoints"]
    st.sort(key=lambda x: x["Timestamp"])
    print("send stats (last 8 windows):", [(str(x["Timestamp"])[5:16], x["DeliveryAttempts"], x["Bounces"], x["Complaints"], x["Rejects"]) for x in st[-8:]])
    def dig(t, n):
        r = subprocess.run(["dig", "+short", t, n], capture_output=True, text=True).stdout.strip().replace("\n", " | ")
        print(f"DNS {t} {n}: {r or '(none)'}")
    dig("NS", dom)
    dig("TXT", dom)
    dig("TXT", "_dmarc." + dom)
    dig("MX", "mail." + dom)
    dig("TXT", "mail." + dom)
    if os.environ.get("HOST") == "mailfrom":  # custom MAIL FROM (SPF alignment); falls back to amazonses.com until DNS exists
        v2.put_email_identity_mail_from_attributes(EmailIdentity=dom, MailFromDomain="mail." + dom, BehaviorOnMxFailure="USE_DEFAULT_VALUE")
        print("MAIL FROM set:", v2.get_email_identity(EmailIdentity=dom).get("MailFromAttributes"))
    dig("MX", dom)
    for tk in toks:
        dig("CNAME", f"{tk}._domainkey.{dom}")
    rd = to.split("@", 1)[1]
    print("admin address domain = graciafilms.com:", rd == "graciafilms.com")
    dig("MX", rd)
    dig("TXT", "_dmarc." + rd)
    # recent Lambda log lines about mail to the admin address (address masked)
    logs = boto3.client("logs")
    since = int((time.time() - 3 * 86400) * 1000)
    for pat in ('"newsletter-preview"', '"recap"', '"mail"', '"suppress"', '"MessageRejected"', '"send failed"', '"ses"'):
        try:
            ev = logs.filter_log_events(logGroupName="/aws/lambda/kcs-members-api", startTime=since, filterPattern=pat, limit=20).get("events", [])
        except Exception as e:  # noqa: BLE001
            print("logs:", type(e).__name__)
            break
        for e in ev[-6:]:
            print("LOG", pat, time.strftime("%m-%d %H:%M", time.gmtime(e["timestamp"] / 1000)), e["message"].replace(to, "<admin>")[:220].strip())


def rsvp_audit():
    """MODE=rsvpaudit (read-only)."""
    import datetime as dt
    import hashlib
    sid, focus = os.environ["SID"], os.environ.get("HOST", "").strip()
    fp = lambda v: hashlib.sha256(str(v).encode()).hexdigest()[:8] if v else "-"
    items, kw = [], {}
    while True:
        r = T.scan(FilterExpression="SK = :k", ExpressionAttributeValues={":k": f"RSVP#{sid}"}, **kw)
        items += r["Items"]
        if "LastEvaluatedKey" not in r:
            break
        kw = {"ExclusiveStartKey": r["LastEvaluatedKey"]}
    items.sort(key=lambda x: x.get("decidedAt") or x.get("at") or "")
    print(f"{len(items)} RSVPs for {sid} (sorted by decision time)")
    print("sub8     status     requested            decidedAt            by(fp)   note(fp) msgLen guest dropped noShow")
    target = None
    for it in items:
        sub = it["PK"].split("#", 1)[1]
        if focus and sub.startswith(focus):
            target = (sub, it)
        print(f"{sub[:8]} {it.get('status',''):10} {str(it.get('at',''))[:19]:20} {str(it.get('decidedAt',''))[:19]:20} "
              f"{fp(it.get('by')):8} {fp(it.get('decisionNote')):8} {len(it.get('note') or ''):6} {'y' if it.get('guest') else '-':5} "
              f"{'y' if it.get('guestDropped') else '-':7} {it.get('noShow', '-')}{'   <== focus' if target and target[0] == sub else ''}")
    if not target:
        print("focus member not found")
        return
    sub, it = target
    print("\nfocus: decisionNote =", repr((it.get("decisionNote") or "")[:120]))
    print("focus: item keys =", sorted(k for k in it if k not in ("PK", "SK")))
    cr = T.get_item(Key={"PK": f"MEMBER#{sub}", "SK": f"CREDIT#{sid}#admin#-"}).get("Item")
    print("focus: admin attendance credit =", {k: str(v) for k, v in (cr or {}).items() if k in ("note", "at", "source", "n")} or None)
    if not it.get("decidedAt"):
        return
    t0 = dt.datetime.fromisoformat(str(it["decidedAt"]).replace("Z", "+00:00"))
    if t0.tzinfo is None:
        t0 = t0.replace(tzinfo=dt.timezone.utc)
    same = [x["PK"][7:15] for x in items if str(x.get("decidedAt", ""))[:19] == str(it["decidedAt"])[:19]]
    print(f"rows decided in the same second as the focus row: {len(same)} {same}")
    logs = boto3.client("logs")
    a, b = int((t0 - dt.timedelta(minutes=20)).timestamp() * 1000), int((t0 + dt.timedelta(minutes=20)).timestamp() * 1000)
    print(f"\nLambda log lines 20 min either side of {t0.isoformat()} (mail / error / rsvp):")
    kw = {}
    n = 0
    while True:
        r = logs.filter_log_events(logGroupName="/aws/lambda/kcs-members-api", startTime=a, endTime=b, **kw)
        for e in r["events"]:
            m = e["message"].strip()
            if re.search(r"mail:|error|rsvp|Traceback", m, re.I) and "@" not in m:
                print(" ", dt.datetime.fromtimestamp(e["timestamp"] / 1000, dt.timezone.utc).isoformat()[:19], m[:200])
            if m.startswith("START"):
                n += 1
        if not r.get("nextToken"):
            break
        kw = {"nextToken": r["nextToken"]}
    print(f"  ({n} Lambda invocations in that window)")
    pts = boto3.client("ses").get_send_statistics()["SendDataPoints"]
    print("\nSES send attempts per 15-min bucket within 2 h of the decision (account-wide, counts only):")
    for p in sorted(pts, key=lambda x: x["Timestamp"]):
        if abs((p["Timestamp"] - t0).total_seconds()) <= 7200:
            print(f"  {p['Timestamp'].isoformat()[:16]} attempts={p['DeliveryAttempts']} bounces={p['Bounces']} complaints={p['Complaints']} rejects={p['Rejects']}")


def enc_print(obj):
    """Print `obj` ENCRYPTED to PUBKEY (base64 PEM workflow input; the private key never leaves Claude's sandbox):
    the public log carries ciphertext only (ENCKEY / ENCDATA lines)."""
    import base64
    import tempfile
    pem = base64.b64decode(os.environ["PUBKEY"])
    with tempfile.TemporaryDirectory() as d:
        open(f"{d}/pub.pem", "wb").write(pem)
        open(f"{d}/data", "wb").write(json.dumps(obj, ensure_ascii=False).encode())
        open(f"{d}/k", "w").write(os.urandom(32).hex())
        subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-salt", "-in", f"{d}/data", "-out", f"{d}/data.enc", "-pass", f"file:{d}/k"], check=True)
        subprocess.run(["openssl", "pkeyutl", "-encrypt", "-pubin", "-inkey", f"{d}/pub.pem", "-pkeyopt", "rsa_padding_mode:oaep",
                        "-in", f"{d}/k", "-out", f"{d}/k.enc"], check=True)
        print("ENCKEY " + base64.b64encode(open(f"{d}/k.enc", "rb").read()).decode())
        print("ENCDATA " + base64.b64encode(open(f"{d}/data.enc", "rb").read()).decode())


def admin_claims():
    to = json.load(open(os.path.join(os.path.dirname(__file__), "..", "..", "config", "settings.json")))["rsvpNotify"]
    return {"sub": "ops-preview", "email": to, "token_use": "id", "iat": int(time.time())}


def support():
    """MODE=support: the extra admin whose member display / internal name is HASH (e.g. Annechka) gets "Ticket replies go
    to me" (Reply-To on ticket emails) and "Email me new orders" (SIDS=apply). Prints counts; the address only encrypted."""
    want = os.environ.get("HASH", "").strip().lower()
    admins = {it["SK"] for it in T.query(KeyConditionExpression=Key("PK").eq("ADMINS"))["Items"]}
    cl = admin_claims()
    code, r = call(cl, "GET", "/admin/member-search", query={"q": want})
    hits = [m for m in r.get("members", []) if want in (m.get("name", "").lower(), m.get("internalName", "").lower())]
    match = [m["email"].lower() for m in hits if m.get("email", "").lower() in admins]
    print(f"extra admins: {len(admins)} | members named {want!r}: {len(hits)} | of them extra admins: {len(match)}")
    if len(match) != 1:
        print("not exactly one match: nothing changed")
        return
    if os.environ.get("SIDS") == "apply":
        for act in ("replyTo", "orderMail"):
            c, b = call(cl, "POST", "/admin/admins", {"email": match[0], "action": act, "on": True})
            print(act, c, b.get("error", "on"))
        c, b = call(cl, "GET", "/admin/overview")
        print("replyTo set:", b["admins"]["replyTo"] == match[0], "| orderMail admins:", len(b["admins"]["orderMail"]))
    enc_print({"support_admin": match[0]})


def time_fix_send():
    """MODE=timefixsend: the 19:00 correction approved by Chad (2026-12-05) to every buyer of a live, paid, unrefunded
    order whose ticket email showed 19:30; one email per address (the Lambda skips Chad / the admin address and anyone
    already sent). SIDS=send sends (kcsAllow = that one address per invoke), else dry run. Log: counts and 8-char
    hashes only; the address list is printed encrypted."""
    import hashlib
    today = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 2 * 3600))
    emails, kw = set(), {"FilterExpression": "begins_with(PK, :p)", "ExpressionAttributeValues": {":p": "TORDER#"}}
    while True:
        r = T.scan(**kw)
        for o in r["Items"]:
            if (o["PK"][7:17] >= today and o.get("status") == "paid" and o.get("mode") == "live" and o.get("time") == "19:30"
                    and not o.get("refundedAt") and o.get("email")):
                emails.add(o["email"].strip().lower())
        if "LastEvaluatedKey" not in r:
            break
        kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
    send = os.environ.get("SIDS") == "send"
    cl, out = admin_claims(), []
    global ALLOW
    for e in sorted(emails):
        ALLOW = [e] if send else []
        try:
            code, b = call(cl, "POST", "/admin/tickets/time-correction", {"email": e, "send": send})
        finally:
            ALLOW = []
        st = "sent" if b.get("sent") else b.get("skipped") or ("would send" if b.get("wouldSend") else b.get("error", f"http {code}"))
        print(f"  {hashlib.sha256(e.encode()).hexdigest()[:8]}: {st}, screenings {len(b.get('screenings', []))}")
        out.append({"email": e, "status": st, "screenings": b.get("screenings", [])})
    print(f"addresses: {len(emails)} | sent: {sum(1 for x in out if x['status'] == 'sent')}")
    enc_print(out)


def import_check():
    """MODE=importcheck: Squarespace-imported tickets for SID (orders, tickets, holders, order numbers, when each order
    line was imported) and the seat numbers Admin -> Tickets shows. Read-only; no names or addresses."""
    sid = os.environ["SID"]
    code, r = call(admin_claims(), "GET", "/admin/tickets")
    x = next((y for y in r.get("screenings", []) if y["screeningId"] == sid), None)
    if not x:
        print("screening not in Admin -> Tickets:", code)
        return
    imp = x.get("imported") or {}
    print(f"imported: orders={imp.get('orders')} tickets={imp.get('tickets')} holders={imp.get('holders')} | capacity={x['conf'].get('capacity')} "
          f"left={x['left']} stripe paid tickets={x['totals']['tickets']}")
    for oid in imp.get("orderIds", []):
        it = T.query(KeyConditionExpression=Key("PK").eq(f"ORDERLINE#{oid}#0"))["Items"]
        print(f"  order {oid}: imported at {(it[0].get('at') if it else '?')}")


def screening_check():
    """MODE=screeningcheck: everything stored for SID (credits by source, held imported tickets, credit requests,
    RSVPs, orders) and for its film slug (ratings, reviews, hearts). Counts only; changes nothing."""
    from boto3.dynamodb.conditions import Attr
    sid = os.environ["SID"]
    slug = sid[11:]
    n = {}
    kw = {"FilterExpression": Attr("screeningId").eq(sid) | Attr("SK").contains(slug) | Attr("PK").contains(sid)}
    while True:
        r = T.scan(**kw)
        for it in r["Items"]:
            pk, sk = it["PK"].split("#")[0], it["SK"].split("#")[0]
            k = f"{pk}/{sk}" + (f" source={it['source']}" if it.get("source") else "") + (" +review" if it.get("review") else "")
            n[k] = n.get(k, 0) + 1
        if "LastEvaluatedKey" not in r:
            break
        kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
    print(f"items for {sid} / {slug}:", n or "none")
    if os.environ.get("HOST") == "delete-credits":  # a screening that never happened: its credits go (ORDERLINE markers stay)
        gone, kw = 0, {"FilterExpression": Attr("screeningId").eq(sid) & Attr("SK").begins_with("CREDIT#")}
        while True:
            r = T.scan(**kw)
            for it in r["Items"]:
                T.delete_item(Key={"PK": it["PK"], "SK": it["SK"]})
                gone += 1
            if "LastEvaluatedKey" not in r:
                break
            kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
        print("credits deleted:", gone)


def buyer_check():
    """MODE=buyercheck (see the docstring). Reads DynamoDB and CloudWatch only: changes nothing, sends nothing."""
    import hashlib
    want, sid = os.environ["HASH"].strip().lower(), os.environ["SID"]
    if len(want) < 12:
        raise SystemExit("HASH too short")

    def key(e):
        e = (e or "").strip().lower()
        a, _, d = e.partition("@")
        return a.split("+", 1)[0].replace(".", "") + "@gmail.com" if d in ("gmail.com", "googlemail.com") else e

    def hit(e):
        return isinstance(e, str) and bool(e) and any(hashlib.sha256(x.encode()).hexdigest().startswith(want) for x in (e.strip().lower(), key(e)))

    items, kw = [], {}
    while True:
        r = T.scan(**kw)
        items += r["Items"]
        if "LastEvaluatedKey" not in r:
            break
        kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
    subs = {it["PK"][7:] for it in items if it["PK"].startswith("MEMBER#") and (
        hit(it.get("email")) or (it["SK"].startswith("EMAIL#") and hit(it["SK"][6:])))}

    def mine(it):
        return (it.get("sub") in subs or (it["PK"].startswith("MEMBER#") and it["PK"][7:] in subs) or it["SK"] in subs
                or hit(it.get("email")) or hit(it.get("emailWas")) or hit(it.get("guestKey"))
                or (it["PK"].startswith("PENDING#") and hit(it["PK"][8:])))
    own = [it for it in items if mine(it) and it["PK"].split("#")[0] in ("MEMBER", "TORDER", "HOLD", "WAIT", "PENDING", "ACTIVITY")]
    orders = [it for it in own if it["PK"].startswith("TORDER#")]
    holds = [it for it in items if it["PK"] == f"HOLD#{sid}"]
    seats = [it for it in items if it["PK"] == "SEATS" and it["SK"] == sid]
    profs = {it["PK"][7:]: it for it in items if it["PK"].startswith("MEMBER#") and it["SK"] == "PROFILE"}
    logs, lc = [], boto3.client("logs", region_name="us-east-1")
    for pat in ('"stripe"', '"tickets:"', '"mail:"', '"Traceback"', '"ERROR"') if os.environ.get("SIDS") == "logs" else ():  # slow (10+ min)
        for pg in lc.get_paginator("filter_log_events").paginate(logGroupName="/aws/lambda/kcs-members-api", filterPattern=pat,
                                                                 startTime=int((time.time() - 10 * 86400) * 1000)):
            logs += [[e["timestamp"], e["message"][:400]] for e in pg["events"]]
    print(f"members: {len(subs)} | own items: {len(own)} | orders: {len(orders)} | holds on the screening: {len(holds)} | log lines: {len(logs)}")
    enc_print(json.loads(json.dumps({"subs": sorted(subs), "own": own, "holds": holds, "seats": seats, "logs": sorted(logs)[-400:],
                                     "orders_sid": [{**{k: it.get(k) for k in ("SK", "sub", "status", "at", "qty", "resale", "mode", "buyerName", "email", "contact")},
                                                      "member": {k: (profs.get(it.get("sub")) or {}).get(k) for k in ("name", "email", "whatsapp", "telegram", "createdAt")}} for it in items
                                                    if it["PK"] == f"TORDER#{sid}"]}, default=str)))


if __name__ == "__main__":
    if os.environ.get("MODE") == "reconcile":
        reconcile(os.environ["SID"])
    else:
        {"read": read, "setup": setup, "purchase": purchase, "host": set_host, "address": set_address, "newsletter": newsletter, "hostfind": host_find, "hosts": set_hosts, "rsvpseats": rsvp_seats, "invitelink": invite_link_name, "board": admin_board, "ses": ses_status, "rsvpaudit": rsvp_audit, "previews": previews, "orderfix": order_fix, "nltest": nl_test, "timefix": time_fix, "sesdiag": ses_diag, "support": support, "timefixsend": time_fix_send, "importcheck": import_check, "screeningcheck": screening_check, "buyercheck": buyer_check}[os.environ.get("MODE", "read")]()
    sys.exit(0)
