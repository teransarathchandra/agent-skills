"""Tests for atelier 0.5: measured states (an open menu, hover, focus) and what they add to their page.

Pure functions run everywhere; the browser tests capture tests/fixtures/atelier/states.html and skip when Playwright or
Chromium is missing. No test touches the network.
"""
import contextlib
import functools
import http.server
import io
import json
import tempfile
import threading
import unittest
from pathlib import Path

try:  # `python -m unittest discover -s tests` puts tests/ on the path; `-m unittest tests.x` imports the package
    from test_atelier_tools import FIXTURES, at, browser_available, measure, text_group
except ImportError:  # pragma: no cover
    from tests.test_atelier_tools import FIXTURES, at, browser_available, measure, text_group

PAGE = FIXTURES / "states.html"
DIRECTION = FIXTURES / "states-direction.json"
BTN = "#b4441c|#ffffff|4|no border|16|700|40|none"
GHOST = "none|#1d1f1c|4|1 #1d1f1c|14|400|36|none"


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        at.main(argv)
    return buf.getvalue()


def direction():
    return json.loads(DIRECTION.read_text(encoding="utf-8"))


def page(**over):
    base = dict(ground="#f4f1ea", fonts={"Georgia|32|400": 20, "Verdana|16|400": 80},
                text=[text_group("#1d1f1c", "#f4f1ea", selector="p")],
                anatomy={"viewportFills": {}, "textArea": 0, "elements": 0, "gaps": {}, "radii": {"4": {"count": 1, "selector": "button"}},
                         "controls": {BTN: {"count": 1, "selector": "button.btn", "text": "Options"}}, "lines": []},
                targets=[{"selector": "a#away", "x": 0, "y": 0, "w": 80, "h": 19}])
    base.update(over)
    return measure(**base)


class StateFindings(unittest.TestCase):
    def test_only_what_the_state_adds(self):
        low = text_group("#9a9a9a", "#f4f1ea", selector="div#menu > p")
        base = page(text=[text_group("#1d1f1c", "#f4f1ea"), text_group("#999999", "#ffffff", selector="footer p")])
        state = page(text=base["text"] + [low])
        keys = {f["key"] for f in at.state_findings("menu", base, state, 1440)}
        self.assertEqual(keys, {"state|menu|contrast|#9a9a9a|#f4f1ea|False"}, "the footer's failure belongs to the page, reported once")
        f = at.state_findings("menu", base, state, 1440)[0]
        self.assertTrue(f["what"].startswith("[menu] "))
        self.assertEqual(f["width"], 1440)
        self.assertEqual(at.state_findings("menu", base, base, 1440), [], "an unchanged state adds nothing")

    def test_budgets_count_page_and_state_together(self):
        base = page()
        anat = dict(base["anatomy"], controls={BTN: {"count": 1, "selector": "b", "text": ""}, GHOST: {"count": 1, "selector": "div#menu > button", "text": "x"}})
        state = page(fonts=dict(base["fonts"], **{"Verdana|14|400": 30}), anatomy=anat)
        keys = {f["key"] for f in at.state_findings("menu", base, state, 1440, direction())}
        self.assertTrue({"state|menu|type-scale", "state|menu|controls"} <= keys, keys)
        roomy = dict(direction(), type_sizes_max=3, controls_max=2)
        self.assertFalse({"state|menu|type-scale", "state|menu|controls"} & {f["key"] for f in at.state_findings("menu", base, state, 1440, roomy)})

    def test_a_page_colour_re_ranked_by_the_state_is_not_new(self):
        greys = ["#e91e63", "#3f51b5", "#009688", "#cddc39", "#ff9800", "#795548", "#00bcd4", "#9c27b0", "#4caf50", "#673ab7", "#2196f3"]
        base = page(text=[text_group(c, "#f4f1ea", chars=1000 - 80 * i, selector=f"p.g{i}") for i, c in enumerate(greys)])
        # The open state shows more of the lightest greys, so they rank among the heaviest.
        state = page(text=[text_group(c, "#f4f1ea", chars=100 + 300 * i, selector=f"p.g{i}") for i, c in enumerate(greys)])
        found = [f["key"] for f in at.state_findings("menu", base, state, 1440, direction())
                 if "|colour|" in f["key"] or "|off-token|" in f["key"] or "|colour-vision|" in f["key"]]
        self.assertEqual(found, [])

    def test_page_level_checks_do_not_apply_to_a_state(self):
        base = page()
        state = page(overlays=[{"selector": "div#menu", "share": 0.4, "position": "fixed"}], animated=3,
                     anatomy=dict(base["anatomy"], viewportFills={"#b4441c": 1440 * 900 * 0.5}),
                     targets=base["targets"] + [{"selector": "div#menu > button.x", "x": 10, "y": 10, "w": 16, "h": 16}],
                     fonts={"Georgia|32|400": 20})  # the body face is not used inside the menu
        d = dict(direction(), accent_budget=0.05, motion="none")
        found = at.state_findings("menu", base, state, 1440, d)
        checks = {f["key"].split("|")[2] for f in found}
        self.assertNotIn("overlay", checks)
        self.assertFalse([f for f in found if f["key"].split("|")[3:4] in (["accent"], ["motion"]) or "|face|unused|" in f["key"]], found)
        self.assertEqual([f["where"] for f in found if f["check"] == "target-size"], ["div#menu > button.x"],
                         "a page control under the open menu is not the state's; a tiny close button in it is")

    def test_states_section_and_escaping(self):
        base = page()
        state = page(text=base["text"] + [text_group("#9a9a9a", "#f4f1ea", selector="div|x")])
        ev = at.build_evidence("x", {1440: base}, states={
            "menu": {"width": 1440, "action": "click", "selector": "#a|b", "m": state},
            "away": {"width": 1440, "action": "click", "selector": "a", "navigated": "/next"},
            "gone": {"width": 1440, "action": "hover", "selector": "#none"},
            "calm": {"width": 1440, "action": "hover", "selector": "#q", "m": base},
            "inert": {"width": 1440, "action": "click", "selector": "footer", "m": base},
            "narrow": {"width": 390, "action": "click", "selector": "#q", "m": base}})
        md = at.render_markdown(ev)
        self.assertIn("- **menu** at 1440 (click `#a\\|b`): 1 new:", md)
        self.assertIn("`div\\|x`", md)
        self.assertIn("navigated to /next, so it was not measured", md)
        self.assertIn("- **gone** at 1440 (hover `#none`): not measured", md)
        self.assertIn("- **calm** at 1440 (hover `#q`): nothing new measured.", md)
        self.assertIn("- **narrow** at 390 (click `#q`): not measured", md, "a state at a width that was not captured")
        self.assertIn("- **inert** at 1440 (click `footer`): nothing new measured. The measurement saw no more text than the page", md,
                      "a click that changed nothing is not passed off as a clean state")
        self.assertEqual([s["name"] for s in ev["states"]], ["menu", "away", "gone", "calm", "inert", "narrow"])

    def test_a_fixed_state_is_resolved_in_the_diff(self):
        base = page()
        before = at.build_evidence("x", {1440: base}, states={"menu": {"width": 1440, "action": "click", "selector": "b",
                                                                        "m": page(text=base["text"] + [text_group("#9a9a9a", "#f4f1ea")])}})
        after = at.build_evidence("x", {1440: base}, states={"menu": {"width": 1440, "action": "click", "selector": "b", "m": base}})
        diff = at.diff_evidence(before, after)
        self.assertEqual([f["key"] for f in diff["resolved"]], ["state|menu|contrast|#9a9a9a|#f4f1ea|False"])


@unittest.skipUnless(browser_available(), "Playwright with Chromium is not installed")
class StatesEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.args = ["--widths", "1440", "--settle", "100", "--tabs", "0", "--no-reduced-motion", "--direction", str(DIRECTION),
                    "--state", "1440:menu=click:#menu-toggle", "--state", "1440:hover=hover:#menu-toggle",
                    "--state", "1440:away=click:#away", "--state", "1440:field=focus:#q"]
        run(["capture", str(PAGE), "--out", str(cls.root / "pass1")] + cls.args)
        cls.ev = json.loads((cls.root / "pass1" / "evidence.json").read_text(encoding="utf-8"))
        cls.md = (cls.root / "pass1" / "evidence.md").read_text(encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_closed_page_is_clean_and_the_open_menu_is_not(self):
        keys = {f["key"] for f in self.ev["findings"]}
        self.assertEqual({k for k in keys if not k.startswith("state|")}, set(), "every planted defect is inside the menu")
        self.assertEqual(keys, {"state|menu|contrast|#9a9a9a|#f4f1ea|False", "state|menu|off-token|#9a9a9a",
                                "state|menu|direction|radius|12", "state|menu|direction|shadow|box-shadow",
                                "state|menu|type-scale", "state|menu|controls"})

    def test_measuring_does_not_close_the_state(self):
        # The menu closes on scroll. Its text being measured proves the measurement saw it open.
        menu = next(f for f in self.ev["findings"] if f["key"].startswith("state|menu|contrast"))
        self.assertIn("div#menu", menu["where"])
        self.assertGreater(next(s for s in self.ev["states"] if s["name"] == "menu")["text_delta"], 0)
        self.assertTrue((self.root / "pass1" / "1440-menu.png").is_file())

    def test_other_states(self):
        rows = {s["name"]: s for s in self.ev["states"]}
        self.assertEqual((rows["hover"]["measured"], rows["hover"]["new"]), (True, []))
        self.assertEqual((rows["field"]["measured"], rows["field"]["new"]), (True, []))
        self.assertEqual(rows["away"]["navigated"], "/theme-media.html", "path inside the site, never the disk path or a query")
        self.assertFalse(rows["away"]["measured"])
        self.assertIn("## States", self.md)
        self.assertIn("- **hover** at 1440 (hover `#menu-toggle`): nothing new measured.", self.md)

    def test_one_name_at_two_widths_keeps_both(self):
        out = self.root / "two-widths"
        run(["capture", str(PAGE), "--out", str(out), "--widths", "1440,390", "--settle", "100", "--tabs", "0", "--no-reduced-motion",
             "--direction", str(DIRECTION), "--state", "1440:menu=click:#menu-toggle", "--state", "390:menu=click:#menu-toggle"])
        ev = json.loads((out / "evidence.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted((s["name"], s["width"]) for s in ev["states"]), [("menu-1440", 1440), ("menu-390", 390)])
        keys = {f["key"] for f in ev["findings"]}
        self.assertIn("state|menu-390|direction|radius|12", keys)
        self.assertIn("state|menu-1440|direction|radius|12", keys)

    def test_a_state_on_a_redirected_page_is_measured(self):
        class Redirecting(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                if self.path.startswith("/old"):
                    self.send_response(301)
                    self.send_header("Location", "/states.html")
                    self.end_headers()
                    return
                super().do_GET()
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Redirecting, directory=str(FIXTURES)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            out = self.root / "redirected"
            run(["capture", f"http://127.0.0.1:{server.server_address[1]}/old", "--out", str(out), "--widths", "1440", "--settle", "100",
                 "--tabs", "0", "--no-reduced-motion", "--state", "1440:menu=click:#menu-toggle"])
        finally:
            server.shutdown()
            server.server_close()
        ev = json.loads((out / "evidence.json").read_text(encoding="utf-8"))
        menu = ev["states"][0]
        self.assertIsNone(menu["navigated"], "the menu opened in place on the page the load landed on")
        self.assertTrue(menu["measured"])
        self.assertIn("state|menu|contrast|#9a9a9a|#f4f1ea|False", {f["key"] for f in ev["findings"]})

    def test_programmatic_focus_shows_the_focus_visible_ring(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            pg = browser.new_page()
            pg.goto(PAGE.resolve().as_uri())
            pg.mouse.move(0, 0)  # as capture does before each state
            pg.locator("#q").focus()
            ring = pg.evaluate("(() => { var q = document.getElementById('q'); return [q.matches(':focus-visible'), getComputedStyle(q).outlineWidth]; })()")
            browser.close()
        self.assertEqual(ring, [True, "3px"])

    def test_a_fixed_menu_resolves_across_passes(self):
        fixed = self.root / "states.html"
        fixed.write_text(PAGE.read_text(encoding="utf-8").replace("#menu .hint { color: #9a9a9a; }", "#menu .hint { color: var(--ink); }"),
                         encoding="utf-8")
        (self.root / "theme-media.html").write_text((FIXTURES / "theme-media.html").read_text(encoding="utf-8"), encoding="utf-8")
        run(["capture", str(fixed), "--out", str(self.root / "pass2"), "--compare", str(self.root / "pass1" / "evidence.json")] + self.args)
        md = (self.root / "pass2" / "evidence.md").read_text(encoding="utf-8")
        ev = json.loads((self.root / "pass2" / "evidence.json").read_text(encoding="utf-8"))
        keys = {f["key"] for f in ev["findings"]}
        self.assertNotIn("state|menu|contrast|#9a9a9a|#f4f1ea|False", keys)
        self.assertIn("state|menu|direction|radius|12", keys)
        self.assertIn("- resolved: contrast: [menu] 2.49:1", md)


if __name__ == "__main__":
    unittest.main()
