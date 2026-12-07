"""Tests for atelier 0.10: inferring the contract a product already keeps (`atelier.py infer`).

The round trip is the core check: the inferred contract must validate, and checking the same captures against it must
flag the planted one-offs and nothing else. Pure functions run everywhere; the end-to-end test surveys the fixture site
and skips without Playwright and Chromium. No test touches the network.
"""
import contextlib
import copy
import io
import json
import tempfile
import unittest
from pathlib import Path

try:  # `python -m unittest discover -s tests` puts tests/ on the path; `-m unittest tests.x` imports the package
    from test_atelier_tools import FIXTURES, at, browser_available, measure, text_group
except ImportError:  # pragma: no cover
    from tests.test_atelier_tools import FIXTURES, at, browser_available, measure, text_group

GROUND, INK, ACCENT, RULE = "#f4f1ea", "#1d1f1c", "#b4441c", "#9fb4cc"
BTN = "#b4441c|#ffffff|4|no border|16|700|40|none"
GHOST = "none|#1d1f1c|4|1 #1d1f1c|16|400|40|none"


def anatomy(**over):
    base = {"viewportFills": {ACCENT: 1440 * 900 * 0.03}, "textArea": 0, "elements": 0, "gaps": {"16": 3, "32": 2, "24": 1},
            "radii": {"4": {"count": 3, "selector": "button.btn"}}, "controls": {BTN: {"count": 2, "selector": "button.btn", "text": "Go"}},
            "lines": []}
    base.update(over)
    return base


def m(width=1440, fonts=None, text=None, fills=None, borders=None, ground=GROUND, tokens=None, **over):
    """A route as the product draws it: Verdana body, Georgia headings, ink on the ground, an accent button."""
    text = text if text is not None else [text_group(INK, ground, chars=2000), text_group("#ffffff", ACCENT, chars=60, weight=700, selector="button.btn")]
    fonts = fonts if fonts is not None else {"Verdana|16|400": 2000, "Georgia|32|400": 40, "Verdana|16|700": 60}
    out = measure(viewport={"width": width, "height": 900, "dpr": 1}, ground=ground, text=text, fonts=fonts,
                  fills=fills if fills is not None else [{"colour": ACCENT, "area": 5000, "selector": "button.btn"}],
                  borders=borders if borders is not None else [{"colour": RULE, "length": 1440, "selector": "nav"}],
                  anatomy=over.pop("anatomy", anatomy()),
                  tokens={"colours": tokens or {}, "count": len(tokens or {}), "unreadableSheets": 0, "reducedMotionRule": False})
    out.update(over)
    return out


def pg(route, scheme="", **over):
    return {"route": route, "scheme": scheme, "vps": {1440: m(**over)}}


def product(**last):
    """Three routes that keep one system; `last` changes the third."""
    return [pg("/"), pg("/pricing"), pg("/docs", **last)]


def infer(pages):
    r = at.infer_contract(pages)
    return r, at.infer_drift(pages, r["direction"])


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
        code = at.main(argv)
    return code, buf.getvalue()


class RoundTrip(unittest.TestCase):
    def test_a_product_that_keeps_its_system_infers_a_contract_it_passes(self):
        r, drift = infer(product())
        d = r["direction"]
        self.assertEqual(at.validate_direction(d), [])
        self.assertEqual((d["ground"], d["ink"], d["accent"], d["on_accent"]), (GROUND, INK, ACCENT, "#ffffff"))
        self.assertEqual((d["body"], d["display"]), ("Verdana", "Georgia"))
        self.assertEqual((d["radii"], d["shadows"], d["motion"], d["spacing_base"], d["controls_max"]), ([4], "none", "none", 8, 1))
        self.assertEqual(d["type_sizes_max"], 2)
        self.assertEqual(d["accent_budget"], 0.03)
        self.assertTrue(d["picked"])
        self.assertEqual(r["outliers"], [])
        self.assertEqual(drift, [])

    def test_planted_one_offs_are_outliers_and_exactly_what_the_contract_flags(self):
        stray = "#7a3cff"
        r, drift = infer(product(
            text=[text_group(INK, GROUND, chars=2000), text_group("#ffffff", ACCENT, chars=60, weight=700),
                  text_group(stray, GROUND, chars=8, selector="span.promo"), text_group(INK, GROUND, chars=9, selector="em.odd")],
            fonts={"Verdana|16|400": 2000, "Georgia|32|400": 40, "Verdana|16|700": 60, "Comic Sans MS|16|400": 9},
            anatomy=anatomy(radii={"4": {"count": 3, "selector": "button.btn"}, "12": {"count": 1, "selector": "div.promo"}})))
        self.assertEqual(at.validate_direction(r["direction"]), [])
        kinds = {(o["aspect"], o["value"]) for o in r["outliers"]}
        self.assertEqual(kinds, {("colour", stray), ("face", "Comic Sans MS"), ("radius", "12px")})
        self.assertTrue(all(o["routes"] == ["/docs"] for o in r["outliers"]))
        keys = {g["key"] for g in drift}
        self.assertEqual(keys, {f"direction|colour|{stray}", "direction|face|extra|comic sans ms", "direction|radius|12"})
        self.assertTrue(all(g["routes"] == ["/docs"] for g in drift))

    def test_a_one_off_size_is_an_outlier_and_the_budget_flags_its_route(self):
        r, drift = infer(product(fonts={"Verdana|16|400": 2000, "Georgia|32|400": 40, "Verdana|16|700": 60,
                                        "Verdana|13|400": 5, "Verdana|19|400": 6}))
        self.assertEqual(r["direction"]["type_sizes_max"], 2)
        self.assertEqual({o["value"] for o in r["outliers"] if o["aspect"] == "type size"}, {"13px", "19px"})
        self.assertEqual([g["key"] for g in drift], ["direction|type-scale|fonts"])

    def test_a_routes_largest_size_is_its_display_size_and_kept(self):
        r, drift = infer([pg("/", fonts={"Verdana|16|400": 5000, "Georgia|48|400": 12})])  # 48px is 0.2% of the text
        self.assertEqual(r["direction"]["type_sizes_max"], 2)
        self.assertEqual((r["outliers"], drift), ([], []))

    def test_a_repeat_in_one_layout_is_kept_and_a_one_off_shown_at_every_width_is_not(self):
        sheet = {"4": {"count": 3, "selector": "a"}, "12": {"count": 2, "selector": "div.sheet"}}  # two sheets, 390 only
        one = {"4": {"count": 3, "selector": "a"}, "10": {"count": 1, "selector": "div.odd"}}  # one element, every width
        page = {"route": "/", "scheme": "", "vps": {1440: m(anatomy=anatomy(radii=one)), 1024: m(width=1024, anatomy=anatomy(radii=one)),
                                                    390: m(width=390, anatomy=anatomy(radii=dict(one, **sheet)))}}
        r, drift = infer([page])
        self.assertEqual(r["direction"]["radii"], [4, 12])
        self.assertEqual([o["value"] for o in r["outliers"]], ["10px"])
        self.assertEqual({g["key"] for g in drift}, {"direction|radius|10"})
        heavy = [{"value": "rgba(0,0,0,.4) 0px 30px 60px 0px", "normalized": [["#000000", 0.4]], "selector": "div.card"}]
        page = {"route": "/", "scheme": "", "vps": {w: m(width=w, shadows=heavy) for w in (1440, 1024, 390)}}
        self.assertEqual(infer([page])[0]["direction"]["shadows"], "subtle")  # one heavy shadow, seen at three widths
        page["vps"][390]["shadows"] = heavy * 2
        self.assertEqual(infer([page])[0]["direction"]["shadows"], "any")

    def test_a_one_off_only_the_narrow_layout_renders_is_found_at_that_width(self):
        narrow = m(width=390, anatomy=anatomy(radii={"4": {"count": 3, "selector": "a"}, "12": {"count": 1, "selector": "div.sheet"}}))
        pages = [pg("/"), pg("/a")]
        pages[1]["vps"][390] = narrow
        r, drift = infer(pages)
        self.assertEqual(r["direction"]["radii"], [4])
        self.assertEqual([(g["key"], g["widths"]) for g in drift], [("direction|radius|12", [390])])

    def test_one_capture_keeps_what_repeats_within_it(self):
        one = [pg("/", anatomy=anatomy(radii={"4": {"count": 2, "selector": "a"}, "10": {"count": 1, "selector": "b"}},
                                       controls={BTN: {"count": 3, "selector": "a", "text": "x"}, GHOST: {"count": 1, "selector": "b", "text": "y"}}))]
        r, drift = infer(one)
        self.assertEqual(r["direction"]["radii"], [4])
        self.assertEqual(r["direction"]["controls_max"], 1)
        self.assertEqual({o["aspect"] for o in r["outliers"]}, {"radius", "button style"})
        self.assertEqual({g["key"] for g in drift}, {"direction|radius|10", "direction|controls|controls"})

    def test_role_faces_are_on_every_route(self):
        r, drift = infer(product(fonts={"Verdana|16|400": 2000, "Verdana|16|700": 60}))  # no Georgia on /docs
        d = r["direction"]
        self.assertNotIn("display", d)
        self.assertEqual(d["extra_faces"], ["Georgia"])
        self.assertEqual(drift, [])

    def test_a_secondary_text_colour_is_muted_only_when_it_reads_on_the_ground(self):
        grey = "#55606e"  # off the line from ink to ground: not a mix of the two
        texts = [text_group(INK, GROUND, chars=2000), text_group("#ffffff", ACCENT, chars=60, weight=700), text_group(grey, GROUND, chars=400)]
        r, _ = infer([pg("/", text=texts), pg("/a", text=texts)])
        self.assertEqual(r["direction"]["muted"], grey)
        pale = "#cfe0f5"  # text on a dark band: neutral, but not secondary text on the ground
        texts[2] = text_group(pale, "#2b2b2b", chars=400)
        r, _ = infer([pg("/", text=texts), pg("/a", text=texts)])
        self.assertNotIn("muted", r["direction"])
        self.assertEqual(r["direction"]["colours"]["text-1"], pale)

    def test_a_colour_every_route_defines_as_a_token_is_declared_by_name(self):
        tokens = {"--rule": [159, 180, 204], "--only-here": [1, 2, 3]}
        pages = [pg("/", tokens=tokens), pg("/a", tokens=tokens)]
        r, drift = infer(pages)
        self.assertEqual(r["direction"]["colours"], {"border-1": "--rule"})
        self.assertEqual(at.validate_direction(r["direction"]), [])
        self.assertEqual(drift, [])
        pages[1]["vps"][1440]["tokens"]["colours"] = {}  # not defined on every route: the hex, so it resolves everywhere
        self.assertEqual(infer(pages)[0]["direction"]["colours"], {"border-1": RULE})


class Stances(unittest.TestCase):
    def shadow(self, value, colour="#000000", alpha=0.15):
        return {"value": value, "normalized": [[colour, alpha]], "selector": "div.card"}

    def test_shadows(self):
        self.assertEqual(infer(product())[0]["direction"]["shadows"], "none")
        soft = [self.shadow("rgba(0,0,0,.15) 0px 1px 2px 0px")]
        r, drift = infer([pg("/", shadows=soft), pg("/a", shadows=soft)])
        self.assertEqual(r["direction"]["shadows"], "subtle")
        heavy = [self.shadow("rgba(0,0,0,.4) 0px 30px 60px 0px", alpha=0.4)]
        r, drift = infer([pg("/", shadows=soft), pg("/a", shadows=soft + heavy)])
        self.assertEqual(r["direction"]["shadows"], "subtle")
        self.assertIn(("shadow", ["/a"]), [(o["aspect"], o["routes"]) for o in r["outliers"]])
        self.assertEqual([g["key"] for g in drift], ["direction|shadow|box-shadow"])
        r, drift = infer([pg("/", shadows=heavy), pg("/a", shadows=heavy)])
        self.assertEqual((r["direction"]["shadows"], drift), ("any", []))

    def test_motion_and_spacing(self):
        self.assertEqual(infer([pg("/", animated=2)])[0]["direction"]["motion"], "feedback")
        self.assertEqual(infer([pg("/", animated=9)])[0]["direction"]["motion"], "expressive")
        r = infer([pg("/", anatomy=anatomy(gaps={"12": 4, "20": 2}))])[0]
        self.assertEqual(r["direction"]["spacing_base"], 4)
        r = infer([pg("/", anatomy=anatomy(gaps={"13": 4, "21": 2}))])[0]
        self.assertNotIn("spacing_base", r["direction"])
        self.assertIn("no base", r["basis"]["spacing_base"])
        r = infer([pg("/", anatomy=anatomy(gaps={"16": 2}))])[0]
        self.assertIn("too few", r["basis"]["spacing_base"])

    def test_square_corners_only_still_checks_radii(self):
        r, _ = infer([pg("/", anatomy=anatomy(radii={}))])
        self.assertEqual(r["direction"]["radii"], [0])
        self.assertEqual(at.validate_direction(r["direction"]), [])
        f = at.direction_conformance(m(anatomy=anatomy(radii={"6": {"count": 1, "selector": "x"}})), r["direction"], 1440, [])
        self.assertIn("direction|radius|6", {x["key"] for x in f["findings"]})

    def test_the_accent_budget_is_the_most_any_route_paints_rounded_up(self):
        a = anatomy(viewportFills={ACCENT: 1440 * 900 * 0.041})
        r, drift = infer([pg("/"), pg("/a", anatomy=a)])
        self.assertEqual(r["direction"]["accent_budget"], 0.05)
        self.assertEqual(drift, [])
        exact = anatomy(viewportFills={ACCENT: 1440 * 900 * 0.07})  # 0.07 * 100 is not 7 in floating point
        self.assertEqual(infer([pg("/", anatomy=exact)])[0]["direction"]["accent_budget"], 0.07)

    def test_a_dark_scheme_is_colour_overrides(self):
        dg, di = "#15171a", "#e8e4da"
        dark = dict(text=[text_group(di, dg, chars=2000), text_group("#ffffff", ACCENT, chars=60, weight=700)], ground=dg,
                    borders=[{"colour": "#2a2d31", "length": 1440, "selector": "nav"}])
        pages = product() + [pg("/", scheme="dark", **dark), pg("/pricing", scheme="dark", **dark)]
        r, drift = infer(pages)
        d = r["direction"]
        self.assertEqual(at.validate_direction(d), [])
        self.assertEqual((d["ground"], d["ink"]), (GROUND, INK))
        self.assertEqual(d["schemes"]["dark"]["ground"], dg)
        self.assertEqual(d["schemes"]["dark"]["ink"], di)
        self.assertNotIn("radii", d["schemes"]["dark"])
        self.assertEqual(drift, [])


class Output(unittest.TestCase):
    def test_design_tokens_follow_the_format(self):
        r = at.infer_contract(product(anatomy=anatomy(radii={"4": {"count": 3, "selector": "a"}, "pill": {"count": 2, "selector": "b"}})))
        t = at.dtcg_tokens(r)
        self.assertEqual(t["color"]["ground"], {"$type": "color", "$value": {"colorSpace": "srgb", "components": [0.9569, 0.9451, 0.9176],
                                                                               "hex": GROUND}})
        self.assertEqual(t["font-family"]["body"], {"$type": "fontFamily", "$value": "Verdana"})
        self.assertEqual(t["radius"]["r4"], {"$type": "dimension", "$value": {"value": 4, "unit": "px"}})
        self.assertIn("pill", t["radius"])
        self.assertEqual(t["space"]["base"]["$value"], {"value": 8, "unit": "px"})
        self.assertEqual(set(t["font-size"]), {"s16", "s32"})

        def names(node):
            for k, v in node.items():
                if not k.startswith("$"):
                    yield k
                    if isinstance(v, dict) and "$value" not in v:
                        yield from names(v)
        self.assertTrue(all(not set(n) & set("{}.$") for n in names(t)))
        self.assertEqual(at._token_name("s13.5"), "s13-5")

    def test_render_escapes_and_names_every_section(self):
        r = at.infer_contract([pg("/a|b"), pg("/c", anatomy=anatomy(radii={"4": {"count": 3, "selector": "x"}, "9": {"count": 1, "selector": "y"}}))])
        r["direction"]["name"] = "As built: x|y"
        text = at.render_infer(r, at.infer_drift([pg("/a|b"), pg("/c")], r["direction"]))
        for heading in ("## Contract", "## Outliers", "## What this contract flags today", "## Next"):
            self.assertIn(heading, text)
        self.assertIn("/a\\|b", text)
        self.assertIn("x\\|y", text)


class Command(unittest.TestCase):
    def write_capture(self, folder: Path, page) -> None:
        folder.mkdir(parents=True)
        ev = {"target": "https://ex.com/", "widths": [1440], "scheme": page["scheme"] or None,
              "viewports": {"1440": page["vps"][1440]}, "findings": []}
        (folder / "evidence.json").write_text(json.dumps(ev), encoding="utf-8")

    def test_from_a_survey_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sv = root / "survey"
            for slug, p in (("index", pg("/")), ("pricing", pg("/pricing")), ("evil", pg("/evil", ground="#000000"))):
                self.write_capture(sv / slug if slug != "evil" else root / "evil", p)
            rows = [{"route": "/", "folder": "index"}, {"route": "/pricing", "folder": "pricing"},
                    {"route": "/evil", "folder": "../evil"}, {"route": "/gone", "error": "could not load"}]
            (sv / "survey.json").write_text(json.dumps({"routes": rows}), encoding="utf-8")
            out = root / "inferred"
            code, printed = run(["infer", str(sv), "--out", str(out), "--name", "fixture"])
            self.assertEqual(code, 0)
            self.assertIn("2 capture(s)", printed)
            d = at.pick_direction(json.loads((out / "directions.json").read_text(encoding="utf-8")))
            self.assertEqual(d["name"], "As built: fixture")
            self.assertEqual(d["ground"], GROUND)  # the folder outside the survey was never read
            self.assertEqual(at.validate_direction(d), [])
            self.assertEqual(at.load_direction(str(out / "directions.json"))["name"], d["name"])
            self.assertTrue((out / "tokens.tokens.json").is_file())
            md = (out / "inferred.md").read_text(encoding="utf-8")
            self.assertIn("/pricing", md)
            self.assertNotIn(tmp, md + (out / "directions.json").read_text(encoding="utf-8"))
            # Its own output is replaced; a contract a person wrote is never overwritten.
            self.assertEqual(run(["infer", str(sv / "index"), "--out", str(out)])[0], 0)
            mine = root / "review"
            mine.mkdir()
            (mine / "directions.json").write_text(json.dumps([{"name": "Mine", "ground": "#fff", "ink": "#000", "picked": True}]), encoding="utf-8")
            self.assertEqual(run(["infer", str(sv), "--out", str(mine)])[0], 2)
            self.assertEqual(json.loads((mine / "directions.json").read_text(encoding="utf-8"))[0]["name"], "Mine")

    def test_bad_input_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "evidence.json"
            bad.write_text("{}", encoding="utf-8")
            self.assertEqual(run(["infer", str(bad), "--out", str(Path(tmp) / "o")])[0], 2)
            self.assertEqual(run(["infer", tmp + "/missing", "--out", str(Path(tmp) / "o")])[0], 2)
            self.assertFalse((Path(tmp) / "o").exists())


@unittest.skipUnless(browser_available(), "Playwright with Chromium is not installed")
class InferEndToEnd(unittest.TestCase):
    def test_survey_then_infer_on_the_fixture_site(self):
        with tempfile.TemporaryDirectory() as tmp:
            sv, out = Path(tmp) / "sv", Path(tmp) / "inferred"
            run(["survey", str(FIXTURES / "site" / "index.html"), "--out", str(sv), "--discover", "--settle", "100"])
            self.assertEqual(run(["infer", str(sv), "--out", str(out)])[0], 0)
            d = at.pick_direction(json.loads((out / "directions.json").read_text(encoding="utf-8")))
            self.assertEqual((d["ground"], d["ink"], d["accent"], d["on_accent"]), ("#f4f1ea", "#1d1f1c", "#b4441c", "#ffffff"))
            self.assertEqual((d["body"], d["display"], d["radii"], d["controls_max"]), ("Verdana", "Georgia", [4], 1))
            # The ghost and square buttons are each on one route once: outliers, and the contract flags the route with two styles.
            md = (out / "inferred.md").read_text(encoding="utf-8")
            self.assertIn("border 1 #1d1f1c", md.split("## Outliers")[1].split("## What")[0])
            self.assertIn("48px tall", md.split("## Outliers")[1].split("## What")[0])
            drift = md.split("## What this contract flags today")[1]
            self.assertIn("/pricing.html", drift)
            # Capture with the inferred contract flags the same thing.
            run(["capture", str(FIXTURES / "site" / "pricing.html"), "--out", str(Path(tmp) / "p"), "--widths", "1440",
                 "--direction", str(out / "directions.json"), "--settle", "100", "--no-trace"])
            ev = json.loads((Path(tmp) / "p" / "evidence.json").read_text(encoding="utf-8"))
            self.assertEqual({f["key"] for f in ev["findings"] if f["check"] == "direction"}, {"direction|controls|controls"})


if __name__ == "__main__":
    unittest.main()
