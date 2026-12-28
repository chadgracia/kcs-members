"""Contact sheet of the current posters of upcoming public screenings, to check them for email (data/email_posters.json).
Prints "<slug> <poster id>" for each; writes sheet.jpg. Runs on GitHub (workflow ops-poster-sheet.yml). ALL=1 = private ones too."""
import csv, io, json, os, sys
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import build_catalog as bc  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

films = json.load(open(os.path.join(bc.ROOT, "data", "films.json"), encoding="utf-8"))
films = films.get("films") or films
rows = [r for r in csv.DictReader(open(os.path.join(bc.ROOT, "data", "screenings.csv"), encoding="utf-8")) if r["date"] >= date.today().isoformat()]
slugs = list(dict.fromkeys(r["letterboxd_slug"] for r in rows if os.environ.get("ALL") or (r.get("event") or "") not in ("intermission", "special")))
W, H, COLS = 300, 450, 5
sheet = Image.new("RGB", (W * COLS, (H + 24) * -(-len(slugs) // COLS)), "white")
for i, s in enumerate(slugs):
    url = (films.get(s) or {}).get("posterUrl")
    data = open(os.path.join(bc.ROOT, "web", "posters", s + ".jpg"), "rb").read() if bc.poster_override(s) else bc._download(url) if url else None
    print("poster", s, bc.poster_id(s, url) or "(none)", "" if data else "NO IMAGE")
    x, y = i % COLS * W, i // COLS * (H + 24)
    ImageDraw.Draw(sheet).text((x + 4, y + 6), s, fill="black")
    if data:
        sheet.paste(Image.open(io.BytesIO(data)).convert("RGB").resize((W - 6, H - 4)), (x, y + 22))
sheet.save("sheet.jpg", quality=85)
if os.environ.get("SHEET_B64"):  # also in the log, where artifacts can't be downloaded
    import base64
    small = sheet.resize((sheet.width * 3 // 4, sheet.height * 3 // 4))
    b = io.BytesIO(); small.save(b, "JPEG", quality=70)
    t = base64.b64encode(b.getvalue()).decode()
    print("\n".join("B64 " + t[i:i + 4000] for i in range(0, len(t), 4000)))
