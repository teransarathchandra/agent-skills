"""Tests for skills/atelier/scripts/atelier.py and measure.js.

Pure functions run everywhere. The browser tests run the real capture on fixture pages with planted
defects (and a clean control that must produce nothing) and skip when Playwright or Chromium is missing.
"""
import base64
import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "atelier" / "scripts" / "atelier.py"
FIXTURES = ROOT / "tests" / "fixtures" / "atelier"
spec = importlib.util.spec_from_file_location("atelier_tools", SCRIPT)
at = importlib.util.module_from_spec(spec)
spec.loader.exec_module(at)


def measure(**over):
    """A minimal atelierMeasure() result."""
    base = {
        "viewport": {"width": 1440, "height": 900, "dpr": 1},
        "document": {"lang": "en", "title": "t", "height": 900, "iframes": 0},
        "text": [], "unmeasurable": [], "placeholders": [], "fills": [], "borders": [], "shadows": [],
        "gradients": [], "glass": 0, "animated": 0, "uppercaseTracked": 0, "textElements": 0,
        "longMeasure": [], "hiddenText": [], "targets": [], "names": [], "images": [], "cardRows": [],
        "nestedCards": 0, "headings": [{"level": 1, "text": "Title"}], "overflow": None, "fonts": {},
        "clipped": [], "overlays": [], "firstViewport": {"largest": None, "actions": 0, "mediaShare": 0, "centred": False},
        "ground": "#ffffff", "tokens": {"colours": {}, "count": 0, "unreadableSheets": 0, "reducedMotionRule": False},
        "webfonts": [],
    }
    base.update(over)
    return base


def text_group(fg, bg, chars=100, size=16, weight=400, ratio=None, selector="p"):
    r = ratio if ratio is not None else at.contrast_ratio(at.hex_to_rgb(fg), at.hex_to_rgb(bg))
    large = size >= 24 or (size >= 18.66 and weight >= 700)
    return {"fg": fg, "bg": bg, "large": large, "ratio": r, "required": 3 if large else 4.5, "count": 1,
            "chars": chars, "selector": selector, "text": "sample", "size": size, "weight": weight}


class ColourMaths(unittest.TestCase):
    def test_contrast_matches_wcag_reference_values(self):
        self.assertEqual(at.contrast_ratio((0, 0, 0), (255, 255, 255)), 21.0)
        self.assertEqual(at.contrast_ratio(at.hex_to_rgb("#777"), at.hex_to_rgb("#fff")), 4.47)  # 4.478, truncated
        self.assertEqual(at.contrast_ratio(at.hex_to_rgb("#767676"), at.hex_to_rgb("#ffffff")), 4.54)

    def test_hex_parsing(self):
        self.assertEqual(at.hex_to_rgb("#abc"), (170, 187, 204))
        self.assertEqual(at.rgb_to_hex((170, 187, 204)), "#aabbcc")
        with self.assertRaises(ValueError):
            at.hex_to_rgb("blue")

    def test_oklch_and_delta_e(self):
        L, C, _ = at.oklch((255, 255, 255))
        self.assertAlmostEqual(L, 1.0, places=3)
        self.assertLess(C, 0.001)
        self.assertEqual(at.delta_e((10, 20, 30), (10, 20, 30)), 0)
        self.assertGreater(at.delta_e((255, 0, 0), (0, 0, 255)), 0.3)

    def test_cluster_merges_near_colours(self):
        clusters = at.cluster_colours([("#ffffff", 90), ("#fefefe", 5), ("#c8362b", 5)])
        self.assertEqual([c["colour"] for c in clusters], ["#ffffff", "#c8362b"])
        self.assertAlmostEqual(clusters[0]["share"], 0.95)

    def test_glow_detection(self):
        glow = {"value": "rgb(124, 58, 237) 0px 0px 24px 0px", "normalized": [["#7c3aed", 1]]}
        soft = {"value": "rgba(0, 0, 0, 0.1) 0px 2px 8px 0px", "normalized": [["#000000", 0.1]]}
        inset = {"value": "rgb(124, 58, 237) 0px 0px 24px 0px inset", "normalized": [["#7c3aed", 1]]}
        self.assertEqual(at.glow_shadows(glow), 1)
        self.assertEqual(at.glow_shadows(soft), 0)
        self.assertEqual(at.glow_shadows(inset), 0)
        self.assertEqual(at.split_shadows("rgb(1, 2, 3) 0px 0px 4px, rgb(4, 5, 6) 1px 1px 2px"),
                         ["rgb(1, 2, 3) 0px 0px 4px", "rgb(4, 5, 6) 1px 1px 2px"])


class Findings(unittest.TestCase):
    def test_target_spacing_exception(self):
        lone = [{"selector": "a.lone", "x": 0, "y": 0, "w": 16, "h": 16}]
        self.assertEqual(at.target_findings(lone, 390), [])
        crowded = lone + [{"selector": "a.next", "x": 18, "y": 0, "w": 16, "h": 16}]
        self.assertEqual(len(at.target_findings(crowded, 390)), 2)
        nested = [{"selector": "a", "x": 0, "y": 0, "w": 16, "h": 16}, {"selector": "a > span", "x": 2, "y": 2, "w": 10, "h": 10}]
        self.assertEqual(len(at.target_findings(nested, 390)), 0)  # the 10px one sits inside; the 16px one is alone

    def test_contrast_and_overflow_are_measured(self):
        m = measure(text=[text_group("#999999", "#ffffff"), text_group("#111111", "#ffffff")],
                    overflow={"scrollWidth": 640, "culprits": [{"selector": "div.wide", "left": 0, "right": 640}]})
        f = at.analyse_viewport(m, 390)
        self.assertEqual(sorted(x["check"] for x in f), ["contrast", "overflow"])
        self.assertTrue(all(x["confidence"] == "measured" for x in f))

    def test_large_text_uses_three_to_one(self):
        ok_large = text_group("#888888", "#ffffff", size=28)  # 3.54:1
        self.assertEqual(at.analyse_viewport(measure(text=[ok_large]), 1440), [])

    def test_token_adherence_is_skipped_without_tokens(self):
        findings, note = at.token_findings(measure(text=[text_group("#123456", "#ffffff")]), 1440)
        self.assertEqual(findings, [])
        self.assertIn("not checked", note)

    def test_off_token_names_browser_defaults(self):
        m = measure(text=[text_group("#0000ee", "#ffffff")], tokens={"colours": {"--ink": [17, 17, 17, 1]}})
        findings, _ = at.token_findings(m, 1440)
        self.assertEqual(len(findings), 1)
        self.assertIn("default link blue", findings[0]["what"])

    def test_document_checks(self):
        m = measure(document={"lang": "", "title": "", "height": 1, "iframes": 0},
                    headings=[{"level": 1, "text": "a"}, {"level": 3, "text": "b"}], animated=3)
        checks = sorted(f["check"] for f in at.document_findings(m))
        self.assertEqual(checks, ["headings", "lang", "reduced-motion"])

    def test_focus_findings(self):
        steps = [{"selector": "a.ok", "changed": ["outlineStyle"], "visible": True},
                 {"selector": "a.none", "changed": [], "visible": True},
                 {"selector": "a.offscreen", "changed": ["outlineStyle"], "visible": False},
                 {"selector": "a.faint", "changed": ["outlineStyle", "outlineColor"], "visible": True, "outlineRatio": 1.4},
                 {"selector": "a.twotone", "changed": ["outlineColor", "boxShadow"], "visible": True, "outlineRatio": 1.4},
                 {"selector": "input.cb", "changed": [], "visible": True, "hiddenControl": True}, None]
        found = at.focus_findings(steps)
        out = {f["where"]: f["confidence"] for f in found}
        self.assertEqual(out, {"a.none": "uncertain", "a.offscreen": "measured", "a.faint": "measured", "input.cb": "uncertain"})
        self.assertIn("visually hidden control", next(f["what"] for f in found if f["where"] == "input.cb"))

    def test_pseudo_locale_reports_only_new_breakage(self):
        base = measure(overflow={"scrollWidth": 640, "culprits": []})
        base["viewport"]["width"] = 390
        pseudo = measure(overflow={"scrollWidth": 640, "culprits": []},
                         clipped=[{"selector": "button.save", "text": "Save", "shown": 60, "needed": 90, "ellipsis": False, "title": False}])
        pseudo["viewport"]["width"] = 390
        ev = at.build_evidence("page", {390: base}, pseudo={390: pseudo})
        checks = sorted(f["check"] for f in ev["findings"])
        self.assertEqual(checks, ["overflow", "pseudo-locale clipped-text"])

    def test_diff(self):
        old = {"findings": [{"key": "a"}, {"key": "b"}]}
        new = {"findings": [{"key": "b"}, {"key": "c"}]}
        d = at.diff_evidence(old, new)
        self.assertEqual(([f["key"] for f in d["resolved"]], [f["key"] for f in d["new"]], [f["key"] for f in d["persisting"]]),
                         (["a"], ["c"], ["b"]))


class FingerprintAndPatterns(unittest.TestCase):
    def test_ink_is_the_colour_with_most_text_across_grounds(self):
        m = measure(text=[text_group("#222222", "#ffffff", chars=60), text_group("#222222", "#f0f0f0", chars=60),
                          text_group("#aaaaaa", "#ffffff", chars=100)])
        self.assertEqual(at.fingerprint(m)["ink"], "#222222")

    def test_similarity(self):
        a = at.planned_fingerprint("#f4efe6", "#1b1b1b", "#b5432a", "Fraunces", "Inter")
        self.assertEqual(at.similarity(a, a)[0], 1.0)
        b = at.planned_fingerprint("#0f1418", "#e7ecef", "#f2a93b", "Space Grotesk", "IBM Plex Sans")
        score, overlaps = at.similarity(a, b)
        self.assertLess(score, 0.3)
        self.assertEqual(overlaps, [])

    def test_monochrome_palettes_are_not_close_on_palette_alone(self):
        a = at.planned_fingerprint("#FFF", "#000", None, "Fraunces", "Fraunces")
        self.assertEqual(a["ground"], "#ffffff")
        b = at.planned_fingerprint("#ffffff", "#000000", None, "Inter", "Inter")
        self.assertLess(at.similarity(a, b)[0], 0.7)
        self.assertGreaterEqual(at.similarity(a, dict(b, display="Fraunces", body="Fraunces"))[0], 0.7)

    def test_warm_paper_question(self):
        fp = at.planned_fingerprint("#f4efe6", "#1b1b1b", "#b5432a", "Fraunces", "Fraunces")
        names = [n for n, _ in at.pattern_questions(measure(), fp)]
        self.assertIn("Warm paper with one earthy accent", names)

    def test_purple_question_skips_deep_navy(self):
        violet = at.planned_fingerprint("#ffffff", "#111111", "#6d28d9", "Fraunces", "Fraunces")
        navy = at.planned_fingerprint("#ffffff", "#111111", "#0b4f8a", "Fraunces", "Fraunces")
        self.assertIn("Generic purple or blue accent", [n for n, _ in at.pattern_questions(measure(), violet)])
        self.assertNotIn("Generic purple or blue accent", [n for n, _ in at.pattern_questions(measure(), navy)])

    def test_every_question_names_a_patterns_entry(self):
        patterns = (ROOT / "skills" / "atelier" / "references" / "patterns.md").read_text(encoding="utf-8")
        loud = measure(gradients=[{"selector": "s", "area": 1}], uppercaseTracked=9, glass=1, animated=8, nestedCards=4,
                       cardRows=[{"selector": "c", "perRow": 3, "items": 3}],
                       shadows=[{"value": "rgb(124, 58, 237) 0px 0px 24px 0px", "normalized": [["#7c3aed", 1]]}],
                       firstViewport={"largest": {"size": 72, "text": "Hi", "selector": "h1"}, "actions": 2, "mediaShare": 0, "centred": True})
        fp = at.planned_fingerprint("#ffffff", "#111111", "#6d28d9", "Inter", "Inter")
        names = [n for n, _ in at.pattern_questions(loud, fp)]
        self.assertGreaterEqual(len(names), 10)
        for name in names:
            self.assertIn(f"## {name}\n", patterns)


class Ledger(unittest.TestCase):
    def run_cli(self, *argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            at.main(list(argv))
        return buf.getvalue()

    def test_opt_in_exclusion_and_off_switch(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ledger.jsonl"
            old = os.environ.get("ATELIER_LEDGER")
            os.environ["ATELIER_LEDGER"] = str(path)
            try:
                plan = ["--ground", "#f4efe6", "--ink", "#1b1b1b", "--accent", "#b5432a", "--display", "Fraunces"]
                self.assertIn("opt-in", self.run_cli("ledger", "add", "--project", "one", *plan))
                self.assertFalse(path.exists())
                self.run_cli("ledger", "add", "--project", "one", "--init", *plan)
                self.assertTrue(path.exists())
                self.assertIn("CLOSE", self.run_cli("ledger", "check", "--project", "two", *plan))
                self.assertIn("Nothing to compare", self.run_cli("ledger", "check", "--project", "one", *plan))
                self.assertEqual(at.ledger_check(at.ledger_read(path), at.planned_fingerprint("#fff", "#000", None, None, None), "one"), [])
                with path.open("a", encoding="utf-8") as fh:
                    fh.write('{"project": "x"}\n[1, 2]\n')
                self.assertEqual(len(at.ledger_read(path)), 1)  # malformed entries are skipped
                os.environ["ATELIER_LEDGER"] = "off"
                self.assertIn("off", self.run_cli("ledger", "check", "--project", "two", *plan))
            finally:
                if old is None:
                    os.environ.pop("ATELIER_LEDGER", None)
                else:
                    os.environ["ATELIER_LEDGER"] = old


class DirectionBoard(unittest.TestCase):
    def test_contrast_prechecks(self):
        checks = at.direction_checks({"ground": "#ffffff", "ink": "#9aa0a6", "accent": "#a5d8ff"})
        failed = {c["pair"] for c in checks if not c["pass"]}
        self.assertEqual(failed, {"ink on ground", "accent on ground (controls, large text)"})

    def test_board_escapes_user_text(self):
        page = at.board_html([{"name": "<script>x</script>", "ground": "#fff", "ink": "#000", "concept": "a & b"}], webfonts=False)
        self.assertNotIn("<script>x", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertNotIn("fonts.googleapis", page)

    def test_contrast_pairs(self):
        rows = at.contrast_pairs(["#000000", "#ffffff", "#888888", "#ffffff", "#bbbbbb", "#ffffff"])
        self.assertEqual([(r["text"], r["large_or_ui"]) for r in rows], [(True, True), (False, True), (False, False)])
        with self.assertRaises(ValueError):
            at.contrast_pairs(["#000000"])

    def test_capture_keeps_state_current(self):
        with tempfile.TemporaryDirectory() as tmp:
            review = Path(tmp) / "review"
            (review / "pass2").mkdir(parents=True)
            state = review / "STATE.md"
            state.write_text("Step: 7\nLatest capture: OLD-CAPTURE\nNext: fix\n", encoding="utf-8")
            self.assertTrue(at.update_state(review / "pass2", review / "pass2" / "evidence.md"))
            text = state.read_text(encoding="utf-8")
            self.assertIn("pass2", text)
            self.assertNotIn("OLD-CAPTURE", text)
            self.assertTrue(text.startswith("Step: 7") and "Next: fix" in text)
            self.assertFalse(at.update_state(Path(tmp) / "elsewhere", Path(tmp) / "e.md"))
            (Path(tmp) / "STATE.md").write_text("project status\n", encoding="utf-8")
            self.assertFalse(at.update_state(Path(tmp) / "pass1", Path(tmp) / "pass1" / "evidence.md"))
            self.assertEqual((Path(tmp) / "STATE.md").read_text(encoding="utf-8"), "project status\n")

    def test_url_handling(self):
        long_url = "https://example.com/p?token=" + "a" * 300
        self.assertEqual(at._url(long_url), long_url)
        self.assertTrue(at._url(str(FIXTURES / "clean.html")).startswith("file://"))

    def test_off_token_lookalikes_are_not_called_unstyled(self):
        m = measure(text=[text_group("#767676", "#ffffff")], tokens={"colours": {"--ink": [17, 17, 17, 1]}})
        what = at.token_findings(m, 1440)[0][0]["what"]
        self.assertIn("matches the browser's default input border", what)
        self.assertNotIn("never styled", what)

    def test_cli_rejects_bad_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "d.json"
            bad.write_text('[{"name": "A", "ground": "cream", "ink": "#000"}]', encoding="utf-8")
            with self.assertRaises(SystemExit):
                at.main(["board", str(bad), "--out", tmp])
            with self.assertRaises(SystemExit):
                at.main(["capture", "x.html", "--out", tmp, "--widths", "1440", "--state", "390:menu=button"])
            with self.assertRaises(SystemExit):
                at.main(["capture", "x.html", "--out", tmp, "--widths", "390", "--state", "390:viewport=button"])
            m = measure()
            for name in ("a.json", "b.json"):
                (Path(tmp) / name).write_text(json.dumps(m), encoding="utf-8")
            with self.assertRaises(SystemExit):
                at.main(["report", str(Path(tmp) / "a.json"), str(Path(tmp) / "b.json"), "--out", tmp])

    def test_state_parsing(self):
        self.assertEqual(at.parse_state("390:menu=button.menu"), (390, "menu", "click", "button.menu"))
        self.assertEqual(at.parse_state("1440:cta=hover:a.cta"), (1440, "cta", "hover", "a.cta"))


def browser_available():
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            p.chromium.launch().close()
        return True
    except Exception:  # noqa: BLE001
        return False


@unittest.skipUnless(browser_available(), "Playwright with Chromium is not installed")
class CaptureEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.ev = {}
        for name in ("defects", "clean", "app-shell"):
            out = Path(cls.tmp.name) / name
            with contextlib.redirect_stdout(io.StringIO()):
                at.main(["capture", str(FIXTURES / f"{name}.html"), "--out", str(out), "--widths", "1440,390",
                         "--settle", "100", "--tabs", "12", "--pseudo-locale", "--no-reduced-motion"])
            cls.ev[name] = json.loads((out / "evidence.json").read_text(encoding="utf-8"))
            cls.ev[name + "_md"] = (out / "evidence.md").read_text(encoding="utf-8")
            cls.ev[name + "_dir"] = out

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def found(self, check, contains="", confidence=None):
        return [f for f in self.ev["defects"]["findings"]
                if f["check"] == check and contains in f["what"] + f["where"] and (confidence is None or f["confidence"] == confidence)]

    def test_every_planted_defect_is_found(self):
        self.assertTrue(self.found("contrast", "p.faint", "measured"), "oklch low-contrast text")
        self.assertTrue(self.found("contrast", "p.faded", "measured"), "group opacity lowers contrast")
        self.assertTrue(self.found("placeholder-contrast", "input", "measured"))
        overflow = self.found("overflow", "div.wide", "measured")
        self.assertTrue(overflow and overflow[0]["widths"] == [390], "overflow only at 390")
        self.assertTrue(self.found("target-size", "icons", "measured"))
        self.assertTrue(self.found("image", "missing alt", "measured"))
        self.assertTrue(self.found("name", "button", "measured"))
        self.assertTrue(self.found("lang"))
        self.assertTrue(self.found("headings", "h3"))
        self.assertTrue(self.found("off-token", "#ff00aa", "measured"))
        self.assertTrue(self.found("focus", "a.nofocus", "uncertain"))
        self.assertTrue(self.found("clipped-text", "span.clip", "uncertain"))

    def test_text_over_gradient_is_unmeasurable_not_guessed(self):
        self.assertFalse(self.found("contrast", "Unlock"))
        self.assertIn("gradient behind text", self.ev["defects_md"])

    def test_pattern_questions(self):
        names = {n for n, _ in self.ev["defects"]["questions"]}
        self.assertTrue({"Overused gradient backgrounds", "Oversized centred hero", "Repetitive three-column cards"} <= names)

    def test_clean_control_has_no_findings_or_questions(self):
        self.assertEqual(self.ev["clean"]["findings"], [])
        self.assertEqual(self.ev["clean"]["questions"], [])
        self.assertIn("not checked", self.ev["clean"]["token_note"])

    def test_ancestor_opacity_and_app_shell_ground(self):
        shell = self.ev["app-shell"]
        faded = [f for f in shell["findings"] if f["check"] == "contrast" and "card" in f["where"]]
        self.assertTrue(faded, "a parent's opacity over an opaque card must lower its contrast")
        self.assertTrue(shell["fingerprint"]["dark"], "a full-page #app wrapper is the ground, not the white body")
        self.assertEqual(shell["fingerprint"]["ground"], "#11161c")

    def test_pseudo_locale_reaches_attribute_text(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.set_content('<input placeholder="Search"><input type="submit"><input type="button" value="Go">')
            page.evaluate((ROOT / "skills" / "atelier" / "scripts" / "measure.js").read_text(encoding="utf-8"))
            page.evaluate("atelierPseudoLocalize()")
            placeholder, submit, button = page.evaluate(
                "[...document.querySelectorAll('input')].map(i => i.placeholder || i.value)")
            browser.close()
        self.assertTrue(placeholder.startswith("Šéåŕçĥ") and len(placeholder) > len("Search"))
        self.assertTrue(submit.startswith("Šûƀmîţ") and len(submit) > len("Submit"))
        self.assertTrue(button.startswith("Gö") and len(button) > 2)

    def test_states_start_from_a_fresh_page(self):
        page = Path(self.tmp.name) / "states.html"
        page.write_text('<!DOCTYPE html><html lang="en"><body style="margin:0"><h1>States</h1>'
                        '<button id="paint" onclick="document.body.style.background=\'#ff0000\'">Paint</button>'
                        '<a id="other" href="#x">Other</a></body></html>', encoding="utf-8")
        out = Path(self.tmp.name) / "states"
        with contextlib.redirect_stdout(io.StringIO()):
            at.main(["capture", str(page), "--out", str(out), "--widths", "800", "--settle", "50", "--tabs", "2",
                     "--no-reduced-motion", "--state", "800:a=click:#paint", "--state", "800:b=focus:#other"])
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            view = browser.new_page()
            corner = []
            for name in ("800-a.png", "800-b.png"):
                data = base64.b64encode((out / name).read_bytes()).decode("ascii")
                view.set_content(f'<canvas id="c"></canvas><img id="i" src="data:image/png;base64,{data}">')
                view.wait_for_function("document.getElementById('i').complete")
                corner.append(view.evaluate("""() => { const i = document.getElementById('i'), c = document.getElementById('c');
                    c.width = i.naturalWidth; c.height = i.naturalHeight; const x = c.getContext('2d'); x.drawImage(i, 0, 0);
                    return Array.from(x.getImageData(c.width - 5, c.height - 5, 1, 1).data.slice(0, 3)); }"""))
            browser.close()
        self.assertEqual(corner[0], [255, 0, 0], "state a painted the page red")
        self.assertEqual(corner[1], [255, 255, 255], "state b must not inherit state a's click")

    def test_captures_exist_and_focus_probe_stops_at_wrap(self):
        out = self.ev["defects_dir"]
        for name in ("1440.png", "390.png", "390-viewport.png", "390-pseudo-locale.png", "1440-pseudo-locale.png"):
            self.assertTrue((out / name).stat().st_size > 1000, name)
        indexes = [s["index"] for s in self.ev["defects"]["focus"] if s]
        self.assertEqual(len(indexes), len(set(indexes)))


if __name__ == "__main__":
    unittest.main()
