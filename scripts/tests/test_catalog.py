import json
import os
import sys
import unittest
import unittest.mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import build_catalog as bc  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.rows = bc.load_rows(os.path.join(ROOT, "data", "screenings.csv"))

    def test_csv_shape(self):
        self.assertEqual(len(self.rows), 89)
        self.assertEqual(self.rows[0]["date"], "2024-08-14")
        self.assertEqual(self.rows[-1]["date"], "2027-10-27")

    def test_slugify(self):
        self.assertEqual(bc.slugify("Akira Kurosawa"), "akira-kurosawa")
        self.assertEqual(bc.slugify("Miloš Forman"), "milos-forman")
        self.assertEqual(bc.slugify("Jūzō Itami"), "juzo-itami")
        self.assertEqual(bc.slugify("Wong Kar-Wai"), "wong-kar-wai")

    def test_csv_fallback(self):
        c = bc.build(self.rows, {})
        self.assertEqual(len(c["screenings"]), 89)  # + My Dinner with Andre 2027-01-03 (2027-01-02); + The Breakfast Club double feature 2027-05-16 (2026-12-29); + The Gold Rush 2026-12-31 (2026-12-29); + Unforgiven 2027-03-31 (2026-12-23); +4 on 2026-12-17 (Lawrence of Arabia, Kind Hearts and Coronets, Fitzcarraldo, Burden of Dreams); Oct 2027 1927 month: 3 new rows + Metropolis moved, Ghost in the Shell on 2027-01-20; 2024-08-14 sex, lies added 2026-12-15; Dog Day Afternoon 2026-09-23 never screened (removed)
        self.assertEqual(len(c["films"]), 85)  # + My Dinner with Andre (2027-01-02); + The Breakfast Club (2026-12-29); + The Gold Rush (2026-12-29); + Unforgiven (2026-12-23); + Lawrence of Arabia, Kind Hearts and Coronets, Fitzcarraldo, Burden of Dreams (2026-12-17); + Ghost in the Shell, The Jazz Singer, Sunrise, The General (Dec 2026 scheduling); + A Woman Under the Influence (2026-12-15); Il Sorpasso (2026-07-15) cancelled; Dog Day Afternoon never screened
        self.assertNotIn("il-sorpasso", c["films"])
        zub = [s["id"] for s in c["screenings"] if s["event"] == "countryside"]
        self.assertEqual(zub, ["2025-05-24_cinema-paradiso", "2025-09-06_ghostbusters", "2025-09-13_the-russian-woodpecker",
                               "2025-11-01_casablanca", "2025-12-25_its-a-wonderful-life", "2026-04-25_the-blues-brothers",
                               "2026-07-18_coco-2017"])
        self.assertTrue(all(s["venue"] == "Zubyria Theater, Litochki" for s in c["screenings"] if s["event"] == "countryside"))
        gd = [s for s in c["screenings"] if s["slug"] == "groundhog-day"][0]
        self.assertTrue(gd["special"])
        self.assertEqual({s["venue"] for s in c["screenings"] if s["date"] == "2025-11-29"}, {"Budynok Kino"})
        by = {s["id"]: s["venue"] for s in c["screenings"]}
        self.assertEqual(by["2026-12-23_its-a-wonderful-life"], "Kino42")  # blank = Kino42 for ordinary public screenings
        self.assertEqual({s["venue"] for s in c["screenings"] if s["event"] == "special"}, {""})
        self.assertFalse([s["id"] for s in c["screenings"] if s["event"] == "intermission" and "Kino42" in s["venue"]])
        pt = c["films"]["paris-texas"]
        self.assertEqual(pt["rating"], 4.36)
        self.assertEqual(pt["decade"], "1980s")
        self.assertEqual(pt["crew"]["director"], [{"n": "Wim Wenders", "s": "wim-wenders"}])
        kuro = [f for f in c["films"].values() if any(d["s"] == "akira-kurosawa" for d in f["crew"]["director"])]
        self.assertEqual(len(kuro), 4)
        cj = c["films"]["the-court-jester"]["crew"]["director"]
        self.assertEqual([d["s"] for d in cj], ["norman-panama", "melvin-frank"])
        self.assertNotIn("rating", c["films"]["sex-lies-and-videotape"])
        self.assertEqual(c["screenings"][-1]["reserveUrl"], bc.DEFAULT_RESERVE)

    def test_enriched_wins_and_keeps_csv_director(self):
        films = {"paris-texas": {"rating": 4.4, "ratingCount": 1000, "year": 1984,
                                 "posterUrl": "https://x/p.jpg", "crew": {"writer": [{"n": "Sam Shepard", "s": "sam-shepard"}]},
                                 "source": "letterboxd"}}
        f = bc.build(self.rows, films)["films"]["paris-texas"]
        self.assertEqual(f["rating"], 4.4)
        self.assertEqual(f["source"], "letterboxd")
        self.assertEqual(f["crew"]["director"][0]["s"], "wim-wenders")
        self.assertEqual(f["crew"]["writer"][0]["s"], "sam-shepard")
        self.assertNotIn("posterUrl", f)

    def test_intermission_public_without_host_or_address(self):
        public, full = bc.split_public(bc.build(self.rows, {}), "2026-11-28")
        ids = [s["id"] for s in public["screenings"]]
        for sid in ("2026-11-22_roman-holiday", "2026-11-29_a-matter-of-life-and-death", "2026-12-06_sleuth"):
            self.assertIn(sid, ids)
        self.assertIn("sleuth", public["films"])
        self.assertFalse(any("private" in s for s in public["screenings"]))
        # only upcoming invite-only screenings are private (Christmas and New Year's Eve 2026), and they never reach the public file
        self.assertEqual([s["id"] for s in full["screenings"] if s["private"]], ["2026-12-25_the-thin-man", "2026-12-31_the-gold-rush"])
        self.assertNotIn("2026-12-25_the-thin-man", ids)
        self.assertNotIn("the-thin-man", public["films"])
        later, _ = bc.split_public(bc.build(self.rows, {}), "2026-12-26")
        self.assertIn("2026-12-25_the-thin-man", [s["id"] for s in later["screenings"]])  # joins the archive after the date
        sl = [s for s in public["screenings"] if s["slug"] == "sleuth"][0]
        self.assertEqual((sl["invitation"], sl["reserveUrl"], sl["venue"], sl["note"]), (True, "", "Private screening", ""))

    def test_silent_and_bw_flags(self):
        cat = bc.build(self.rows, {})
        self.assertTrue(cat["films"]["casablanca"]["bw"])
        self.assertFalse(cat["films"]["casablanca"].get("silent", False))
        self.assertFalse(cat["films"]["blade-runner"].get("bw", False))
        bc.build_candidates(cat, bc.load_candidates(os.path.join(ROOT, "data", "candidates.csv")), {})
        c = cat["candidates"]
        self.assertTrue(c["the-cabinet-of-dr-caligari-1920"]["silent"] and c["the-cabinet-of-dr-caligari-1920"]["bw"])
        self.assertNotIn("metropolis", c)  # scheduled (2027-10-27): left Future Films
        self.assertTrue(cat["films"]["metropolis"]["silent"] and cat["films"]["metropolis"]["bw"])
        self.assertTrue(c["the-artist"]["silent"] and c["the-artist"]["bw"])
        self.assertFalse(cat["films"]["the-jazz-singer"].get("silent", False))  # scheduled 2027-10-06 (part-talkie)
        self.assertNotIn("sunrise-a-song-of-two-humans", c)
        self.assertFalse(c["vertigo"].get("bw", False))
        self.assertTrue(c["schindlers-list"]["bw"])
        self.assertEqual(sum(1 for f in c.values() if f.get("silent")), 29)  # The Gold Rush, Metropolis, Sunrise, The General are now scheduled

    def test_screened_twice(self):
        c = bc.build(self.rows, {})
        dates = [s["date"] for s in c["screenings"] if s["slug"] == "casablanca"]
        self.assertEqual(dates, ["2025-01-22", "2025-11-01", "2026-12-13"])  # + annual Intermission Casablanca
        lotr = [s for s in c["screenings"] if s["date"] == "2025-11-29"]
        self.assertEqual(len(lotr), 3)

    def test_bigger_poster(self):
        u = "https://a.ltrbxd.com/resized/film-poster/5/1/paris-texas-0-230-0-345-crop.jpg?v=1"
        self.assertIn("-0-500-0-750-crop", bc.bigger(u))


class ParserTests(unittest.TestCase):
    def test_parse_fixture(self):
        try:
            import bs4  # noqa: F401
        except ImportError:
            self.skipTest("beautifulsoup4 not installed")
        import enrich_letterboxd as el
        html = """<html><head>
<meta property="og:title" content="Paris, Texas (1984)">
<meta property="og:description" content="A drifter walks out of the desert.">
<script type="application/ld+json">
/* <![CDATA[ */
{"image":"https://a.ltrbxd.com/p-0-230-0-345-crop.jpg","aggregateRating":{"ratingValue":4.36,"ratingCount":250000}}
/* ]]> */
</script></head><body>
<h4 class="tagline">A place for us.</h4>
<p class="text-footer">145&nbsp;mins &nbsp; More at IMDb</p>
<div id="tab-panel-cast"><a href="/actor/harry-dean-stanton/" title="Travis Henderson">Harry Dean Stanton</a>
<a href="/actor/nastassja-kinski/" title="Jane Henderson">Nastassja Kinski</a></div>
<div id="tab-panel-crew"><a href="/director/wim-wenders/">Wim Wenders</a><a href="/writer/sam-shepard/">Sam Shepard</a>
<a href="/cinematography/robby-muller/">Robby Müller</a><a href="/composer/ry-cooder/">Ry Cooder</a><a href="/casting/x/">X</a></div>
<div id="tab-panel-details"><a href="/studio/road-movies/">Road Movies</a><a href="/films/country/germany/">Germany</a>
<a href="/films/language/english/">English</a></div>
<div id="tab-panel-genres"><a href="/films/genre/drama/">Drama</a></div>
</body></html>"""
        f = el.parse(html, "paris-texas")
        self.assertEqual((f["title"], f["year"]), ("Paris, Texas", 1984))
        self.assertEqual((f["rating"], f["ratingCount"], f["runtime"]), (4.36, 250000, 145))
        self.assertEqual(f["cast"][0], {"n": "Harry Dean Stanton", "s": "harry-dean-stanton", "c": "Travis Henderson"})
        self.assertEqual(sorted(f["crew"]), ["cinematography", "composer", "director", "writer"])
        self.assertEqual(f["countries"], [{"n": "Germany", "s": "germany"}])
        self.assertEqual(f["genres"][0]["s"], "drama")
        self.assertEqual(f["tagline"], "A place for us.")
        self.assertTrue(f["posterUrl"].startswith("https://a.ltrbxd.com/"))
        json.dumps(f)


if __name__ == "__main__":
    unittest.main()


class EmailPosterTests(unittest.TestCase):
    """Never email a racy or disturbing poster: only checked pictures, or our own email version."""
    def test_only_checked_pictures(self):
        import json, os
        url = "https://a.ltrbxd.com/resized/film-poster/x-0-600-0-900-crop.jpg?v=1"
        films = {s: {"posterUrl": url} for s in ("ghost-in-the-shell", "persona", "new-film")}
        films["metropolis"] = json.load(open(os.path.join(bc.ROOT, "data", "films.json"), encoding="utf-8"))
        films["metropolis"] = (films["metropolis"].get("films") or films["metropolis"])["metropolis"]
        cat = {"films": {s: {"poster": f"/media/posters/{s}.jpg", "emailPoster": "stale"} for s in films}}
        with open(os.path.join(bc.ROOT, "data", "email_posters.json"), encoding="utf-8") as f:
            checked = json.load(f)
        checked["metropolis"] = bc.poster_id("metropolis", films["metropolis"]["posterUrl"])
        with unittest.mock.patch("json.load", return_value=checked):
            bc.email_posters(cat, films)
        got = {s: f.get("emailPoster") for s, f in cat["films"].items()}
        self.assertEqual(got, {"ghost-in-the-shell": "/posters/email/ghost-in-the-shell.jpg",  # our own version
                               "persona": None,      # checked once, but the picture has changed since
                               "new-film": None,     # never checked
                               "metropolis": "/media/posters/metropolis.jpg"})


class PosterOverrideTests(unittest.TestCase):
    def test_own_poster_wins(self):
        import build_catalog
        self.assertEqual(build_catalog.poster_override("casablanca"), "/posters/casablanca.jpg")
        self.assertEqual(build_catalog.poster_override("no-such-film"), "")


class FilmTextTests(unittest.TestCase):
    def test_our_wording_wins_and_empty_removes(self):
        import json as _json
        import tempfile as _tf
        cat = {"films": {"a": {"tagline": "Lurid.", "synopsis": "Wrong."}, "b": {"tagline": "Keep"}}, "candidates": {}}
        with _tf.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            _json.dump({"_note": "x", "a": {"tagline": "", "synopsis": "Right."}}, f)
        bc.apply_film_text(cat, f.name)
        self.assertEqual(cat["films"]["a"], {"synopsis": "Right."})
        self.assertEqual(cat["films"]["b"], {"tagline": "Keep"})

    def test_repo_file_is_valid(self):
        import json as _json
        d = _json.load(open(os.path.join(ROOT, "data", "film_text.json"), encoding="utf-8"))
        for slug, o in d.items():
            if not slug.startswith("_"):
                self.assertLessEqual(len(o.get("tagline", "")), 160, slug)
                self.assertLessEqual(len(o.get("synopsis", "")), 320, slug)
                if o.get("contentNote"):  # one short line above the ticket button, both languages
                    for k in ("en", "uk"):
                        self.assertTrue(0 < len(o["contentNote"][k]) <= 120, (slug, k))
