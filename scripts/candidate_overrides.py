"""Dump Future Films admin overrides (DynamoDB PK=CANDIDATE) to data/candidate_overrides.json for the catalog build
and enrichment (CI only; the file is gitignored). Prints counts only."""
import json
import os
import sys

import boto3
from boto3.dynamodb.conditions import Key

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out_path = os.path.join(ROOT, "data", "candidate_overrides.json")
table = boto3.resource("dynamodb", region_name="us-east-1").Table(os.environ.get("TABLE_NAME", "kcs-members"))
items, kw = [], {"KeyConditionExpression": Key("PK").eq("CANDIDATE")}
while True:
    r = table.query(**kw)
    items += r["Items"]
    if "LastEvaluatedKey" not in r:
        break
    kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
ov = {it["SK"]: {k: (int(v) if k == "year" and v is not None else v) for k, v in it.items()
                 if k in ("added", "removed", "confirmed", "title", "year", "pending", "source", "addedAt", "rating", "rejected")} for it in items}
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(ov, f, ensure_ascii=False, indent=1, default=str)
print(f"candidate overrides: {sum(1 for o in ov.values() if o.get('added'))} added, "
      f"{sum(1 for o in ov.values() if o.get('removed'))} removed, {sum(1 for o in ov.values() if o.get('confirmed'))} confirmed")
# Screenings created from a poll winner in Admin (PK=SCREENINGADD) -> data/screening_additions.json (gitignored)
adds, kw = [], {"KeyConditionExpression": Key("PK").eq("SCREENINGADD")}
while True:
    r = table.query(**kw)
    adds += r["Items"]
    if "LastEvaluatedKey" not in r:
        break
    kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
with open(os.path.join(ROOT, "data", "screening_additions.json"), "w", encoding="utf-8") as f:
    json.dump([{k: str(it.get(k, "")) for k in ("date", "slug", "title", "year", "note")} for it in adds], f, ensure_ascii=False, indent=1)
print(f"screening additions: {len(adds)}")
sys.exit(0)
