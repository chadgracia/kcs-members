#!/usr/bin/env python3
"""Enrich data/films.json from Letterboxd film pages (runs in GitHub Actions).

For each unique letterboxd_slug in data/screenings.csv: GET https://letterboxd.com/film/{slug}/
(browser-like UA, 1 request/sec) and parse rating, poster, title/year, synopsis, tagline,
runtime, cast (top 10), key crew (max 4 per role), countries, languages, studios, genres.

A film whose fetch fails keeps its previous entry. Writes data/films.json only if the content
changed. Prints a summary line `ENRICH: ok=N failed=N blocked=N` (blocked = 403/challenge page).
Requires beautifulsoup4.
"""
import csv
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(ROOT, "data", "screenings.csv")
CANDIDATES_PATH = os.path.join(ROOT, "data", "candidates.csv")
OUT_PATH = os.path.join(ROOT, "data", "films.json")

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
CREW_ROLES = ("director", "writer", "cinematography", "editor", "composer", "producer")
MAX_CAST = 10
MAX_PER_ROLE = 4


class Blocked(Exception):
    pass


def fetch(slug):
    req = urllib.request.Request(
        f"https://letterboxd.com/film/{slug}/",
        headers={"User-Agent": UA, "Accept": "text/html,application/xhtml+xml",
                 "Accept-Language": "en-US,en;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            html = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code in (403, 429, 503):
            raise Blocked(f"HTTP {e.code}")
        raise
    if "Just a moment..." in html[:5000] or "cf-challenge" in html[:20000]:
        raise Blocked("challenge page")
    return html


def _slug_from_href(href, prefix):
    m = re.match(rf"^/{prefix}/([^/]+)/", href or "")
    return m.group(1) if m else None


def _text(el):
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip() if el else ""


def parse(html, slug):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "html.parser")
    film = {"slug": slug}

    for s in soup.find_all("script", type="application/ld+json"):
        raw = re.sub(r"/\*.*?\*/", "", s.string or "", flags=re.S).strip()
        try:
            ld = json.loads(raw)
        except ValueError:
            continue
        agg = ld.get("aggregateRating") or {}
        if agg.get("ratingValue") is not None:
            film["rating"] = round(float(agg["ratingValue"]), 2)
        if agg.get("ratingCount") is not None:
            film["ratingCount"] = int(agg["ratingCount"])
        if ld.get("image"):
            film["posterUrl"] = ld["image"]
        break

    og_title = soup.find("meta", property="og:title")
    if og_title and og_title.get("content"):
        m = re.match(r"^(.*)\s+\((\d{4})\)\s*$", og_title["content"].strip())
        if m:
            film["title"], film["year"] = m.group(1).strip(), int(m.group(2))
        else:
            film["title"] = og_title["content"].strip()
    og_desc = soup.find("meta", property="og:description")
    if og_desc and og_desc.get("content"):
        film["synopsis"] = og_desc["content"].strip()
    tagline = soup.select_one(".tagline")
    if tagline:
        film["tagline"] = _text(tagline)
    footer = soup.select_one("p.text-footer")
    if footer:
        m = re.search(r"(\d+)\s*(?:&nbsp;|\s)*mins?", footer.get_text(" "))
        if m:
            film["runtime"] = int(m.group(1))

    cast = []
    for a in soup.select('#tab-panel-cast a[href^="/actor/"]'):
        s = _slug_from_href(a.get("href"), "actor")
        if not s or any(c["s"] == s for c in cast):
            continue
        cast.append({"n": _text(a), "s": s, "c": (a.get("title") or "").strip()})
        if len(cast) >= MAX_CAST:
            break
    if cast:
        film["cast"] = cast

    crew = {}
    for a in soup.select("#tab-panel-crew a[href]"):
        m = re.match(r"^/([a-z-]+)/([^/]+)/$", a.get("href") or "")
        if not m or m.group(1) not in CREW_ROLES:
            continue
        role, s = m.groups()
        lst = crew.setdefault(role, [])
        if len(lst) < MAX_PER_ROLE and not any(p["s"] == s for p in lst):
            lst.append({"n": _text(a), "s": s})
    if crew:
        film["crew"] = crew

    for key, pattern in (("countries", r"^/films/country/([^/]+)/"),
                         ("languages", r"^/films/language/([^/]+)/"),
                         ("studios", r"^/studio/([^/]+)/")):
        vals = []
        for a in soup.select("#tab-panel-details a[href]"):
            m = re.match(pattern, a.get("href") or "")
            if m and not any(v["s"] == m.group(1) for v in vals):
                vals.append({"n": _text(a), "s": m.group(1)})
        if vals:
            film[key] = vals

    genres = []
    for a in soup.select('#tab-panel-genres a[href^="/films/genre/"]'):
        m = re.match(r"^/films/genre/([^/]+)/", a.get("href") or "")
        if m and not any(g["s"] == m.group(1) for g in genres):
            genres.append({"n": _text(a), "s": m.group(1)})
    if genres:
        film["genres"] = genres

    film["source"] = "letterboxd"
    return film


OVERRIDES_PATH = os.path.join(ROOT, "data", "candidate_overrides.json")  # generated in CI from DynamoDB (admin adds)


def wanted_slugs():
    """(screened, candidates): screened films are refreshed every full run; candidate films are fetched once and
    cached in films.json (later runs only fetch new slugs)."""
    def read(path):
        out = []
        try:
            with open(path, encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    s = (row.get("letterboxd_slug") or "").strip()
                    if s and s not in out:
                        out.append(s)
        except OSError:
            pass
        return out
    screened = read(CSV_PATH)
    cands = [s for s in read(CANDIDATES_PATH) if s not in screened]
    try:
        with open(OVERRIDES_PATH, encoding="utf-8") as f:
            for s, o in json.load(f).items():
                if o.get("added") and s not in screened and s not in cands:
                    cands.append(s)
    except (OSError, ValueError):
        pass
    return screened, cands


def main():
    new_only = "--new-only" in sys.argv
    try:
        with open(OUT_PATH, encoding="utf-8") as f:
            old = json.load(f)
    except (OSError, ValueError):
        old = {}
    screened, cands = wanted_slugs()
    # full run: refresh screened films + fetch uncached candidates; --new-only (deploy): only slugs not cached yet
    slugs = list(dict.fromkeys(([] if new_only else screened) + [s for s in screened + cands if s not in old]))
    if new_only:
        slugs = slugs[:30]  # deploy-time top-up (admin-added films); the weekly/manual enrich run does the bulk
    print(f"ENRICH: {len(slugs)} to fetch ({len(screened)} screened, {len(cands)} candidates, {len(old)} cached)")

    new, ok, failed, blocked = dict(old), 0, [], []  # keep every cached entry; overwrite what we refetch
    for i, slug in enumerate(slugs):
        if i:
            time.sleep(1.0)  # ~1 request/second
        try:
            film = parse(fetch(slug), slug)
            if not film.get("year") or not film.get("title"):
                raise ValueError("page parsed without title/year")
            new[slug] = film
            ok += 1
        except Blocked as e:
            blocked.append(f"{slug} ({e})")
            if len(blocked) >= 3 and ok == 0 or len(blocked) >= 10:
                print("ENRICH: Letterboxd is blocking this runner; stopping early (progress so far is kept).")
                break
            time.sleep(20)
        except Exception as e:  # keep the previous entry
            failed.append(f"{slug} ({type(e).__name__}: {e})")
        if ok and ok % 50 == 0:
            print(f"ENRICH: {ok} fetched...", flush=True)
            with open(OUT_PATH, "w", encoding="utf-8") as f:  # checkpoint: a killed run keeps its progress
                f.write(json.dumps(new, ensure_ascii=False, indent=1, sort_keys=True) + "\n")

    print(f"ENRICH: ok={ok} failed={len(failed)} blocked={len(blocked)} of {len(slugs)}")
    for line in failed + blocked:
        print("  -", line)
    out = json.dumps(new, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    prev = json.dumps(old, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    if out != prev and new:
        with open(OUT_PATH, "w", encoding="utf-8") as f:
            f.write(out)
        print("ENRICH: data/films.json updated")
    else:
        print("ENRICH: no change")
    return 0


if __name__ == "__main__":
    sys.exit(main())
