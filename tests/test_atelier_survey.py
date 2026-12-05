"""Tests for atelier 0.4: colour schemes in the contract, the controls budget, and the multi-route survey.

Pure functions run everywhere. The browser tests capture tests/fixtures/atelier/site/ and the theme pages, and serve a
small signed-in app from 127.0.0.1 to test redirects and --storage-state; they skip when Playwright or Chromium is
missing. No test touches the network beyond localhost.
"""
import contextlib
import copy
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

SITE = FIXTURES / "site"
SITE_DIRECTION = SITE / "direction.json"
TOKEN = "s3cret-session-token-81f2"


def direction():
    return copy.deepcopy(json.loads(SITE_DIRECTION.read_text(encoding="utf-8")))


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        at.main(argv)
    return buf.getvalue()


def anatomy(**over):
    base = {"viewportFills": {}, "textArea": 0, "elements": 0, "gaps": {}, "radii": {}, "controls": {}, "lines": []}
    base.update(over)
    return base


BTN = "#b4441c|#ffffff|4|no border|16|700|40|none"
GHOST = "none|#1d1f1c|4|1 #1d1f1c|16|400|40|none"
SQUARE = "#1d1f1c|#f4f1ea|0|no border|16|700|48|none"


def page(route, sizes=(16, 32), controls=(BTN,), findings=(), scheme="light", radii=("4",)):
    fonts = {f"Verdana|{s}|400": 10 for s in sizes}
    m = measure(fonts=fonts, anatomy=anatomy(controls={c: {"count": 1, "selector": "button", "text": "Go"} for c in controls},
                                             radii={r: {"count": 1, "selector": "button"} for r in radii}))
    return {"route": route, "scheme": scheme, "m": m, "ev": {"findings": list(findings)}}


class Schemes(unittest.TestCase):
    def test_fixture_direction_is_valid(self):
        self.assertEqual(at.validate_direction(direction()), [])

    def test_scheme_mistakes_are_named(self):
        d = direction()
        d["schemes"] = {"dark": {"grund": "#101010", "display": "Inter", "ink": "white", "colours": {"ok": "green"}}, "sepia": {"ground": "#f0e0c0"}}
        d["controls_max"] = 0
        errs = "\n".join(at.validate_direction(d))
        for needle in ("schemes.dark: 'grund' cannot change per scheme", "did you mean 'ground'", "schemes.dark: 'display' cannot change",
                       "schemes.dark: ink must be a hex", "schemes.dark: colours.ok must be hex", "schemes.sepia: unknown scheme",
                       "controls_max must be a whole number"):
            self.assertIn(needle, errs)
        self.assertIn("schemes must be an object", "\n".join(at.validate_direction(dict(direction(), schemes=["dark"]))))

    def test_a_scheme_overrides_colour_only(self):
        d = direction()
        d["colours"] = {"rule": "--rule", "ok": "#2f7d4a"}
        d["schemes"]["dark"]["colours"] = {"ok": "#5fbf7f"}
        dark = at.for_scheme(d, "dark")
        self.assertEqual((dark["ground"], dark["ink"], dark["display"], dark["radii"]), ("#15171a", "#e8e4da", "Georgia", [0, 4]))
        self.assertEqual(dark["colours"], {"rule": "--rule", "ok": "#5fbf7f"})
        self.assertIs(at.for_scheme(d, "light"), d)
        self.assertIs(at.for_scheme(d, None), d)
        self.assertEqual(d["colours"]["ok"], "#2f7d4a", "the shared direction is not changed")

    def test_dark_is_checked_against_the_dark_palette(self):
        m = measure(ground="#15171a", text=[text_group("#e8e4da", "#15171a", selector="p")])
        res = at.direction_conformance(m, direction(), 1440, [], scheme="dark")
        self.assertEqual({f["key"] for f in res["findings"] if f["key"].startswith(("direction|ground", "direction|colour|#", "direction|scheme"))}, set())
        light = at.direction_conformance(m, direction(), 1440, [])
        self.assertIn("direction|ground|ground", {f["key"] for f in light["findings"]}, "without the scheme it is the light contract")
        self.assertEqual(res["scheme"], "dark")

    def test_an_unrendered_theme_is_one_finding_not_a_palette_of_them(self):
        m = measure(ground="#f4f1ea", text=[text_group("#1d1f1c", "#f4f1ea"), text_group("#777777", "#f4f1ea", selector="small")])
        res = at.direction_conformance(m, direction(), 1440, [], scheme="dark")
        keys = {f["key"] for f in res["findings"]}
        self.assertIn("direction|scheme|dark", keys)
        self.assertFalse([k for k in keys if k.split("|")[1] in ("ground", "colour")], keys)
        self.assertIn("--dark-class", next(f["what"] for f in res["findings"] if f["key"] == "direction|scheme|dark"))

    def test_no_override_no_guard(self):
        d = direction()
        del d["schemes"]
        m = measure(ground="#f4f1ea")
        self.assertIsNone(at.scheme_not_rendered(m, d, "dark"))
        self.assertIsNone(at.scheme_not_rendered(m, direction(), None))
        self.assertIsNone(at.scheme_not_rendered(measure(ground="#15171a"), direction(), "dark"))

    def test_accent_share_uses_the_scheme_accent(self):
        m = measure(ground="#15171a", anatomy=anatomy(viewportFills={"#e07a4f": 1440 * 900 * 0.2, "#15171a": 1440 * 900 * 0.8}))
        dark = at.build_evidence("x", {1440: m}, direction=direction(), scheme="dark")
        self.assertAlmostEqual(dark["anatomy"]["accent_share"], 0.2, places=2)
        light = at.build_evidence("x", {1440: m}, direction=direction())
        self.assertFalse(light["anatomy"]["accent_share"], "the light accent is not on the page")

    def test_controls_budget_on_one_page(self):
        m = measure(anatomy=anatomy(controls={k: {"count": 2, "selector": "button", "text": "x"} for k in (BTN, GHOST, SQUARE)}))
        res = at.direction_conformance(m, direction(), 1440, [])
        f = next(f for f in res["findings"] if f["key"] == "direction|controls|controls")
        self.assertIn("3 distinct button styles", f["what"])
        self.assertIn("fill #b4441c, text #ffffff, radius 4px, no border, 16px/700, 40px tall", f["what"])
        self.assertIn(("Button styles", "off"), {(r["aspect"], r["result"]) for r in res["rows"]})
        two = measure(anatomy=anatomy(controls={k: {"count": 1, "selector": "b", "text": ""} for k in (BTN, GHOST)}))
        self.assertNotIn("direction|controls|controls", {f["key"] for f in at.direction_conformance(two, direction(), 1440, [])["findings"]})

    def test_control_labels(self):
        self.assertEqual(at.control_label("none|#111111|4 pill|no border|14|500|32|uppercase"),
                         "fill none, text #111111, radius 4px/pill, no border, 14px/500, 32px tall, uppercase")
        self.assertEqual(at.control_label("odd"), "odd")


class ThemeSetup(unittest.TestCase):
    def args(self, **over):
        base = dict(dark_class=None, dark_storage=None, dark_script=None, storage_state=None)
        base.update(over)
        return at.argparse.Namespace(**base)

    def test_hooks_apply_to_dark_only_and_notes_hold_no_values(self):
        a = self.args(dark_class=["dark"], dark_storage=["theme=dark", "auth=hunter2"])
        opts, notes = at.theme_setup(a, "dark")
        self.assertEqual(opts["color_scheme"], "dark")
        self.assertIn('"dark"', opts["init_script"])
        self.assertIn("localStorage.setItem(\"auth\", \"hunter2\")", opts["init_script"])
        self.assertEqual(notes, ["class dark on <html>", "localStorage theme set", "localStorage auth set"])
        self.assertNotIn("hunter2", json.dumps(notes))
        light, notes = at.theme_setup(a, "light")
        self.assertEqual((light, notes), ({"color_scheme": "light"}, []))

    def test_storage_state_is_passed_not_recorded(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            fh.write("{}")
        opts, notes = at.theme_setup(self.args(storage_state=fh.name), None)
        self.assertEqual(opts, {"storage_state": fh.name})
        self.assertEqual(notes, ["signed in with --storage-state"])
        Path(fh.name).unlink()

    def test_hooks_need_the_dark_scheme_and_valid_values(self):
        with self.assertRaises(SystemExit) as e:
            at._check_setup(self.args(dark_class=["dark"]), [None])
        self.assertIn("use them with the dark scheme", str(e.exception))
        with self.assertRaises(SystemExit) as e:
            at._check_setup(self.args(dark_storage=["theme"]), ["dark"])
        self.assertIn("KEY=VALUE", str(e.exception))
        with self.assertRaises(SystemExit) as e:
            at._check_setup(self.args(storage_state="/no/such/auth.json"), [None])
        self.assertIn("no such file", str(e.exception))
        at._check_setup(self.args(dark_class=["dark"]), ["light", "dark"])


class Routes(unittest.TestCase):
    def test_routes_resolve_on_one_site(self):
        self.assertEqual(at.resolve_routes("https://ex.com/app/", ["/pricing", "docs", "https://ex.com/a#x", "/pricing"]),
                         ["https://ex.com/app/", "https://ex.com/pricing", "https://ex.com/app/docs", "https://ex.com/a"])
        with self.assertRaises(SystemExit) as e:
            at.resolve_routes("https://ex.com/", ["https://other.com/"])
        self.assertIn("not on the surveyed site", str(e.exception))
        start = "file:///srv/site/index.html"
        self.assertEqual(at.resolve_routes(start, ["/pricing.html", "docs/guide.html"]),
                         [start, "file:///srv/site/pricing.html", "file:///srv/site/docs/guide.html"])
        with self.assertRaises(SystemExit):
            at.resolve_routes(start, ["../secrets.html"])

    def test_discovery_follows_only_safe_same_site_pages(self):
        start = "https://ex.com/"
        hrefs = ["/pricing", "/pricing?x=1", "/pricing#plans", "https://EX.com/docs/", "/logout", "/account/sign-out", "/users/3/delete",
                 "/Unsubscribe", "/report.pdf", "/logo.svg", "mailto:a@b.c", "javascript:void(0)", "https://other.com/", "/", "#top",
                 "/blog/post.html", "/a", "/b", "/billing/cancel", "/admin/impersonate/4", "/settings/disable-2fa"]
        self.assertEqual(at.discover_routes(start, hrefs, 10),
                         ["https://ex.com/pricing", "https://ex.com/docs/", "https://ex.com/blog/post.html", "https://ex.com/a", "https://ex.com/b"])
        self.assertEqual(len(at.discover_routes(start, hrefs, 2)), 2)
        self.assertEqual(at.discover_routes(start, ["/border", "/preset", "/disclosure", "/orders-history", "/order", "/a/log-out", "/x.delete.html"], 9),
                         ["https://ex.com/border", "https://ex.com/preset", "https://ex.com/disclosure", "https://ex.com/orders-history"],
                         "whole words only")
        project = "file:///srv/acme-payments/order-portal/index.html"
        self.assertEqual(at.discover_routes(project, ["pricing.html", "cancel.html"], 5), ["file:///srv/acme-payments/order-portal/pricing.html"],
                         "the folder a local site sits in is not part of the check")
        local = "file:///srv/site/index.html"
        self.assertEqual(at.discover_routes(local, ["pricing.html", "../up.html", "file:///etc/passwd", "logout.html"], 5),
                         ["file:///srv/site/pricing.html"])

    def test_hash_routes_are_routes_and_anchors_are_not(self):
        self.assertEqual(at.resolve_routes("http://app/#/home", ["/#/settings", "/#!/billing", "/#top"]),
                         ["http://app/#/home", "http://app/#/settings", "http://app/#!/billing", "http://app/"])
        self.assertEqual(at.discover_routes("http://app/", ["#/settings", "#top", "/#/settings", "#/account/delete"], 5),
                         ["http://app/#/settings"])
        self.assertEqual(at.route_label("http://app/#/settings", "http://app/"), "/#/settings")
        self.assertEqual(at.route_slug("/#/settings"), "settings")
        self.assertEqual(at.route_slug("/#!/billing/plans"), "billing-plans")

    def test_normalisation_is_not_a_redirect(self):
        for a, b in (("http://Ex.com/pricing", "http://ex.com/pricing/"), ("https://ex.com:443/a%20b", "https://ex.com/a b"),
                     ("http://ex.com:80/", "http://ex.com"), ("http://ex.com/a#top", "http://ex.com/a")):
            self.assertTrue(at._same_url(a, b), (a, b))
        for a, b in (("http://ex.com/a", "http://ex.com/login"), ("http://ex.com/a?x=1", "http://ex.com/a"),
                     ("http://ex.com/#/a", "http://ex.com/#/b"), ("http://ex.com:8080/", "http://ex.com/")):
            self.assertFalse(at._same_url(a, b), (a, b))

    def test_slugs_cannot_leave_the_output_folder(self):
        for label in ("/../../etc/passwd", "/..", "/a/./b", "/%2e%2e/x", "/ü/ß", "/a?b=../c"):
            slug = at.route_slug(label)
            self.assertRegex(slug, r"^[a-z0-9_-]+$", label)
            self.assertNotIn("..", slug)
        self.assertEqual(at.route_slug("/"), "home")
        self.assertEqual(at.route_slug("/docs/guide.html"), "docs-guide")
        self.assertEqual(at.route_slug("/docs/guide", ["docs-guide"]), "docs-guide-2")
        self.assertEqual(at.route_label("file:///srv/site/docs/a.html", "file:///srv/site/index.html"), "/docs/a.html")
        self.assertEqual(at.route_label("https://ex.com/p?q=1", "https://ex.com/"), "/p?q=1")


class SignInWall(unittest.TestCase):
    def test_most_routes_on_one_page_is_a_wall(self):
        rows = [{"route": "/a", "landed_on": "/login"}, {"route": "/b", "landed_on": "/login", "same_as": "/a"}, {"route": "/c"}]
        self.assertEqual(at.sign_in_wall(rows), ("/login", 2))
        self.assertEqual(at.sign_in_wall(rows[:1] + [{"route": "/c"}, {"route": "/d"}]), (None, 0), "one redirect is not a wall")
        self.assertEqual(at.sign_in_wall([{"route": "/a", "landed_on": "/x"}, {"route": "/b", "landed_on": "/y"}]), (None, 0))
        self.assertEqual(at.sign_in_wall([{"route": "/a", "error": "x"}]), (None, 0))


class SurveySummary(unittest.TestCase):
    def test_budgets_add_up_across_routes_and_one_offs_are_inventory(self):
        pages = [page("/", sizes=(16, 32)), page("/pricing", sizes=(13, 16, 32), controls=(BTN, GHOST)),
                 page("/docs", sizes=(16, 20, 32), controls=(SQUARE,), radii=("0",))]
        sv = at.survey_summary(pages, direction())
        keys = {f["key"] for f in sv["findings"]}
        self.assertEqual(keys, {"survey|type-sizes|light", "survey|controls|light"})
        light = sv["schemes"]["light"]
        self.assertEqual([(r["budget"], r["result"]) for r in light["budgets"]],
                         [("Type sizes", "off"), ("Button styles", "off"), ("Corner radii", "ok")])
        self.assertEqual({x["size"]: x["routes"] for x in light["sizes"]}[13.0], ["/pricing"])
        self.assertEqual(light["controls"][0]["routes"], ["/", "/pricing"], "the most widely used style first")
        ok = at.survey_summary(pages[:1], direction())
        self.assertEqual(ok["findings"], [])
        self.assertEqual(at.survey_summary(pages)["findings"], [], "without a direction it is inventory only")

    def test_findings_seen_on_several_routes_are_grouped(self):
        shared = {"key": "contrast|#8f8f8f|#f4f1ea", "check": "contrast", "confidence": "measured", "what": "2.86:1", "where": "p.footnote"}
        once = {"key": "contrast|#999|#fff", "check": "contrast", "confidence": "measured", "what": "2.8:1", "where": "p"}
        sv = at.survey_summary([page("/", findings=[shared, once]), page("/a", findings=[shared]), page("/b", findings=[shared])])
        self.assertEqual([(x["key"], x["routes"]) for x in sv["schemes"]["light"]["shared"]], [(shared["key"], ["/", "/a", "/b"])])

    def test_budgets_once_and_an_unrendered_scheme_collapses(self):
        miss = {"key": "direction|scheme|dark", "check": "direction", "confidence": "measured", "what": "x", "where": "ground"}
        pages = [page("/", sizes=(13, 16, 20, 32)), page("/a"), page("/", scheme="dark", sizes=(13, 16, 20, 32), findings=[miss]),
                 page("/a", scheme="dark", findings=[miss])]
        sv = at.survey_summary(pages, direction())
        keys = [f["key"] for f in sv["findings"]]
        self.assertEqual(keys, ["survey|type-sizes|light", "survey|scheme|dark"])
        self.assertIn("did not render on any of the 2 routes", sv["findings"][1]["what"])
        self.assertTrue(sv["schemes"]["dark"]["not_rendered"])
        dark_first = at.survey_summary([pages[2], pages[3], pages[0], pages[1]], direction())
        self.assertEqual([f["key"] for f in dark_first["findings"]], ["survey|scheme|dark", "survey|type-sizes|light"],
                         "an unrendered first scheme hands the budgets to the next")
        self.assertTrue(dark_first["schemes"]["light"]["inventory"])
        partial = at.survey_summary([page("/", scheme="dark", findings=[miss]), page("/a", scheme="dark")], direction())
        self.assertIn("on 1 of 2 routes: /", partial["findings"][0]["what"])

    def test_render_escapes_page_text(self):
        sv = at.survey_summary([page("/a|b")])
        doc = at.render_survey({"target": "https://ex.com/", "captured_at": "now", "widths": [1440], "scheme_names": ["light"],
                                "setup": ["class x|y on <html>"], "routes": [{"route": "/a|b", "scheme": "light", "folder": "a-b",
                                                                              "measured": 0, "uncertain": 0, "off": None}],
                                "wall": None, "findings": [], "summary": sv})
        self.assertIn("/a\\|b", doc)
        self.assertIn("x\\|y", doc)
        self.assertNotIn("| /a|b |", doc)


class Docs(unittest.TestCase):
    def test_survey_is_documented(self):
        skill = FIXTURES.parents[2] / "skills" / "atelier"
        survey = (skill / "references" / "survey.md").read_text(encoding="utf-8")
        for flag in ("--routes", "--discover", "--max-routes", "--schemes", "--storage-state", "--dark-class", "--dark-storage", "--dark-script"):
            self.assertIn(flag, survey, flag)
        self.assertIn("references/survey.md", (skill / "SKILL.md").read_text(encoding="utf-8"))
        contract = (skill / "references" / "contract.md").read_text(encoding="utf-8")
        for field in ("`schemes`", "`controls_max`"):
            self.assertIn(field, contract)


class _App(http.server.BaseHTTPRequestHandler):
    """A signed-in app: every page but /login redirects there without the session cookie. Records each path asked for."""
    seen = []
    PAGES = {"/": ("Moorings", "/pricing /docs /logout"), "/pricing": ("Pricing", "/"), "/docs": ("Guide", "/"), "/login": ("Sign in", "")}

    def log_message(self, *a):  # quiet
        pass

    def do_GET(self):
        path = self.path.split("?")[0]
        type(self).seen.append(path)
        signed_in = f"session={TOKEN}" in (self.headers.get("Cookie") or "")
        if path == "/logout":
            self.send_response(302)
            self.send_header("Set-Cookie", "session=; Max-Age=0; Path=/")
            self.send_header("Location", "/login")
            self.end_headers()
            return
        if path not in self.PAGES and signed_in:
            self.send_error(404)
            return
        if path not in self.PAGES or (path != "/login" and not signed_in):
            self.send_response(302)
            self.send_header("Location", "/login?return_to=" + path)  # like real apps: the query differs per route
            self.end_headers()
            return
        title, links = self.PAGES[path]
        nav = "".join(f'<a href="{h}">{h}</a> ' for h in links.split())
        body = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{title}</title></head>'
                f'<body style="margin:0;background:#f4f1ea;color:#1d1f1c;font:16px Verdana,sans-serif">'
                f'<nav>{nav}</nav><main><h1 style="font:400 32px Georgia,serif">{title}</h1><p>Text.</p></main></body></html>').encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@unittest.skipUnless(browser_available(), "Playwright with Chromium is not installed")
class SurveyEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.out = cls.root / "site"
        run(["survey", str(SITE / "index.html"), "--out", str(cls.out), "--discover", "--direction", str(SITE_DIRECTION),
             "--schemes", "light", "--settle", "100"])
        cls.sv = json.loads((cls.out / "survey.json").read_text(encoding="utf-8"))
        cls.md = (cls.out / "survey.md").read_text(encoding="utf-8")
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _App)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def test_discovery_on_a_local_site(self):
        self.assertEqual([r["route"] for r in self.sv["routes"]], ["/index.html", "/pricing.html", "/docs/guide.html"])
        for r in self.sv["routes"]:
            self.assertTrue((self.out / r["folder"] / "evidence.json").is_file(), r)
            self.assertTrue((self.out / r["folder"]).resolve().is_relative_to(self.out.resolve()))

    def test_product_budgets_fail_where_every_page_passes(self):
        keys = {f["key"] for f in self.sv["findings"]}
        self.assertEqual(keys, {"survey|type-sizes|light", "survey|controls|light"})
        for r in self.sv["routes"]:
            ev = json.loads((self.out / r["folder"] / "evidence.json").read_text(encoding="utf-8"))
            rows = {row["aspect"]: row["result"] for row in ev["direction"]["rows"]}
            self.assertEqual((rows["Type sizes"], rows["Button styles"]), ("ok", "ok"), r["route"])
            self.assertEqual([f["key"] for f in ev["findings"] if f["check"] == "direction"], [],
                             f"{r['route']} conforms on its own (tokens read from a file:// sheet)")

    def test_the_shared_defect_is_seen_on_every_route(self):
        shared = self.sv["summary"]["schemes"]["light"]["shared"]
        contrast = [x for x in shared if x["check"] == "contrast"]
        self.assertEqual(len(contrast), 1)
        self.assertEqual(len(contrast[0]["routes"]), 3)
        self.assertIn("Seen on more than one route", self.md)
        self.assertIn("13px (only /pricing.html)", self.md)

    def test_a_dark_scheme_the_site_lacks_is_one_finding(self):
        out = self.root / "dark"
        run(["survey", str(SITE / "index.html"), "--out", str(out), "--routes", "pricing.html", "--direction", str(SITE_DIRECTION),
             "--settle", "100"])
        sv = json.loads((out / "survey.json").read_text(encoding="utf-8"))
        self.assertEqual(sv["scheme_names"], ["light", "dark"], "the direction's schemes are surveyed by default")
        self.assertIn("survey|scheme|dark", {f["key"] for f in sv["findings"]})
        self.assertTrue((out / "dark" / "pricing" / "evidence.md").is_file())

    def test_every_route_behind_a_sign_in_is_reported_once(self):
        out = self.root / "wall"
        _App.seen = []
        run(["survey", self.base + "/", "--out", str(out), "--routes", "/pricing", "/docs", "--settle", "100"])
        sv = json.loads((out / "survey.json").read_text(encoding="utf-8"))
        self.assertEqual(sv["wall"], "/login")
        self.assertEqual(sv["findings"][0]["key"], "survey|wall")
        self.assertEqual(len([r for r in sv["routes"] if r.get("folder")]), 1, "the sign-in page is measured once")
        self.assertEqual([r.get("same_as") for r in sv["routes"]], [None, "/", "/"])
        self.assertIn("Routes landed on one page", (out / "survey.md").read_text(encoding="utf-8"))
        self.assertIn("every route landed on /login", sv["findings"][0]["what"])

    def test_signed_in_survey_with_storage_state(self):
        state = self.root / "auth.json"
        state.write_text(json.dumps({"cookies": [{"name": "session", "value": TOKEN, "domain": "127.0.0.1", "path": "/", "expires": -1,
                                                  "httpOnly": True, "secure": False, "sameSite": "Lax"}], "origins": []}), encoding="utf-8")
        out = self.root / "signed-in"
        _App.seen = []
        with self.assertRaises(SystemExit) as e:
            run(["survey", self.base + "/", "--out", str(out), "--discover", "--storage-state", str(state)])
        self.assertIn("--discover is off while signed in", str(e.exception))
        run(["survey", self.base + "/", "--out", str(out), "--routes", "/pricing", "/docs", "--storage-state", str(state), "--settle", "100"])
        sv = json.loads((out / "survey.json").read_text(encoding="utf-8"))
        self.assertIsNone(sv["wall"])
        self.assertEqual([r["route"] for r in sv["routes"]], ["/", "/pricing", "/docs"])
        self.assertNotIn("/login", _App.seen)
        self.assertEqual(sv["setup"], ["signed in with --storage-state"])
        self.assertNotIn("survey|wall", {f["key"] for f in sv["findings"]})
        written = "".join(p.read_text(encoding="utf-8", errors="replace") for p in out.rglob("*") if p.suffix in (".json", ".md"))
        self.assertNotIn(TOKEN, written)
        self.assertNotIn(str(state), written, "the storage state's path is not recorded either")
        self.assertFalse([p for p in out.rglob("*.json") if p.name not in ("survey.json", "evidence.json")], "nothing is copied")

    def test_discovery_never_requests_a_sign_out_link(self):
        _App.seen = []
        run(["survey", self.base + "/", "--out", str(self.root / "disc"), "--discover", "--settle", "100"])
        self.assertIn("/", _App.seen)
        self.assertNotIn("/logout", _App.seen)

    def test_a_folder_the_survey_did_not_make_is_never_removed(self):
        out = self.root / "keep"
        (out / "docs").mkdir(parents=True)
        (out / "docs" / "notes.txt").write_text("mine", encoding="utf-8")
        run(["survey", self.base + "/", "--out", str(out), "--routes", "/pricing", "/docs", "--settle", "100"])
        self.assertEqual((out / "docs" / "notes.txt").read_text(encoding="utf-8"), "mine", "a same-page route keeps a folder it found")
        self.assertFalse((out / "pricing").exists(), "a folder this run made for a same-page route is removed")

    def test_named_routes_are_never_cut(self):
        out = self.root / "many"
        run(["survey", str(SITE / "index.html"), "--out", str(out), "--routes", "pricing.html", "docs/guide.html", "--max-routes", "1",
             "--discover", "--schemes", "light", "--settle", "100"])
        sv = json.loads((out / "survey.json").read_text(encoding="utf-8"))
        self.assertEqual([r["route"] for r in sv["routes"]], ["/index.html", "/pricing.html", "/docs/guide.html"])

    def test_an_error_route_is_flagged(self):
        state = self.root / "auth404.json"
        state.write_text(json.dumps({"cookies": [{"name": "session", "value": TOKEN, "domain": "127.0.0.1", "path": "/", "expires": -1,
                                                  "httpOnly": True, "secure": False, "sameSite": "Lax"}], "origins": []}), encoding="utf-8")
        out = self.root / "missing"
        run(["survey", self.base + "/", "--out", str(out), "--routes", "/gone", "--storage-state", str(state), "--settle", "100"])
        sv = json.loads((out / "survey.json").read_text(encoding="utf-8"))
        self.assertEqual([r.get("status") for r in sv["routes"]], [None, 404])
        self.assertIn("survey|status|/gone|", {f["key"] for f in sv["findings"]})
        self.assertIsNone(sv["wall"])

    def test_redirected_capture_says_where_it_landed(self):
        out = self.root / "landed"
        run(["capture", self.base + "/pricing", "--out", str(out), "--widths", "1440", "--settle", "100", "--tabs", "0", "--no-reduced-motion"])
        ev = json.loads((out / "evidence.json").read_text(encoding="utf-8"))
        self.assertIn(f"landed on {self.base}/login", ev["setup"], "scheme, host and path only: no query, which can carry a token")

    def test_dark_theme_hooks(self):
        common = ["--widths", "1440", "--settle", "100", "--tabs", "0", "--no-reduced-motion", "--scheme", "dark", "--direction", str(SITE_DIRECTION)]
        cases = [("theme-media.html", [], True), ("theme-class.html", [], False), ("theme-class.html", ["--dark-class", "dark"], True),
                 ("theme-class.html", ["--dark-storage", "theme=dark"], True)]
        for name, hooks, dark in cases:
            with self.subTest(page=name, hooks=hooks):
                out = self.root / ("theme-" + "-".join([name] + hooks).replace("=", "-"))
                run(["capture", str(FIXTURES / name), "--out", str(out)] + common + hooks)
                ev = json.loads((out / "evidence.json").read_text(encoding="utf-8"))
                keys = {f["key"] for f in ev["findings"]}
                self.assertEqual("direction|scheme|dark" not in keys, dark, keys)
                if dark:
                    self.assertFalse({k for k in keys if k.startswith(("direction|ground", "direction|colour|#"))}, keys)
        with self.assertRaises(SystemExit):
            run(["capture", str(FIXTURES / "theme-class.html"), "--out", str(self.root / "x"), "--dark-class", "dark"])


if __name__ == "__main__":
    unittest.main()
