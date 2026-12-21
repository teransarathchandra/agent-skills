"""Tests for atelier 0.12: try-on (`atelier.py tryon`), each proposed direction painted onto the product's own page.

Pure functions run everywhere; the browser tests paint a direction onto tests/fixtures/atelier/tryon.html, which plants
one element per rule of the remap, and read each element back. They skip without Playwright and Chromium and never
touch the network (system faces, --offline).
"""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

try:  # `python -m unittest discover -s tests` puts tests/ on the path; `-m unittest tests.x` imports the package
    from test_atelier_tools import FIXTURES, at, browser_available, text_group
except ImportError:  # pragma: no cover
    from tests.test_atelier_tools import FIXTURES, at, browser_available, text_group

SRC = {"ground": "#ffffff", "ink": "#222222", "muted": "#6b6b6b", "accent": "#2456d6", "on_accent": "#ffffff"}
DARK = {"name": "Night shift", "ground": "#121212", "ink": "#eeeeee", "muted": "#a0a0a0", "accent": "#f2c14e",
        "display": "Georgia", "body": "Verdana", "radii": [0, 4], "shadows": "none"}


def lightness(hex_value):
    return at.oklch(at.hex_to_rgb(hex_value))[0]


def de(a, b):
    return at.delta_e(at.hex_to_rgb(a), at.hex_to_rgb(b))


class Remap(unittest.TestCase):
    def test_a_role_becomes_the_directions_role(self):
        tgt, _ = at.tryon_targets(SRC, DARK)
        self.assertEqual(at.remap_colour("#2456d6", SRC, tgt), ("#f2c14e", "accent"))
        self.assertEqual(at.remap_colour("#ffffff", SRC, tgt)[0], "#121212")

    def test_a_mix_of_two_roles_becomes_the_same_mix_of_the_directions(self):
        tgt, _ = at.tryon_targets(SRC, DARK)
        new, how = at.remap_colour("#dedede", SRC, tgt)  # a hairline between ground and ink
        self.assertIn("ground to ink", how)
        t = at.mix_position("#dedede", "#ffffff", "#222222")[0]
        self.assertLess(de(new, at._mix("#121212", "#eeeeee", t)), 0.01)

    def test_a_colour_no_role_owns_is_kept(self):
        tgt, _ = at.tryon_targets(SRC, DARK)
        self.assertIsNone(at.remap_colour("#1f7a3a", SRC, tgt))  # a status green
        self.assertIsNone(at.remap_colour("#d0193a", SRC, tgt))

    def test_a_grey_past_the_ink_stays_past_it(self):
        tgt, _ = at.tryon_targets(SRC, DARK)
        new, how = at.remap_colour("#0a0a0a", SRC, tgt)  # a heading darker than the body ink, on white
        self.assertIn("grey", how)
        self.assertGreater(lightness(new), lightness("#eeeeee"))  # on black it is brighter than the ink

    def test_greys_tinted_like_the_ink_are_on_the_ladder_and_a_richer_brand_colour_is_not(self):
        slate = {"ground": "#ffffff", "ink": "#50617a"}  # a tinted-neutral system
        tgt, _ = at.tryon_targets(slate, DARK)
        self.assertIsNotNone(at.remap_colour("#061b31", slate, tgt))  # the darker heading navy
        self.assertIsNone(at.remap_colour("#0d1738", slate, tgt))     # a navy panel, richer than the ink

    def test_a_surface_off_the_ground_is_raised_either_way(self):
        light = {"ground": "#f4f1ea", "ink": "#1d1f1c"}
        tgt, _ = at.tryon_targets(light, DARK)
        new, _ = at.remap_colour("#ffffff", light, tgt)  # a white card on warm paper: past the ground, not a mix
        self.assertNotEqual(new, "#121212")
        self.assertLess(lightness(new), lightness("#121212"))  # lighter than paper became darker than the dark ground


class Targets(unittest.TestCase):
    def test_what_the_direction_leaves_open_is_derived_and_said(self):
        tgt, notes = at.tryon_targets(SRC, {"name": "Two inks", "ground": "#f4f1ea", "ink": "#1d1f1c"})
        self.assertEqual(tgt["accent"], "#1d1f1c")  # no accent: the ink takes the accent's place
        self.assertIn(tgt["on_accent"], ("#f4f1ea", "#ffffff"))
        t = at.mix_position("#6b6b6b", "#ffffff", "#222222")[0]
        self.assertLess(de(tgt["muted"], at._mix("#f4f1ea", "#1d1f1c", t)), 0.005)
        self.assertEqual(len(notes), 3)

    def test_an_accent_with_nowhere_to_land_is_said(self):
        _, notes = at.tryon_targets({"ground": "#ffffff", "ink": "#222222"}, DARK)
        self.assertTrue(any("nowhere to land" in n for n in notes))


class Source(unittest.TestCase):
    def test_small_roles_one_page_carries_are_found(self):
        m = {"text": [text_group("#ffffff", "#2456d6", chars=20), text_group("#6b6b6b", "#ffffff", chars=40),
                      text_group("#0a0a0a", "#ffffff", chars=60)]}  # the darker heading is not muted
        src, basis = at.tryon_source({"ground": "#ffffff", "ink": "#222222", "accent": "#2456d6", "text-1": "#123456"},
                                     {"ground": "g"}, m)
        self.assertEqual(src["on_accent"], "#ffffff")
        self.assertEqual(src["muted"], "#6b6b6b")
        self.assertNotIn("text-1", src)
        self.assertIn("on this page", basis["muted"])

    def test_infers_roles_are_never_overwritten(self):
        m = {"text": [text_group("#777777", "#ffffff", chars=400)]}
        src, _ = at.tryon_source({"ground": "#ffffff", "ink": "#222222", "muted": "#555555"}, {}, m)
        self.assertEqual(src["muted"], "#555555")


class Faces(unittest.TestCase):
    def test_one_family_for_both_splits_headings_from_text(self):
        faces, roles, notes = at.tryon_faces({"Arial": {"chars": 900, "headingChars": 40},
                                              "IconGlyphs": {"chars": 6, "headingChars": 0}}, DARK)
        self.assertEqual(faces["Arial"], {"to": '"Verdana", sans-serif', "split": '"Georgia", serif'})
        self.assertEqual(roles["Arial"], "body and display")
        self.assertNotIn("IconGlyphs", faces)
        self.assertIn("IconGlyphs", notes[0])

    def test_two_families_map_by_role_and_mono_only_when_declared(self):
        fam = {"Inter": {"chars": 900, "headingChars": 0}, "Fraunces": {"chars": 80, "headingChars": 80},
               "JetBrains Mono": {"chars": 50, "headingChars": 0}}
        faces, roles, _ = at.tryon_faces(fam, DARK)
        self.assertEqual(roles, {"Inter": "body", "Fraunces": "display"})
        self.assertEqual(faces["Fraunces"]["to"], '"Georgia", serif')
        self.assertNotIn("JetBrains Mono", faces)
        faces, roles, _ = at.tryon_faces(fam, dict(DARK, mono="Courier New"))
        self.assertEqual(faces["JetBrains Mono"]["to"], '"Courier New", monospace')


class Report(unittest.TestCase):
    def test_only_failures_the_page_does_not_already_have_are_the_directions(self):
        original = {"contrast": [{"where": "h1.hero", "what": "x"}]}
        row = {"contrast": [{"where": "h1.hero", "what": "x"}, {"where": "nav a", "what": "1.2:1 (needs 4.5:1) #fff on #fff, \"Home\""}]}
        self.assertEqual([f["where"] for f in at.tryon_new_contrast(row, original)], ["nav a"])

    def test_a_selector_is_a_label_so_a_new_pair_on_a_shared_one_is_the_directions(self):
        original = {"contrast": [{"where": "div.card > p", "key": "contrast|#999999|#ffffff|False", "what": "x"}]}
        same = {"where": "div.card > p", "key": "contrast|#777777|#121212|False", "what": "y"}
        other = {"where": "div.card > p", "key": "contrast|#f2c14e|#eeeeee|False", "what": "z"}
        row = {"contrast": [same, other], "colours": {"#999999": "#777777", "#ffffff": "#121212"}}
        self.assertEqual(at.tryon_new_contrast(row, original), [other])  # the first is the old failure, repainted

    def test_a_composited_colour_is_matched_through_the_same_remap(self):
        # Text at 50% alpha is measured as a mix the plan has no key for; repainted, it is the same mix of the direction's
        # two, so the failure is the page's. A colour the remap does not give is still the direction's.
        src, tgt = {"ground": "#ffffff", "ink": "#222222"}, {"ground": "#121212", "ink": "#eeeeee"}
        faint = at._mix("#ffffff", "#222222", 0.3)
        now = at.remap_colour(faint, src, tgt)[0]
        original = {"contrast": [{"where": "p.note", "key": f"contrast|{faint}|#ffffff|False", "what": "x"}]}
        same = {"where": "p.note", "key": f"contrast|{now}|#121212|False", "what": "y"}
        other = {"where": "p.note", "key": "contrast|#7a1f1f|#121212|False", "what": "z"}
        row = {"contrast": [same, other], "colours": {"#ffffff": "#121212", "#222222": "#eeeeee"},
               "source": src, "info": {"targets": tgt}}
        self.assertNotIn(faint, row["colours"])
        self.assertEqual(at.tryon_new_contrast(row, original), [other])
        self.assertEqual(at.tryon_new_contrast(dict(row, source=None), original), [same, other])  # without the remap, unmatched

    def test_a_width_that_failed_is_a_row_not_the_end(self):
        ok = {"contrast": [], "faces": {}, "fit": [], "applied": {}, "image_share": 0, "shot": "1440.png",
              "info": {"kept": [], "kept_count": 0, "notes": [], "targets": {}}}
        result = {"target": "t", "widths": [1440, 390], "source": {}, "basis": {}, "source_from": "this page",
                  "original": {1440: {"contrast": [], "shot": "1440.png"}, 390: {"contrast": [], "shot": "390.png"}},
                  "directions": [{"name": "D", "slug": "d", "widths": {1440: ok, 390: {"error": "net::ERR_CONNECTION_RESET"}}}]}
        self.assertIn("Not captured: net::ERR_CONNECTION_RESET", at.tryon_board(result))
        md = at.tryon_markdown(result)
        self.assertIn("**390px** · not captured: net::ERR_CONNECTION_RESET", md)
        self.assertIn("![D at 1440](d/1440.png)", md)

    def test_widths_are_checked_before_the_browser(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "g.json"
            good.write_text(json.dumps([DARK]), encoding="utf-8")
            for bad in ("0", "1440,1440", "390,x"):
                with self.assertRaises(SystemExit):
                    at.main(["tryon", "about:blank", "--directions", str(good), "--out", tmp, "--widths", bad])

    def test_fit_reports_only_what_the_faces_newly_break(self):
        before = {"cut": [{"i": 1, "selector": "div.a", "text": "a", "lost": 4, "by": "itself"}], "overlaps": [], "overflow": None}
        after = {"cut": before["cut"] + [{"i": 2, "selector": "div.tight", "text": "Seven", "lost": 20, "by": "itself"}],
                 "overlaps": [], "overflow": {"scrollWidth": 500}}
        found = at.tryon_fit(before, after, 390)
        self.assertEqual({f["key"] for f in found}, {"tryon-fit|cut|div.tight", "tryon-fit|overflow|390"})

    def test_the_board_escapes_what_it_is_given(self):
        row = {"contrast": [], "faces": {}, "fit": [], "applied": {}, "image_share": 0, "shot": "1440.png",
               "info": {"kept": [], "kept_count": 0, "notes": [], "targets": {"ground": "#000000"}}}
        result = {"target": "<x>", "widths": [1440], "original": {1440: {"contrast": [], "shot": "1440.png"}},
                  "directions": [{"name": "<script>alert(1)</script>", "slug": "s", "widths": {1440: row}}]}
        page = at.tryon_board(result)
        self.assertNotIn("<script>alert", page)
        self.assertIn("&lt;script&gt;", page)

    def test_a_bad_directions_file_stops_before_the_browser(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "d.json"
            bad.write_text(json.dumps([{"name": "x", "ground": "white", "ink": "#000000"}]), encoding="utf-8")
            with self.assertRaises(SystemExit) as e:
                at.main(["tryon", "about:blank", "--directions", str(bad), "--out", tmp])
            self.assertIn("ground", str(e.exception))
            good = Path(tmp) / "g.json"
            good.write_text(json.dumps([DARK]), encoding="utf-8")
            with self.assertRaises(SystemExit) as e:
                at.main(["tryon", "about:blank", "--directions", str(good), "--out", tmp, "--only", "Nope"])
            self.assertIn("Nope", str(e.exception))


@unittest.skipUnless(browser_available(), "Playwright with Chromium is not installed")
class PaintedPage(unittest.TestCase):
    """The plan painted onto the fixture, each element read back."""

    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()
        page = cls.browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto((FIXTURES / "tryon.html").resolve().as_uri())
        page.evaluate(at.MEASURE_JS.read_text(encoding="utf-8"))
        cls.scan = page.evaluate("atelierTryonScan()")
        cls.plan, cls.info = at.tryon_plan(cls.scan, SRC, DARK)
        cls.applied = page.evaluate("p => atelierTryonApply(p)", cls.plan)
        cls.page = page

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def style(self, sel, prop, pseudo=None):
        return self.page.evaluate("([s, p, ps]) => { const el = document.querySelector(s) || document.getElementById('host').shadowRoot.querySelector(s);"
                                  " return getComputedStyle(el, ps).getPropertyValue(p); }", [sel, prop, pseudo])

    def hexof(self, value):
        nums = [int(float(x)) for x in value[value.index("(") + 1:value.index(")")].replace(",", " ").split()[:3]]
        return at.rgb_to_hex(nums)

    def test_roles_move_to_the_direction(self):
        self.assertEqual(self.hexof(self.style("body", "background-color")), "#121212")
        self.assertEqual(self.hexof(self.style("#body", "color")), "#eeeeee")
        self.assertEqual(self.hexof(self.style("#label", "color")), "#a0a0a0")
        self.assertEqual(self.hexof(self.style("#link", "color")), "#f2c14e")
        self.assertEqual(self.hexof(self.style("#cta", "background-color")), "#f2c14e")
        self.assertIn(self.hexof(self.style("#cta", "color")), ("#000000", "#121212"))  # derived: legible on yellow

    def test_greys_mixes_gradients_pseudo_elements_and_shadow_roots_follow(self):
        self.assertGreater(lightness(self.hexof(self.style("#title", "color"))), lightness("#eeeeee"))
        rule = self.hexof(self.style("#rule", "border-top-color"))
        self.assertLess(lightness(rule), 0.5)  # a light hairline on white is a dark one on black
        self.assertIn("rgb(242, 193, 78)", self.style("#band", "background-image"))
        self.assertEqual(self.hexof(self.style("#stamp", "color", "::before")), "#f2c14e")
        self.assertEqual(self.hexof(self.style("#inner", "color")), "#f2c14e")

    def test_a_pair_no_role_owns_stays_a_pair(self):
        self.assertEqual(self.hexof(self.style("#status", "background-color")), "#1f7a3a")
        self.assertEqual(self.hexof(self.style("#status", "color")), "#ffffff")

    def test_faces_corners_and_shadows(self):
        self.assertTrue(self.style("#body", "font-family").startswith('"Verdana"') or self.style("#body", "font-family").startswith("Verdana"))
        self.assertIn("Georgia", self.style("#title", "font-family"))
        self.assertIn("IconGlyphs", self.style("#glyph", "font-family"))
        self.assertEqual(self.style("#cta", "border-top-left-radius"), "4px")  # a pill, and the direction has none
        self.assertEqual(self.style("#card", "border-bottom-right-radius"), "4px")
        self.assertEqual(self.style("#card", "box-shadow"), "none")

    def test_a_page_that_leaves_its_ground_to_the_browser_gets_the_directions(self):
        page = self.browser.new_page(viewport={"width": 800, "height": 600})
        try:
            page.goto((FIXTURES / "adapt-bare.html").resolve().as_uri())
            page.evaluate(at.MEASURE_JS.read_text(encoding="utf-8"))
            plan, _ = at.tryon_plan(page.evaluate("atelierTryonScan()"), {"ground": "#ffffff", "ink": "#1d1f1c"}, DARK)
            applied = page.evaluate("p => atelierTryonApply(p)", plan)
            self.assertTrue(applied.get("canvas"))
            self.assertEqual(self.hexof(page.evaluate("getComputedStyle(document.documentElement).backgroundColor")), "#121212")
        finally:
            page.close()
        self.assertFalse(self.applied.get("canvas"))  # the fixture paints its own ground

    def test_the_scan_names_what_cannot_be_repainted(self):
        self.assertGreater(self.scan["imageShare"], 0)
        self.assertIn("img#picture", self.scan["imagery"][0]["selector"])
        self.assertEqual(self.scan["shadowRoots"], 1)
        self.assertGreater(self.applied["textMapped"], self.applied["textKept"])
        self.assertGreater(self.applied["pseudoRules"], 0)


@unittest.skipUnless(browser_available(), "Playwright with Chromium is not installed")
class Command(unittest.TestCase):
    def test_the_board_the_notes_and_nothing_a_gate_could_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            dirs = Path(tmp) / "directions.json"
            dirs.write_text(json.dumps([dict(DARK, picked=True), {"name": "Paper", "ground": "#f4f1ea", "ink": "#1d1f1c",
                                                                  "accent": "#b4441c", "body": "Arial"}]), encoding="utf-8")
            out = Path(tmp) / "tryon"
            with contextlib.redirect_stdout(io.StringIO()):
                code = at.main(["tryon", str(FIXTURES / "tryon.html"), "--directions", str(dirs), "--out", str(out),
                                "--widths", "1440,390", "--settle", "100", "--offline"])
            self.assertEqual(code, 0)
            for f in ("index.html", "tryon.md", "tryon.json", "original/390-view.png", "night-shift/1440.png", "paper/390-view.png"):
                self.assertTrue((out / f).is_file(), f)
            self.assertFalse(list(out.rglob("evidence.json")))  # a simulation is never evidence
            result = json.loads((out / "tryon.json").read_text(encoding="utf-8"))
            night = result["directions"][0]["widths"]["390"]
            self.assertIn("tryon-fit|cut|div#tight", {f["key"] for f in night["fit"]})  # Verdana is wider than Arial
            self.assertEqual(result["directions"][1]["widths"]["390"]["fit"], [])  # Arial stays Arial
            self.assertEqual(night["faces"], {"Georgia": True, "Verdana": True})
            md = (out / "tryon.md").read_text(encoding="utf-8")
            self.assertIn("A simulation, not the build", md)
            self.assertIn("| accent | `#2456d6` |", md)


if __name__ == "__main__":
    unittest.main()
