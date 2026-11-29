"""Ticket-import diagnosis (manual workflow ops-import.yml). Prints only counts, timings and redacted log lines:
never an email address, token or secret."""
import collections
import os
import re
import time

import boto3

REGION = "us-east-1"
HOURS = float(os.environ.get("HOURS", "24"))
EMAIL_RE = re.compile(r"[^\s@\"',]+@[^\s@\"',]+")
red = lambda s: EMAIL_RE.sub("<email>", str(s))

print(f"== API Lambda invocations, last {HOURS:g}h (REPORT + timeouts/errors/import lines) ==")
logs = boto3.client("logs", region_name=REGION)
start = int((time.time() - HOURS * 3600) * 1000)
for page in logs.get_paginator("filter_log_events").paginate(logGroupName="/aws/lambda/kcs-members-api", startTime=start):
    for ev in page["events"]:
        m = ev["message"].strip()
        ts = time.strftime("%m-%d %H:%M:%S", time.gmtime(ev["timestamp"] / 1000))
        if m.startswith("REPORT "):
            d = re.search(r"Duration: ([\d.]+) ms", m)
            mem = re.search(r"Max Memory Used: (\d+) MB", m)
            if d and float(d.group(1)) > 3000:
                print(ts, f"LONG invocation duration={float(d.group(1))/1000:.1f}s mem={mem.group(1) if mem else '?'}MB",
                      "status=timeout" if "Status: timeout" in m else "")
        elif re.search(r"timed out|Task timed|Error|Traceback|orders import|Runtime\.|MemoryError", m):
            print(ts, red(m)[:400])

print("\n== DynamoDB state (counts only) ==")
ddb = boto3.client("dynamodb", region_name=REGION)
c = collections.Counter()
orderline_at = []
kw = {"TableName": "kcs-members", "ProjectionExpression": "PK, SK, #a", "ExpressionAttributeNames": {"#a": "at"}}
while True:
    r = ddb.scan(**kw)
    for it in r["Items"]:
        pk, sk = it["PK"]["S"], it["SK"]["S"]
        if pk.startswith("ORDERLINE#"):
            c["orderline markers"] += 1
            if "at" in it:
                orderline_at.append(it["at"]["S"])
        elif pk.startswith("PENDING#"):
            c["pending ticket credits (unregistered emails)"] += 1
        elif pk == "PRODUCTMAP":
            c["saved product mappings (admin overrides)"] += 1
        elif pk.startswith("MEMBER#") and sk.startswith("CREDIT#") and "#ticket#" in sk:
            c["member ticket credits"] += 1
        elif pk.startswith("MEMBER#") and sk == "PROFILE":
            c["member profiles"] += 1
    if "LastEvaluatedKey" not in r:
        break
    kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
for k in sorted(c):
    print(f"{k}: {c[k]}")
if orderline_at:
    orderline_at.sort()
    print("orderline markers written between", orderline_at[0], "and", orderline_at[-1])
