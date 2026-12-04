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


if __name__ == "__main__":
    if os.environ.get("MODE") == "reconcile":
        reconcile(os.environ["SID"])
    else:
        {"read": read, "setup": setup, "purchase": purchase, "host": set_host, "address": set_address, "newsletter": newsletter, "hostfind": host_find, "hosts": set_hosts, "rsvpseats": rsvp_seats, "board": admin_board, "ses": ses_status}[os.environ.get("MODE", "read")]()
    sys.exit(0)
