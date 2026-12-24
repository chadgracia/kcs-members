"""Did the morning-after email go out, and what came back? Read-only; prints counts only (public logs)."""
import collections
import os
import re
import sys
import time

import boto3
from boto3.dynamodb.conditions import Attr, Key

T = boto3.resource("dynamodb", region_name="us-east-1").Table("kcs-members")
DAYS = int(os.environ.get("DAYS") or 21)
since = time.strftime("%Y-%m-%d", time.gmtime(time.time() - DAYS * 86400))


def scan(**kw):
    start = None
    while True:
        r = T.scan(**kw, **({"ExclusiveStartKey": start} if start else {}))
        yield from r["Items"]
        start = r.get("LastEvaluatedKey")
        if not start:
            return


sent, credits, pending, orders, ratings, posts, wants, rated_at = (collections.Counter() for _ in range(8))
tok, state = collections.Counter(), {}
for it in scan(FilterExpression=Attr("PK").begins_with("MA") | Attr("PK").begins_with("MORNING") | Attr("SK").begins_with("CREDIT#") | Attr("PK").begins_with("PENDING#")
               | Attr("SK").begins_with("RATING#") | Attr("PK").begins_with("CONFIG") | Attr("PK").begins_with("DISCUSS#") | Attr("SK").begins_with("WANT#")):
    pk, sk = it["PK"], it["SK"]
    if pk.startswith("MASENT#"):
        sent[pk[7:]] += 1
    elif pk.startswith("MATOKEN"):
        tok["all"] += 1
    elif pk.startswith("MORNING") and "#" not in pk:
        state[sk] = {k: (str(v) if not isinstance(v, str) else v) for k, v in it.items() if k in ("sentAt", "sent", "previewAt", "skip", "mode", "checkedAt", "started", "status")}
    elif pk == "CONFIG" and sk == "MORNING":
        print("global switch off:", bool(it.get("off")))
    elif sk.startswith("RATING#"):
        ratings[sk[7:]] += 1
        rated_at[(it.get("at") or it.get("ratedAt") or "")[:10]] += 1
    elif sk.startswith("CREDIT#") or "#CREDIT#" in sk or pk.startswith("PENDING#"):
        sid = it.get("screeningId", "")
        if sid[:10] >= since:
            (pending if pk.startswith("PENDING#") else credits)[(sid, it.get("source", "?"))] += 1
    elif pk.startswith("DISCUSS#"):
        posts[pk[8:]] += 1
    elif sk.startswith("WANT#"):
        wants["hearts"] += 1
print("state:", {k: v for k, v in sorted(state.items()) if k[:10] >= since})
print("emails logged as sent, per screening:", {k: v for k, v in sorted(sent.items()) if k[:10] >= since})
print("member credits:", dict(sorted((f"{a} {b}", n) for (a, b), n in credits.items())))
print("held for people without an account:", dict(sorted((f"{a} {b}", n) for (a, b), n in pending.items())))
print("ratings by film (recent):", {k: v for k, v in ratings.items() if any(k == s[0][11:] for s in list(credits) + list(pending))}, "| all films:", sum(ratings.values()), "| by day:", dict(sorted(rated_at.items())[-12:]))
print("discussion posts:", sum(posts.values()), "in", len(posts), "films; hearts:", wants["hearts"], "; rating links made:", tok["all"])
logs = boto3.client("logs", region_name="us-east-1")
seen = collections.Counter()
for page in logs.get_paginator("filter_log_events").paginate(logGroupName="/aws/lambda/kcs-members-api", startTime=int((time.time() - 3 * 86400) * 1000), filterPattern="?morning ?MORNING"):
    for ev in page["events"]:
        m = re.sub(r"\S+@\S+", "<addr>", ev["message"].strip())
        if re.match(r"(mail: )?morning", m):
            seen[(time.strftime("%m-%d %H:%M", time.gmtime(ev["timestamp"] / 1000 + 7200)), m[:150] if not re.search(r"[0-9a-f-]{30,}", m) else m[:60])] += 1
print("log lines (Kyiv time):")
for (t, m), n in sorted(seen.items())[-40:]:
    print(" ", t, m, f"x{n}")
