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
            "reserveUrl": r.get("reserve_url") or DEFAULT_RESERVE,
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
    return {"films": out, "screenings": screenings, "defaultReserveUrl": DEFAULT_RESERVE}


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
    for slug, f in catalog["films"].items():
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
    print(f"posters: {copied} copied, {len(catalog['films']) - missing} available, {missing} without a poster URL")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bucket")
    ap.add_argument("--out", default=os.path.join(ROOT, "web", "catalog.json"))
    a = ap.parse_args()
    rows = load_rows(os.path.join(ROOT, "data", "screenings.csv"))
    try:
        with open(os.path.join(ROOT, "data", "films.json"), encoding="utf-8") as f:
            films = json.load(f)
    except (OSError, ValueError):
        films = {}
    catalog = build(rows, films)
    if a.bucket:
        sync_posters(catalog, films, a.bucket)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, separators=(",", ":"))
    enriched = sum(1 for f in catalog["films"].values() if f["source"] == "letterboxd")
    print(f"catalog: {len(catalog['screenings'])} screenings, {len(catalog['films'])} films, {enriched} enriched")
    return 0


if __name__ == "__main__":
    sys.exit(main())
