"""Re-check every stored WhatsApp number with libphonenumber (same rules as the API).

Valid numbers are rewritten in E.164 if stored differently. Invalid ones are left exactly as stored: the API flags
them ("Check number" for admins, a fix-it prompt on the member's Profile). The public Actions log gets COUNTS ONLY;
the list of invalid numbers (display name, internal name, number) is emailed to settings.json rsvpNotify via SES.
APPLY=0 reports without writing.
"""
import json
import os

import boto3
import phonenumbers
from boto3.dynamodb.conditions import Attr

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
APPLY = os.environ.get("APPLY", "1") == "1"


def check(v):
    s = "".join(ch for ch in v if ch not in " -().")
    if s.startswith("00"):
        s = "+" + s[2:]
    try:
        n = phonenumbers.parse(s, None)
    except phonenumbers.NumberParseException:
        return None, None
    if not phonenumbers.is_valid_number(n):
        return None, None
    return phonenumbers.format_number(n, phonenumbers.PhoneNumberFormat.E164), phonenumbers.format_number(n, phonenumbers.PhoneNumberFormat.INTERNATIONAL)


def main():
    t = boto3.resource("dynamodb").Table("kcs-members")
    items, kw = [], {"FilterExpression": Attr("SK").eq("PROFILE") & Attr("whatsapp").exists()}
    while True:
        r = t.scan(**kw)
        items += r["Items"]
        if not r.get("LastEvaluatedKey"):
            break
        kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
    have = [it for it in items if it.get("whatsapp")]
    ok, fixed, bad = 0, 0, []
    for it in have:
        e164, disp = check(it["whatsapp"])
        if e164 is None:
            bad.append(it)
            continue
        ok += 1
        if e164 != it["whatsapp"]:
            fixed += 1
            if APPLY:
                t.update_item(Key={"PK": it["PK"], "SK": "PROFILE"}, UpdateExpression="SET whatsapp = :w",
                              ExpressionAttributeValues={":w": e164})
    print(f"profiles with a WhatsApp number: {len(have)} | valid: {ok} (reformatted to E.164: {fixed}{'' if APPLY else ', dry run'}) | invalid: {len(bad)}")
    if not bad:
        return
    to = json.load(open(os.path.join(ROOT, "config", "settings.json"))).get("rsvpNotify", "")
    site = "https://members.kyivcinemasociety.org"
    lines = []
    for it in bad:
        import hashlib
        pid = hashlib.sha256(("kcs-member|" + it["sub"]).encode()).hexdigest()[:12]
        lines.append(f"- {it.get('name') or '(no display name)'}"
                     + (f" ({it['internalName']})" if it.get("internalName") else "")
                     + f": stored {it['whatsapp']} - not a valid phone number. {site}/member/{pid}")
    text = ("These stored WhatsApp numbers failed libphonenumber validation. They were left as they are; the site shows\n"
            "a red 'Check number' flag in Admin (RSVPs, member page, Members filter 'WhatsApp to check') and asks each\n"
            "member to fix the number the next time they open Profile.\n\n" + "\n".join(lines) + "\n")
    try:
        boto3.client("ses").send_email(Source="Kyiv Cinema Society <no-reply@kyivcinemasociety.org>", Destination={"ToAddresses": [to]},
                                       Message={"Subject": {"Data": f"KCS: {len(bad)} WhatsApp number(s) to check", "Charset": "UTF-8"},
                                                "Body": {"Text": {"Data": text, "Charset": "UTF-8"}}})
        print(f"list of invalid numbers emailed to the admin address ({len(bad)} entries)")
    except Exception as e:  # noqa: BLE001
        print(f"email failed: {type(e).__name__}")


if __name__ == "__main__":
    main()
