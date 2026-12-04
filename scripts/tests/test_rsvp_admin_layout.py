"""Admin -> RSVPs request card layout (2026-12-04 regression: a stored decision note sat in the auto-width status
column, widened it to the whole sentence and squeezed name / contact / member message into a 1-character column).
Renders the REAL row template from web/app.js with the REAL web/styles.css in Chromium at desktop and phone widths,
with a long member message plus a long decision note, and checks every cell keeps a readable width."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = open(os.path.join(ROOT, "web", "app.js"), encoding="utf-8").read()
CSS = os.path.join(ROOT, "web", "styles.css")

ROW = {"sub": "s1", "pid": "p1", "name": "Geoff Example", "internalName": "", "credits": 3, "guest": "", "guestDropped": "",
       "email": "member.with.a.rather.long.address@example.com", "telegram": "some_long_handle", "whatsapp": "+380983950448",
       "note": ("Would love to join but know that there only a few seats, so if it's too full please give my place to someone "
                "new, I completely understand and will come to the next one. ") * 2,
       "decisionNote": "Sorry, I'm going to make room for some new people this weekend, but do hope to have you back soon.",
       "shown": "approved", "at": "2026-12-01T10:00:00Z"}


def row_template():
    m = re.search(r"const rows = d\.requests\.map\(\(r\) => (`<li class=\"ra-req\">.*?</li>`)\)\.join\(\"\"\);", SRC, re.S)
    return m.group(1)


def node_ok():
    if not shutil.which("node"):
        return False
    return subprocess.run(["node", "-e", "require('playwright')"], capture_output=True).returncode == 0


class TemplateTests(unittest.TestCase):
    def test_decision_note_is_not_inside_the_status_cell(self):
        tpl = row_template()
        st = re.search(r'<div class="ra-st">.*?</div>', tpl, re.S).group(0)
        self.assertNotIn("decisionNote", st)
        self.assertIn('class="hint ra-dnote"', tpl)
        css = open(CSS, encoding="utf-8").read()
        self.assertIn("grid-area: dnote", css)
        self.assertEqual(len(re.findall(r'grid-template-areas:[^;]*dnote dnote', css)), 2)  # desktop + phone


@unittest.skipUnless(node_ok(), "node + playwright not available")
class LayoutTests(unittest.TestCase):
    def test_long_message_and_note_keep_columns_readable(self):
        js = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const [tplFile, cssFile, rowJson] = process.argv.slice(2);
const tpl = fs.readFileSync(tplFile, 'utf8');
const r = JSON.parse(rowJson);
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const t = (k) => k === 'rv.approved' ? 'Approved' : k === 'ra.noteSent' ? 'Note sent' : k;
const d = { past: false };
const key = (x) => x.sub;
const adminPic = () => '<span class="avatar avatar-sm"></span>';
const realName = () => '';
const contact = (x) => `<span class="ra-c">${esc(x.email)}</span><span class="ra-c">@${esc(x.telegram)}</span><span class="ra-c">${esc(x.whatsapp)}</span>`;
const actions = () => '<button class="btn btn-small">Decline</button>';
const fmtShort = (s) => s;
const RV_STATUS = { approved: 'badge-ok' };
const html = new Function('r', 'd', 'esc', 't', 'key', 'adminPic', 'realName', 'contact', 'actions', 'fmtShort', 'RV_STATUS', 'return ' + tpl)(
  r, d, esc, t, key, adminPic, realName, contact, actions, fmtShort, RV_STATUS);
(async () => {
  const b = await chromium.launch();
  const out = {};
  for (const w of [1280, 900, 375]) {
    const p = await b.newPage({ viewport: { width: w, height: 900 } });
    await p.setContent(`<style>${fs.readFileSync(cssFile, 'utf8')}</style><main class="wrap"><ul class="ra-list">${html}</ul></main>`);
    out[w] = await p.evaluate(() => {
      const box = (s) => { const e = document.querySelector(s); const q = e.getBoundingClientRect(); return { w: q.width, x: q.x, y: q.y, h: q.height }; };
      return { who: box('.ra-who'), contact: box('.ra-contact'), note: box('.ra-note'), dnote: box('.ra-dnote'), st: box('.ra-st'),
               li: box('.ra-req'), scroll: document.documentElement.scrollWidth, vw: innerWidth };
    });
    await p.close();
  }
  await b.close();
  process.stdout.write(JSON.stringify(out));
})();
"""
        with tempfile.TemporaryDirectory() as tmp:
            sf, tf = os.path.join(tmp, "layout.js"), os.path.join(tmp, "tpl.txt")
            open(sf, "w").write(js)
            open(tf, "w").write(row_template())
            res = subprocess.run(["node", sf, tf, CSS, json.dumps(ROW)], capture_output=True, text=True, timeout=120,
                                 env={**os.environ, "NODE_PATH": subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()})
            self.assertEqual(res.returncode, 0, res.stderr)
            out = json.loads(res.stdout)
        for w, m in out.items():
            with self.subTest(width=w):
                self.assertLessEqual(m["scroll"], m["vw"], "no sideways scroll")
                for cell in ("who", "contact", "note"):
                    self.assertGreater(m[cell]["w"], 120, f"{cell} column collapsed: {m[cell]}")
                # the decision note is its own line under the row, at least as wide as the message column
                self.assertGreaterEqual(m["dnote"]["y"], max(m["who"]["y"] + m["who"]["h"], m["note"]["y"] + m["note"]["h"]) - 1)
                self.assertGreater(m["dnote"]["w"], m["note"]["w"] - 1)
                self.assertLess(m["st"]["w"], 260)


if __name__ == "__main__":
    unittest.main()
