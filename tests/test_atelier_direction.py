"""Tests for atelier 0.3: the direction contract, the reference benchmark, contrast fixes and colour-vision checks.

Pure functions run everywhere; the browser tests capture fixture pages against tests/fixtures/atelier/directions.json
and skip when Playwright or Chromium is missing. No test touches the network.
"""
import contextlib
import copy
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

try:  # `python -m unittest discover -s tests` puts tests/ on the path; `-m unittest tests.x` imports the package
    from test_atelier_tools import FIXTURES, SCRIPT, at, browser_available, measure, text_group
except ImportError:  # pragma: no cover
    from tests.test_atelier_tools import FIXTURES, SCRIPT, at, browser_available, measure, text_group

DIRECTIONS = FIXTURES / "directions.json"


def picked():
    return copy.deepcopy(at.pick_direction(json.loads(DIRECTIONS.read_text(encoding="utf-8"))))


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        at.main(argv)
    return buf.getvalue()


def anatomy(**over):
    base = {"viewportFills": {}, "textArea": 0, "elements": 0, "gaps": {}, "radii": {}, "controls": {}, "lines": []}
    base.update(over)
    return base


def conform(m, d=None, questions=()):
    return at.direction_conformance(m, d or picked(), 1440, list(questions))


def rules(result):
    return {f["key"] for f in result["findings"]}


class ContractValidation(unittest.TestCase):
    def test_fixture_directions_are_valid(self):
        for d in json.loads(DIRECTIONS.read_text(encoding="utf-8")):
            self.assertEqual(at.validate_direction(d), [], d["name"])

    def test_every_mistake_is_named(self):
        d = picked()
        d.update({"acent": "#ff0000", "ink": "black", "accent_budget": 2, "type_sizes_max": True, "spacing_base": 7.5,
                  "radii": [4, "round"], "shadows": "soft", "motion": "lots", "avoid": ["purple-ish", "glass"],
                  "embrace": ["glass"], "colours": {"ok": "green"}, "extra_faces": "Inter"})
        errs = "\n".join(at.validate_direction(d))
        for needle in ("unknown key 'acent'", "ink must be a hex", "accent_budget", "type_sizes_max", "spacing_base",
                       "radii must be", "shadows must be", "motion must be", "unknown pattern 'purple-ish'",
                       "glass is in both", "colours.ok", "extra_faces"):
            self.assertIn(needle, errs)
        self.assertIn("needs an accent", "\n".join(at.validate_direction({"name": "x", "ground": "#fff", "ink": "#000", "accent_budget": 0.1})))
        self.assertIn("'ground' is required", "\n".join(at.validate_direction({"name": "x", "ink": "#000"})))

    def test_only_likely_typos_are_errors(self):
        d = dict(picked(), risks="may read as austere", layout="ledger columns", best_at="calm")
        self.assertEqual(at.validate_direction(d), [])
        self.assertEqual(at.unknown_keys(d)[1], ["risks", "layout", "best_at"])
        self.assertIn("did you mean 'colours'", "\n".join(at.validate_direction(dict(picked(), colors={}))))

    def test_pattern_ids_accept_names_and_cover_every_question(self):
        self.assertEqual(at._pattern_id("Repetitive three-column cards"), "equal-cards")
        self.assertEqual(at._pattern_id(" GLASS "), "glass")
        emitted = set(re.findall(r'q\.append\(\("([^"]+)"', SCRIPT.read_text(encoding="utf-8")))
        self.assertEqual(emitted, set(at.PATTERN_IDS.values()))

    def test_picking(self):
        one = {"name": "a", "ground": "#fff", "ink": "#000"}
        self.assertIs(at.pick_direction(one), one)
        self.assertIs(at.pick_direction([one]), one)
        self.assertEqual(at.pick_direction([one, dict(one, name="b", picked=True)])["name"], "b")
        for bad in ([one, dict(one)], [], [dict(one, picked=True), dict(one, picked=True)], "x"):
            with self.assertRaises(ValueError):
                at.pick_direction(bad)

    def test_cli_rejects_a_bad_contract_before_capturing(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "d.json"
            bad.write_text(json.dumps([dict(picked(), motion="sometimes")]), encoding="utf-8")
            for cmd in (["capture", "nowhere.html", "--out", tmp], ["report", "m.json", "--out", tmp], ["board", str(bad), "--out", tmp]):
                with self.assertRaises(SystemExit) as cm, contextlib.redirect_stderr(io.StringIO()):
                    at.main(cmd + (["--direction", str(bad)] if cmd[0] != "board" else []))
                self.assertIn("motion must be", str(cm.exception.code))
            two = Path(tmp) / "two.json"
            two.write_text(json.dumps([picked(), picked()]), encoding="utf-8")
            with self.assertRaises(SystemExit):
                at.main(["board", str(two), "--out", tmp, "--offline"])
            with self.assertRaises(SystemExit):
                at.main(["report", "m.json", "--out", tmp, "--references", str(Path(tmp) / "missing.json")])


class Conformance(unittest.TestCase):
    def page(self, **over):
        base = dict(ground="#f4f1ea", webfonts=[], fonts={"Georgia|40|400": 40, "Verdana|16|400": 400},
                    text=[text_group("#1d1f1c", "#f4f1ea", chars=400)], fills=[{"colour": "#f4f1ea", "area": 1e6, "selector": "body"}],
                    tokens={"colours": {"--rule": [216, 210, 196, 1]}, "count": 1, "unreadableSheets": 0, "reducedMotionRule": False},
                    anatomy=anatomy(gaps={"8": 4, "16": 6}, radii={"0": {"count": 2, "selector": "section"}, "4": {"count": 1, "selector": "button"}}))
        base.update(over)
        return measure(**base)

    def test_a_conforming_page_has_no_findings(self):
        res = conform(self.page())
        self.assertEqual(res["findings"], [])
        self.assertTrue(all(r["result"] == "ok" for r in res["rows"]), res["rows"])

    def test_fallback_unused_and_extra_faces(self):
        d = dict(picked(), display="Fraunces", mono="JetBrains Mono")
        res = conform(self.page(fonts={"Fraunces|40|400": 40, "Inter|16|400": 400}), d)
        whats = " ".join(f["what"] for f in res["findings"])
        self.assertIn("display face Fraunces never loaded", whats)
        self.assertIn("body face Verdana is not used", whats)
        self.assertIn("Inter sets 400 characters", whats)
        self.assertFalse([k for k in rules(res) if "jetbrains" in k], "an unused mono face is a row, not a finding")
        loaded = conform(self.page(fonts={"Fraunces|40|400": 40, "Verdana|16|400": 400}, webfonts=["Fraunces"]), d)
        self.assertEqual(loaded["findings"], [])

    def test_loader_renamed_faces_match_the_brief(self):
        self.assertEqual(at.face_key("__Inter_Fallback_d65c78"), "inter")
        self.assertEqual(at.face_key("__Roboto_Mono_a1b2c3"), "roboto mono")
        self.assertEqual(at.face_key("Inter Variable"), "inter")
        self.assertEqual(at.face_key("'IBM Plex Sans'"), "ibm plex sans")
        d = dict(picked(), display="Fraunces", body="Inter")
        nextjs = self.page(fonts={"__Fraunces_1a2b3c|40|400": 40, "__Inter_d65c78|16|400": 400},
                           webfonts=["__Fraunces_1a2b3c", "__Inter_d65c78", "__Inter_Fallback_d65c78"])
        self.assertEqual(conform(nextjs, d)["findings"], [])
        fontsource = self.page(fonts={"Fraunces Variable|40|400": 40, "Inter Variable|16|400": 400},
                               webfonts=["Fraunces Variable", "Inter Variable"])
        self.assertEqual(conform(fontsource, d)["findings"], [])

    def test_translucent_tokens_render_over_the_ground(self):
        palette, missing = at.declared_colours(dict(picked(), colours={"line": "--hairline"}), {"--hairline": [0, 0, 0, 0.1]})
        self.assertEqual(missing, [])
        self.assertEqual(palette["line"], at.rgb_to_hex([0.9 * c for c in at.hex_to_rgb("#f4f1ea")]))

    def test_too_few_gaps_are_not_judged(self):
        res = conform(self.page(anatomy=anatomy(gaps={"13": 3})))
        self.assertFalse([k for k in rules(res) if "spacing" in k])
        self.assertEqual([r["result"] for r in res["rows"] if r["aspect"] == "Spacing"], ["not measured"])

    def test_tints_of_declared_colours_are_in_palette(self):
        hairline = at.rgb_to_hex([round(0.15 * i + 0.85 * g) for i, g in zip(at.hex_to_rgb("#1d1f1c"), at.hex_to_rgb("#f4f1ea"))])
        self.assertTrue(at.in_palette(hairline, ["#f4f1ea", "#1d1f1c"]))
        self.assertFalse(at.in_palette("#6d28d9", ["#f4f1ea", "#1d1f1c", "#b4441c"]))
        res = conform(self.page(borders=[{"colour": hairline, "length": 900, "selector": "hr"}],
                                text=[text_group("#6d28d9", "#f4f1ea", chars=50, selector="a")]))
        self.assertEqual(rules(res), {"direction|colour|#6d28d9"})

    def test_colour_tokens_resolve_and_missing_ones_are_named(self):
        res = conform(self.page(tokens={"colours": {}, "count": 0, "unreadableSheets": 0, "reducedMotionRule": False}))
        self.assertIn("direction|colour|token|rule (--rule)", rules(res))
        self.assertEqual(res["findings"][0]["confidence"], "uncertain")

    def test_accent_budget(self):
        over = conform(self.page(anatomy=anatomy(viewportFills={"#b4441c": 1440 * 900 * 0.2})))
        self.assertIn("direction|accent|first viewport", rules(over))
        old = conform(self.page(anatomy=None))
        self.assertNotIn("direction|accent|first viewport", rules(old))
        self.assertIn("not measured", [r["result"] for r in old["rows"] if r["aspect"] == "Accent budget"])

    def test_type_spacing_radii_shadow_motion(self):
        m = self.page(fonts={f"Verdana|{s}|400": 50 for s in (12, 13, 14, 16, 18, 40)} | {"Georgia|40|400": 9},
                      anatomy=anatomy(gaps={"13": 9, "16": 2}, radii={"12": {"count": 3, "selector": "div.card"}, "pill": {"count": 1, "selector": "a"}}),
                      shadows=[{"selector": "div.card", "value": "rgba(0, 0, 0, 0.25) 0px 10px 30px 0px", "normalized": [["#000000", 0.25]]},
                               {"selector": "a", "value": "rgba(0, 0, 0, 0) 0px 0px 0px 0px", "normalized": [["#000000", 0]]}],
                      animated=2)
        found = rules(conform(m))
        for key in ("direction|type-scale|fonts", "direction|spacing|layout", "direction|radius|12", "direction|radius|pill",
                    "direction|shadow|box-shadow", "direction|motion|animations"):
            self.assertIn(key, found)
        lenient = dict(picked(), radii=[0, 12, "pill"], shadows="any", motion="expressive")
        self.assertFalse({k for k in rules(conform(m, lenient)) if k.split("|")[1] in ("radius", "shadow", "motion")})
        subtle = dict(picked(), shadows="subtle")
        self.assertIn("direction|shadow|box-shadow", rules(conform(m, subtle)), "a 30px blur is not subtle")

    def test_drop_and_text_shadows_count_against_the_stance(self):
        other = [{"kind": "drop-shadow", "selector": "img.logo", "value": "rgba(0, 0, 0, 0.5) 0px 20px 40px", "normalized": [["#000000", 0.5]]},
                 {"kind": "text-shadow", "selector": "h1", "value": "rgb(0, 0, 0) 1px 1px 2px", "normalized": [["#000000", 1]]}]
        found = rules(conform(self.page(otherShadows=other)))
        self.assertEqual({k for k in found if "shadow" in k}, {"direction|shadow|drop-shadow", "direction|shadow|text-shadow"})
        subtle = {k for k in rules(conform(self.page(otherShadows=other), dict(picked(), shadows="subtle"))) if "shadow" in k}
        self.assertEqual(subtle, {"direction|shadow|drop-shadow"}, "a 2px text shadow is subtle; a 40px drop shadow is not")
        self.assertEqual(at.anatomy_summary(self.page(otherShadows=other))["shadows"], 2)

    def test_avoid_and_embrace_partition_the_questions(self):
        qs = [("Repetitive three-column cards", "1 row"), ("Tracked uppercase micro-labels", "5"), ("Decorative glow", "2")]
        res = conform(self.page(), questions=qs)
        self.assertEqual([q[0] for q in res["questions"]], ["Decorative glow"])
        self.assertEqual([q[0] for q in res["embraced"]], ["Tracked uppercase micro-labels"])
        self.assertIn("direction|avoid|equal-cards", rules(res))

    def test_evidence_and_markdown_carry_the_contract(self):
        m = self.page(gradients=[{"selector": "div.wash", "area": 0.3}])
        ev = at.build_evidence("page", {1440: m}, direction=picked())
        self.assertIn("direction|avoid|gradient", {f["key"] for f in ev["findings"]})
        self.assertNotIn("Overused gradient backgrounds", [q[0] for q in ev["questions"]])
        md = at.render_markdown(ev)
        self.assertIn("## Direction conformance: Night ledger", md)
        self.assertIn("## Anatomy at 1440", md)
        self.assertIsNone(at.build_evidence("page", {1440: m})["direction"])

    def test_report_cli_checks_saved_measurements(self):
        with tempfile.TemporaryDirectory() as tmp:
            mfile = Path(tmp) / "measure-1440.json"
            mfile.write_text(json.dumps(self.page(ground="#ffffff")), encoding="utf-8")
            out = run(["report", str(mfile), "--out", tmp, "--direction", str(DIRECTIONS)])
            self.assertIn("1 direction aspect(s) off", out)
            ev = json.loads((Path(tmp) / "evidence.json").read_text(encoding="utf-8"))
            self.assertIn("direction|ground|ground", {f["key"] for f in ev["findings"]})


class ColourFixes(unittest.TestCase):
    def test_oklch_round_trip(self):
        for h in ("#ff7a29", "#141714", "#1a7f37", "#0969da", "#ffffff", "#000000", "#f4f1ea"):
            self.assertEqual(at.oklch_to_hex(*at.oklch(at.hex_to_rgb(h))), h)

    def test_nearest_passing_keeps_hue_and_passes(self):
        for fg, bg, need in (("#9aa09a", "#ffffff", 4.5), ("#ff7a29", "#ffffff", 4.5), ("#3a3f44", "#101418", 4.5), ("#a5d8ff", "#ffffff", 3)):
            hexv, ratio = at.nearest_passing(fg, bg, need)
            self.assertGreaterEqual(at.contrast_ratio(at.hex_to_rgb(hexv), at.hex_to_rgb(bg)), need)
            self.assertEqual(ratio, at.contrast_ratio(at.hex_to_rgb(hexv), at.hex_to_rgb(bg)))
            h0, h1 = at.oklch(at.hex_to_rgb(fg))[2], at.oklch(at.hex_to_rgb(hexv))[2]
            if at.oklch(at.hex_to_rgb(fg))[1] > 0.05:
                self.assertLess(min(abs(h0 - h1), 360 - abs(h0 - h1)), 12, (fg, hexv))
        self.assertIsNone(at.nearest_passing("#777777", "#777777", 22))

    def test_contrast_findings_name_a_fix_and_a_token(self):
        m = measure(text=[text_group("#9aa09a", "#ffffff")], tokens={"colours": {"--ink-2": [61, 66, 61, 1], "--accent": [200, 0, 0, 1]}})
        what = at.analyse_viewport(m, 1440)[0]["what"]
        self.assertIn("fix: nearest passing #", what)
        self.assertIn("or token --ink-2 #3d423d", what)
        self.assertNotIn("--accent", what, "a red token is not a fix for grey text")

    def test_contrast_cli_suggests(self):
        out = run(["contrast", "#bbbbbb", "#ffffff", "#000000", "#ffffff"])
        lines = out.splitlines()
        self.assertIn("nearest for text: #", lines[0])
        self.assertIn("nearest for large text and UI: #", lines[0])
        self.assertNotIn("nearest", lines[1])

    def test_board_names_a_passing_colour(self):
        page = at.board_html([dict(picked(), ink="#c8c8c8")], webfonts=False)
        self.assertRegex(page, r"FAIL \(4\.5\) · try #[0-9a-f]{6}")
        self.assertIn("accent ≤ 5% of first view", page)
        self.assertIn("radii 0/4", page)


class ColourVision(unittest.TestCase):
    def test_red_green_merge_and_blue_orange_do_not(self):
        hits = at.vision_collisions([("#cc3333", "danger"), ("#339933", "ok"), ("#0969da", "info")])
        self.assertEqual([(h["a_label"], h["b_label"], h["kind"]) for h in hits], [("danger", "ok", "deuteranopia")])
        self.assertEqual(at.vision_collisions([("#0969da", "a"), ("#ff7a29", "b")]), [])

    def test_simulation_keeps_greys(self):
        for kind in at.CVD_MATRICES:
            for grey in ((0, 0, 0), (128, 128, 128), (255, 255, 255)):
                self.assertLessEqual(max(abs(a - b) for a, b in zip(at.simulate_cvd(grey, kind), grey)), 2)

    def test_page_findings_ignore_neutrals_and_tiny_uses(self):
        m = measure(text=[text_group("#cc3333", "#ffffff", chars=40, selector="p.bad"), text_group("#339933", "#ffffff", chars=40, selector="p.ok"),
                          text_group("#888888", "#ffffff", chars=400), text_group("#0000ff", "#ffffff", chars=3)])
        found = at.vision_findings(m, 1440)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["check"], "colour-vision")
        self.assertEqual(found[0]["confidence"], "uncertain")

    def test_vision_cli(self):
        self.assertIn("MERGE danger #cc3333 and ok #339933", run(["vision", "danger=#cc3333", "ok=#339933"]))
        self.assertIn("stay distinct", run(["vision", "#0969da", "#ff7a29"]))
        self.assertIn("close", run(["vision", "#0969da", "#0a6adb"]))
        for bad in (["#0969da"], ["red", "#000000"]):
            with self.assertRaises(SystemExit):
                at.main(["vision"] + bad)


class Benchmark(unittest.TestCase):
    def test_anatomy_summary(self):
        m = measure(fonts={"Verdana|16|400": 300, "Verdana|20|700": 40, "Georgia|40|400": 20},
                    fills=[{"colour": "#ffffff", "area": 9e5, "selector": "body"}, {"colour": "#b4441c", "area": 9e4, "selector": "a"}],
                    anatomy=anatomy(viewportFills={"#b4441c": 1440 * 900 * 0.1}, textArea=1440 * 90, elements=12,
                                    gaps={"8": 6, "13": 2}, radii={"0": {"count": 3}, "4": {"count": 2}, "pill": {"count": 1}},
                                    controls={"a": {}, "b": {}}, lines=[60, 70, 80]))
        s = at.anatomy_summary(m)
        self.assertEqual((s["type_sizes"], s["faces"], s["scale_step"], s["display_ratio"]), (3, 2, 1.62, 2.5))
        self.assertEqual((s["accent_share"], s["text_density"], s["elements"]), (0.1, 0.1, 12))
        self.assertEqual((s["gap_values"], s["gaps_on_4"], s["radii"], s["controls"], s["line_length"]), (2, 0.75, 2, 2, 70))
        self.assertIsNone(at.anatomy_summary(measure())["accent_share"])

    def test_notes_mark_only_what_sits_outside_the_references(self):
        build = {"type_sizes": 11, "faces": 2, "text_density": 0.05, "gaps_on_4": None}
        rows = {r["key"]: r for r in at.benchmark(build, [("a", {"type_sizes": 5, "faces": 2, "text_density": 0.2}),
                                                          ("b", {"type_sizes": 6, "faces": 3, "text_density": 0.25})])}
        self.assertEqual(rows["type_sizes"]["note"], "above the references (5-6)")
        self.assertEqual(rows["faces"]["note"], "")
        self.assertEqual(rows["text_density"]["note"], "below the references (20%-25%)")
        self.assertEqual(rows["gaps_on_4"]["build"], "n/m")
        self.assertEqual(rows["type_sizes"]["refs"], ["5", "6"])

    def test_references_are_loaded_from_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            ref = Path(tmp) / "harbour-site" / "evidence.json"
            ref.parent.mkdir()
            ref.write_text(json.dumps(at.build_evidence("https://example.org", {1280: measure(viewport={"width": 1280, "height": 800, "dpr": 1})})),
                           encoding="utf-8")
            (label, summary, width), = at.load_references([str(ref)])
            self.assertEqual((label, width), ("harbour-site", 1280))
            ev = at.build_evidence("page", {1440: measure()}, references=at.load_references([str(ref)]))
            md = at.render_markdown(ev)
            self.assertIn("## Against the references", md)
            self.assertIn("harbour-site at 1280", md)
            self.assertNotIn("## Anatomy at", md)
            junk = Path(tmp) / "junk.json"
            junk.write_text("{}", encoding="utf-8")
            with self.assertRaises(SystemExit):
                at.load_references([str(junk)])
            with contextlib.redirect_stderr(io.StringIO()) as err:  # an unmatched glob means "no references yet"
                self.assertEqual(at.load_references([str(Path(tmp) / "references" / "*" / "evidence.json")]), [])
            self.assertIn("matched no files", err.getvalue())
            self.assertIsNone(at.build_evidence("page", {1440: measure()}, references=[])["benchmark"])


@unittest.skipUnless(browser_available(), "Playwright with Chromium is not installed")
class DirectionEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        common = ["--widths", "1440,390", "--settle", "100", "--tabs", "4", "--no-reduced-motion", "--direction", str(DIRECTIONS)]
        run(["capture", str(FIXTURES / "conforming.html"), "--out", str(root / "conforming")] + common)
        run(["capture", str(FIXTURES / "violating.html"), "--out", str(root / "violating"), "--vision",
             "--references", str(root / "conforming" / "evidence.json")] + common)
        cls.ok = json.loads((root / "conforming" / "evidence.json").read_text(encoding="utf-8"))
        cls.bad = json.loads((root / "violating" / "evidence.json").read_text(encoding="utf-8"))
        cls.root = root

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_conforming_page_is_clean(self):
        self.assertEqual(self.ok["findings"], [])
        self.assertEqual(self.ok["questions"], [])
        self.assertEqual({r["result"] for r in self.ok["direction"]["rows"]}, {"ok"})
        self.assertEqual({q[0] for q in self.ok["direction"]["embraced"]},
                         {"Tracked uppercase micro-labels", "Warm paper with one earthy accent"})

    def test_every_planted_drift_is_found(self):
        keys = {f["key"] for f in self.bad["findings"]}
        for key in ("direction|face|unused|georgia", "direction|face|unused|verdana", "direction|face|extra|arial",
                    "direction|face|extra|fraunces", "direction|ground|ground", "direction|colour|#6d28d9",
                    "direction|colour|#339933", "direction|colour|#cc3333", "direction|accent|first viewport",
                    "direction|type-scale|fonts", "direction|spacing|layout", "direction|radius|12",
                    "direction|motion|animations", "direction|avoid|gradient", "direction|avoid|equal-cards",
                    "direction|colour|token|rule (--rule)", "colour-vision|#339933|#cc3333"):
            self.assertIn(key, keys)
        self.assertTrue(any(k.startswith("direction|shadow|") for k in keys))
        self.assertIn("fix: nearest passing", next(f["what"] for f in self.bad["findings"] if f["check"] == "contrast"))

    def test_benchmark_against_a_captured_reference(self):
        rows = {r["key"]: r for r in self.bad["benchmark"]["rows"]}
        self.assertEqual(self.bad["benchmark"]["references"], [{"label": "conforming", "width": 1440}])
        self.assertTrue(rows["type_sizes"]["note"].startswith("above"))
        self.assertTrue(rows["accent_share"]["note"].startswith("above"))
        self.assertEqual(rows["faces"]["note"], "")

    def measure_html(self, body, call="atelierMeasure()"):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1000, "height": 800})
            page.set_content(f'<!DOCTYPE html><html lang="en"><body style="margin:0;background:#ffffff">{body}</body></html>')
            page.evaluate((SCRIPT.parent / "measure.js").read_text(encoding="utf-8"))
            result = page.evaluate(call)
            browser.close()
        return result

    def test_percentage_radii_and_nested_fills(self):
        m = self.measure_html('<div style="box-sizing:border-box;background:#b4441c;height:400px;padding:40px">'
                              '<div style="background:#ffffff;width:500px;height:200px;border-radius:8px">card</div>'
                              '<div style="width:120px;height:120px;border-radius:50%;background:#1d1f1c"></div></div>')
        a = m["anatomy"]
        self.assertIn("pill", a["radii"], "border-radius: 50% is a circle, not 50px")
        self.assertNotIn("50", a["radii"])
        accent = a["viewportFills"]["#b4441c"]
        self.assertEqual(accent, 1000 * 400 - 500 * 200 - 120 * 120, "a nested fill is taken out of the fill it covers")

    def test_every_corner_and_every_shadow_channel_is_measured(self):
        m = self.measure_html('<div style="background:#eeeeee;width:200px;height:100px;border-radius:0 8px 8px 0">a</div>'
                              '<h1 style="text-shadow:0 2px 6px rgba(0,0,0,.4)">Title <span>inherits</span></h1>'
                              '<div style="width:60px;height:60px;background:#cccccc;filter:drop-shadow(0 4px 8px rgba(0,0,0,.3)) blur(0px)"></div>')
        self.assertIn("8", m["anatomy"]["radii"], "an asymmetric radius is not hidden behind a square top-left corner")
        kinds = sorted((s["kind"], s["selector"].split(" > ")[-1]) for s in m["otherShadows"])
        self.assertEqual(kinds, [("drop-shadow", "div"), ("text-shadow", "h1")], "text-shadow is reported where declared, not per inheriting child")
        drop = next(s for s in m["otherShadows"] if s["kind"] == "drop-shadow")
        self.assertEqual(at._shadow_parts(drop)[0][1:3], (4.0, 8.0))

    def test_an_anatomy_failure_keeps_the_other_checks(self):
        # Break only the anatomy pass (the one caller of matches), and only during the call: Playwright uses it too.
        m = self.measure_html('<p style="color:#bbbbbb">Faint text that must still be measured.</p>',
                              call="""() => { const orig = Element.prototype.matches;
                                      Element.prototype.matches = function () { throw new Error('boom'); };
                                      try { return atelierMeasure(); } finally { Element.prototype.matches = orig; } }""")
        self.assertIsNone(m["anatomy"])
        self.assertIn("boom", m["anatomyError"])
        self.assertTrue(m["text"], "contrast data must survive")
        self.assertIn("the measurement failed (", at.render_markdown(at.build_evidence("page", {1000: m})))

    def test_vision_captures(self):
        out = self.root / "violating"
        normal = (out / "1440.png").read_bytes()
        for kind in at.VISION_KINDS:
            shot = out / f"1440-vision-{kind}.png"
            self.assertTrue(shot.stat().st_size > 1000, kind)
            self.assertNotEqual(shot.read_bytes(), normal)
        self.assertEqual(len([k for k in self.bad["captures"] if " vision " in k]), 4)


if __name__ == "__main__":
    unittest.main()
