"""Tests for atelier 0.9: each finding traced to the CSS rule, file and line that set its value.

Pure functions run everywhere; the browser tests serve tests/fixtures/atelier/source.html (one element per cascade
case, a Sass source map written by Dart Sass 1.83.0) over a local HTTP server and skip when Playwright or Chromium is
missing. No test touches the network.
"""
import contextlib
import functools
import http.server
import io
import json
import os
import shutil
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

try:  # `python -m unittest discover -s tests` puts tests/ on the path; `-m unittest tests.x` imports the package
    from test_atelier_tools import FIXTURES, at, browser_available
except ImportError:  # pragma: no cover
    from tests.test_atelier_tools import FIXTURES, at, browser_available

REPO = Path(__file__).resolve().parent.parent
DIRECTION = FIXTURES / "states-direction.json"
DEV_ID = "tests/fixtures/atelier/styles/badge.css"  # where a Vite dev server would say the injected <style> came from
DEV_ID2 = "tests/fixtures/atelier/styles/chip.css"


def call(argv, env=None):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), mock.patch.dict(os.environ, env or {}, clear=False):
        try:
            code = at.main(argv)
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else 2
    return code, out.getvalue(), err.getvalue()


def decl(name, value, important=False, ranged=True):
    d = {"name": name, "value": value + (" !important" if important else "")}
    if important:
        d["important"] = True
    if ranged:
        d["range"] = {"startLine": 0, "startColumn": 0, "endLine": 0, "endColumn": 1}
    return d


def rule(selector, *decls, layers=None, origin="regular"):
    r = {"selectorList": {"text": selector}, "origin": origin, "style": {"cssProperties": list(decls)}}
    if layers:
        r["layers"] = [{"text": x} for x in layers]
    return {"rule": r}


class SourceMaps(unittest.TestCase):
    def test_a_map_dart_sass_wrote(self):
        smap = json.loads((FIXTURES / "styles" / "cards.css.map").read_text(encoding="utf-8"))
        scss = (FIXTURES / "styles" / "cards.scss").read_text(encoding="utf-8").splitlines()
        css = (FIXTURES / "styles" / "cards.css").read_text(encoding="utf-8").splitlines()
        for needle in ("border-radius", "box-shadow"):
            gl = next(i for i, x in enumerate(css) if needle in x)
            src, line, _col = at.map_lookup(smap, gl, css[gl].index(needle))
            self.assertEqual(src, "cards.scss")
            self.assertIn(needle, scss[line])

    def test_source_root_is_joined_as_a_path(self):
        smap = {"version": 3, "sourceRoot": "src", "sources": ["a.scss"], "mappings": "AAAA"}
        self.assertEqual(at.map_lookup(smap, 0, 0), ("src/a.scss", 0, 0))
        self.assertEqual(at.map_lookup(dict(smap, sourceRoot="http://h/src/"), 0, 0), ("http://h/src/a.scss", 0, 0))

    def test_an_unmapped_segment_ends_the_mapping_before_it(self):
        # Line 0: column 0 maps to a.scss:0:0; column 10 starts unmapped code (a one-field segment, "U" = 10).
        smap = {"version": 3, "sources": ["a.scss"], "mappings": "AAAA,U"}
        self.assertEqual(at.map_lookup(smap, 0, 4), ("a.scss", 0, 0))
        self.assertIsNone(at.map_lookup(smap, 0, 12))

    def test_a_map_is_decoded_once(self):
        smap = {"version": 3, "sources": ["a.scss"], "mappings": "AAAA;AACA,EAAE"}
        self.assertEqual(at.map_lookup(smap, 1, 4), ("a.scss", 1, 2))
        with mock.patch.object(at, "_vlq", side_effect=AssertionError("decoded again")):
            self.assertEqual(at.map_lookup(smap, 1, 0), ("a.scss", 1, 0))
            self.assertIsNone(at.map_lookup(smap, 7, 0))

    def test_vlq(self):
        self.assertEqual(at._vlq("AAAA"), [0, 0, 0, 0])
        self.assertEqual(at._vlq("D"), [-1])
        self.assertEqual(at._vlq("gB"), [16])
        self.assertIsNone(at.map_lookup({"mappings": "!!", "sources": ["a"]}, 0, 0))
        self.assertIsNone(at.map_lookup({"mappings": "AAAA", "sources": []}, 0, 0))

    def test_only_a_data_uri_or_the_captured_site_is_fetched(self):
        target = "http://127.0.0.1:5173/app"
        with mock.patch.object(at.urllib.request.OpenerDirector, "open", side_effect=AssertionError("never fetched")):
            for sheet, mp in (("http://127.0.0.1:5173/a.css", "file:///etc/hosts"),
                              ("http://127.0.0.1:5173/a.css", "http://169.254.169.254/latest/meta-data/x.map"),
                              ("http://127.0.0.1:5173/a.css", "http://127.0.0.1:9999/a.css.map"),
                              # The page linked a stylesheet from an internal host: the map beside it is not read either.
                              ("http://10.0.0.5/admin.css", "admin.css.map"),
                              ("file:///Users/x/site/a.css", "a.css.map")):
                data, why = at._fetch_map(sheet, mp, target)
                self.assertIsNone(data)
                self.assertIn("not on the captured site", why)
            good = "data:application/json;base64,eyJ2ZXJzaW9uIjozLCJzb3VyY2VzIjpbImEuc2NzcyJdLCJtYXBwaW5ncyI6IkFBQUEifQ=="
            data, why = at._fetch_map("http://127.0.0.1:5173/a.css", good, target)
            self.assertEqual((data["sources"], why), (["a.scss"], None))
            big = "data:application/json," + "x" * (at.MAP_MAX_BYTES + 1)
            self.assertIn("over 5 MB", at._fetch_map("http://127.0.0.1:5173/a.css", big, target)[1])

    def test_a_large_map_is_refused_before_it_is_all_read(self):
        sent = {"bytes": 0}
        stopped = threading.Event()

        class Maps(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                self.send_response(200)
                if self.path == "/sized.map":  # says how big it is: refused from the header
                    self.send_header("Content-Length", str(at.MAP_MAX_BYTES * 4))
                    self.end_headers()
                    return
                if self.path == "/small.map":
                    body = b'{"version":3,"sources":["a.scss"],"mappings":"AAAA"}'
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                self.end_headers()  # no length: streamed until the reader stops
                try:
                    for _ in range(64):
                        self.wfile.write(b"x" * 1024 * 1024)
                        sent["bytes"] += 1024 * 1024
                except OSError:
                    pass
                finally:
                    stopped.set()
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Maps)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        try:
            self.assertIn("over 5 MB", at._fetch_map(base + "/a.css", "sized.map", base + "/")[1])
            self.assertEqual(at._fetch_map(base + "/a.css", "small.map", base + "/")[0]["sources"], ["a.scss"])
            # The same origin written another way (the host's case) is the captured site.
            port = srv.server_address[1]
            self.assertEqual(at._fetch_map(f"http://localhost:{port}/a.css", "small.map", f"http://LocalHost:{port}/")[0]["sources"], ["a.scss"])
            data, why = at._fetch_map(base + "/a.css", "endless.map", base + "/")
            self.assertIsNone(data)
            self.assertIn("over 5 MB", why)
            self.assertTrue(stopped.wait(10))
            self.assertLess(sent["bytes"], 32 * 1024 * 1024)  # the reader stopped at the cap; it did not take all 64 MB
        finally:
            srv.shutdown()
            srv.server_close()


class Paths(unittest.TestCase):
    def test_never_an_absolute_path_from_this_machine_or_a_query(self):
        target = "http://127.0.0.1:5173/app"
        here = Path.cwd().resolve()
        self.assertEqual(at.project_path(str(here / "src" / "Card.css"), target), "src/Card.css")
        outside = Path(tempfile.gettempdir()).resolve() / "elsewhere" / "theme" / "x.css"
        outside.parent.mkdir(parents=True, exist_ok=True)
        outside.write_text("", encoding="utf-8")
        try:
            self.assertEqual(at.project_path(str(outside), target), "…/theme/x.css")
        finally:
            shutil.rmtree(outside.parent.parent)
        self.assertEqual(at.project_path("http://127.0.0.1:5173/src/App.css?t=123", target), "/src/App.css")
        self.assertEqual(at.project_path("https://cdn.example.com/x.css?token=SECRET", target), "https://cdn.example.com/x.css")
        self.assertEqual(at.project_path("webpack://my-app/./src/a.scss", target), "src/a.scss")
        # Another machine's path (a dev server in a container): never whole.
        self.assertEqual(at.project_path("/home/someone/proj/src/a.scss", target), "…/src/a.scss")
        self.assertEqual(at.project_path("data:text/css,a{}", target), "data:")
        self.assertEqual(at.project_path("C:\\Users\\someone\\proj\\src\\a.scss", target), "…/src/a.scss")
        # The same origin however it is written: host case and a default port do not matter.
        self.assertEqual(at.project_path("HTTPS://Example.com:443/a.css", "https://example.com/"), "/a.css")
        self.assertEqual(at.project_path("src/a.scss\n::error::x", target), "src/a.scss ::error::x")


class Cascade(unittest.TestCase):
    NAMES = ("border-radius", "border-top-left-radius")

    def winner(self, matched):
        r, d, imp = at.Tracer._winner(matched, self.NAMES)
        return ((r or {}).get("selectorList", {}).get("text", "style attribute"), d["value"], imp)

    def test_the_cascade(self):
        later = {"matchedCSSRules": [rule(".a", decl("border-radius", "4px")), rule(".b", decl("border-top-left-radius", "11px"))]}
        self.assertEqual(self.winner(later), (".b", "11px", False))
        imp = {"matchedCSSRules": [rule(".imp", decl("border-radius", "7px", True)), rule("div.imp.x", decl("border-radius", "2px"))]}
        self.assertEqual(self.winner(imp), (".imp", "7px !important", True))
        inline = dict(imp, inlineStyle={"cssProperties": [decl("border-radius", "8px")]})
        self.assertEqual(self.winner(inline), (".imp", "7px !important", True))  # a rule's !important beats the attribute
        inline_imp = dict(imp, inlineStyle={"cssProperties": [decl("border-radius", "10px", True)]})
        self.assertEqual(self.winner(inline_imp), ("style attribute", "10px !important", True))
        plain_inline = {"matchedCSSRules": [rule(".a", decl("border-radius", "4px"))], "inlineStyle": {"cssProperties": [decl("border-radius", "8px")]}}
        self.assertEqual(self.winner(plain_inline), ("style attribute", "8px", False))
        layered = {"matchedCSSRules": [rule(".a", decl("border-radius", "3px", True), layers=["base"]),
                                       rule(".a", decl("border-radius", "9px", True), layers=["theme"])]}
        self.assertEqual(self.winner(layered)[1], "3px !important")  # important declarations reverse layer order
        one_layer = {"matchedCSSRules": [rule(".a", decl("border-radius", "3px", True), layers=["base"]),
                                         rule(".a.b", decl("border-radius", "5px", True), layers=["base"]),
                                         rule(".a", decl("border-radius", "9px", True), layers=["theme"])]}
        self.assertEqual(self.winner(one_layer)[0], ".a.b")  # within the winning layer, the last rule
        ua = {"matchedCSSRules": [rule("mark", decl("border-radius", "1px", ranged=False), origin="user-agent")]}
        self.assertEqual(self.winner(ua)[0], "mark")
        unranged = {"matchedCSSRules": [rule(".a", decl("border-radius", "4px", ranged=False))]}
        self.assertIsNone(at.Tracer._winner(unranged, self.NAMES))  # an expanded longhand is not a declaration

    def test_wording(self):
        self.assertEqual(at.describe_source({"traced": False, "why": "the element was gone"}), "not traced: the element was gone")
        s = at.describe_source({"traced": True, "origin": "stylesheet", "selector": ".tok", "file": "src/a.css", "line": 4,
                                "declared": "border-radius: var(--r)", "tokens": [{"name": "--r", "value": "16px", "selector": ":root",
                                                                                   "file": "src/tokens.css", "line": 2}]})
        self.assertEqual(s, "`.tok` in src/a.css:4: `border-radius: var(--r)`; --r = 16px, from `:root` in src/tokens.css:2")
        self.assertEqual(at.describe_source({"traced": True, "origin": "stylesheet", "selector": ".a", "file": "/x.css", "line": 1,
                                             "column": 4812, "declared": "color: red"}), "`.a` in /x.css:1:4812: `color: red`")
        self.assertEqual(at.describe_source({"traced": True, "origin": "style attribute", "declared": "color: red"}),
                         "the element's style attribute: `color: red`")
        self.assertIn("a stylesheet the page's scripts built",
                      at.describe_source({"traced": True, "origin": "script-built stylesheet", "selector": ".b", "declared": "x: y"}))

    def test_hints_never_reach_evidence_and_keys_are_unchanged(self):
        f = at.trace_hint(at._finding("direction", "measured", 1440, "corner radius 12px", "p.card", key="direction|radius|12"), 3, "border-radius")
        before = (f["key"], f["what"], f["where"])
        at.attach_sources([f], {"sources": {"3|border-radius": {"traced": True, "origin": "stylesheet", "selector": ".card"}}})
        self.assertNotIn("trace", f)
        self.assertEqual(f["source"]["selector"], ".card")
        self.assertEqual((f["key"], f["what"], f["where"]), before)
        self.assertEqual(at.trace_hint({}, None, "border-radius"), {})  # no ref, nothing to trace
        self.assertEqual(at.trace_hint({}, 1, "outline"), {})  # not a family capture traces


class Annotations(unittest.TestCase):
    def test_file_and_line_only_for_a_file_in_the_working_folder(self):
        with mock.patch("pathlib.Path.cwd", return_value=REPO):
            src = {"traced": True, "file": "tests/fixtures/atelier/styles/source.css", "line": 22}
            self.assertEqual(at.annotation_place(src), "file=tests/fixtures/atelier/styles/source.css,line=22,")
            self.assertEqual(at.annotation_place(dict(src, file="/tests/fixtures/atelier/styles/source.css")),
                             "file=tests/fixtures/atelier/styles/source.css,line=22,")  # a dev server's path
            self.assertEqual(at.annotation_place(dict(src, served=True)), "file=tests/fixtures/atelier/styles/source.css,")
            for bad in (dict(src, file="src/missing.css"), dict(src, file="…/theme/x.css"), dict(src, file="../../etc/hosts"),
                        dict(src, traced=False), {}):
                self.assertEqual(at.annotation_place(bad), "", bad)


class Server:
    def __init__(self, root):
        self.root = root

    def __enter__(self):
        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(self.root)))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{self.server.server_address[1]}/source.html"

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()


class TraceOrder(unittest.TestCase):
    def test_the_directions_findings_are_traced_first_within_the_cap(self):
        class Fake:
            def __init__(self, page, target):
                pass

            def trace(self, ref, family):
                return {"traced": True, "ref": ref}

            def close(self):
                pass
        findings = [{"check": "contrast", "trace": {"ref": 1, "family": "color"}},
                    {"check": "direction", "trace": {"ref": 2, "family": "border-radius"}}]
        with mock.patch.object(at, "Tracer", Fake):
            out = at.trace_findings(None, "http://x/", findings, limit=1)
        self.assertTrue(out["2|border-radius"]["traced"])
        self.assertEqual(out["1|color"], {"traced": False, "why": "over the 1 elements traced per capture"})


@unittest.skipUnless(browser_available(), "Playwright with Chromium is not installed")
class SourceEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        site = cls.root / "site"
        shutil.copytree(FIXTURES / "styles", site / "styles")
        html = (FIXTURES / "source.html").read_text(encoding="utf-8").replace("{{DEV_ID}}", str(REPO / DEV_ID)).replace("{{DEV_ID2}}", str(REPO / DEV_ID2))
        (site / "source.html").write_text(html, encoding="utf-8")
        states = cls.root / "states.json"
        states.write_text(json.dumps([{"name": "drawer", "width": 1440, "steps": [{"click": "#open"}]}]), encoding="utf-8")
        common = ["--widths", "1440,390", "--settle", "100", "--tabs", "0", "--no-reduced-motion", "--direction", str(DIRECTION),
                  "--states", str(states)]
        cwd = os.getcwd()
        os.chdir(REPO)  # paths are reported relative to the working folder, as in a repository's CI
        try:
            with Server(site) as url:
                t = time.monotonic()
                cls.code = call(["capture", url, "--out", str(cls.root / "traced"), *common])[0]
                cls.traced_s = time.monotonic() - t
                t = time.monotonic()
                call(["capture", url, "--out", str(cls.root / "plain"), *common, "--no-trace"])
                cls.plain_s = time.monotonic() - t
        finally:
            os.chdir(cwd)
        cls.ev = json.loads((cls.root / "traced" / "evidence.json").read_text(encoding="utf-8"))
        cls.plain = json.loads((cls.root / "plain" / "evidence.json").read_text(encoding="utf-8"))
        cls.md = (cls.root / "traced" / "evidence.md").read_text(encoding="utf-8")
        cls.by_where = {}
        for f in cls.ev["findings"]:
            cls.by_where.setdefault((f["check"], f["where"]), f)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def src(self, where, check="direction"):
        f = self.by_where.get((check, where))
        self.assertIsNotNone(f, (check, where, sorted(self.by_where)))
        return f.get("source") or {}

    def assertSource(self, where, selector, file, line, check="direction", **more):
        s = self.src(where, check)
        self.assertTrue(s.get("traced"), s)
        self.assertEqual((s.get("selector"), s.get("file"), s.get("line")), (selector, file, line), s)
        for k, v in more.items():
            self.assertEqual(s.get(k), v, (k, s))
        return s

    def test_each_cascade_case(self):
        css = "/styles/source.css"
        self.assertSource("html > body > p.card.featured", ".card.featured", "/styles/cards.scss", 8, mapped=True)  # the Sass line
        self.assertSource("html > body > p.note", ".note", "/styles/cards.scss", 13, mapped=True)
        self.assertSource("html > body > p.lay.r", ".lay", css, 13)  # the theme layer beats the base layer
        self.assertSource("html > body > p.imp.x", ".imp", css, 16, important=True)
        self.assertSource("html > body > p.long.y", ".long.y", css, 20, property="border-top-left-radius")
        self.assertSource("html > body > p.r", "style attribute", None, None, origin="style attribute",
                          declared="border-radius: 8px")  # what was written, not the longhand the browser expanded it to
        self.assertSource("html > body > p.inl2.r", "style attribute", None, None, important=True)
        self.assertSource("html > body > p.bd", ".bd", css, 25, check="off-token")
        self.assertSource("html > body > p.glow", ".glow", css, 32)
        self.assertSource("html > body > p.inline-sheet.r", ".inline-sheet", "/source.html", 14)
        self.assertSource("html > body > p.badge.r", ".badge", DEV_ID, 2, served=True)
        self.assertSource("html > body > p.built.r", ".built", None, None, origin="script-built stylesheet")
        self.assertSource("html > body > p.chip.r", ".chip", DEV_ID2, 2, served=True)  # no URL, not inline: Vite's way
        self.assertSource("html > body > p.loose.r", ".loose", None, None, origin="script-built stylesheet")
        self.assertEqual(self.src("body > p > mark")["origin"], "browser default")

    def test_the_corner_that_shows_is_the_one_traced(self):
        self.assertSource("html > body > p.corner.z", ".corner.z", "/styles/source.css", 36, property="border-bottom-right-radius")

    def test_a_value_no_declaration_reproduces_is_not_traced(self):
        # An animation holds the radius at 17px; the static rule says 4px. Better no line than the wrong one.
        s = self.src("html > body > p.anim.r")
        self.assertEqual(s, {"traced": False, "why": "the rule found does not reproduce the rendered value"})

    def test_each_colour_check_traces_the_element_it_names(self):
        # One pink: a 3px dot (fills under 16px² do not count for the direction's colour check) and a frame's border.
        # The direction names the frame and the token check the dot; each traces the element it names.
        self.assertSource("html > body > p.frame.w", ".frame", "/styles/source.css", 40, check="direction", property="border-top-color")
        self.assertSource("body > p > span.dot", ".dot", "/styles/source.css", 37, check="off-token")
        self.assertSource("html > body > p.bg", ".bg", "/styles/source.css", 24, check="off-token")

    def test_minified_css_gives_the_column(self):
        self.assertSource("html > body > p.mini.r", ".mini", "/styles/min.css", 1, column=191)

    def test_a_token_names_where_it_is_defined(self):
        s = self.assertSource("html > body > p.tok.r", ".tok", "/styles/source.css", 22)
        self.assertEqual(s["tokens"], [{"selector": ":root", "file": "/styles/source.css", "line": 6, "origin": "stylesheet",
                                        "name": "--r-lg", "value": "16px"}])

    def test_a_narrower_widths_own_rule_is_kept(self):
        s = self.assertSource("html > body > p.mw.r", ".mw", "/styles/source.css", 45)
        f = next(f for f in self.ev["findings"] if f["where"] == "html > body > p.mw.r")
        self.assertEqual((f["source_at"]["390"]["selector"], f["source_at"]["390"]["line"]), (".mw.r", 46))
        self.assertIn("; at 390: `.mw.r` in /styles/source.css:46", self.md)

    def test_the_measured_side_and_corner_are_the_ones_traced(self):
        # The left border is wider, but the colour measured is the top's.
        self.assertSource("html > body > p.frame.w", ".frame", "/styles/source.css", 40, check="direction", property="border-top-color")
        # 27px is the top left; the other corners are 29px.
        self.assertSource("html > body > p.two.k", ".two.k", "/styles/source.css", 49, property="border-top-left-radius")

    def test_an_input_is_traced(self):
        self.assertSource("body > p > input.fld", ".fld", "/styles/source.css", 50)

    def test_inherit_is_walked_past_for_any_property(self):
        s = self.assertSource("body > div.par > p.kid.r", ".par", "/styles/source.css", 51)
        self.assertEqual(s["inherited"], 1)

    def test_the_last_important_rule_in_the_winning_layer(self):
        self.assertSource("html > body > p.li.v", ".li.v", "/styles/source.css", 53)

    def test_inherit_is_never_the_source(self):
        # `a { color: inherit }` would reproduce any colour; the colour is decided by .dim-zone.
        s = self.assertSource("div.dim-zone > p > a", ".dim-zone", "/styles/source.css", 42, check="contrast")
        self.assertEqual(s["inherited"], 2)

    def test_current_color_names_where_the_text_colour_is_decided(self):
        s = self.assertSource("body > div.cur-zone > div.cur", ".cur", "/styles/source.css", 44, property="border-top-color")
        self.assertEqual((s["current_color"]["selector"], s["current_color"]["line"], s["current_color"]["inherited"]),
                         (".cur-zone", 43, 1))

    def test_inherited_text_colour(self):
        s = self.assertSource("section.muted-zone > div > p", ".muted-zone", "/styles/source.css", 27, check="contrast")
        self.assertEqual(s["inherited"], 2)

    def test_a_map_that_points_at_a_local_file_is_not_read(self):
        s = self.assertSource("html > body > p.refused.r", ".refused", "/styles/refuse.css", 1)
        self.assertIn("not on the captured site", s["note"])

    def test_a_value_only_a_narrow_layout_has_is_traced_at_that_width(self):
        f = next(f for f in self.ev["findings"] if f["key"] == "direction|radius|13")
        self.assertEqual(f["widths"], [390])
        self.assertEqual((f["source"]["selector"], f["source"]["line"]), (".mq", 30))

    def test_a_state_is_traced_in_its_own_context(self):
        f = next(f for f in self.ev["findings"] if f["key"] == "state|drawer|direction|radius|14")
        self.assertEqual((f["source"]["selector"], f["source"]["file"], f["source"]["line"]), (".drawer", "/styles/source.css", 34))

    def test_measurements_keep_no_traces(self):
        self.assertFalse([w for w, m in self.ev["viewports"].items() if "sources" in m])

    def test_tracing_changes_no_key_and_no_text(self):
        strip = lambda ev: sorted((f["key"], f["what"], f["where"]) for f in ev["findings"])
        self.assertEqual(strip(self.ev), strip(self.plain))
        self.assertFalse(any("source" in f for f in self.plain["findings"]))
        self.assertNotIn("Set by", (self.root / "plain" / "evidence.md").read_text(encoding="utf-8"))
        self.assertFalse(any("trace" in f for f in self.ev["findings"]))

    def test_evidence_md_has_the_column_and_no_machine_paths(self):
        self.assertIn("| Set by |", self.md)
        self.assertIn("`.card.featured` in /styles/cards.scss:8: `border-radius: 12px`", self.md)
        text = self.md + json.dumps(self.ev)
        self.assertNotIn(str(Path.home()), text)
        self.assertNotIn(str(REPO), text)

    def test_tracing_costs_little(self):
        print(f"\n  capture with tracing {self.traced_s:.1f}s, without {self.plain_s:.1f}s")
        self.assertLess(self.traced_s - self.plain_s, 10)

    def test_every_traced_value_was_checked(self):
        sources = [f["source"] for f in self.ev["findings"] if f.get("source")]
        self.assertGreaterEqual(len(sources), 18)
        untraced = [f["where"] for f in self.ev["findings"] if f.get("source") and not f["source"].get("traced")]
        self.assertEqual(untraced, ["html > body > p.anim.r"])  # only the animated corner
        self.assertEqual(self.code, 0)

    def test_the_gate_points_at_the_line(self):
        cwd = os.getcwd()
        os.chdir(REPO)
        try:
            ev = json.loads(json.dumps(self.ev))
            for f in ev["findings"]:  # as if the site were this repository
                s = f.get("source") or {}
                if s.get("file") == "/styles/source.css":
                    s["file"] = "tests/fixtures/atelier/styles/source.css"
            p = self.root / "gate.json"
            p.write_text(json.dumps(ev), encoding="utf-8")
            code, out, _ = call(["check", str(p), "--format", "github"])
        finally:
            os.chdir(cwd)
        self.assertEqual(code, 1)
        self.assertIn("::error file=tests/fixtures/atelier/styles/source.css,line=27,title=atelier contrast::", out)
        self.assertIn("set by `.muted-zone` in tests/fixtures/atelier/styles/source.css:27", out)
        self.assertIn("::error title=atelier direction::", out)  # a browser default names no file


if __name__ == "__main__":
    unittest.main()
