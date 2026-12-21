"""Tests for atelier 0.12: reading order against what is seen, the declared primary action, and the squint view.

Pure functions run everywhere; the browser test captures tests/fixtures/atelier/order.html, which plants one defect per
check beside near misses that must stay clean, and skips without Playwright and Chromium. No test touches the network.
"""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

try:  # `python -m unittest discover -s tests` puts tests/ on the path; `-m unittest tests.x` imports the package
    from test_atelier_tools import FIXTURES, at, browser_available
except ImportError:  # pragma: no cover
    from tests.test_atelier_tools import FIXTURES, at, browser_available


def reorder(focusables=0, selector="nav.top"):
    return {"selector": selector, "why": "flex-direction: row-reverse", "children": 3, "moved": 2,
            "focusables": focusables, "item": "Rules", "seenAt": 1, "readAt": 3}


class Order(unittest.TestCase):
    def test_moved_controls_are_measured_and_moved_content_is_a_question(self):
        f = at.order_findings([reorder(focusables=3), reorder(selector="div.card")], 390)
        self.assertEqual([(x["check"], x["confidence"]) for x in f], [("focus-order", "measured"), ("reading-order", "uncertain")])
        self.assertIn("Tab moves against what is seen", f[0]["what"])
        self.assertIn('"Rules" is seen 1st and read 3rd', f[1]["what"])

    def test_containers_alike_are_one_finding(self):
        f = at.order_findings([reorder(selector="article.news"), reorder(selector="article.news")], 1440)
        self.assertEqual(len(f), 1)
        self.assertIn("in 2 containers alike", f[0]["what"])

    def test_focus_order_cannot_be_accepted_and_reading_order_can(self):
        f = at.order_findings([reorder(focusables=1), reorder(selector="div.card")], 390)
        self.assertEqual(at.accessibility_basis(f[0]), "WCAG 2.4.3")
        self.assertIsNone(at.accessibility_basis(f[1]))


class Primary(unittest.TestCase):
    base = {"declared": "#cta", "found": 1, "visible": True, "selector": "a#cta", "top": 120, "height": 48, "viewport": 900,
            "text": "Start a booking", "inFirstView": True, "covered": None, "alike": []}

    def test_a_clean_primary_action_says_nothing(self):
        self.assertEqual(at.primary_findings(dict(self.base), 1440), [])
        self.assertEqual(at.primary_findings(None, 1440), [])

    def test_each_fact(self):
        keys = lambda pr: [(f["key"], f["confidence"]) for f in at.primary_findings(dict(self.base, **pr), 390)]
        self.assertEqual(keys({"inFirstView": False, "top": 1210}), [("primary-action|below|390", "measured")])
        self.assertEqual(keys({"covered": "div#banner"}), [("primary-action|covered|390", "measured")])
        self.assertEqual(keys({"alike": ["See the tide table"]}), [("primary-action|alike|390", "uncertain")])
        self.assertEqual(keys({"visible": False, "found": 1}), [("primary-action|missing|390", "measured")])
        self.assertIn("matches nothing", at.primary_findings({"declared": "#nope", "found": 0, "visible": False}, 390)[0]["what"])
        self.assertIn("not a valid selector", at.primary_findings({"declared": "a[", "error": "not a valid selector"}, 390)[0]["what"])

    def test_a_primary_action_is_design_and_can_be_accepted(self):
        f = at.primary_findings(dict(self.base, inFirstView=False, top=1210), 390)[0]
        self.assertIsNone(at.accessibility_basis(f))


@unittest.skipUnless(browser_available(), "Playwright with Chromium is not installed")
class Captured(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "pass1"
        with contextlib.redirect_stdout(io.StringIO()):
            at.main(["capture", str(FIXTURES / "order.html"), "--out", str(cls.out), "--widths", "1440,1024,390",
                     "--settle", "100", "--tabs", "4", "--no-reduced-motion", "--no-trace", "--primary", "#cta"])
        cls.ev = json.loads((cls.out / "evidence.json").read_text(encoding="utf-8"))
        cls.keys = {(f["key"], w) for f in cls.ev["findings"] for w in f["widths"]}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def of(self, prefix):
        return {k for k in self.keys if k[0].startswith(prefix)}

    def test_the_reversed_nav_and_the_moved_title_are_found_and_nothing_else(self):
        self.assertEqual({k for k, _ in self.of("focus-order")}, {"focus-order|nav#top"})
        self.assertEqual({k for k, _ in self.of("reading-order")}, {"reading-order|div#feature", "reading-order|article#news",
                                                               "reading-order|div#tools"})  # a disabled button is no Tab stop
        nav = next(f for f in self.ev["findings"] if f["key"] == "focus-order|nav#top")
        self.assertIn('"Rules" is seen 1st and read 3rd', nav["what"])
        news = next(f for f in self.ev["findings"] if f["key"] == "reading-order|article#news")
        self.assertIn('"6 months ago" is seen 2nd and read 3rd', news["what"])

    def test_the_primary_action_at_each_width(self):
        self.assertEqual(self.of("primary-action"), {("primary-action|alike|1440", 1440), ("primary-action|covered|1024", 1024),
                                                     ("primary-action|alike|1024", 1024), ("primary-action|below|390", 390)})
        # At 390 the look-alike is below the first view too, so nothing there competes.
        covered = next(f for f in self.ev["findings"] if f["key"] == "primary-action|covered|1024")
        self.assertIn("div#banner", covered["what"])

    def test_squint_views_are_captured_and_listed(self):
        for w in (1440, 1024, 390):
            self.assertTrue((self.out / f"{w}-squint.png").is_file())
            self.assertIn(f"{w} squint", self.ev["captures"])
        self.assertIn("squint", (self.out / "evidence.md").read_text(encoding="utf-8"))

    def test_without_the_flags_there_is_no_primary_check_and_no_squint(self):
        out = Path(self.tmp.name) / "plain"
        with contextlib.redirect_stdout(io.StringIO()):
            at.main(["capture", str(FIXTURES / "order.html"), "--out", str(out), "--widths", "1440", "--settle", "100",
                     "--tabs", "2", "--no-reduced-motion", "--no-trace", "--no-squint"])
        ev = json.loads((out / "evidence.json").read_text(encoding="utf-8"))
        self.assertFalse([f for f in ev["findings"] if f["check"] == "primary-action"])
        self.assertFalse(list(out.glob("*-squint.png")))


if __name__ == "__main__":
    unittest.main()
