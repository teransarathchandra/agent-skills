"""Tests for atelier 0.6: states reached in several steps (--states), and the direction checked at every width.

Pure functions run everywhere; the browser tests serve tests/fixtures/atelier/flows.html over a local HTTP server (a
client-side route needs a real origin) and skip when Playwright or Chromium is missing. No test touches the network.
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

DIRECTION = FIXTURES / "states-direction.json"
TOKEN = "LEAK-me-7731"
SPACED = "LEAK me 7731 skipper"  # a URL carries it as LEAK+me+7731+skipper
STATES = [
    {"name": "dismiss", "width": 1440, "steps": [{"click": "#dismiss"}]},
    {"name": "signup-error", "width": 1440, "steps": [{"fill": "#email", "text": TOKEN}, {"select": "#size", "value": "large"},
                                                     {"check": "#terms"}, {"click": "#send"}, {"wait": "#error"}]},
    {"name": "nested", "width": 1440, "steps": [{"click": "#more"}, {"click": "#sub-toggle"}]},
    {"name": "search", "width": 1440, "steps": [{"press": "Control+k"}, {"wait": "#search", "timeout": 2000},
                                               {"fill": "#query", "text": "slipway"}]},
    {"name": "settings", "width": 1440, "steps": [{"click": "#to-settings"}]},
    {"name": "away", "width": 1440, "steps": [{"click": "#away"}]},
    {"name": "broken", "width": 390, "steps": [{"click": "#more"}, {"click": "#nope"}]},
    {"name": "lookup", "width": 1440, "steps": [{"fill": "#berth", "text": TOKEN + "-berth"}, {"click": "#find"}]},
    {"name": "gone", "width": 1440, "steps": [{"fill": "#who", "text": SPACED}, {"click": "#ask"}]},
    {"name": "after-dismiss", "width": 1440, "steps": [{"hover": "#more"}]},
]


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        at.main(argv)
    return buf.getvalue()


def direction():
    return json.loads(DIRECTION.read_text(encoding="utf-8"))


class Validate(unittest.TestCase):
    def test_every_problem_is_listed_at_once(self):
        data = [{"name": "menu", "width": 1440, "steps": [{"tap": "#a"}]},
                {"name": "form", "width": 1440, "steps": [{"click": ""}, {"fill": "#email"}]},
                {"name": "narrow", "width": 768, "steps": [{"click": "#a"}]},
                {"name": "viewport", "width": 1440, "steps": [{"click": "#a"}]},
                {"name": "menu", "width": 1440, "steps": [{"click": "#a"}]}]
        specs, errs = at.validate_states(data, [1440, 390])
        text = "\n".join(errs)
        for part in ("state 'menu', step 1: give exactly one of", "state 'form', step 1: click needs a selector",
                     "state 'form', step 2: fill needs 'text'", "width 768 is not in --widths 1440,390",
                     "state 'viewport': the name is reserved", "two states are named 'menu' at 1440"):
            self.assertIn(part, text)
        self.assertEqual(len(errs), 6, errs)

    def test_shapes(self):
        for data, part in (({}, "non-empty list"), ([], "non-empty list"), (["x"], "must be an object"),
                           ([{"name": "a b", "width": 1440, "steps": [{"click": "#a"}]}], "letters, digits"),
                           ([{"name": "a", "width": "1440", "steps": [{"click": "#a"}]}], "width must be"),
                           ([{"name": "a", "width": 1440, "steps": []}], "steps must be a non-empty list"),
                           ([{"name": "a", "width": 1440, "steps": [{"click": "#a", "hover": "#b"}]}], "exactly one of"),
                           ([{"name": "a", "width": 1440, "steps": [{"click": "#a", "text": "x"}]}], "'text' does not go with click"),
                           ([{"name": "a", "width": 1440, "steps": [{"wait": "#a", "timeout": 60000}]}], "from 100 to 30000"),
                           ([{"name": "a", "width": 1440, "steps": [{"press": "Enter", "on": ""}]}], "'on' must be a selector"),
                           ([{"name": "a", "width": 1440, "colour": "red", "steps": [{"click": "#a"}]}], "unknown key 'colour'")):
            _specs, errs = at.validate_states(data, [1440])
            self.assertTrue(any(part in e for e in errs), (data, errs))

    def test_a_clean_file(self):
        specs, errs = at.validate_states(STATES, [1440, 390])
        self.assertEqual(errs, [])
        self.assertEqual([s["steps"][0]["verb"] for s in specs], ["click", "fill", "click", "press", "click", "click", "click", "fill", "fill", "hover"])

    def test_a_state_flag_name_is_taken(self):
        _specs, errs = at.validate_states([{"name": "menu", "width": 390, "steps": [{"click": "#a"}]}], [390], taken=[("menu", 390)])
        self.assertEqual(errs, ["state 'menu': two states are named 'menu' at 390"])

    def test_the_cli_exits_before_any_browser(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "states.json"
            bad.write_text(json.dumps([{"name": "x", "width": 1024, "steps": [{"tap": "#a"}]}]), encoding="utf-8")
            for content, part in ((None, "step 1: give exactly one of"), ("{nope", "not valid JSON")):
                if content:
                    bad.write_text(content, encoding="utf-8")
                with self.assertRaises(SystemExit) as cm:
                    at.main(["capture", "http://127.0.0.1:9/", "--out", str(Path(tmp) / "o"), "--widths", "1440", "--states", str(bad)])
                self.assertIn(part, str(cm.exception))
            with self.assertRaises(SystemExit) as cm:
                at.main(["capture", "http://127.0.0.1:9/", "--out", str(Path(tmp) / "o"), "--states", str(Path(tmp) / "none.json")])
            self.assertIn("no such file", str(cm.exception))
            with self.assertRaises(SystemExit) as cm:
                at.main(["capture", "http://127.0.0.1:9/", "--out", str(Path(tmp) / "o"), "--widths", "1440",
                         "--state", "1440:menu=click:#a", "--state", "1440:menu=hover:#b"])
            self.assertIn("two states are named 'menu' at 1440", str(cm.exception))


class Steps(unittest.TestCase):
    def test_typed_values_are_never_described(self):
        self.assertEqual(at.describe_step({"verb": "fill", "fill": "#password", "text": "hunter2-secret"}), "fill #password (14 characters)")
        self.assertEqual(at.describe_step({"verb": "select", "select": "#plan", "value": "enterprise"}), "select an option in #plan")
        self.assertEqual(at.describe_step({"verb": "press", "press": "Escape", "on": "#dialog"}), "press Escape on #dialog")
        self.assertEqual(at.describe_step({"verb": "wait", "wait": "[role=alert]"}), "wait for [role=alert]")
        self.assertEqual(at.state_spec((390, "menu", "click", "button[aria-controls=nav]")),
                         {"name": "menu", "width": 390, "steps": [{"verb": "click", "click": "button[aria-controls=nav]"}],
                          "network": [], "offline": False})

    def test_a_failed_step_names_itself_and_hides_the_value(self):
        class Loc:
            def __init__(self, sel):
                self.sel = sel
                self.first = self

            def click(self, timeout):
                pass

            def fill(self, text, timeout):
                raise RuntimeError(f"Locator.fill: element is not an <input> and could not be filled; {'x' * 29} while typing \"{text}\"\nCall log: ...")

        class Page:
            def locator(self, sel):
                return Loc(sel)

        secret = TOKEN + "-a-long-card-reference"  # quoted across the 120-character cut
        steps = [{"verb": "click", "click": "#open"}, {"verb": "fill", "fill": "#card", "text": secret}]
        with self.assertRaises(at.StepFailed) as cm:
            at.run_steps(Page(), steps)
        msg = str(cm.exception)
        self.assertTrue(msg.startswith("step 2 (fill #card (34 characters)) failed: Locator.fill"), msg)
        self.assertNotIn(TOKEN[:6], msg, "no fragment of the value survives the cut")
        self.assertNotIn("Call log", msg)

    def test_redact_url_forms(self):
        self.assertEqual(at.redact("GET /s?q=a+b%40c+d&x=1 and a b@c d and a%20b%40c%20d", ["a b@c d"]), "GET /s?q=…&x=1 and … and …")

    def test_scrub(self):
        secrets = at.typed_values([{"steps": [{"text": TOKEN}, {"value": "password"}, {"text": "abc"}, {"verb": "click"}]}])
        self.assertEqual(secrets, [TOKEN, "password"], "values under four characters match too much page text to remove")
        ev = {"findings": [{"what": f'"{TOKEN} is not an email"', "key": "state|e|contrast|#999999|#ffffff|False",
                            "where": "input[type=password]", "widths": [1440]},
                           {"what": f"console: bad {TOKEN}", "key": f"runtime|console: bad {TOKEN}", "where": "console/network", "widths": []}],
              "captures": {"390 password": "review/password/390-password.png"}, "target": "http://x/password"}
        out = at.scrub(ev, secrets)
        self.assertEqual([(f["what"], f["key"]) for f in out["findings"]],
                         [('"… is not an email"', "state|e|contrast|#999999|#ffffff|False"), ("console: bad …", "runtime|console: bad …")])
        self.assertEqual(out["findings"][0]["where"], "input[type=password]", "selectors, paths and other keys are left alone")
        self.assertEqual((out["captures"], out["target"]), (ev["captures"], ev["target"]))
        self.assertIs(at.scrub(ev, []), ev)

    def test_the_signed_in_note(self):
        err = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            at.main(["capture", "http://127.0.0.1:9/", "--out", str(Path(tmp) / "o"), "--widths", "1440",
                     "--state", "1440:menu=click:#a", "--storage-state", str(Path(tmp) / "missing.json")])
        self.assertIn("note: states act on a signed-in app", err.getvalue())


class EveryWidth(unittest.TestCase):
    def test_a_budget_at_one_width_is_counted_at_that_width(self):
        d = direction()
        wide = measure(ground="#f4f1ea", fonts={"Georgia|44|400": 10, "Verdana|16|400": 90})
        fluid = measure(ground="#f4f1ea", fonts={"Georgia|24|400": 10, "Verdana|16|400": 90}, viewport={"width": 390, "height": 844, "dpr": 1})
        ev = at.build_evidence("http://x/", {1440: wide, 390: fluid}, direction=d)
        self.assertNotIn("type-scale", " ".join(f["key"] for f in ev["findings"]), "44 at 1440 and 24 at 390: two sizes at each width")
        crowded = measure(ground="#f4f1ea", fonts={"Georgia|24|400": 10, "Verdana|16|400": 90, "Verdana|12|400": 5},
                          viewport={"width": 390, "height": 844, "dpr": 1})
        ev = at.build_evidence("http://x/", {1440: wide, 390: crowded}, direction=d)
        scale = [f for f in ev["findings"] if "type-scale" in f["key"]]
        self.assertEqual([(f["key"], f["widths"]) for f in scale], [("direction|type-scale|fonts|390", [390])])
        self.assertIn("3 distinct type sizes (12, 16, 24)", scale[0]["what"])
        self.assertEqual(ev["direction"]["narrower"], [{"width": 390, "aspects": ["type sizes"]}])
        both = at.build_evidence("http://x/", {1440: measure(ground="#f4f1ea", fonts={"Georgia|44|400": 1, "Verdana|16|400": 9, "Verdana|14|400": 1}),
                                               390: crowded}, direction=d)
        self.assertEqual(both["direction"]["narrower"], [], "over budget at the widest too: the table already shows it")
        self.assertIn("Off only at narrower widths, each with a `direction` finding above: type sizes at 390.", at.render_markdown(ev, None, ""))
        # Over budget at both widths, with other sizes: each width's finding describes that width.
        wide3 = measure(ground="#f4f1ea", fonts={"Georgia|44|400": 10, "Verdana|16|400": 90, "Verdana|14|400": 5})
        ev = at.build_evidence("http://x/", {1440: wide3, 390: crowded}, direction=d)
        scale = sorted((f["widths"], f["what"].split(";")[0]) for f in ev["findings"] if "type-scale" in f["key"])
        self.assertEqual(scale, [([390], "3 distinct type sizes (12, 16, 24)"), ([1440], "3 distinct type sizes (14, 16, 44)")])

    def test_an_aspect_off_at_both_widths_is_not_narrower_only(self):
        d = direction()
        small = {"width": 390, "height": 844, "dpr": 1}

        def radius(r, **over):
            return measure(ground="#f4f1ea", anatomy={"radii": {r: {"count": 1, "selector": "div.card"}}, "controls": {}}, **over)
        ev = at.build_evidence("http://x/", {1440: radius("12"), 390: radius("8", viewport=small)}, direction=d)
        self.assertEqual({f["key"]: f["widths"] for f in ev["findings"] if "radius" in f["key"]},
                         {"direction|radius|12": [1440], "direction|radius|8": [390]})
        self.assertEqual(ev["direction"]["narrower"], [], "12px at 1440 and 8px at 390: radii are off at both")
        # Off-palette colours are capped at the heaviest eight, ranked per width: the ninth at 1440 is first at 390.
        hues = ["#0070f0", "#20a040", "#e0009a", "#7030a0", "#00a0a0", "#c09000", "#f05000", "#3040ff", "#40c080"]

        def palette(weights, **over):
            return measure(ground="#f4f1ea", text=[text_group(c, "#f4f1ea", chars=n, selector=f"p.c{i}") for i, (c, n) in enumerate(zip(hues, weights))], **over)
        ev = at.build_evidence("http://x/", {1440: palette([100] * 8 + [1]), 390: palette([1] * 8 + [1000], viewport=small)}, direction=d)
        keys = {f["key"]: f["widths"] for f in ev["findings"] if f["key"].startswith("direction|colour|")}
        self.assertEqual(keys["direction|colour|#40c080"], [390], "ranked out at 1440, so a finding at 390 only")
        self.assertEqual(ev["direction"]["narrower"], [], "the palette is off at 1440 too")

    def test_what_narrow_widths_do_not_answer_for(self):
        d = dict(direction(), accent_budget=0.05, spacing_base=8, avoid=["glass"])
        wide = measure(ground="#f4f1ea", fonts={"Georgia|32|400": 10, "Verdana|16|400": 90})
        narrow = measure(ground="#f4f1ea", fonts={"Verdana|16|400": 90}, viewport={"width": 390, "height": 844, "dpr": 1},
                         anatomy={"viewportFills": {"#b4441c": 390 * 844}, "gaps": {"13": 9}, "controls": {}, "radii": {}})
        self.assertEqual(at.narrow_conformance({1440: wide, 390: narrow}, d, None), [],
                         "no accent budget, spacing, avoid list or unused display face at a narrower width")

    def test_one_finding_at_two_widths(self):
        d = direction()
        both = dict(shadows=[{"selector": "div.card", "value": "0 2px 6px rgba(0,0,0,.3)", "normalized": [["#000000", 0.3]]}])
        ev = at.build_evidence("http://x/", {1440: measure(ground="#f4f1ea", **both),
                                             390: measure(ground="#f4f1ea", viewport={"width": 390, "height": 844, "dpr": 1}, **both)},
                               direction=d)
        shadow = [f for f in ev["findings"] if f["key"] == "direction|shadow|box-shadow"]
        self.assertEqual(len(shadow), 1)
        self.assertEqual(shadow[0]["widths"], [1440, 390])
        self.assertEqual(ev["direction"]["narrower"], [], "off at the widest too: the table already says so")
        # The same radius on 1 element at 1440 and on 8 at 390: both counts are reported.
        def radius(n, **over):
            return measure(ground="#f4f1ea", anatomy={"radii": {"8": {"count": n, "selector": "div.card"}}, "controls": {}}, **over)
        ev = at.build_evidence("http://x/", {1440: radius(1), 390: radius(8, viewport={"width": 390, "height": 844, "dpr": 1})}, direction=d)
        r8 = next(f for f in ev["findings"] if f["key"] == "direction|radius|8")
        self.assertEqual(r8["what"], "corner radius 8px on 1 element(s); the direction allows 0, 4; "
                                     "at 390: corner radius 8px on 8 element(s); the direction allows 0, 4")


class Server:
    def __enter__(self):
        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(FIXTURES)))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{self.server.server_address[1]}/flows.html"

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()


@unittest.skipUnless(browser_available(), "Playwright with Chromium is not installed")
class FlowsEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.states = cls.root / "states.json"
        cls.states.write_text(json.dumps(STATES), encoding="utf-8")
        cls.common = ["--settle", "100", "--tabs", "0", "--no-reduced-motion", "--direction", str(DIRECTION)]
        with Server() as url:
            cls.url = url
            cls.out = run(["capture", url, "--out", str(cls.root / "pass1"), "--widths", "1440,390", "--states", str(cls.states)] + cls.common)
            run(["capture", url, "--out", str(cls.root / "flag"), "--widths", "1440", "--state", "1440:panel=click:#more"] + cls.common)
            one = cls.root / "one.json"
            one.write_text(json.dumps([{"name": "panel", "width": 1440, "steps": [{"click": "#more"}]}]), encoding="utf-8")
            run(["capture", url, "--out", str(cls.root / "file"), "--widths", "1440", "--states", str(one)] + cls.common)
        cls.ev = json.loads((cls.root / "pass1" / "evidence.json").read_text(encoding="utf-8"))
        cls.md = (cls.root / "pass1" / "evidence.md").read_text(encoding="utf-8")
        cls.rows = {s["name"]: s for s in cls.ev["states"]}
        cls.keys = {f["key"]: f for f in cls.ev["findings"]}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_a_form_error_reached_in_steps(self):
        row = self.rows["signup-error"]
        self.assertTrue(row["measured"])
        self.assertEqual(row["steps"], ["fill #email (12 characters)", "select an option in #size", "check #terms", "click #send", "wait for #error"])
        self.assertEqual(set(row["new"]), {"state|signup-error|direction|radius|12", "state|signup-error|contrast|#9a9a9a|#f4f1ea|False",
                                           "state|signup-error|off-token|#9a9a9a"})
        self.assertTrue((self.root / "pass1" / "1440-signup-error.png").is_file())
        self.assertIn("(fill #email (12 characters) → select an option in #size → check #terms → click #send → wait for #error): 3 new", self.md)

    def test_a_nested_menu(self):
        self.assertEqual(self.rows["nested"]["new"], ["state|nested|direction|radius|20"], "only the submenu is rounded")
        self.assertIn("div#sub", self.keys["state|nested|direction|radius|20"]["where"])

    def test_a_shortcut_a_wait_and_typing(self):
        row = self.rows["search"]
        self.assertEqual((row["measured"], row["new"]), (True, []))
        self.assertGreater(row["text_delta"], 0, "the dialog opened")

    def test_a_client_route_is_measured_and_a_link_is_not(self):
        self.assertEqual((self.rows["settings"]["client_route"], self.rows["settings"]["navigated"]), ("/settings", None))
        self.assertEqual(self.rows["settings"]["new"], ["state|settings|direction|shadow|box-shadow"])
        self.assertIn("client route /settings", self.md)
        self.assertEqual((self.rows["away"]["navigated"], self.rows["away"]["measured"]), ("/theme-media.html", False))

    def test_a_server_rendered_form_is_the_same_page(self):
        row = self.rows["lookup"]
        self.assertEqual((row["reloaded"], row["navigated"], row["measured"]), (True, None, True))
        self.assertIn("(fill #berth (18 characters) → click #find), the page loaded again: nothing new measured", self.md)

    def test_each_state_has_its_own_storage(self):
        self.assertLess(self.rows["dismiss"]["text_delta"], 0, "dismissing removes the notice")
        self.assertEqual(self.rows["after-dismiss"]["text_delta"], 0, "a later state still has the notice: nothing stored leaked into it")

    def test_an_error_page_is_logged_without_its_query(self):
        self.assertEqual(self.rows["gone"]["navigated"], "/missing.html")
        http = [k for k in self.keys if k.startswith("runtime|HTTP 404")]
        self.assertEqual(len(http), 1, http)
        self.assertTrue(http[0].endswith("/missing.html"), http[0])
        self.assertIn("runtime|console error: signup rejected by the harbour office, booking form value: …", self.keys,
                      "a console line that repeats a typed value, removed before the key is cut")
        for f in self.root.rglob("*"):
            if f.is_file() and f.suffix != ".png" and f.name != "states.json":
                text = f.read_text(encoding="utf-8", errors="replace")
                for form in (SPACED, "LEAK+me+7731", "LEAK%20me%207731"):
                    self.assertNotIn(form, text, f)

    def test_a_failed_step(self):
        self.assertFalse(self.rows["broken"]["measured"])
        self.assertIn("runtime|state broken at 390: step 2 (click #nope) failed", " ".join(self.keys))
        self.assertFalse((self.root / "pass1" / "390-broken.png").exists())

    def test_the_contract_at_390(self):
        self.assertEqual(self.keys["direction|radius|8"]["widths"], [390])
        self.assertEqual(self.keys["direction|shadow|box-shadow"]["widths"], [390])
        self.assertEqual(self.ev["direction"]["narrower"], [{"width": 390, "aspects": ["corner radii", "shadows"]}])
        self.assertIn("Off only at narrower widths, each with a `direction` finding above: corner radii, shadows at 390.", self.md)
        self.assertIn("0 direction aspect(s) off at 1440 and 2 more at narrower widths", self.out)

    def test_the_page_itself_is_clean(self):
        page = {k for k in self.keys if not k.startswith(("state|", "runtime|"))}
        self.assertEqual(page, {"direction|radius|8", "direction|shadow|box-shadow"}, "a fluid type scale is not over budget")

    def test_a_typed_value_is_written_nowhere(self):
        self.assertIn('"… is not an email address"', self.md, "the page echoed it into faint text, and the contrast finding quotes it")
        for f in self.root.rglob("*"):
            if f.is_file() and f.suffix != ".png" and f.name != "states.json":
                text = f.read_text(encoding="utf-8", errors="replace")
                self.assertNotIn(TOKEN, text, f)
                self.assertNotIn(TOKEN[:6], text, f"a fragment of the value in {f}")

    def test_the_dossier(self):
        run(["dossier", str(self.root)])
        doc = (self.root / "dossier.html").read_text(encoding="utf-8")
        self.assertIn("(click #more → click #sub-toggle): 1 new finding(s)", doc)
        self.assertIn("(click <code>#to-settings</code>), client route /settings: 1 new finding(s)", doc)
        self.assertIn("Off only at narrower widths in pass1: corner radii, shadows at 390.", doc)
        self.assertIn("(fill #berth (18 characters) → click #find), the page loaded again: nothing new measured", doc)
        self.assertNotIn(TOKEN, doc)

    def test_one_step_in_a_file_is_the_same_as_the_flag(self):
        flag = json.loads((self.root / "flag" / "evidence.json").read_text(encoding="utf-8"))
        file = json.loads((self.root / "file" / "evidence.json").read_text(encoding="utf-8"))
        self.assertEqual(flag["states"], file["states"])
        self.assertEqual([f["key"] for f in flag["findings"]], [f["key"] for f in file["findings"]])
        self.assertEqual(flag["states"][0]["action"], "click")
        self.assertEqual(flag["states"][0]["selector"], "#more")


if __name__ == "__main__":
    unittest.main()
