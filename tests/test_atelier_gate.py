"""Tests for atelier 0.8: findings accepted with a reason, and `atelier.py check`, a gate for CI.

Pure functions run everywhere; the browser tests serve tests/fixtures/atelier/data.html over a local HTTP server and
skip when Playwright or Chromium is missing. No test touches the network.
"""
import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

try:  # `python -m unittest discover -s tests` puts tests/ on the path; `-m unittest tests.x` imports the package
    from test_atelier_tools import FIXTURES, at, browser_available
    from test_atelier_network import Server
except ImportError:  # pragma: no cover
    from tests.test_atelier_tools import FIXTURES, at, browser_available
    from tests.test_atelier_network import Server

DIRECTION = FIXTURES / "states-direction.json"
API = "**/api/moorings*"


def F(key, check, confidence="measured", what="x", where="main > p", widths=(1440,)):
    return {"key": key, "check": check, "confidence": confidence, "what": what, "where": where, "widths": list(widths)}


def evidence():
    return {"target": "http://example.test/", "findings": [
        F("direction|radius|12", "direction", what="corner radius 12px on 3 element(s); the direction allows 0, 4"),
        F("contrast|#999999|#ffffff|False", "contrast", what="2.8:1 (needs 4.5:1)"),
        F("state|error|contrast|#999999|#ffffff|False", "contrast", what="[error] 2.8:1 (needs 4.5:1)"),
        F("pseudo-locale overflow|390", "pseudo-locale overflow", widths=(390,)),
        F("image|img.hero|missing", "image", what="missing alt"),
        F("image|img.hero|upscaled", "image", what="upscaled 400px to 1200px"),
        F("hidden|.reveal", "hidden-after-load", confidence="uncertain"),
        F("runtime|page error: boom", "runtime", what="page error: boom"),
        F("off-token|#e4ded2", "off-token", what="background #e4ded2 is not a token colour"),
    ]}


REASON = "The rebrand moves cards to 12px; the contract changes with it."


def call(argv, env=None):
    """atelier.main, with its exit code, stdout and stderr."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), mock.patch.dict(os.environ, env or {}, clear=False):
        try:
            code = at.main(argv)
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else 2
            err.write(str(exc.code))
    return code, out.getvalue(), err.getvalue()


class Accepted(unittest.TestCase):
    def test_every_problem_in_the_file_is_listed_at_once(self):
        _entries, errs = at.validate_accepted([
            {"key": "direction|radius|12"},
            {"key": "off-token|#e4ded2", "reason": "Kept for the photo credits.", "note": "x"},
            {"key": "direction|radius|12", "reason": "A second decision on the same finding."},
            {"key": "off-token|#000000", "reason": "Kept for the photo credits.", "until": "next spring"},
        ])
        text = "\n".join(errs)
        for part in ("entry 1 (direction|radius|12): reason must say why it stays", "entry 2 (off-token|#e4ded2): unknown field 'note'",
                     "entry 3 (direction|radius|12): the key is accepted twice", "entry 4 (off-token|#000000): until must be a date"):
            self.assertIn(part, text)
        self.assertEqual(len(errs), 4, errs)

    def test_shapes(self):
        self.assertIn("holds a list", at.validate_accepted({"key": "x"})[1][0])
        self.assertIn("must be an object", at.validate_accepted(["x"])[1][0])
        self.assertIn("reason must say why", at.validate_accepted([{"key": "k", "reason": "ok"}])[1][0])
        self.assertIn("key must be", at.validate_accepted([{"key": "", "reason": REASON}])[1][0])
        self.assertEqual(at.validate_accepted([{"key": "k", "reason": REASON, "until": "2027-01-31", "by": "design lead"}])[1], [])
        # Python 3.11+ reads 20270131 as a date and 3.9 does not: both refuse it here.
        self.assertIn("until must be a date", at.validate_accepted([{"key": "k", "reason": REASON, "until": "20270131"}])[1][0])

    def test_accessibility_is_classified_by_the_check_not_the_key(self):
        basis = {f["key"]: at.accessibility_basis(f) for f in evidence()["findings"]}
        self.assertEqual(basis["contrast|#999999|#ffffff|False"], "WCAG 1.4.3")
        self.assertEqual(basis["state|error|contrast|#999999|#ffffff|False"], "WCAG 1.4.3")  # a state keeps its check
        self.assertEqual(basis["pseudo-locale overflow|390"], "WCAG 1.4.10")  # the pseudo-locale prefix is stripped
        self.assertEqual(basis["image|img.hero|missing"], "WCAG 1.1.1")
        self.assertEqual(at.accessibility_basis(F("headings|skip|1|3", "headings")), "heading structure, best practice")
        self.assertEqual(at.accessibility_basis(F("reduced-motion|a", "reduced-motion")), "WCAG 2.3.3, AAA")
        for k in ("direction|radius|12", "image|img.hero|upscaled", "off-token|#e4ded2", "runtime|page error: boom"):
            self.assertIsNone(basis[k], k)

    def test_what_a_file_decides(self):
        ev = evidence()
        before = json.dumps(ev["findings"])
        acc = at.apply_accepted(ev, [
            {"key": "direction|radius|12", "reason": REASON, "until": "2027-03-01"},
            {"key": "state|error|contrast|#999999|#ffffff|False", "reason": "The error grey matches the brand book."},
            {"key": "pseudo-locale overflow|390", "reason": "We ship in English only, for now."},
            {"key": "off-token|#e4ded2", "reason": "Skeleton grey, until the tokens land.", "until": "2026-12-01"},
            {"key": "direction|radius|99", "reason": "A radius the page no longer has."},
        ], today=at._dt.date(2026, 12, 6))
        self.assertEqual([a["key"] for a in acc["accepted"]], ["direction|radius|12"])
        self.assertEqual(acc["accepted"][0]["reason"], REASON)
        self.assertEqual([(a["key"], a["basis"]) for a in acc["refused"]],
                         [("state|error|contrast|#999999|#ffffff|False", "WCAG 1.4.3"), ("pseudo-locale overflow|390", "WCAG 1.4.10")])
        self.assertEqual([a["key"] for a in acc["expired"]], ["off-token|#e4ded2"])
        self.assertEqual([a["key"] for a in acc["stale"]], ["direction|radius|99"])
        self.assertEqual(json.dumps(ev["findings"]), before)  # keys and --compare keep working
        ev["accepted"] = acc
        self.assertNotIn("direction|radius|12", {f["key"] for f in at.open_findings(ev)})
        self.assertIn("off-token|#e4ded2", {f["key"] for f in at.open_findings(ev)})

    def test_an_acceptance_holds_through_its_last_day(self):
        ev = evidence()
        a = [{"key": "direction|radius|12", "reason": REASON, "until": "2026-12-06"}]
        self.assertEqual(len(at.apply_accepted(ev, a, at._dt.date(2026, 12, 6))["accepted"]), 1)
        self.assertEqual(len(at.apply_accepted(ev, a, at._dt.date(2026, 12, 7))["expired"]), 1)


class Gate(unittest.TestCase):
    def test_only_open_measured_findings_fail(self):
        ev = evidence()
        ev["accepted"] = at.apply_accepted(ev, [{"key": "direction|radius|12", "reason": REASON}], at._dt.date(2026, 12, 6))
        failing, _ = at.gate(ev)
        keys = {f["key"] for f in failing}
        self.assertNotIn("direction|radius|12", keys)  # accepted
        self.assertNotIn("hidden|.reveal", keys)  # uncertain never fails
        self.assertNotIn("runtime|page error: boom", keys)  # runtime only when asked
        self.assertIn("runtime|page error: boom", {f["key"] for f in at.gate(ev, runtime=True)[0]})
        self.assertIn("contrast|#999999|#ffffff|False", keys)

    def test_a_baseline_holds_known_findings_and_names_what_was_resolved(self):
        ev = evidence()
        failing, resolved = at.gate(ev, {f["key"] for f in ev["findings"]} | {"direction|radius|20"})
        self.assertEqual((failing, resolved), ([], ["direction|radius|20"]))

    def test_github_escaping(self):
        self.assertEqual(at.gh_data("50% off\r\n::warning::x"), "50%25 off%0D%0A::warning::x")
        self.assertEqual(at.gh_property("a: b, c%"), "a%3A b%2C c%25")


class Check(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.ev = self.root / "evidence.json"
        self.write(evidence())

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, ev, name="evidence.json"):
        p = self.root / name
        p.write_text(json.dumps(ev), encoding="utf-8")
        return p

    def test_exit_codes(self):
        code, out, _ = call(["check", str(self.ev)])
        self.assertEqual(code, 1)
        self.assertIn("FAIL contrast: 2.8:1", out)
        self.assertEqual(call(["check", str(self.root / "missing.json")])[0], 2)
        self.assertEqual(call(["check", str(self.write({"target": "x"}, "bad.json"))])[0], 2)
        broken = self.write([{"key": "direction|radius|12"}], "accepted.json")
        code, _, err = call(["check", str(self.ev), "--accepted", str(broken)])
        self.assertEqual(code, 2)
        self.assertIn("reason must say why it stays", err)
        self.assertEqual(call(["check", str(self.ev), "--baseline", str(self.write({"findings": []}, "notbase.json"))])[0], 2)

    def test_accepting_an_accessibility_finding_breaks_the_gate(self):
        acc = self.write([{"key": "contrast|#999999|#ffffff|False", "reason": "The brand grey is not negotiable."}], "accepted.json")
        code, _, err = call(["check", str(self.ev), "--accepted", str(acc)])
        self.assertEqual(code, 2)
        self.assertIn("contrast|#999999|#ffffff|False (WCAG 1.4.3)", err)

    def test_baseline_then_a_new_finding(self):
        base = self.root / "baseline.json"
        self.assertEqual(call(["check", str(self.ev), "--write-baseline", str(base)])[0], 0)
        recorded = json.loads(base.read_text(encoding="utf-8"))
        self.assertEqual(recorded["atelier_baseline"], 1)
        self.assertNotIn("hidden|.reveal", {x["key"] for x in recorded["findings"]})  # uncertain is never debt
        self.assertEqual(call(["check", str(self.ev), "--baseline", str(base)])[0], 0)
        ev = evidence()
        ev["findings"] = [f for f in ev["findings"] if f["key"] != "off-token|#e4ded2"]
        ev["findings"].append(F("direction|shadow|box-shadow", "direction", what="2 element(s) have shadows"))
        code, out, _ = call(["check", str(self.write(ev)), "--baseline", str(base)])
        self.assertEqual(code, 1)
        self.assertEqual([x for x in out.splitlines() if x.startswith("FAIL")], ["FAIL direction: 2 element(s) have shadows (main > p)"])
        self.assertIn("1 baseline finding(s) resolved; rewrite the baseline to ratchet", out)

    def test_check_uses_what_the_capture_recorded_unless_given_a_file(self):
        ev = evidence()
        ev["findings"] = [f for f in ev["findings"] if f["check"] in ("direction", "hidden-after-load")]
        ev["accepted"] = at.apply_accepted(ev, [{"key": "direction|radius|12", "reason": REASON}], at._dt.date(2026, 12, 6))
        p = self.write(ev)
        self.assertEqual(call(["check", str(p)])[0], 0)
        self.assertEqual(call(["check", str(p), "--accepted", str(self.write([], "none.json"))])[0], 1)
        self.assertEqual(call(["check", str(p), "--today", "2026-12-06", "--accepted",
                               str(self.write([{"key": "direction|radius|12", "reason": REASON, "until": "2026-12-01"}], "old.json"))])[0], 1)

    def test_plain_output_cannot_be_steered_by_page_text_either(self):
        # A runner reads workflow commands from any line a step prints, whatever --format says.
        ev = {"target": "x", "findings": [F("runtime|console error: a\n::error::injected", "runtime", what="console error: a\n::error::injected\r\x1b[31m",
                                            where="b\n::warning::w"), F("direction|radius|3", "direction", what="radius\n::error::x")]}
        acc = self.write([{"key": "direction|radius|9\n::error::stale", "reason": REASON}], "stale.json")
        code, out, _ = call(["check", str(self.write(ev)), "--runtime", "--accepted", str(acc)])
        self.assertEqual(code, 1)
        for line in out.splitlines():
            self.assertTrue(line.startswith(("FAIL ", "note: ", "atelier check: ")), line)
        self.assertIn("FAIL runtime: console error: a ::error::injected [31m (b ::warning::w)", out)

    def test_a_crash_is_broken_input_not_a_regression(self):
        for findings in (["not a finding"], [{"key": "k", "check": "direction"}], "nope"):
            code, _, err = call(["check", str(self.write({"target": "x", "findings": findings}, "odd.json"))])
            self.assertEqual(code, 2, (findings, err))
        code, _, err = call(["check", str(self.ev), "--write-baseline", str(self.root / "no" / "such" / "dir" / "b.json")])
        self.assertEqual(code, 2, err)
        self.assertIn("could not check", err)

    def test_the_baseline_records_no_query(self):
        ev = evidence()
        ev["target"] = "https://app.example.test/orders?token=SECRET-77#top"
        base = self.root / "b.json"
        call(["check", str(self.write(ev)), "--write-baseline", str(base)])
        self.assertNotIn("SECRET-77", base.read_text(encoding="utf-8"))
        self.assertEqual(json.loads(base.read_text(encoding="utf-8"))["target"], "https://app.example.test/orders")

    def test_github_format_cannot_be_steered_by_page_text_and_is_capped(self):
        ev = {"target": "x", "findings": [F(f"direction|radius|{i}", "direction", what=f"radius {i}px 100%\n::error::injected {i}",
                                            where="a, b: c") for i in range(13)]}
        summary = self.root / "summary.md"
        code, out, _ = call(["check", str(self.write(ev)), "--format", "github"], env={"GITHUB_STEP_SUMMARY": str(summary)})
        self.assertEqual(code, 1)
        lines = out.splitlines()
        self.assertEqual(sum(x.startswith("::error ") for x in lines), 10)
        self.assertFalse([x for x in lines if not x.startswith(("::error ", "::notice::"))], lines)
        self.assertIn("radius 0px 100%25%0A::error::injected 0", out)
        self.assertIn("3 more failing finding(s) in the step summary", out)
        self.assertEqual(summary.read_text(encoding="utf-8").count("| direction |"), 13)

    def test_the_step_summary_is_escaped_and_capped(self):
        ev = {"target": "x", "findings": [F(f"direction|radius|{i}", "direction", what=f"r{i}", where="a[href=\"x|y\"] `b`")
                                          for i in range(205)]}
        summary = self.root / "summary.md"
        call(["check", str(self.write(ev)), "--format", "github"], env={"GITHUB_STEP_SUMMARY": str(summary)})
        text = summary.read_text(encoding="utf-8")
        rows = [x for x in text.splitlines() if x.startswith("| direction |")]
        self.assertEqual(len(rows), at.SUMMARY_ROWS)
        self.assertIn("5 more in evidence.json.", text)
        self.assertEqual(rows[0], "| direction | r0 | `a[href=\"x\\|y\"] 'b'` |")


class FailedAddress(unittest.TestCase):
    def test_a_same_site_failure_is_named_by_its_path(self):
        self.assertEqual(at.failed_address("http://127.0.0.1:8751/api/x.json?t=SECRET", "http://127.0.0.1:8751/data.html"), "/api/x.json")
        self.assertEqual(at.failed_address("https://cdn.example.com/a.js?v=1", "http://127.0.0.1:8751/"), "https://cdn.example.com/a.js")
        self.assertEqual(at.failed_address("http://127.0.0.1:9999/x", "http://127.0.0.1:8751/"), "http://127.0.0.1:9999/x")
        site = "file:///Users/x/site/index.html"
        self.assertEqual(at.failed_address("file:///Users/x/site/img/a.png", site), "/img/a.png")
        # Outside the site's folder, two different files must not both become "/".
        self.assertEqual(at.failed_address("file:///etc/a.png", site), "file:///etc/a.png")
        self.assertNotEqual(at.failed_address("file:///etc/a.png", site), at.failed_address("file:///var/b.js", site))


@unittest.skipUnless(browser_available(), "Playwright with Chromium is not installed")
class GateEndToEnd(unittest.TestCase):
    """data.html with the 0.7 states: accept one, let one expire, keep one stale; baseline, then a new defect."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        two = [{"name": "loading", "width": 1440, "network": [{"match": API, "hold": True}]},
               {"name": "empty", "width": 1440, "network": [{"match": API, "respond": {"status": 200, "json": []}}]}]
        three = two + [{"name": "error", "width": 1440, "network": [{"match": API, "respond": {"status": 500, "body": "x"}}]}]
        missing = [{"name": "saved", "width": 1440, "steps": [{"click": "h1"}],
                    "network": [{"match": "**/api/missing.json", "method": "POST", "respond": {"status": 200, "json": {}}}]}]
        for name, data in (("two", two), ("three", three), ("missing", missing)):
            (cls.root / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
        cls.acc = cls.root / "accepted.json"
        cls.acc.write_text(json.dumps([
            {"key": "state|loading|direction|radius|6", "reason": "The skeleton keeps the 6px of the cards it stands in for."},
            {"key": "state|empty|direction|radius|16", "reason": "The empty card was meant to go with the old cards.", "until": "2020-01-01"},
            {"key": "direction|radius|99", "reason": "A radius this page no longer renders."},
        ]), encoding="utf-8")
        common = ["--widths", "1440", "--settle", "100", "--tabs", "0", "--no-reduced-motion", "--direction", str(DIRECTION)]
        with Server() as url:  # one port
            call(["capture", url, "--out", str(cls.root / "pass1"), *common, "--states", str(cls.root / "two.json"),
                  "--accepted", str(cls.acc)])
            call(["capture", url + "?both", "--out", str(cls.root / "missing-a"), *common, "--states", str(cls.root / "missing.json")])
        with Server() as url:  # another port
            call(["capture", url, "--out", str(cls.root / "pass2"), *common, "--states", str(cls.root / "three.json"),
                  "--accepted", str(cls.acc), "--compare", str(cls.root / "pass1" / "evidence.json")])
            call(["capture", url + "?both", "--out", str(cls.root / "missing-b"), *common, "--states", str(cls.root / "missing.json")])
            refused = cls.root / "refused.json"  # the direction check stands in for an accessibility one here
            refused.write_text(json.dumps([{"key": "state|empty|direction|radius|16", "reason": "A stand-in for an accessibility finding."}]),
                               encoding="utf-8")
            with mock.patch.dict(at.ACCESSIBILITY, {"direction": "WCAG test"}):
                cls.refused = call(["capture", url, "--out", str(cls.root / "refused"), *common, "--states", str(cls.root / "two.json"),
                                    "--accepted", str(refused)])
        cls.ev = json.loads((cls.root / "pass1" / "evidence.json").read_text(encoding="utf-8"))
        cls.md = (cls.root / "pass1" / "evidence.md").read_text(encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_accepted_finding_moves_to_its_own_section(self):
        self.assertIn("state|loading|direction|radius|6", {f["key"] for f in self.ev["findings"]})  # evidence.json unchanged
        findings, rest = self.md.split("## Accepted: 1", 1)
        findings = findings.split("## Findings:", 1)[1]
        self.assertNotIn("[loading] corner radius 6px", findings)
        self.assertIn("[empty] corner radius 16px", findings)
        self.assertIn("The skeleton keeps the 6px of the cards it stands in for.", rest)
        self.assertIn("`state|empty|direction|radius|16` (until 2020-01-01)", rest)
        self.assertIn("Acceptances no finding matches any more (remove them from accepted.json): `direction|radius|99`", rest)

    def test_the_gate_from_a_baseline(self):
        base = self.root / "baseline.json"
        code, out, _ = call(["check", str(self.root / "pass1" / "evidence.json")])
        self.assertEqual(code, 1)
        self.assertEqual(sorted(x.split(":")[0] for x in out.splitlines() if x.startswith("FAIL")), ["FAIL direction", "FAIL off-token"])
        self.assertEqual(call(["check", str(self.root / "pass1" / "evidence.json"), "--write-baseline", str(base)])[0], 0)
        # pass2 is another capture of the same page on another port, with an error state added.
        code, out, _ = call(["check", str(self.root / "pass2" / "evidence.json"), "--baseline", str(base)])
        self.assertEqual(code, 1)
        failing = [x for x in out.splitlines() if x.startswith("FAIL")]
        self.assertEqual(len(failing), 1, out)
        self.assertTrue(failing[0].startswith("FAIL direction: [error] "), failing)
        diff = (self.root / "pass2" / "evidence.md").read_text(encoding="utf-8").split("## Since", 1)[1].split("## Findings", 1)[0]
        self.assertIn("0 resolved, 2 new", diff)  # the shadow and the page error the 500 makes the app throw
        self.assertIn("new: runtime: page error: moorings answered 500", diff)
        self.assertIn("2 persisting", diff)  # the accepted 6px radius is decided, so in none of the three
        self.assertNotIn("[loading] corner radius 6px", diff)

    def test_capture_exits_2_on_a_refused_acceptance_but_writes_its_evidence(self):
        code, _, err = self.refused
        self.assertEqual(code, 2)
        self.assertIn("cannot be accepted", err)
        self.assertTrue((self.root / "refused" / "evidence.md").is_file())

    def test_keys_hold_across_ports_failed_requests_included(self):
        a, b = (json.loads((self.root / d / "evidence.json").read_text(encoding="utf-8")) for d in ("missing-a", "missing-b"))
        ka, kb = ({f["key"] for f in e["findings"]} for e in (a, b))
        self.assertEqual(ka, kb)
        self.assertIn("runtime|HTTP 404: /api/missing.json", ka)

    def test_the_dossier_shows_the_decision(self):
        review = self.root / "review"
        shutil.copytree(self.root / "pass1", review / "pass1")
        shutil.copytree(self.root / "pass2", review / "pass1-dark")  # a scheme variant; only it has the error state
        # Without review/accepted.json, each capture's own recorded decisions stand.
        self.assertEqual(call(["dossier", str(review)])[0], 0)
        html = (review / "dossier.html").read_text(encoding="utf-8")
        self.assertIn("The skeleton keeps the 6px of the cards it stands in for.", html.split("Accepted in pass1", 1)[1])
        self.assertIn('<div class="card"><b>2</b>measured open in pass1</div>', html)  # the 6px radius is accepted
        acc = json.loads(self.acc.read_text(encoding="utf-8")) + [
            {"key": "state|error|direction|shadow|box-shadow", "reason": "The banner's shadow is the one shadow the product allows."}]
        (review / "accepted.json").write_text(json.dumps(acc), encoding="utf-8")
        self.assertEqual(call(["dossier", str(review)])[0], 0)
        html = (review / "dossier.html").read_text(encoding="utf-8")
        accepted = html.split("Accepted in pass1", 1)[1]
        still_open = html.split("Still open in pass1", 1)[1].split("Accepted in pass1", 1)[0]
        self.assertIn("The skeleton keeps the 6px of the cards it stands in for.", accepted)
        self.assertNotIn("[loading] corner radius 6px", still_open)
        self.assertIn("[empty] corner radius 16px", still_open)
        variant = html.split("Also open in pass1-dark", 1)[1].split("</table>", 1)[0]
        self.assertNotIn("[loading] corner radius 6px", variant)
        self.assertIn("[empty] corner radius 16px", variant)
        self.assertNotIn("[error] 1 element(s) have shadows", variant)
        # ...and its acceptance is shown, with its reason and the capture it applies to.
        self.assertIn("The banner&#x27;s shadow is the one shadow the product allows.</td><td></td><td>pass1-dark</td>", accepted)
        stale = html.split("Acceptances no finding matches (remove them): ", 1)[1].split("</p>", 1)[0]
        self.assertEqual(stale, "direction|radius|99")  # not the shadow, which only the variant has
        (review / "accepted.json").write_text("[{\"key\": \"x\"}]", encoding="utf-8")
        code, out, _ = call(["dossier", str(review)])
        self.assertIn("1 file(s) unreadable", out)


if __name__ == "__main__":
    unittest.main()
