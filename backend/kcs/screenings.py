"""Screenings bundled into the Lambda package at deploy (catalog.json, built from data/screenings.csv)."""
import json
import os
from datetime import datetime, timedelta, timezone

_cache = None


def _path():
    return os.environ.get("CATALOG_PATH") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "catalog.json")


def catalog():
    global _cache
    if _cache is None:
        with open(_path(), encoding="utf-8") as f:
            c = json.load(f)
        _cache = {
            "raw_films": c["films"],
            "candidates": c.get("candidates") or {},
            "screenings": {s["id"]: s for s in c["screenings"]},
            "films": {k: {"title": v.get("title"), "year": v.get("year"), "poster": v.get("poster"), "emailPoster": v.get("emailPoster"), "decade": v.get("decade"),
                          "directors": [d["s"] for d in (v.get("crew") or {}).get("director", [])],
                          "countries": [x["s"] for x in v.get("countries") or []],
                          "genres": [x["s"] for x in v.get("genres") or []], "runtime": v.get("runtime"),
                          "rating": v.get("rating"), "silent": bool(v.get("silent")), "bw": bool(v.get("bw"))}
                      for k, v in c["films"].items()},
        }
    return _cache


def reset():
    global _cache
    _cache = None


def get(sid):
    return catalog()["screenings"].get(sid)


def is_special(sid):
    """Special screenings (event = special, e.g. at a member's house) are archived but never counted."""
    s = get(sid)
    return bool(s) and s.get("event") == "special"


def private_payload():
    """Screenings flagged private (none since 2026-12-02: Intermission is in the public catalog) and their films,
    for GET /me/private-screenings, which also carries the member's RSVP view."""
    c = catalog()
    shows = [s for s in c["screenings"].values() if s.get("private")]
    return {"screenings": shows, "films": {s["slug"]: c["raw_films"][s["slug"]] for s in shows if s["slug"] in c["raw_films"]}}


def archive_slugs():
    """Distinct films with at least one past screening (the archive; upcoming-only films excluded)."""
    today = today_kyiv()
    return {s["slug"] for s in catalog()["screenings"].values() if s["date"] < today}


def on_date(date):
    return sorted(s["id"] for s in catalog()["screenings"].values() if s["date"] == date)


def catalog_candidate(slug):
    """From the bundled catalog only (CSV list; screened films already removed). Use lambda_function.cand_index()
    for the live list including admin adds / removes / confirmations."""
    return catalog()["candidates"].get(slug)


def screened_slugs():
    return {s["slug"] for s in catalog()["screenings"].values()}


def past_screenings_by_slug():
    today = today_kyiv()
    out = {}
    for s in catalog()["screenings"].values():
        if s["date"] < today and s.get("event") != "special":
            out.setdefault(s["slug"], []).append(s)
    return out


def year_screenings(year):
    """Past, counted (non-special) screenings in a calendar year."""
    today = today_kyiv()
    return [s for s in catalog()["screenings"].values() if s["date"][:4] == str(year) and s["date"] < today and s.get("event") != "special"]


def has_film(slug):
    return slug in catalog()["films"]


def film(slug):
    return catalog()["films"].get(slug) or {}


def all_screenings():
    return list(catalog()["screenings"].values())


def today_kyiv():
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("Europe/Kyiv")).strftime("%Y-%m-%d")
    except Exception:  # no tz database: Kyiv is UTC+2 in winter, +3 in summer; +2 errs on the safe side
        return (datetime.now(timezone.utc) + timedelta(hours=2)).strftime("%Y-%m-%d")


def is_past(sid):
    s = get(sid)
    return bool(s) and s["date"] < today_kyiv()
