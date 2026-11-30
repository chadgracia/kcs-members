"""Achievements computed from a member's attended screenings + the film catalog.

Rules live in config/achievements.json (bundled into the Lambda as achievements.json); admin overrides
(rename / disable) are stored in DynamoDB CONFIG/ACHIEVEMENTS and applied on top.
"""
import json
import os

from kcs import screenings

_rules = None
EDITABLE = ("en", "uk", "enabled")


def _path():
    return os.environ.get("ACHIEVEMENTS_PATH") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "achievements.json")


def rules():
    global _rules
    if _rules is None:
        with open(_path(), encoding="utf-8") as f:
            _rules = json.load(f)["achievements"]
    return _rules


def reset():
    global _rules
    _rules = None


def with_overrides(overrides):
    out = []
    for r in rules():
        o = (overrides or {}).get(r["id"]) or {}
        item = dict(r)
        item["enabled"] = o.get("enabled", True) is not False
        for k in ("en", "uk", "desc_en", "desc_uk"):
            if o.get(k):
                item[k] = o[k]
        out.append(item)
    return out


def _longest_streak(attended_dates):
    today = screenings.today_kyiv()
    dates = sorted({s["date"] for s in screenings.all_screenings() if s["date"] < today and s.get("event") != "special"})
    best = run = 0
    for d in dates:
        run = run + 1 if d in attended_dates else 0
        best = max(best, run)
    return best


def value_of(rule, shows, extra=None):
    """shows: attended screening dicts (each with id, date, slug, event)."""
    films = {s["slug"] for s in shows}
    t = rule["type"]
    if t == "films":
        return len(films)
    if t == "same_director":
        per = {}
        for slug in films:
            for d in screenings.film(slug).get("directors", []):
                per.setdefault(d, set()).add(slug)
        return max((len(v) for v in per.values()), default=0)
    if t == "director":
        return sum(1 for slug in films if rule["director"] in screenings.film(slug).get("directors", []))
    if t == "countries":
        return len({c for slug in films for c in screenings.film(slug).get("countries", [])})
    if t == "decades":
        return len({screenings.film(slug).get("decade") for slug in films} - {None, ""})
    if t == "event":
        return sum(1 for s in shows if s.get("event") == rule["event"])
    if t == "screenings":
        ids = {s["id"] for s in shows}
        return sum(1 for sid in rule["screenings"] if sid in ids)
    if t == "date_window":
        return sum(1 for s in shows if rule["from"] <= s["date"][5:] <= rule["to"])
    if t == "before":
        return sum(1 for s in shows if s["date"] < rule["date"])
    if t == "streak":
        return _longest_streak({s["date"] for s in shows})
    if t == "ratings":
        return int((extra or {}).get("ratings", 0))
    if t == "asked":
        return int((extra or {}).get("asked", 0))
    if t == "flag":  # silent / bw: catalog value, admin override wins
        ov = (extra or {}).get("flags") or {}
        return sum(1 for slug in films if (ov.get(slug) or {}).get(rule["flag"], screenings.film(slug).get(rule["flag"], False)))
    if t == "genre":
        return sum(1 for slug in films if rule["genre"] in screenings.film(slug).get("genres", []))
    if t == "runtime_over":
        return sum(1 for slug in films if (screenings.film(slug).get("runtime") or 0) > int(rule["minutes"]))
    if t in ("reviews", "contrarian"):
        return int((extra or {}).get(t, 0))
    return 0


def compute(attended_sids, overrides, extra=None):
    """extra: {"ratings": number of films the member has rated} (ratings never affect anything else)."""
    # Special screenings never count toward achievements.
    shows = [s for s in (screenings.get(sid) for sid in attended_sids) if s and s.get("event") != "special"]
    films = {s["slug"] for s in shows}
    out = []
    for r in with_overrides(overrides):
        if not r["enabled"]:
            continue
        target = int(r.get("min", 1))
        v = value_of(r, shows, extra)
        out.append({"id": r["id"], "icon": r.get("icon", ""), "en": r["en"], "uk": r.get("uk") or r["en"],
                    "desc_en": r.get("desc_en", ""), "desc_uk": r.get("desc_uk", ""),
                    "value": v, "target": target, "earned": v >= target})
    stats = {
        "films": len(films),
        "countries": value_of({"type": "countries"}, shows),
        "decades": value_of({"type": "decades"}, shows),
    }
    return {"items": out, "stats": stats}
