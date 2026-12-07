"""Tests for atelier 0.11: user adaptations (`capture --adapt`): WCAG text spacing, the reader's text size and contrast themes.

Pure functions run everywhere; the browser tests capture tests/fixtures/atelier/adapt.html, which plants one defect per
check beside near misses that must stay clean, and skip without Playwright and Chromium. No test touches the network.
"""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

try:  # `python -m unittest discover -s tests` puts tests/ on the path; `-m unittest tests.x` imports the package
    from test_atelier_tools import FIXTURES, at, browser_available, measure
except ImportError:  # pragma: no cover
    from tests.test_atelier_tools import FIXTURES, at, browser_available, measure


def probe(cut=(), overlaps=(), overflow=None, sizes=(16, 16), chars=(100, 100)):
    return {"cut": [dict({"text": "t", "lost": 10, "by": "itself", "ellipsis": False}, selector=s) for s in cut],
            "overlaps": [{"a": a, "b": b, "aText": "x", "bText": "y"} for a, b in overlaps],
            "overflow": overflow, "sizes": list(sizes), "chars": list(chars)}


def forced(boundaries=(), icons=(), active=True):
    return {"active": active, "canvas": "#ffffff",
            "boundaries": [{"selector": s, "tag": "div", "text": "Book"} for s in boundaries],
            "icons": [{"selector": s, "colour": "#ffd400", "bg": "#ffffff", "ratio": 1.43, "label": ""} for s in icons]}


def keys(findings):
    return {f["key"] for f in findings}


class Findings(unittest.TestCase):
    def test_only_what_the_setting_breaks_is_reported(self):
        base = probe(cut=["div.already"], overlaps=[("p.a", "p.b")])
        adapt = {"base": base,
                 "spacing": probe(cut=["div.already", "div.card"], overlaps=[("p.a", "p.b"), ("p.c", "p.d")], overflow={"scrollWidth": 500})}
        found, rows = at.adaptation_findings(adapt, 390)
        self.assertEqual(keys(found), {"text-spacing|cut|div.card", "text-spacing|overlap|p.c|p.d", "text-spacing|overflow|390"})
        self.assertTrue(all(f["check"] == "text-spacing" and f["confidence"] == "measured" for f in found))
        self.assertEqual(rows, [{"adaptation": "spacing", "width": 390, "applied": True, "new": 3, "note": ""}])
        self.assertIn("WCAG text spacing", found[0]["what"])
        # Overflow already present before the setting is not new.
        adapt["base"]["overflow"] = {"scrollWidth": 450}
        self.assertNotIn("text-spacing|overflow|390", keys(at.adaptation_findings(adapt, 390)[0]))

    def test_what_stays_after_the_setting_is_removed_is_not_the_settings(self):
        adapt = {"base": probe(), "text": probe(cut=["div.card", "div.ticker"], overlaps=[("p.a", "p.b")], overflow={"scrollWidth": 500}, sizes=(32, 32)),
                 "text-undone": probe(cut=["div.ticker"], overlaps=[("p.a", "p.b")], overflow={"scrollWidth": 500})}
        found, rows = at.adaptation_findings(adapt, 390)
        self.assertEqual(keys(found), {"text-size|cut|div.card"})
        self.assertEqual(rows[0]["new"], 1)
        self.assertIn("2 change(s) that stayed after the setting was removed", rows[0]["note"])

    def test_text_that_ignores_the_readers_size_is_counted_by_characters(self):
        base = probe(sizes=(16, 12, 0), chars=(900, 100, 50))
        grew = {"base": base, "text": probe(sizes=(32, 12, 0), chars=(900, 100, 50))}
        found, rows = at.adaptation_findings(grew, 1440)
        self.assertEqual(keys(found), {"text-size|fixed"})
        self.assertIn("10% of the text", found[0]["what"])
        self.assertEqual(found[0]["confidence"], "uncertain")  # a design fact; zoom still works
        self.assertEqual(rows[0]["note"], "90% of the text grew")
        small = {"base": probe(sizes=(16, 12), chars=(980, 20)), "text": probe(sizes=(32, 12), chars=(980, 20))}
        self.assertEqual(at.adaptation_findings(small, 1440)[0], [])  # under 5%: a footnote, not a finding

    def test_cut_text_names_what_hides_it(self):
        b = probe()
        t = probe(cut=["p.x"])
        t["cut"][0].update(by="div.card", ellipsis=True)
        f = at.adaptation_findings({"base": b, "text": t}, 390)[0][0]
        self.assertEqual((f["check"], f["key"]), ("text-size", "text-size|cut|p.x"))
        self.assertIn("`div.card`", f["what"])
        self.assertIn("ellipsis", f["what"])

    def test_contrast_themes_merge_boundaries_and_keep_icons_per_palette(self):
        adapt = {"base": probe(), "contrast-light": forced(boundaries=["div#book"], icons=["svg.pale"]),
                 "contrast-dark": forced(boundaries=["div#book"], icons=["svg.dark"])}
        found, rows = at.adaptation_findings(adapt, 1440)
        self.assertEqual(keys(found), {"forced-colours|boundary|div#book", "forced-colours|icon|light|svg.pale",
                                       "forced-colours|icon|dark|svg.dark"})
        boundary = next(f for f in found if "boundary" in f["key"])
        self.assertIn("light and dark", boundary["what"])
        self.assertEqual(rows, [{"adaptation": "contrast", "width": 1440, "applied": True, "new": 3, "note": "light and dark themes"}])

    def test_a_theme_that_did_not_apply_reports_nothing_and_says_so(self):
        adapt = {"base": probe(), "contrast-light": forced(boundaries=["div#book"], active=False),
                 "contrast-dark": forced(active=False)}
        found, rows = at.adaptation_findings(adapt, 1440)
        self.assertEqual(found, [])
        self.assertFalse(rows[0]["applied"])
        self.assertIn("did not apply", rows[0]["note"])

    def test_findings_are_capped_and_the_row_counts_them_all(self):
        adapt = {"base": probe(), "spacing": probe(cut=[f"p.n{i}" for i in range(20)])}
        found, rows = at.adaptation_findings(adapt, 390)
        self.assertEqual(len(found), at.ADAPT_CAP)
        self.assertEqual(rows[0]["new"], 20)

    def test_a_failed_run_is_a_row_not_a_finding(self):
        found, rows = at.adaptation_findings({"requested": ["spacing", "contrast"]}, 390)
        self.assertEqual(found, [])
        self.assertEqual([r["adaptation"] for r in rows], ["spacing", "contrast"])  # only what was asked for
        self.assertTrue(all(not r["applied"] for r in rows))

    def test_elements_are_compared_by_identity_not_by_selector(self):
        twin = lambda i: dict(probe(cut=["div.twin"])["cut"][0], i=i)
        adapt = {"base": dict(probe(), cut=[twin(3)]), "spacing": dict(probe(), cut=[twin(3), twin(4)])}
        self.assertEqual(keys(at.adaptation_findings(adapt, 390)[0]), {"text-spacing|cut|div.twin"})
        adapt["spacing"]["cut"] = [twin(3)]
        self.assertEqual(at.adaptation_findings(adapt, 390)[0], [])

    def test_spacing_that_did_not_apply_is_named_or_counted(self):
        adapt = {"base": probe(), "spacing": probe(),
                 "spacing-held": {"held": 2, "inline": [{"selector": "p.tight", "text": "Showers"}]}}
        found, rows = at.adaptation_findings(adapt, 390)
        self.assertEqual(keys(found), {"text-spacing|fixed|p.tight"})
        self.assertEqual(rows[0]["new"], 1)
        self.assertIn("not tested on 2 element(s)", rows[0]["note"])


class Evidence(unittest.TestCase):
    def test_section_and_findings_in_evidence(self):
        adapt = {390: {"base": probe(), "spacing": probe(cut=["div|card"])}}
        ev = at.build_evidence("file:///x.html", {390: measure(viewport={"width": 390, "height": 844, "dpr": 1})}, adaptations=adapt)
        self.assertIn("text-spacing|cut|div|card", keys(ev["findings"]))
        md = at.render_markdown(ev)
        self.assertIn("## User adaptations", md)
        self.assertIn("div\\|card", md)
        self.assertNotIn("## User adaptations", at.render_markdown(at.build_evidence("file:///x.html", {1440: measure()})))

    def test_adaptation_findings_cannot_be_accepted(self):
        for check in ("text-spacing", "text-size", "forced-colours"):
            self.assertTrue(at.accessibility_basis({"check": check}), check)
        self.assertEqual(at.accessibility_basis({"check": "text-spacing"}), "WCAG 1.4.12")

    def test_the_flag_names_only_known_adaptations(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            at.main(["capture", "x.html", "--out", "o", "--adapt", "zoom"])

    def test_the_spacing_values_are_wcags(self):
        for value in ("line-height:1.5", "letter-spacing:.12em", "word-spacing:.16em", "margin-bottom:2em"):
            self.assertIn(value, at.TEXT_SPACING_CSS)


def capture(page, out, *extra):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        at.main(["capture", str(FIXTURES / page), "--out", str(out), "--widths", "1440,390", "--settle", "100", "--no-trace",
                 "--no-reduced-motion", *extra])
    return json.loads((out / "evidence.json").read_text(encoding="utf-8"))


@unittest.skipUnless(browser_available(), "Playwright with Chromium is not installed")
class AdaptEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "adapt"
        cls.ev = capture("adapt.html", cls.out, "--adapt")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def adapt_keys(self, ev):
        return {f["key"] for f in ev["findings"] if f["check"] in ("text-spacing", "text-size", "forced-colours")}

    def test_each_planted_defect_and_nothing_else(self):
        self.assertEqual(self.adapt_keys(self.ev), {
            "text-spacing|cut|div#card", "text-spacing|overflow|390",
            "text-spacing|cut|body > main > div.twin",  # the second twin; the first is cut before any setting
            "text-spacing|fixed|body > main > p.tight",  # an !important line height in its style attribute
            "text-spacing|fixed|body > main > p.flush",  # an !important paragraph margin in its style attribute
            "text-spacing|cut|div#clipx", "text-size|cut|div#clipx",  # the inner box clips sideways only; the outer cuts it
            "text-size|cut|div#card", "text-size|overlap|p#teaser|p#after",
            "text-size|overflow|390", "text-size|fixed",
            "forced-colours|boundary|div#book",
            "forced-colours|icon|light|main > div.row > svg", "forced-colours|icon|dark|button#search > svg"})

    def test_spacing_the_page_outranks_is_counted_as_not_tested(self):
        notes = {r["note"] for r in self.ev["adaptations"] if r["adaptation"] == "spacing"}
        # Only the layered !important; .firm.firm's two classes lose to the test sheet's three ids.
        self.assertEqual(notes, {"not tested on 1 element(s): an !important in the page's own CSS outranks the test spacing"})

    def test_near_misses_stay_clean(self):
        text = json.dumps([f for f in self.ev["findings"] if f["check"] in ("text-spacing", "text-size", "forced-colours")])
        for clean in ("div#already", "div#scroller", "div#framed", "p#under", "div#cover", "svg.deco", "main > svg", "button#hold", "button#ask", "own-icon"):
            self.assertNotIn(clean, text)

    def test_every_adaptation_is_captured_and_summarised(self):
        rows = {(r["adaptation"], r["width"]) for r in self.ev["adaptations"]}
        self.assertEqual(rows, {(a, w) for a in at.ADAPTATIONS for w in (1440, 390)})
        for name in ("text-spacing", "text-size", "contrast-light", "contrast-dark"):
            for w in (1440, 390):
                self.assertTrue((self.out / f"{w}-{name}.png").is_file(), (w, name))
        self.assertIn("## User adaptations", (self.out / "evidence.md").read_text(encoding="utf-8"))

    def test_the_page_is_measured_as_it_was_without_the_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            plain = capture("adapt.html", Path(tmp) / "plain")
        self.assertEqual(plain["adaptations"], [])
        self.assertEqual(self.adapt_keys(plain), set())
        self.assertEqual({f["key"] for f in plain["findings"]}, {f["key"] for f in self.ev["findings"]} - self.adapt_keys(self.ev))

    def test_icons_are_judged_on_the_themes_canvas_and_links_keep_their_affordance(self):
        with tempfile.TemporaryDirectory() as tmp:
            ev = capture("adapt-bare.html", Path(tmp) / "bare", "--adapt", "contrast")
        # A white icon on a page with no background: lost on the white theme, plain on the black one.
        self.assertEqual(self.adapt_keys(ev), {"forced-colours|icon|light|html > body > svg"})

    def test_one_adaptation_and_a_content_security_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            ev = capture("adapt-csp.html", Path(tmp) / "csp", "--adapt", "spacing")
        self.assertEqual({r["adaptation"] for r in ev["adaptations"]}, {"spacing"})
        self.assertIn("text-spacing|cut|div#card", {f["key"] for f in ev["findings"]})  # a policy that refuses inline styles


if __name__ == "__main__":
    unittest.main()
