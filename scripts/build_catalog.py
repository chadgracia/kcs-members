#!/usr/bin/env python3
"""Build web/catalog.json from data/screenings.csv + data/films.json.

- CSV values are the fallback; enriched Letterboxd values (films.json) win where present.
- With --bucket, posters from films.json are copied into s3://<bucket>/media/posters/
  (never hotlinked) and the catalog points at /media/posters/<file>.
- Optional CSV column reserve_url overrides the default Reserve Seat link per screening.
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


def build(rows, films):
    screenings, out = [], {}
    for r in sorted(rows, key=lambda r: r["date"]):
        slug = r["letterboxd_slug"]
        screenings.append({
            "id": f"{r['date']}_{slug}", "date": r["date"], "slug": slug, "title": r["title"],
            "series": r.get("series") or "KCS", "note": r.get("note", ""), "event": r.get("event", ""),
            "venue": r.get("venue", ""), "special": r.get("event", "") == "special",
            # Intermission = Chad's private Sunday film night: seats by invitation only, never a Reserve Seat link.
            "invitation": (r.get("series") or "") == "Intermission",
            "reserveUrl": "" if (r.get("series") or "") == "Intermission" else (r.get("reserve_url") or DEFAULT_RESERVE),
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


def build_candidates(catalog, rows, films):
    """data/candidates.csv -> catalog["candidates"] (films KCS has NOT screened yet). Any candidate that appears in
    screenings.csv is hidden automatically. Letterboxd data (films.json) fills poster/rating/director/runtime."""
    screened = {s["slug"] for s in catalog["screenings"]}
    out = {}
    for r in rows:
        slug = (r.get("letterboxd_slug") or "").strip()
        if not slug or slug in screened or slug in out:
            continue
        f = {"slug": slug, "title": (r.get("title") or slug).strip(), "year": to_int(r.get("year")), "note": (r.get("note") or "").strip()}
        if r.get("director"):
            f["crew"] = {"director": [{"n": d.strip(), "s": slugify(d)} for d in r["director"].split("/") if d.strip()]}
        csv_directors = (f.get("crew") or {}).get("director")
        e = films.get(slug) or {}
        for k, v in e.items():
            if k in ("posterUrl",) or v in (None, "", [], {}):
                continue
            f[k] = v
        if csv_directors and not (f.get("crew") or {}).get("director"):
            f.setdefault("crew", {})["director"] = csv_directors
        f["source"] = e.get("source", "csv")
        f["letterboxdUrl"] = f"https://letterboxd.com/film/{slug}/"
        f["candidate"] = True
        if f.get("year"):
            f["decade"] = f"{f['year'] // 10 * 10}s"
        out[slug] = f
    catalog["candidates"] = out
    return catalog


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


def sync_posters(catalog, films, bucket):
    ls = subprocess.run(["aws", "s3", "ls", f"s3://{bucket}/media/posters/"],
                        capture_output=True, text=True)
    existing = {line.split()[-1] for line in ls.stdout.splitlines() if line.strip()}
    copied = missing = 0
    for slug, f in list(catalog["films"].items()) + list(catalog.get("candidates", {}).items()):
        url = (films.get(slug) or {}).get("posterUrl")
        if not url:
            missing += 1
            continue
        key = poster_key(slug, url)
        if key not in existing:
            data = None
            for u in (bigger(url), url):
                try:
                    req = urllib.request.Request(u, headers={"User-Agent": UA})
                    with urllib.request.urlopen(req, timeout=30) as r:
                        data = r.read()
                    break
                except Exception:
                    continue
            if not data:
                print(f"poster: download failed for {slug}")
                continue
            with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
                tmp.write(data)
            subprocess.run(["aws", "s3", "cp", tmp.name, f"s3://{bucket}/media/posters/{key}",
                            "--content-type", "image/jpeg", "--cache-control",
                            "public, max-age=31536000, immutable", "--only-show-errors"], check=True)
            os.unlink(tmp.name)
            copied += 1
        f["poster"] = f"/media/posters/{key}"
    print(f"posters: {copied} copied, {len(catalog['films']) + len(catalog.get('candidates', {})) - missing} available, {missing} without a poster URL")


def today_kyiv():
    from datetime import datetime, timedelta, timezone
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("Europe/Kyiv")).strftime("%Y-%m-%d")
    except Exception:
        return (datetime.now(timezone.utc) + timedelta(hours=2)).strftime("%Y-%m-%d")


def split_public(catalog, today):
    """Upcoming invitation-only (Intermission) screenings are members-only: the public catalog (served as a static
    file) leaves them out, and films that appear only in them. The full catalog goes into the Lambda package only,
    flagged `private`, and signed-in members get those screenings from GET /me/private-screenings."""
    full = json.loads(json.dumps(catalog))
    for s in full["screenings"]:
        s["private"] = bool(s.get("invitation")) and s["date"] >= today
    public = {k: v for k, v in full.items() if k not in ("screenings", "films")}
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
    try:
        with open(os.path.join(ROOT, "data", "films.json"), encoding="utf-8") as f:
            films = json.load(f)
    except (OSError, ValueError):
        films = {}
    catalog = build(rows, films)
    build_candidates(catalog, load_candidates(os.path.join(ROOT, "data", "candidates.csv")), films)
    if a.bucket:
        sync_posters(catalog, films, a.bucket)
    public, full = split_public(catalog, a.today or today_kyiv())
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(public, f, ensure_ascii=False, separators=(",", ":"))
    with open(a.full_out, "w", encoding="utf-8") as f:
        json.dump(full, f, ensure_ascii=False, separators=(",", ":"))
    enriched = sum(1 for f in catalog["films"].values() if f["source"] == "letterboxd")
    hidden = len(full["screenings"]) - len(public["screenings"])
    print(f"catalog: {len(full['screenings'])} screenings ({hidden} members-only), {len(full['films'])} films, {enriched} enriched")
    return 0


if __name__ == "__main__":
    sys.exit(main())
