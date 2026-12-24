"""Why pages fail or feel slow: API Lambda durations, cold starts, timeouts and server errors (last DAYS days).
Read-only. Prints counts, paths and exception class names only (this repo's logs are public): never messages, emails or ids."""
import collections
import os
import re
import time

import boto3

DAYS = min(int(os.environ.get("DAYS") or 14), 60)
logs = boto3.client("logs", region_name="us-east-1")
start = int((time.time() - DAYS * 86400) * 1000)


def events(pattern):
    for page in logs.get_paginator("filter_log_events").paginate(logGroupName="/aws/lambda/kcs-members-api", startTime=start, filterPattern=pattern):
        yield from page["events"]


def pct(v, p):
    return round(v[min(len(v) - 1, int(len(v) * p))]) if v else 0


dur, init, mem, timeouts = [], [], [], 0
for ev in events('"REPORT RequestId"'):
    m = ev["message"]
    dur.append(float(re.search(r"\tDuration: ([\d.]+)", m).group(1)))
    i = re.search(r"Init Duration: ([\d.]+)", m)
    if i:
        init.append(float(i.group(1)))
    mem.append(int(re.search(r"Max Memory Used: (\d+)", m).group(1)))
    timeouts += "timeout" in m.lower()
dur.sort(), init.sort()
print(f"last {DAYS} days: {len(dur)} requests; ms p50={pct(dur, .5)} p90={pct(dur, .9)} p99={pct(dur, .99)} max={pct(dur, 1)}")
print(f"over 3 s: {sum(d > 3000 for d in dur)}, over 10 s: {sum(d > 10000 for d in dur)}, timed out: {timeouts}")
print(f"cold starts: {len(init)}; ms p50={pct(init, .5)} max={pct(init, 1)}; peak memory {max(mem or [0])} MB")

errs = collections.Counter()
for ev in events('"error:"'):
    m = re.match(r"error: (/[a-z0-9/_-]*) ([A-Za-z_.]+)", ev["message"])
    if m:
        errs[(time.strftime("%m-%d", time.gmtime(ev["timestamp"] / 1000)), m.group(1), m.group(2))] += 1
print("server errors (day, path, exception):", len(errs) or "none")
for (d, p, x), n in sorted(errs.items()):
    print(f"  {d} {p} {x} x{n}")

slow = collections.defaultdict(list)
for ev in events('"slow:"'):
    m = re.match(r"slow: ([A-Z]+ /[a-z0-9/_-]*) (\d+) ms", ev["message"])
    if m:
        slow[m.group(1)].append(int(m.group(2)))
print("slow requests by path (logged from 1.5 s):")
for p, v in sorted(slow.items(), key=lambda x: -len(x[1])):
    v.sort()
    print(f"  {p}: {len(v)}, p50={pct(v, .5)} ms, max={v[-1]} ms")
