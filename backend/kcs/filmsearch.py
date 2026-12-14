"""Film title search for "Suggest a film" (Chad 2026-12-14): Wikidata, the free database behind Wikipedia, which stores
each film's Letterboxd ID (property P6127). No account or key. Three small calls to www.wikidata.org per search
(wbsearchentities -> wbgetentities for the films -> wbgetentities for director names), cached 10 min per container.
Also resolves boxd.it short links (the Letterboxd phone app's Share link) to the letterboxd.com film slug."""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://www.wikidata.org/w/api.php"
UA = "KCSMembers/1.0 (https://members.kyivcinemasociety.org)"
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,120}$")
_cache = {}


def _get(params, timeout=5):
    url = API + "?" + urllib.parse.urlencode({**params, "format": "json"})
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read(2_000_000).decode("utf-8"))


def _val(ent, prop):
    for c in (ent.get("claims") or {}).get(prop) or []:
        v = ((c.get("mainsnak") or {}).get("datavalue") or {}).get("value")
        if v is not None:
            return v
    return None


def _label(ent, langs):
    labels = ent.get("labels") or {}
    for lg in langs:
        if labels.get(lg, {}).get("value"):
            return labels[lg]["value"]
    return ""


def split_year(q):
    """'Scrooge 1951' / 'Scrooge (1951)' -> ('Scrooge', 1951)."""
    m = re.match(r"^(.*?)[\s(]+((?:18|19|20)\d\d)\)?\s*$", q)
    return (m.group(1).strip(), int(m.group(2))) if m and m.group(1).strip() else (q, None)


def search(q, limit=8):
    """[{slug, title, year, director, qid}] for films whose Wikidata item has a Letterboxd ID. Raises on network errors."""
    q = re.sub(r"\s+", " ", str(q or "")).strip()[:100]
    text, want_year = split_year(q)
    key = q.lower()
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < 600:
        return hit[1]
    cyr = bool(re.search(r"[Ѐ-ӿ]", text))
    tries = ["uk", "ru"] if cyr else ["en"]
    out = []
    for lang in tries:
        found = _get({"action": "wbsearchentities", "search": text, "language": lang, "uselang": lang, "type": "item", "limit": 20})
        ids = [x["id"] for x in found.get("search") or [] if x.get("id")]
        if not ids:
            continue
        langs = ["en", lang] if lang != "en" else ["en"]
        ents = _get({"action": "wbgetentities", "ids": "|".join(ids), "props": "labels|claims", "languages": "|".join(dict.fromkeys(langs + ["uk"]))}).get("entities") or {}
        films = []
        for i in ids:
            e = ents.get(i) or {}
            slug = _val(e, "P6127")
            if not isinstance(slug, str) or not SLUG.match(slug):
                continue
            date = _val(e, "P577")
            year = int(date["time"][1:5]) if isinstance(date, dict) and re.match(r"^\+\d{4}", date.get("time", "")) else None
            d = _val(e, "P57")
            films.append({"slug": slug, "title": _label(e, langs) or slug, "titleUk": _label(e, ["uk"]), "year": year,
                          "dirId": d.get("id") if isinstance(d, dict) else None, "qid": i})
        dir_ids = sorted({f["dirId"] for f in films if f["dirId"]})
        names = {}
        if dir_ids:
            de = _get({"action": "wbgetentities", "ids": "|".join(dir_ids[:50]), "props": "labels", "languages": "|".join(dict.fromkeys(langs + ["uk"]))}).get("entities") or {}
            names = {k: _label(v, langs) for k, v in de.items()}
        seen = set()
        for f in films:
            if f["slug"] in seen:
                continue
            seen.add(f["slug"])
            out.append({"slug": f["slug"], "title": f["title"], "titleUk": f["titleUk"] if f["titleUk"] != f["title"] else "",
                        "year": f["year"], "director": names.get(f["dirId"], ""), "qid": f["qid"]})
        if out:
            break
    if want_year:
        out.sort(key=lambda f: f["year"] != want_year)
    out = out[:limit]
    _cache[key] = (time.monotonic(), out)
    if len(_cache) > 500:
        _cache.clear()
    return out


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **kw):
        return None


BOXD = re.compile(r"^(?:https?://)?boxd\.it/([A-Za-z0-9]{2,12})/?(?:[?#].*)?$")


def resolve_boxd(url):
    """boxd.it/<code> -> letterboxd.com film slug (reads the redirect, doesn't follow it). None if it can't."""
    m = BOXD.match(str(url or "").strip())
    if not m:
        return None
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        opener.open(urllib.request.Request(f"https://boxd.it/{m.group(1)}", method="HEAD", headers={"User-Agent": UA}), timeout=5)
        return None
    except urllib.error.HTTPError as e:
        loc = e.headers.get("Location", "") if e.code in (301, 302, 303, 307, 308) else ""
    except Exception as e:
        print(f"boxd.it lookup failed: {type(e).__name__}")
        return None
    m2 = re.search(r"letterboxd\.com/(?:[^/]+/)?film/([a-z0-9][a-z0-9-]{0,120})/?", loc, re.I)
    return m2.group(1).lower() if m2 else None
