#!/usr/bin/env python3
"""Build web/catalog.json from data/screenings.csv + data/films.json.

- CSV values are the fallback; enriched Letterboxd values (films.json) win where present.
- With --bucket, posters from films.json are copied into s3://<bucket>/media/posters/
  (never hotlinked) and the catalog points at /media/posters/<file>.
- Optional CSV column reserve_url overrides the default Reserve Seat link per screening; sold_out=1 shows "Sold out" instead.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_RESERVE = "https://www.kyivcinemasociety.org/reserve"
UA = "Mozilla/5.0 (compatible; KCS-Members/1.0)"


def slugify(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def to_float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def to_int(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def load_rows(path):
    with open(path, encoding="utf-8") as f:
        rows = [{k: (v or "").strip() for k, v in r.items()} for r in csv.DictReader(f)]
    for r in rows:
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", r["date"]) or not r["letterboxd_slug"]:
            raise ValueError(f"bad row: {r}")
    return rows


def load_additions(path, rows):
    """Screenings created in Admin from a poll winner (dumped by scripts/candidate_overrides.py in CI). A screening
    already in screenings.csv (same date + slug) is skipped: the CSV wins once Chad adds the row there."""
    try:
        with open(path, encoding="utf-8") as f:
            adds = json.load(f)
    except (OSError, ValueError):
        return []
    have = {(r["date"], r["letterboxd_slug"]) for r in rows}
    out = []
    for a in adds:
        if re.match(r"^\d{4}-\d{2}-\d{2}$", a.get("date", "")) and a.get("slug") and (a["date"], a["slug"]) not in have:
            out.append({"date": a["date"], "weekday": "", "series": "KCS", "title": a.get("title") or a["slug"], "year": a.get("year", ""),
                        "director": "", "letterboxd_slug": a["slug"], "letterboxd_rating": "", "runtime_min": "",
                        "note": a.get("note", ""), "venue": "", "event": "", "silent": "", "bw": ""})
    return out


HOME_VENUE = "Kino42"


def venue_of(r):
    """CSV venue; blank = Kino42, where every ordinary public screening is held (Chad 2026-12-24). Special events
    (e.g. at a member's house) and private screenings never get it."""
    v = (r.get("venue") or "").strip()
    return v or ("" if r.get("event") or (r.get("series") or "KCS") != "KCS" else HOME_VENUE)


def build(rows, films):
    screenings, out = [], {}
    for r in sorted(rows, key=lambda r: r["date"]):
        slug = r["letterboxd_slug"]
        screenings.append({
            # event_title (optional): this screening's own title, e.g. "Catered Christmas Dinner & Film: A Christmas Carol".
            # Used wherever the SCREENING is listed (calendar, admin, emails); the film keeps its own title.
            "id": f"{r['date']}_{slug}", "date": r["date"], "slug": slug, "title": (r.get("event_title") or "").strip() or r["title"],
            "eventTitle": (r.get("event_title") or "").strip(),
            "series": r.get("series") or "KCS", "note": r.get("note", ""), "event": r.get("event", ""),
            "venue": venue_of(r), "special": r.get("event", "") == "special",
            # Private screenings (series "Intermission"): seats by invitation only, never a Reserve Seat link.
            "invitation": (r.get("series") or "") == "Intermission",
            # invite_only = "1": an Intermission screening only invited members can see (Admin -> Intermission invite list).
            # Kept out of the public catalog while upcoming; joins the archive after the date like any other.
            "inviteOnly": (r.get("invite_only") or "").strip() in ("1", "true", "yes"),
            "reserveUrl": "" if (r.get("series") or "") == "Intermission" else (r.get("reserve_url") or DEFAULT_RESERVE),
            # sold_out = "1": sold out on Squarespace -> the site shows "Sold out" instead of Reserve Seat
            "soldOut": (r.get("sold_out") or "").strip() in ("1", "true", "yes"),
        })
        f = out.setdefault(slug, {"slug": slug})
        # CSV fallback (latest row wins for title; "– Part 1" style titles come from earlier rows)
        f["title"] = r["title"]
        f.setdefault("year", to_int(r["year"]))
        if to_float(r.get("letterboxd_rating")) is not None:
            f["rating"] = to_float(r["letterboxd_rating"])
        if to_int(r.get("runtime_min")):
            f["runtime"] = to_int(r["runtime_min"])
        if r.get("director"):
            f["crew"] = {"director": [{"n": d.strip(), "s": slugify(d)} for d in r["director"].split("/") if d.strip()]}
        # silent / black-and-white: our own data (Letterboxd has no field); admin can override at runtime
        for flag in ("silent", "bw"):
            if (r.get(flag) or "").strip() in ("1", "true", "yes"):
                f[flag] = True

    for slug, f in out.items():
        e = films.get(slug) or {}
        csv_directors = (f.get("crew") or {}).get("director")
        for k, v in e.items():
            if k in ("posterUrl",) or v in (None, "", [], {}):
                continue
            f[k] = v
        if csv_directors and not (f.get("crew") or {}).get("director"):
            f.setdefault("crew", {})["director"] = csv_directors
        f["source"] = e.get("source", "csv")
        f["letterboxdUrl"] = f"https://letterboxd.com/film/{slug}/"
        if f.get("year"):
            f["decade"] = f"{f['year'] // 10 * 10}s"
    return {"films": out, "screenings": screenings, "defaultReserveUrl": DEFAULT_RESERVE, "candidates": {}}


def candidate_record(slug, title, year, e):
    """Light record for Future Films cards and candidate pages (web/candidates.json is lazy-loaded)."""
    crew = e.get("crew") or {}
    f = {"slug": slug, "title": e.get("title") or title or slug, "year": e.get("year") or to_int(year)}
    if f["year"]:
        f["decade"] = f"{f['year'] // 10 * 10}s"
    if e.get("rating"):
        f["rating"] = e["rating"]
    if e.get("runtime"):
        f["runtime"] = e["runtime"]
    for k, src, n in (("dirs", crew.get("director"), 3), ("cast", e.get("cast"), 5), ("genres", e.get("genres"), 4),
                      ("countries", e.get("countries"), 3)):
        if src:
            f[k] = [x["n"] for x in src[:n]]
    if e.get("tagline"):
        f["tagline"] = e["tagline"][:160]
    if e.get("synopsis"):
        syn = e["synopsis"]
        f["synopsis"] = syn if len(syn) <= 320 else syn[:317].rsplit(" ", 1)[0] + "…"
    return f


def build_candidates(catalog, rows, films, overrides=None):
    """Future Films. data/candidates.csv (title,year,letterboxd_slug) + admin overrides from DynamoDB (added / removed /
    confirmed, dumped to data/candidate_overrides.json in CI). Any candidate that appears in screenings.csv leaves the
    list automatically. Letterboxd data (films.json) fills poster/rating/director/cast/genres/runtime."""
    screened = {s["slug"] for s in catalog["screenings"]}
    overrides = overrides or {}
    order = [((r.get("letterboxd_slug") or "").strip(), r.get("title"), r.get("year"), r) for r in rows]
    order += [(s, o.get("title"), o.get("year"), {}) for s, o in sorted(overrides.items()) if o.get("added")]
    out = {}
    for slug, title, year, row in order:
        o = overrides.get(slug) or {}
        if not slug or slug in screened or slug in out or o.get("removed") or o.get("pending"):
            continue
        f = candidate_record(slug, (title or "").strip(), year, films.get(slug) or {})
        if o.get("confirmed"):
            f["confirmed"] = True
        for flag in ("silent", "bw"):
            if (row.get(flag) or "").strip() in ("1", "true", "yes"):
                f[flag] = True
        if (films.get(slug) or {}).get("posterUrl"):
            f["_posterUrl"] = films[slug]["posterUrl"]
        out[slug] = f
    catalog["candidates"] = out
    return catalog


def load_overrides(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def load_candidates(path):
    try:
        with open(path, encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except OSError:
        return []


def poster_key(slug, url):
    return f"{slug}-{hashlib.sha256(url.encode()).hexdigest()[:10]}.jpg"


def bigger(url):
    # Letterboxd resized posters: ...-0-230-0-345-crop.jpg -> try a larger rendition first.
    return re.sub(r"-0-\d+-0-\d+-crop", "-0-500-0-750-crop", url)


def _download(url):
    for u in (bigger(url), url):
        try:
            req = urllib.request.Request(u, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except Exception:
            continue
    return None


def apply_film_text(catalog, path):
    """data/film_text.json {slug: {title?, tagline?, synopsis?, contentNote? {en, uk}}}: Chad's own wording beats Letterboxd's (which the weekly
    enrichment rewrites in data/films.json). An empty string removes the field. Keys starting with "_" are notes."""
    try:
        with open(path, encoding="utf-8") as f:
            text = json.load(f)
    except (OSError, ValueError):
        return
    for slug, o in text.items():
        if slug.startswith("_") or not isinstance(o, dict):
            continue
        for rec in (catalog["films"].get(slug), catalog.get("candidates", {}).get(slug)):
            if not rec:
                continue
            if o.get("title"):  # Chad's title beats Letterboxd's (e.g. scrooge-1951 = "A Christmas Carol")
                rec["title"] = o["title"]
            for k in ("tagline", "synopsis", "contentNote"):
                if k in o:
                    if o[k]:
                        rec[k] = o[k]
                    else:
                        rec.pop(k, None)


def poster_override(slug):
    """/posters/<slug>.jpg when web/posters/<slug>.jpg exists (synced to the site bucket with the rest of web/)."""
    return f"/posters/{slug}.jpg" if os.path.isfile(os.path.join(ROOT, "web", "posters", f"{slug}.jpg")) else ""


def poster_id(slug, url):
    """Names one exact picture: our own file by its content, a Letterboxd one by its address (new address = new picture)."""
    if poster_override(slug):
        with open(os.path.join(ROOT, "web", "posters", f"{slug}.jpg"), "rb") as f:
            return "own-" + hashlib.sha256(f.read()).hexdigest()[:10]
    return poster_key(slug, url) if url else ""


def email_posters(catalog, films):
    """film["emailPoster"] = the picture emails may use (Chad 2026-12-28: never email a racy or disturbing poster): our own
    email version in web/posters/email/, else the site's poster if that exact picture was checked (data/email_posters.json)."""
    with open(os.path.join(ROOT, "data", "email_posters.json"), encoding="utf-8") as f:
        checked = json.load(f)
    for slug, f in catalog["films"].items():
        f.pop("emailPoster", None)
        if os.path.isfile(os.path.join(ROOT, "web", "posters", "email", f"{slug}.jpg")):
            f["emailPoster"] = f"/posters/email/{slug}.jpg"
        elif f.get("poster") and checked.get(slug) and checked[slug] == poster_id(slug, (films.get(slug) or {}).get("posterUrl")):
            f["emailPoster"] = f["poster"]
    ok = [s for s, f in catalog["films"].items() if f.get("emailPoster")]
    print(f"email posters: {len(ok)} films have a picture checked for email: {', '.join(sorted(ok))}")


def sync_posters(catalog, films, bucket):
    """Copy posters to s3://<bucket>/media/posters/ (never hotlinked). Only missing keys are downloaded; uploads go
    through boto3 in 8 threads (the first Future Films deploy copies ~1,000 posters)."""
    import boto3
    from concurrent.futures import ThreadPoolExecutor
    s3 = boto3.client("s3")
    existing = set()
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix="media/posters/"):
        existing.update(o["Key"].rsplit("/", 1)[-1] for o in page.get("Contents", []))
    todo, missing = [], 0
    entries = list(catalog["films"].items()) + list(catalog.get("candidates", {}).items())
    for slug, f in entries:
        url = (films.get(slug) or {}).get("posterUrl")
        f.pop("_posterUrl", None)
        if poster_override(slug):  # Chad's own poster in web/posters/ wins over Letterboxd
            f["poster"] = poster_override(slug)
            continue
        if not url:
            missing += 1
            continue
        key = poster_key(slug, url)
        f["poster"] = f"/media/posters/{key}"
        if key not in existing:
            todo.append((slug, f, url, key))

    def one(job):
        slug, f, url, key = job
        data = _download(url)
        if not data:
            print(f"poster: download failed for {slug}")
            f.pop("poster", None)
            return 0
        s3.put_object(Bucket=bucket, Key=f"media/posters/{key}", Body=data, ContentType="image/jpeg",
                      CacheControl="public, max-age=31536000, immutable")
        return 1
    with ThreadPoolExecutor(8) as ex:
        copied = sum(ex.map(one, todo))
    print(f"posters: {copied} copied, {len(entries) - missing} available, {missing} without a poster URL")


def today_kyiv():
    from datetime import datetime, timedelta, timezone
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("Europe/Kyiv")).strftime("%Y-%m-%d")
    except Exception:
        return (datetime.now(timezone.utc) + timedelta(hours=2)).strftime("%Y-%m-%d")


def split_public(catalog, today):
    """Also moves `candidates` (Future Films, ~1,000 films) out of the public catalog: the site lazy-loads them from
    web/candidates.json. The Lambda's full catalog keeps them."""
    """Since 2026-12-02 (RSVPs) Intermission screenings are public too: film, date and "Private screening" only (no
    host, no address; the address lives only in the admin-only RSVP details). Seat requests need sign-in.
    `private` stays in the schema (always False) so GET /me/private-screenings keeps working."""
    full = json.loads(json.dumps(catalog))
    for s in full["screenings"]:
        # Only UPCOMING invite-only screenings are private (served per member by GET /me/private-screenings).
        s["private"] = bool(s.get("inviteOnly")) and s["date"] >= today
    public = {k: v for k, v in full.items() if k not in ("screenings", "films", "candidates")}
    public["screenings"] = [dict(s, private=False) for s in full["screenings"] if not s["private"]]
    used = {s["slug"] for s in public["screenings"]}
    public["films"] = {k: v for k, v in full["films"].items() if k in used}
    for s in public["screenings"]:
        s.pop("private", None)
    return public, full


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bucket")
    ap.add_argument("--out", default=os.path.join(ROOT, "web", "catalog.json"))
    ap.add_argument("--full-out", default=os.path.join(ROOT, "backend", "catalog.json"))
    ap.add_argument("--today", default="")
    a = ap.parse_args()
    rows = load_rows(os.path.join(ROOT, "data", "screenings.csv"))
    rows += load_additions(os.path.join(ROOT, "data", "screening_additions.json"), rows)
    try:
        with open(os.path.join(ROOT, "data", "films.json"), encoding="utf-8") as f:
            films = json.load(f)
    except (OSError, ValueError):
        films = {}
    catalog = build(rows, films)
    build_candidates(catalog, load_candidates(os.path.join(ROOT, "data", "candidates.csv")), films,
                     load_overrides(os.path.join(ROOT, "data", "candidate_overrides.json")))
    apply_film_text(catalog, os.path.join(ROOT, "data", "film_text.json"))
    if a.bucket:
        sync_posters(catalog, films, a.bucket)
        email_posters(catalog, films)
    public, full = split_public(catalog, a.today or today_kyiv())
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(public, f, ensure_ascii=False, separators=(",", ":"))
    with open(a.full_out, "w", encoding="utf-8") as f:
        json.dump(full, f, ensure_ascii=False, separators=(",", ":"))
    for c in full.get("candidates", {}).values():
        c.pop("_posterUrl", None)
    with open(os.path.join(os.path.dirname(a.out), "candidates.json"), "w", encoding="utf-8") as f:
        json.dump({"candidates": list(full.get("candidates", {}).values())}, f, ensure_ascii=False, separators=(",", ":"))
    enriched = sum(1 for f in catalog["films"].values() if f["source"] == "letterboxd")
    hidden = len(full["screenings"]) - len(public["screenings"])
    print(f"catalog: {len(full['screenings'])} screenings ({hidden} members-only), {len(full['films'])} films, {enriched} enriched")
    return 0


if __name__ == "__main__":
    sys.exit(main())
