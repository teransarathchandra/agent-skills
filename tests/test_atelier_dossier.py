"""Tests for atelier 0.5's run dossier: one offline HTML record of a review/ folder.

The run folders are built from synthetic measurements, so most tests need no browser; one renders the dossier in
Chromium to check it loads its images and makes no request outside the run. No test touches the network.
"""
import base64
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

try:  # `python -m unittest discover -s tests` puts tests/ on the path; `-m unittest tests.x` imports the package
    from test_atelier_tools import at, browser_available, measure, text_group
except ImportError:  # pragma: no cover
    from tests.test_atelier_tools import at, browser_available, measure, text_group

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
TOKEN = "LEAK-ME-session-7731"
DIRECTION = {"name": "Night <ledger>", "concept": "One rust stamp & ruled lines.", "display": "Georgia", "body": "Verdana",
             "ground": "#f4f1ea", "ink": "#1d1f1c", "accent": "#b4441c", "type_sizes_max": 4, "radii": [0, 4],
             "schemes": {"dark": {"ground": "#15171a", "ink": "#e8e4da"}}, "picked": True}


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        at.main(argv)
    return buf.getvalue()


def write_pass(review: Path, name: str, text, direction=DIRECTION, shot=True):
    folder = review / name
    folder.mkdir(parents=True)
    captures = {}
    if shot:
        (folder / "1440.png").write_bytes(PNG)
        captures["1440 full page"] = str(folder / "1440.png")
    captures["1440 menu"] = str(folder / "1440-menu.png")  # listed but never written: the dossier says so
    m = measure(ground="#f4f1ea", text=text, fonts={"Georgia|32|400": 20, "Verdana|16|400": 200})
    ev = at.build_evidence("http://localhost:5173/", {1440: m}, captures=captures, direction=direction)
    (folder / "evidence.json").write_text(json.dumps(ev), encoding="utf-8")
    (folder / "evidence.md").write_text("# evidence\n", encoding="utf-8")
    return ev


class Dossier(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.review = Path(self.tmp.name) / "review"
        self.review.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def full_run(self):
        r = self.review
        (r / "BRIEF.md").write_text("# Brief\n\nA harbour <script>alert(1)</script> notice board.\n\n## Avoid\n\n- glass\n- equal cards\n", encoding="utf-8")
        (r / "STATE.md").write_text("Step: 8\nNext: report\n", encoding="utf-8")
        (r / "directions.json").write_text(json.dumps([DIRECTION, {"name": "Tide table", "ground": "#ffffff", "ink": "#111111"}]), encoding="utf-8")
        (r / "auth.json").write_text(json.dumps({"cookies": [{"name": "s", "value": TOKEN}]}), encoding="utf-8")
        bad = text_group("#9a9a9a", "#f4f1ea", selector="p.<b>hint</b>")
        ok = text_group("#1d1f1c", "#f4f1ea")
        write_pass(r, "pass0", [ok, bad, text_group("#8a8a8a", "#f4f1ea", selector="small")])
        write_pass(r, "pass2", [ok, bad])
        write_pass(r, "pass10", [ok])
        (r / "pass2" / "notes.json").write_text(json.dumps({"token": TOKEN}), encoding="utf-8")
        ref = r / "references" / "govuk"
        ref.mkdir(parents=True)
        (ref / "1440.png").write_bytes(PNG)
        (ref / "evidence.json").write_text(json.dumps({"target": "https://www.gov.uk/", "captures": {"1440 full page": str(ref / "1440.png")}}), encoding="utf-8")
        sv = r / "survey"
        sv.mkdir()
        (sv / "survey.json").write_text(json.dumps({"routes": [{"route": "/"}, {"route": "/a"}], "captured_at": "now", "setup": [],
                                                    "findings": [{"what": "5 distinct type sizes across 2 routes"}]}), encoding="utf-8")
        (r / "compare.png").write_bytes(PNG)
        (r / "tryon").mkdir()
        (r / "tryon" / "index.html").write_text("<!DOCTYPE html><title>Try-on</title>", encoding="utf-8")
        (r / "tryon" / "tryon.json").write_text(json.dumps({"directions": []}), encoding="utf-8")
        return run(["dossier", str(r)])

    def doc(self):
        return (self.review / "dossier.html").read_text(encoding="utf-8")

    def test_a_full_run(self):
        out = self.full_run()
        self.assertIn("3 pass(es), 1 survey(s), 1 reference(s)", out)
        doc = self.doc()
        self.assertLess(doc.index(">pass0<"), doc.index(">pass2<"))
        self.assertLess(doc.index(">pass2<"), doc.index(">pass10<"), "passes in numeric order, not text order")
        self.assertIn("1 resolved, 0 new, 1 persisting", doc)
        self.assertIn("Resolved since pass0 (2)", doc)
        self.assertIn("No measured finding is open.", doc)
        self.assertIn("Also considered: Tide table.", doc)
        self.assertIn('href="tryon/index.html">The directions tried on the product</a>', doc)
        self.assertNotIn(">tryon<", doc, "a try-on is never read as a pass")
        self.assertIn("5 distinct type sizes across 2 routes", doc)
        self.assertIn('src="references/govuk/1440.png"', doc)
        self.assertIn('src="compare.png"', doc)
        self.assertIn("Dark scheme", doc)
        self.assertIn("capture missing", doc, "a capture listed in evidence but gone from disk is named, not linked")
        self.assertNotIn("Not in this run", doc)

    def test_page_and_brief_text_is_escaped_and_nothing_runs(self):
        self.full_run()
        doc = self.doc()
        self.assertNotIn("<script", doc)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", doc)
        self.assertIn("Night &lt;ledger&gt;", doc)
        self.assertIn("default-src &#x27;none&#x27;", doc.replace("'", "&#x27;"))
        self.assertNotIn("http-equiv=\"refresh\"", doc)
        for attr in ('src="http', "src='http", 'href="http', "<link", "@import", "url("):
            self.assertNotIn(attr, doc, attr)

    def test_only_known_paths_are_read(self):
        self.full_run()
        self.assertNotIn(TOKEN, self.doc(), "a session file or stray JSON in review/ never reaches the dossier")

    def test_open_findings_of_the_last_pass(self):
        r = self.review
        write_pass(r, "pass1", [text_group("#9a9a9a", "#f4f1ea", selector="p.hint")], direction=None)
        run(["dossier", str(r), "--out", str(Path(self.tmp.name) / "elsewhere" / "run.html")])
        doc = (Path(self.tmp.name) / "elsewhere" / "run.html").read_text(encoding="utf-8")
        self.assertIn("Still open in pass1", doc)
        self.assertIn("2.49:1", doc)
        self.assertIn('src="../review/pass1/1440.png"', doc, "links are relative to wherever the dossier is written")
        for gap in ("no BRIEF.md", "no picked direction", "no reference captures", "1 captured pass(es)", "pass1 was not captured with --direction"):
            self.assertIn(gap, doc)

    def test_unreadable_files_are_named_not_fatal(self):
        r = self.review
        write_pass(r, "pass1", [text_group("#1d1f1c", "#f4f1ea")])
        (r / "pass2").mkdir()
        (r / "pass2" / "evidence.json").write_text("{not json", encoding="utf-8")
        (r / "directions.json").write_text(json.dumps([{"name": "a", "ground": "#fff", "ink": "#000"}, {"name": "b", "ground": "#fff", "ink": "#000"}]),
                                           encoding="utf-8")
        out = run(["dossier", str(r)])
        self.assertIn("1 pass(es)", out)
        self.assertIn("unreadable", out)
        doc = self.doc()
        self.assertIn("evidence.json in pass2: could not be read", doc)
        self.assertIn("directions.json: mark exactly one direction", doc)

    def test_a_scheme_variant_belongs_to_its_pass(self):
        r = self.review
        write_pass(r, "pass1", [text_group("#9a9a9a", "#f4f1ea")])
        write_pass(r, "pass2", [text_group("#1d1f1c", "#f4f1ea")])
        write_pass(r, "pass2-dark", [text_group("#777777", "#15171a", selector="p.dark")])
        run(["dossier", str(r)])
        doc = self.doc()
        self.assertIn("variant of pass2", doc)
        self.assertIn("1 resolved, 0 new, 0 persisting", doc, "pass2 is diffed against pass1, never against its dark variant")
        self.assertNotIn("Since the pass before</th></tr><tr><td>pass2-dark", doc)
        self.assertIn("Still open in pass2", doc)
        self.assertIn("Also open in pass2-dark", doc)
        self.assertNotIn("captured pass(es)", doc, "two passes and a variant are two passes")

    def test_a_direction_without_a_name(self):
        write_pass(self.review, "pass1", [text_group("#1d1f1c", "#f4f1ea")])
        (self.review / "directions.json").write_text(json.dumps({"concept": "c", "ground": "#ffffff", "ink": "#000000"}), encoding="utf-8")
        run(["dossier", str(self.review)])
        self.assertIn("<h1>Atelier run</h1>", self.doc())

    def test_captures_recorded_relative_to_another_folder(self):
        folder = self.review / "pass1"
        write_pass(self.review, "pass1", [text_group("#1d1f1c", "#f4f1ea")])
        ev = json.loads((folder / "evidence.json").read_text(encoding="utf-8"))
        ev["captures"] = {"1440 full page": "review/pass1/1440.png"}  # as recorded when capture ran from the project root
        (folder / "evidence.json").write_text(json.dumps(ev), encoding="utf-8")
        run(["dossier", str(self.review)])
        self.assertIn('src="pass1/1440.png"', self.doc())

    def test_an_empty_or_missing_folder(self):
        run(["dossier", str(self.review)])
        self.assertIn("No captured pass.", self.doc())
        with self.assertRaises(SystemExit):
            run(["dossier", str(self.review / "nope")])

    def test_brief_markdown(self):
        html = at._md_html("# Title\n\nOne\ntwo.\n\n- a\n- b <i>\n\nAfter **bold** [link](http://x)")
        self.assertEqual(html, "<h3>Title</h3>\n<p>One two.</p>\n<ul>\n<li>a</li>\n<li>b &lt;i&gt;</li>\n</ul>\n"
                               "<p>After **bold** [link](http://x)</p>")

    @unittest.skipUnless(browser_available(), "Playwright with Chromium is not installed")
    def test_it_opens_offline_with_its_images(self):
        self.full_run()
        from playwright.sync_api import sync_playwright
        requests = []
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.on("request", lambda req: requests.append(req.url))
            page.goto((self.review / "dossier.html").resolve().as_uri())
            page.wait_for_timeout(300)
            widths = page.evaluate("Array.prototype.map.call(document.images, function (i) { return i.naturalWidth; })")
            browser.close()
        self.assertTrue(widths and all(w == 1 for w in widths), widths)
        self.assertEqual([u for u in requests if not u.startswith("file:")], [])


if __name__ == "__main__":
    unittest.main()
