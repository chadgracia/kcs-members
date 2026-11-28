"""DynamoDB single-table access for KCS Members.

Key design (PK / SK; GSI1PK / GSI1SK):
  MEMBER#<sub>          PROFILE                      member profile        GSI1: EMAIL#<email> / MEMBER
  MEMBER#<sub>          CREDIT#<screeningId>#<src>#<ref>  attendance credit  GSI1: SCREENING#<id> / MEMBER#<sub>
  PENDING#<email>       CREDIT#<orderId>#<line>       ticket credit held for an unregistered email
  ORDERLINE#<orderId>#<line>  META                    CSV import dedupe marker
  SCREENING#<id>        META                          screening             GSI1: SCREENINGS / <startsAt>
  PRODUCTMAP#<key>      META                          Squarespace product -> screening
  ADMIN#<email>         META                          extra admins (bootstrap admins come from env hashes)
  CONFIG                BADGES                        badge tiers
Credit.source is one of: ticket | honor | qr | manual.
Reserved for later: VOTE#..., INTERMISSION#..., COMMENT#<screeningId> / <ts>#<sub>.
"""
import os
from datetime import datetime, timezone

_table = None


def table():
    global _table
    if _table is None:
        import boto3
        _table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
    return _table


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_profile(sub):
    r = table().get_item(Key={"PK": f"MEMBER#{sub}", "SK": "PROFILE"})
    return r.get("Item")


def ensure_profile(sub, email):
    """Create the profile on first sign-in; returns (item, created)."""
    item = get_profile(sub)
    if item:
        if item.get("email") != email:
            table().update_item(
                Key={"PK": f"MEMBER#{sub}", "SK": "PROFILE"},
                UpdateExpression="SET email = :e, GSI1PK = :g",
                ExpressionAttributeValues={":e": email, ":g": f"EMAIL#{email}"},
            )
            item["email"] = email
        return item, False
    item = {
        "PK": f"MEMBER#{sub}", "SK": "PROFILE",
        "GSI1PK": f"EMAIL#{email}", "GSI1SK": "MEMBER",
        "sub": sub, "email": email, "name": "", "telegram": "",
        "createdAt": now_iso(),
    }
    try:
        table().put_item(Item=item, ConditionExpression="attribute_not_exists(PK)")
        return item, True
    except Exception as e:  # race: created by a parallel request
        if "ConditionalCheckFailed" in str(e):
            return get_profile(sub), False
        raise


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


def is_extra_admin(email):
    r = table().get_item(Key={"PK": f"ADMIN#{email}", "SK": "META"})
    return "Item" in r


