"""Merge one member's two accounts (workflow ops-merge-accounts.yml). DRY RUN unless APPLY=1. Sends no email.

KEEP = sha256 prefix (12+ hex) of the sign-in email of the account that stays (it holds the tickets).
DROP = the same for the near-empty account whose EMAIL and WhatsApp number the kept account takes over.
Steps with APPLY=1: delete DROP's Cognito user and MEMBER# items (permanent), then give KEEP that email and number through
the real admin endpoint (POST /admin/member/edit: Cognito + profile + linked old email + edit history), then stop the
newsletter to the old address. Refuses when DROP holds anything worth keeping (SAFE lists what may go).
The log shows item kinds and counts only: never addresses, names or numbers.
"""
import hashlib
import json
import os
import subprocess
import sys
import time

import boto3
from boto3.dynamodb.conditions import Attr, Key

SAFE = {"PROFILE", "EDIT"}  # plus declined / cancelled seat requests


def matches(email, prefix):
    return bool(email) and hashlib.sha256(email.strip().lower().encode()).hexdigest().startswith(prefix)


def blockers(items, drop_items_elsewhere):
    """Kinds of items that make the account NOT disposable."""
    out = []
    for it in items:
        kind = it["SK"].split("#")[0]
        if kind in SAFE or (kind == "RSVP" and it.get("status") in ("declined", "cancelled")):
            continue
        out.append(kind)
    return sorted(out + [it["PK"].split("#")[0] for it in drop_items_elsewhere])


def scan(t, **kw):
    out = []
    while True:
        r = t.scan(**kw)
        out += r["Items"]
        if "LastEvaluatedKey" not in r:
            return out
        kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]


def main():
    keep, drop, apply = os.environ["KEEP"].lower(), os.environ["DROP"].lower(), os.environ.get("APPLY") == "1"
    if len(keep) < 12 or len(drop) < 12 or keep == drop:
        sys.exit("KEEP and DROP must be different hash prefixes of 12+ characters")
    t = boto3.resource("dynamodb", region_name="us-east-1").Table("kcs-members")
    cg = boto3.client("cognito-idp", region_name="us-east-1")
    profs = scan(t, FilterExpression=Attr("SK").eq("PROFILE") & Attr("PK").begins_with("MEMBER#"))
    k, d = [p for p in profs if matches(p.get("email"), keep)], [p for p in profs if matches(p.get("email"), drop)]
    print(f"accounts found: keep={len(k)} drop={len(d)}")
    if len(k) != 1 or len(d) != 1:
        sys.exit("need exactly one of each: nothing changed")
    k, d = k[0], d[0]
    ditems = t.query(KeyConditionExpression=Key("PK").eq(d["PK"]))["Items"]
    other = [it for it in scan(t, FilterExpression=Attr("sub").eq(d["sub"]) & ~Attr("PK").begins_with("MEMBER#"))
             if it["PK"].split("#")[0] in ("TORDER", "WAIT", "DISCUSS", "BRING", "CANDIDATE", "RSVPINVITE")]
    orders = [it for it in scan(t, FilterExpression=Attr("sub").eq(k["sub"]) & Attr("PK").begins_with("TORDER#"))]
    print("drop account items:", sorted(it["SK"].split("#")[0] + (":" + it["status"] if it.get("status") else "") for it in ditems))
    print("keep account orders:", sorted((it["PK"][7:], it.get("status", "")) for it in orders))
    bad = blockers(ditems, other)
    pool = next(p["Id"] for p in cg.get_paginator("list_user_pools").paginate(MaxResults=60).search("UserPools[]") if p["Name"].startswith("kcs-members"))
    users = {s: cg.list_users(UserPoolId=pool, Filter=f'sub = "{s}"', Limit=2)["Users"] for s in (k["sub"], d["sub"])}
    print("sign-in users: keep=%d drop=%d" % (len(users[k["sub"]]), len(users[d["sub"]])))
    cont = {x: t.get_item(Key={"PK": "NLCONTACT", "SK": p["email"]}).get("Item") for x, p in (("keep", k), ("drop", d))}
    print("newsletter:", {x: (c or {}).get("status", "none") for x, c in cont.items()})
    if bad:
        sys.exit(f"REFUSED: the drop account holds {bad}: nothing changed")
    if len(users[k["sub"]]) != 1 or len(users[d["sub"]]) != 1:
        sys.exit("REFUSED: sign-in users not as expected: nothing changed")
    if not apply:
        print("DRY RUN OK: ready to merge; nothing changed")
        return
    new_email, phone, old_email = d["email"], d.get("whatsapp", ""), k["email"]
    cg.admin_delete_user(UserPoolId=pool, Username=users[d["sub"]][0]["Username"])
    for it in ditems:
        t.delete_item(Key={"PK": it["PK"], "SK": it["SK"]})
    print("drop account deleted")
    admin = json.load(open(os.path.join(os.path.dirname(__file__), "..", "..", "config", "settings.json")))["rsvpNotify"]
    ev = {"kcsQuiet": True, "rawPath": "/admin/member/edit", "body": json.dumps({"sub": k["sub"], "email": new_email, **({"whatsapp": phone} if phone else {})}),
          "requestContext": {"http": {"method": "POST"}, "authorizer": {"jwt": {"claims": {
              "sub": "ops-merge", "email": admin, "token_use": "id", "iat": int(time.time())}}}}}
    with open("/tmp/ev.json", "w") as f:
        json.dump(ev, f)
    subprocess.run("aws lambda invoke --function-name kcs-members-api --cli-binary-format raw-in-base64-out --payload file:///tmp/ev.json /tmp/out.json > /dev/null",
                   shell=True, check=True)
    r = json.load(open("/tmp/out.json"))
    b = json.loads(r["body"])
    print("edit:", r["statusCode"], b.get("error") or b.get("changed"))
    if r["statusCode"] != 200:
        sys.exit("the kept account still has its old email: rerun is not possible, fix it in Admin -> member page")
    if cont["drop"]:
        t.update_item(Key={"PK": "NLCONTACT", "SK": new_email}, UpdateExpression="SET #s = :s", ExpressionAttributeNames={"#s": "sub"},
                      ExpressionAttributeValues={":s": k["sub"]})
        if cont["keep"] and cont["keep"].get("status") == "subscribed":
            t.update_item(Key={"PK": "NLCONTACT", "SK": old_email}, UpdateExpression="SET #s = :u, unsubBy = :b, unsubAt = :t",
                          ExpressionAttributeNames={"#s": "status"},
                          ExpressionAttributeValues={":u": "unsubscribed", ":b": "merge", ":t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    p = t.get_item(Key={"PK": k["PK"], "SK": "PROFILE"})["Item"]
    u = cg.list_users(UserPoolId=pool, Filter=f'sub = "{k["sub"]}"', Limit=1)["Users"][0]
    ce = next((a["Value"] for a in u["Attributes"] if a["Name"] == "email"), "")
    n = len([1 for it in scan(t, FilterExpression=Attr("sub").eq(k["sub"]) & Attr("PK").begins_with("TORDER#")) if it.get("status") == "paid"])
    print("CHECK email:", p["email"] == new_email, "| sign-in email:", ce == new_email, "| number:", p.get("whatsapp", "") == phone or not phone,
          "| paid orders:", n)


if __name__ == "__main__":
    main()
