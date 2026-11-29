"""How the silent / bw columns of data/screenings.csv and data/candidates.csv were first filled (2026-11-29), from
knowledge, by year defaults plus explicit lists; UNSURE explains borderline calls. Re-running rewrites both columns for
every row (it would undo hand edits): edit the CSVs directly, or toggle per film in the admin UI (DynamoDB FILMFLAG)."""
import csv, io, sys
# ---- B&W / silent knowledge (film-level). Unsure ones listed in UNSURE with the reason. ----
COLOR_1935_59 = set("""the-adventures-of-robin-hood snow-white-and-the-seven-dwarfs the-wizard-of-oz-1939 gone-with-the-wind pinocchio
fantasia dumbo henry-v-1944 meet-me-in-st-louis black-narcissus the-red-shoes rope an-american-in-paris singin-in-the-rain the-quiet-man
the-african-queen shane gentlemen-prefer-blondes the-band-wagon rear-window seven-brides-for-seven-brothers senso the-barefoot-contessa
a-star-is-born-1954 animal-farm bad-day-at-black-rock the-man-from-laramie all-that-heaven-allows oklahoma rebel-without-a-cause guys-and-dolls
artists-and-models the-ladykillers the-searchers forbidden-planet the-man-who-knew-too-much-1956 night-and-fog high-society bigger-than-life
written-on-the-wind the-ten-commandments-1956 giant gunfight-at-the-ok-corral an-affair-to-remember the-bridge-on-the-river-kwai gigi
dracula-1958 mon-oncle vertigo ride-lonesome rio-bravo black-orpheus ben-hur-1959 floating-weeds mother-india on-the-town
the-court-jester north-by-northwest a-matter-of-life-and-death""".split())
BW_1960_69 = set("""eyes-without-a-face la-dolce-vita breathless le-trou lavventura psycho black-sunday-1960 the-young-one rocco-and-his-brothers
shoot-the-piano-player saturday-night-and-sunday-morning the-housemaid la-notte lola chronicle-of-a-summer viridiana last-year-at-marienbad
through-a-glass-darkly the-exiles the-hustler jules-and-jim la-jetee leclisse the-given-word the-exterminating-angel lolita vivre-sa-vie
the-manchurian-candidate what-ever-happened-to-baby-jane to-kill-a-mockingbird the-house-is-black winter-light 8-half blonde-cobra
flaming-creatures hud the-haunting barren-lives the-cool-world the-servant shock-corridor passenger
dr-strangelove-or-how-i-learned-to-stop-worrying-and-love-the-bomb woman-in-the-dunes black-god-white-devil before-the-revolution
a-hard-days-night the-gospel-according-to-st-matthew onibaba gertrud the-saragossa-manuscript chimes-at-midnight alphaville
the-shop-on-main-street repulsion vinyl faster-pussycat-kill-kill the-golden-thread-1965 masculin-feminin the-war-game seconds
au-hasard-balthazar whos-afraid-of-virginia-woolf the-man-who-had-his-hair-cut-short persona closely-watched-trains andrei-rublev
david-holzmans-diary entranced-earth report the-red-and-the-white marketa-lazarova hour-of-the-wolf high-school
memories-of-underdevelopment shame lucia night-of-the-living-dead faces-1968 the-cow-1969 in-the-year-of-the-pig my-night-at-mauds
the-sorrow-and-the-pity-1969 heaven-and-earth-magic high-and-low the-man-who-shot-liberty-valance cleo-from-5-to-7 the-apartment""".split())
BW_1970 = set("""the-ear the-last-picture-show young-frankenstein eraserhead manhattan raging-bull the-elephant-man killer-of-sheep the-ascent
shes-gotta-have-it down-by-law tetsuo-the-iron-man archangel-1990 the-last-battle schindlers-list clerks dead-man pi man-bites-dog satantango
the-white-ribbon the-artist ida blancanieves-2012 nebraska dawson-city-frozen-time paper-moon stranger-than-paradise wings-of-desire""".split())
SILENT_EXTRA = set("""metropolis napoleon sunrise-a-song-of-two-humans the-crowd the-passion-of-joan-of-arc man-with-a-movie-camera
un-chien-andalou city-lights modern-times the-artist blancanieves-2012 dog-star-man""".split())
NOT_SILENT = {"the-jazz-singer"}
UNSURE = {
 "modern-times": "silent: no spoken dialogue but songs/effects (marked silent)",
 "city-lights": "silent: synchronized score, no dialogue (marked silent)",
 "dog-star-man": "silent: no soundtrack; colour (marked silent, not B&W)",
 "heaven-and-earth-magic": "B&W cut-out animation with soundtrack (marked B&W, not silent)",
 "wings-of-desire": "mostly B&W with colour sequences (marked B&W)",
 "cleo-from-5-to-7": "B&W after a colour opening (marked B&W)",
 "high-and-low": "B&W with one colour shot (marked B&W)",
 "andrei-rublev": "B&W with a colour epilogue (marked B&W)",
 "shes-gotta-have-it": "B&W with one colour scene (marked B&W)",
 "before-the-revolution": "mostly B&W, some colour (marked B&W)",
 "shock-corridor": "B&W with colour dream inserts (marked B&W)",
 "dawson-city-frozen-time": "archival tinted silent footage, sound score (marked B&W, not silent)",
 "a-matter-of-life-and-death": "colour Earth + monochrome 'heaven' (marked colour)",
 "the-wizard-of-oz-1939": "sepia Kansas + colour Oz (marked colour)",
 "night-and-fog": "colour present-day + B&W archive (marked colour)",
 "if": "alternates colour and B&W (marked colour)",
 "daisies": "mixes colour, B&W and tinted (marked colour)",
 "mirror": "mixes colour, B&W and sepia (marked colour)",
 "stalker": "sepia Zone frame + colour (marked colour)",
 "the-asthenic-syndrome": "B&W first part, then colour (marked colour)",
 "happy-together-1997": "mixes B&W and colour (marked colour)",
 "the-blair-witch-project": "B&W 16 mm + colour video (marked colour)",
 "deseret": "B&W and colour (marked colour)",
 "hotel-terminus-the-life-and-times-of-klaus-barbie": "colour interviews + B&W archive (marked colour)",
 "distant-voices-still-lives": "desaturated colour (marked colour)",
 "center-stage-1991": "colour with B&W archive (marked colour)",
 "man-on-wire": "colour with B&W reenactments (marked colour)",
 "sex-in-the-soviet-union": "unknown 2025 documentary (marked colour)",
 "the-phantom-of-the-opera": "B&W with colour sequences (marked B&W, silent)",
 "a-trip-to-the-moon": "B&W; hand-coloured prints exist (marked B&W, silent)",
}
def flags(slug, year):
    y = int(year or 0)
    if y and y <= 1934:
        bw = True
    elif y <= 1959:
        bw = slug not in COLOR_1935_59
    elif y <= 1969:
        bw = slug in BW_1960_69
    else:
        bw = slug in BW_1970
    silent = (slug not in NOT_SILENT) and ((y and y <= 1926) or slug in SILENT_EXTRA)
    return bool(silent), bool(bw)

def rewrite(path, slugcol, yearcol, year_lookup=None):
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    fields = list(rows[0].keys())
    for f in ("silent", "bw"):
        if f not in fields:
            fields.append(f)
    for r in rows:
        y = r.get(yearcol) or (year_lookup or {}).get(r[slugcol], "")
        s, b = flags(r[slugcol], y)
        r["silent"], r["bw"] = ("1" if s else ""), ("1" if b else "")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader(); w.writerows(rows)
    return rows

if __name__ == "__main__":
    s = rewrite("data/screenings.csv", "letterboxd_slug", "year")
    c = rewrite("data/candidates.csv", "letterboxd_slug", "year")
    allslugs = {r["letterboxd_slug"] for r in s} | {r["letterboxd_slug"] for r in c}
    for k in list(BW_1960_69 | BW_1970 | COLOR_1935_59 | SILENT_EXTRA | set(UNSURE)):
        if k not in allslugs:
            print("unknown slug in lists:", k)
    def cnt(rows, f): return len({r["letterboxd_slug"] for r in rows if r[f]})
    print("screenings: silent", cnt(s, "silent"), "bw", cnt(s, "bw"), "| candidates: silent", cnt(c, "silent"), "bw", cnt(c, "bw"))
    print("screened B&W:", sorted({r["letterboxd_slug"] for r in s if r["bw"]}))
