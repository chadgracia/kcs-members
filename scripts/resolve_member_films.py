"""Member-suggested Future Films that the Lambda couldn't rate (Letterboxd unreachable -> CANDIDATE/<slug> pending).
Runs in the deploy after enrich_letterboxd.py --new-only (which fetches them from GitHub's runner): rating >=
settings memberFilmMinRating -> pending cleared (the film shows); lower or no rating -> removed + rejected; no
Letterboxd data after 7 days -> removed + rejected lookup_failed (the member may try again). Updates DynamoDB and
data/candidate_overrides.json (read next by build_catalog.py). Prints counts only. Sends nothing."""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OV_PATH = os.path.join(ROOT, "data", "candidate_overrides.json")
FILMS_PATH = os.path.join(ROOT, "data", "films.json")


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def decide(o, film, min_rating, now):
    """-> (fields to set, outcome) for one pending override; ({}, "wait") = leave it pending."""
    if film and film.get("rating") is not None:
        r = float(film["rating"])
        if r >= min_rating:
            return {"pending": None, "rating": f"{r:.2f}"}, "shown"
        return {"pending": None, "removed": True, "rejected": "low_rating", "rating": f"{r:.2f}"}, "low_rating"
    if film:
        return {"pending": None, "removed": True, "rejected": "no_rating"}, "no_rating"
    added = o.get("addedAt") or ""
    if added and added < (now - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%S"):
        return {"pending": None, "removed": True, "rejected": "lookup_failed"}, "lookup_failed"
    return {}, "wait"


def main():
    with open(os.path.join(ROOT, "config", "settings.json"), encoding="utf-8") as f:
        min_rating = float(json.load(f).get("memberFilmMinRating", 3.5))
    ov, films = load(OV_PATH), load(FILMS_PATH)
    pending = {s: o for s, o in ov.items() if o.get("pending")}
    counts = {}
    if not pending:
        print("member films: none pending")
        return 0
    import boto3
    table = boto3.resource("dynamodb", region_name="us-east-1").Table(os.environ.get("TABLE_NAME", "kcs-members"))
    now = datetime.now(timezone.utc)
    for slug, o in pending.items():
        fields, outcome = decide(o, films.get(slug), min_rating, now)
        counts[outcome] = counts.get(outcome, 0) + 1
        if not fields:
            continue
        sets = {k: v for k, v in fields.items() if v is not None}
        removes = [k for k, v in fields.items() if v is None]
        names = {f"#{k}": k for k in list(sets) + removes}
        expr = ("SET " + ", ".join(f"#{k} = :{k}" for k in sets) if sets else "") + \
               (" REMOVE " + ", ".join(f"#{k}" for k in removes) if removes else "")
        table.update_item(Key={"PK": "CANDIDATE", "SK": slug}, UpdateExpression=expr.strip(), ExpressionAttributeNames=names,
                          ExpressionAttributeValues={f":{k}": v for k, v in sets.items()})
        for k, v in fields.items():
            if v is None:
                o.pop(k, None)
            else:
                o[k] = v
    with open(OV_PATH, "w", encoding="utf-8") as f:
        json.dump(ov, f, ensure_ascii=False, indent=1, default=str)
    print("member films: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
