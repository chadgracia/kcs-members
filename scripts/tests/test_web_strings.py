"""web/app.js string helper: placeholders are filled everywhere they appear (2026-12-03: the admin recap email help
showed a literal "{y}" because t() replaced only the first occurrence)."""
import json
import os
import re
import shutil
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = open(os.path.join(ROOT, "web", "app.js"), encoding="utf-8").read()


def string(key, nth=0):
    return json.loads(re.findall(r'"%s": ("(?:[^"\\]|\\.)*")' % re.escape(key), SRC)[nth])


@unittest.skipUnless(shutil.which("node"), "node not installed")
class TStringTests(unittest.TestCase):
    def run_t(self, key, vars_):
        fn = re.search(r"  const t = \(k, vars\) => \{.*?\n  \};", SRC, re.S).group(0)
        js = (f"const lang='en'; const STR={{en:{{{json.dumps(key)}:{json.dumps(string(key))}}}, "
              f"uk:{{{json.dumps(key)}:{json.dumps(string(key, 1))}}}}};\n{fn}\n"
              f"process.stdout.write(JSON.stringify([t({json.dumps(key)}, {json.dumps(vars_)})]));")
        return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)[0]

    def test_every_placeholder_occurrence_is_filled(self):
        out = self.run_t("rcm.help", {"y": 2026})
        self.assertNotIn("{y}", out)
        self.assertEqual(out.count("2026"), 2)

    def test_no_recap_public_checkbox(self):
        self.assertNotIn('id="rc-pub"', SRC)
        self.assertIn('id="rc-share"', SRC)
        self.assertEqual(string("rc.copied"), "Link copied.")


class RecapEntryPointTests(unittest.TestCase):
    def test_member_pages_2026_12_24(self):
        # every string key exists in both languages for the new keys; suggest box without a form must not break the page
        for k in ("nd.rate", "nd.line", "nd.talk", "nd.heart", "pt.tickets", "nav.films", "cal.more", "rate.line"):
            self.assertTrue(string(k) and string(k, 1), k)
        self.assertIn('if (!document.getElementById("fss")) return;', SRC)
        self.assertNotIn("on the main site", SRC)
        # Home and Calendar must build their lists with upcoming() (private screenings: VIPs and people already coming only)
        for view in ("home", "calendar"):
            body = SRC[SRC.index(f"    async {view}() {{"):][:900]
            self.assertIn("upcoming(c, today)", body)

    def test_home_card_and_profile_links(self):
        self.assertIn("${recapCard()}", SRC)
        self.assertIn('${recapLinks()}`;', SRC)
        for k in ("rcc.title", "rcc.btn", "rcc.profile", "rcc.count"):
            self.assertTrue(string(k) and string(k, 1) and string(k) != string(k, 1), k)  # EN and UK
        self.assertEqual(string("rcc.btn"), "See your year →")


class ClubEmailsTests(unittest.TestCase):
    """Club emails are part of membership (Chad 2026-12-12): no opt-in checkboxes, one switch, a pop-up gate."""
    def test_one_switch_no_checkboxes(self):
        self.assertEqual(SRC.count('name="newsletter" checked'), 0)  # no newsletter boxes on sign-up or the ticket step
        self.assertNotIn('name="newsEmails"', SRC)  # merged into the one switch
        self.assertIn('name="clubEmails"', SRC)
        for k in ("club.join", "club.switch", "club.gateTitle", "club.gateText", "club.gateBtn", "club.blocked", "club.offConfirm"):
            self.assertTrue(string(k) and string(k, 1) and string(k, 1) != string(k), k)  # EN + UK
        self.assertIn("leave", string("nlu.ask").lower() + string("nlu.btn").lower())  # unsubscribe = leaving the club
        self.assertEqual(SRC.count("if (!(await clubCheck()))"), 4)  # seat request, +1 join, checkout, waiting list
        self.assertIn('"newsletter"]', SRC)  # Admin -> Newsletter tab


class AdminShellTests(unittest.TestCase):
    def test_every_tab_has_a_page_and_strings(self):
        block = re.search(r"const ADM_TABS = (\[\[.*?\]\]\]);", SRC, re.S).group(1)
        for tab in [x for x in re.findall(r'"([a-z.]+)"', block) if not x.startswith("adm.g.")]:
            self.assertRegex(SRC, r"\n    async %s\(box\)" % tab)
            for k in ("adm.tab." + tab, "adm.d." + tab):
                self.assertTrue(string(k) and string(k, 1), k)

    def test_an_abandoned_page_cannot_replace_the_new_one(self):
        self.assertIn("if (g !== GEN) return;", SRC)
        self.assertIn("return bound && g !== GEN ? never() : r;", SRC)
        self.assertIn('if (method !== "GET") return apiCall(method, path, body);', SRC)  # writes are never repeated


class NameBoxTests(unittest.TestCase):
    def test_blocking_name_prompt(self):
        self.assertIn('if (needsName()) { namePrompt(); applyStatic(); return; }', SRC)  # nothing else renders
        self.assertNotIn('id="dnl"', SRC)  # no "Not now"
        self.assertIn('href="/signout" data-link>${esc(t("nav.signout"))}</a></div><div id="dnm"', SRC)  # sign out still works
        self.assertTrue(string("dn.block") and string("dn.block", 1) != string("dn.block"))


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(shutil.which("node"), "node not installed")
class DiscussionLinkifyTests(unittest.TestCase):
    """Discussion posts are plain text: everything escaped, only http(s) URLs become links (no javascript: links)."""
    def linkify(self, text):
        esc = re.search(r"  const esc = .*?;\n", SRC).group(0)
        fn = re.search(r"  function linkify\(text\) \{.*?\n  \}\n", SRC, re.S).group(0)
        js = f"{esc}{fn}process.stdout.write(JSON.stringify(linkify({json.dumps(text)})));"
        return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)

    def test_escapes_and_links(self):
        out = self.linkify('<script>alert(1)</script> see https://example.com/a?b=1&c=2. and javascript:alert(1) "x"')
        self.assertNotIn("<script>", out)
        self.assertIn("&lt;script&gt;", out)
        self.assertIn('<a href="https://example.com/a?b=1&amp;c=2" target="_blank" rel="noopener nofollow ugc">', out)
        self.assertIn("</a>.", out)  # trailing punctuation stays outside the link
        self.assertNotIn('href="javascript', out)
        self.assertEqual(out.count("<a "), 1)

    def test_quote_breakout(self):
        out = self.linkify('https://x.com/"onmouseover="alert(1)')
        self.assertNotIn('"onmouseover', out)
        self.assertIn("&quot;onmouseover=&quot;", out)

    def test_strings_en_and_uk(self):
        for k in ("dc.title", "dc.post", "dc.reply", "dc.locked", "dc.hostNotes", "adm.tab.discussions"):
            self.assertTrue(string(k) and string(k, 1) and string(k) != string(k, 1), k)
