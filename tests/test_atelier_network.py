"""Tests for atelier 0.7: loading, empty and error states made by holding, failing or answering a page's requests.

Pure functions run everywhere; the browser tests serve tests/fixtures/atelier/data.html (which fetches
/api/moorings.json after load) over a local HTTP server and skip when Playwright or Chromium is missing. No test
touches the network.
"""
import contextlib
import functools
import http.server
import io
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path

try:  # `python -m unittest discover -s tests` puts tests/ on the path; `-m unittest tests.x` imports the package
    from test_atelier_tools import FIXTURES, at, browser_available, measure, text_group
except ImportError:  # pragma: no cover
    from tests.test_atelier_tools import FIXTURES, at, browser_available, measure, text_group

DIRECTION = FIXTURES / "states-direction.json"
SECRET = "BODY-SECRET-42"
API = "**/api/moorings*"
STATES = [
    {"name": "loading", "width": 1440, "network": [{"match": API, "hold": True}]},
    {"name": "empty", "width": 1440, "network": [{"match": API, "respond": {"status": 200, "json": []}}]},
    {"name": "error", "width": 1440, "network": [{"match": API, "respond": {"status": 500, "body": SECRET}}]},
    {"name": "unreachable", "width": 1440, "network": [{"match": API, "fail": True}]},
    {"name": "offline", "width": 1440, "offline": True},
    {"name": "wrong-method", "width": 1440, "network": [{"match": API, "method": "POST", "hold": True}]},
    {"name": "guarded", "width": 1440, "network": [{"match": "**/data.html", "hold": True}, {"match": "**/data.css", "fail": True},
                                                  {"match": "**/*.js", "fail": True}]},
    # Only the refresh, a second after the click, is held: the first load goes through.
    {"name": "refresh-loading", "width": 1440, "network": [{"match": "**/api/moorings*fresh*", "hold": True}], "steps": [{"click": "#refresh"}]},
    {"name": "refresh-error", "width": 1440, "network": [{"match": API, "respond": {"status": 503, "json": {"error": SECRET}}}],
     "steps": [{"click": "#refresh"}, {"wait": ".banner"}]},
    {"name": "plain", "width": 1440, "steps": [{"hover": "#refresh"}]},
    {"name": "broken-loading", "width": 1440, "network": [{"match": API, "hold": True}], "steps": [{"click": "#missing"}]},
]


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        at.main(argv)
    return buf.getvalue()


class Validate(unittest.TestCase):
    def test_every_problem_is_listed_at_once(self):
        data = [{"name": "a", "width": 1440, "network": [{"hold": True}]},
                {"name": "b", "width": 1440, "network": [{"match": API, "hold": True, "fail": True}]},
                {"name": "c", "width": 1440, "network": [{"match": API, "respond": {"status": 700}}]},
                {"name": "d", "width": 1440, "network": [{"match": API, "respond": {"json": [], "body": "x"}}]},
                {"name": "e", "width": 1440, "network": [{"match": API, "hold": True, "delay": 3000}]},
                {"name": "f", "width": 1440}]
        _specs, errs = at.validate_states(data, [1440])
        text = "\n".join(errs)
        for part in ("state 'a', network rule 1: match must be a URL glob", "state 'b', network rule 1: give exactly one of hold, fail, respond",
                     "state 'c', network rule 1: status is an HTTP status from 100 to 599", "state 'd', network rule 1: respond takes json or body, not both",
                     "state 'e', network rule 1: unknown key 'delay'", "state 'f': steps must be a non-empty list"):
            self.assertIn(part, text)
        self.assertEqual(len(errs), 6, errs)

    def test_shapes(self):
        for rules, part in (("x", "network must be a list"), (["x"], "must be an object"),
                            ([{"match": API, "hold": "yes"}], "hold is true"),
                            ([{"match": API, "method": "HEAD", "fail": True}], "method is one of GET"),
                            ([{"match": API, "respond": []}], "respond is an object"),
                            ([{"match": API, "respond": {"status": 200, "body": 3}}], "body is a string"),
                            ([{"match": API, "respond": {"headers": {}}}], "unknown respond key 'headers'")):
            _specs, errs = at.validate_states([{"name": "s", "width": 1440, "network": rules}], [1440])
            self.assertTrue(any(part in e for e in errs), (rules, errs))
        _specs, errs = at.validate_states([{"name": "s", "width": 1440, "offline": "yes"}], [1440])
        self.assertIn("state 's': offline is true or false", errs)

    def test_a_clean_file(self):
        specs, errs = at.validate_states(STATES, [1440])
        self.assertEqual(errs, [])
        self.assertEqual((specs[0]["steps"], specs[0]["network"][0]["action"], specs[0]["offline"]), ([], "hold", False))
        self.assertEqual((specs[4]["steps"], specs[4]["network"], specs[4]["offline"]), ([], [], True))
        self.assertEqual(specs[5]["network"][0]["method"], "POST")

    def test_rules_as_evidence_shows_them(self):
        _specs, _errs = at.validate_states(STATES, [1440])
        rules = [r for s in _specs for r in s["network"]]
        self.assertEqual([at.describe_rule(r) for r in rules[:4]],
                         ["any **/api/moorings* held", "any **/api/moorings* answered 200 JSON",
                          "any **/api/moorings* answered 500 text", "any **/api/moorings* failed"])
        self.assertNotIn(SECRET, " ".join(at.describe_rule(r) for r in rules))

    def test_a_bad_method_is_listed_not_raised(self):
        for method in (5, True, ["GET"]):
            _specs, errs = at.validate_states([{"name": "s", "width": 1440, "network": [{"match": API, "method": method, "hold": True}]}], [1440])
            self.assertEqual(errs, ["state 's', network rule 1: method is one of GET, POST, PUT, PATCH, DELETE"])

    def test_a_glob_is_recorded_without_its_query(self):
        rule = {"match": "https://api.example.com/v1/data?api_key=SECRET*", "method": "", "action": "hold"}
        self.assertEqual(at.describe_rule(rule), "any https://api.example.com/v1/data?… held")

    def test_what_a_respond_rule_sends(self):
        sent = []

        class Route:
            def __init__(self, url):
                self.request = type("R", (), {"resource_type": "fetch", "method": "GET", "url": url, "is_navigation_request": lambda self: False})()

            def fulfill(self, **kw):
                sent.append(kw)

        class Ctx:
            def route(self, match, handler):
                self.handler = handler
        for resp, want in (({"json": None}, ("null", "application/json")),
                           ({"status": 200, "json": [], "content_type": "application/problem+json"}, ("[]", "application/problem+json")),
                           ({"status": 500, "body": "oops"}, ("oops", "text/plain"))):
            ctx, counts, routed = Ctx(), [0], set()
            specs, _errs = at.validate_states([{"name": "s", "width": 1440, "network": [{"match": API, "respond": resp}]}], [1440])
            at.install_rules(ctx, specs[0]["network"], counts, routed, [])
            route = Route("http://x/api/moorings.json")
            ctx.handler(route, route.request)
            self.assertEqual((sent[-1]["body"], sent[-1]["content_type"], sent[-1]["status"]), want + (resp.get("status", 200),))
            self.assertEqual((counts, routed), ([1], {"http://x/api/moorings.json", at._request_id(route.request)}))

    def test_a_rule_that_matched_nothing_is_noted(self):
        ev = at.build_evidence("http://x/", {1440: measure()}, states={
            "empty": {"width": 1440, "action": "load", "selector": "", "steps": [], "m": measure(),
                      "network": [{"rule": "GET **/api/items held", "matched": 0}]},
            "late": {"width": 1440, "action": "load", "selector": "", "steps": [], "m": measure(), "offline": True}})
        md = at.render_markdown(ev, None, "")
        self.assertIn("- **empty** at 1440 (GET **/api/items held (matched 0)): nothing new measured.\n"
                      "  - capture note (not a finding): GET **/api/items held matched no request", md)
        self.assertIn("- **late** at 1440 (offline): nothing new measured.", md)
        self.assertEqual(ev["states"][1]["offline"], True)
        ev = at.build_evidence("http://x/", {1440: measure()}, states={"wrong": {
            "width": 1440, "action": "load", "selector": "", "steps": [], "network": [{"rule": "any **/api/x held", "matched": 0}],
            "m": measure(text=[text_group("#9a9a9a", "#ffffff", selector="p.faint")])}})
        lines = at.render_markdown(ev, None, "").splitlines()
        i = lines.index("- **wrong** at 1440 (any **/api/x held (matched 0)): 1 new:")
        self.assertTrue(lines[i + 1].startswith("  - capture note (not a finding): any **/api/x held"), lines[i + 1])
        self.assertTrue(lines[i + 2].startswith("  - measured: "), "the state's findings follow the note")


class Server:
    def __enter__(self):
        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(FIXTURES)))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{self.server.server_address[1]}/data.html"

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()


@unittest.skipUnless(browser_available(), "Playwright with Chromium is not installed")
class NetworkEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        states = cls.root / "states.json"
        states.write_text(json.dumps(STATES), encoding="utf-8")
        with Server() as url:
            cls.out = run(["capture", url, "--out", str(cls.root / "pass1"), "--widths", "1440", "--settle", "100", "--tabs", "0",
                           "--no-reduced-motion", "--direction", str(DIRECTION), "--states", str(states)])
            held = cls.root / "held.json"
            held.write_text(json.dumps(STATES[:1]), encoding="utf-8")
            run(["capture", url + "?worker", "--out", str(cls.root / "worker"), "--widths", "1440", "--settle", "100", "--tabs", "0",
                 "--no-reduced-motion", "--states", str(held)])
            both = cls.root / "both.json"
            both.write_text(json.dumps([{"name": "saved", "width": 1440,
                                         "network": [{"match": "**/api/missing.json", "method": "POST", "respond": {"status": 200, "json": {}}}],
                                         "steps": [{"click": "h1"}]}]),
                            encoding="utf-8")
            run(["capture", url + "?both", "--out", str(cls.root / "both"), "--widths", "1440", "--settle", "100", "--tabs", "0",
                 "--no-reduced-motion", "--states", str(both)])
            t = time.monotonic()
            run(["capture", url + "?nocatch", "--out", str(cls.root / "nocatch"), "--widths", "1440", "--settle", "100", "--tabs", "0",
                 "--no-reduced-motion", "--states", str(held)])
            cls.held_seconds = time.monotonic() - t
        cls.ev = json.loads((cls.root / "pass1" / "evidence.json").read_text(encoding="utf-8"))
        cls.md = (cls.root / "pass1" / "evidence.md").read_text(encoding="utf-8")
        cls.rows = {s["name"]: s for s in cls.ev["states"]}
        cls.keys = {f["key"] for f in cls.ev["findings"]}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def new(self, name):
        return set(self.rows[name]["new"])

    def test_the_loaded_page_is_clean(self):
        self.assertEqual({k for k in self.keys if not k.startswith(("state|", "runtime|"))}, set())

    def test_loading(self):
        self.assertEqual(self.rows["loading"]["network"], [{"rule": "any **/api/moorings* held", "matched": 1}])
        self.assertEqual(self.new("loading"), {"state|loading|direction|radius|6", "state|loading|off-token|#e4ded2"})
        self.assertTrue((self.root / "pass1" / "1440-loading.png").is_file())
        self.assertIn("- **loading** at 1440 (any **/api/moorings* held (matched 1)): 2 new:", self.md)

    def test_empty_and_error(self):
        self.assertEqual(self.new("empty"), {"state|empty|direction|radius|16"})
        self.assertEqual(self.new("error"), {"state|error|direction|shadow|box-shadow"})
        self.assertEqual(self.new("unreachable"), {"state|unreachable|direction|shadow|box-shadow"})
        self.assertEqual(self.new("refresh-error"), {"state|refresh-error|direction|shadow|box-shadow"})

    def test_offline(self):
        self.assertEqual(self.new("offline"), {"state|offline|direction|radius|10"})
        self.assertGreater(self.rows["offline"]["text_delta"], 0)

    def test_what_the_state_caused_is_not_a_runtime_finding_but_what_the_app_threw_is(self):
        runtime = sorted(k for k in self.keys if k.startswith("runtime|") and not k.startswith("runtime|state broken-loading"))
        self.assertEqual(runtime, ["runtime|page error: moorings answered 500", "runtime|page error: moorings answered 503"])

    def test_a_held_request_is_never_failed_afterwards(self):
        ev = json.loads((self.root / "nocatch" / "evidence.json").read_text(encoding="utf-8"))
        self.assertEqual(ev["states"][0]["network"][0]["matched"], 1)
        self.assertEqual([f["what"] for f in ev["findings"] if f["check"] == "runtime"], [],
                         "a page with no error handling would throw if the held request were failed when the capture ends")

    def test_only_the_request_a_rule_answered_is_quiet(self):
        ev = json.loads((self.root / "both" / "evidence.json").read_text(encoding="utf-8"))
        self.assertEqual(ev["states"][0]["network"][0]["matched"], 1)
        http = [f["what"] for f in ev["findings"] if f["what"].startswith("HTTP ")]
        # The rule answered the POST; the GET to the same address really failed, and only the state made it.
        self.assertEqual(len(http), 1, http)
        self.assertTrue(http[0].startswith("HTTP 404: ") and http[0].endswith("/api/missing.json"), http)
        self.assertEqual(ev["states"][0]["measured"], True)

    def test_a_held_state_does_not_wait_for_a_quiet_network(self):
        # Waiting for the network to go quiet would cost the full 10 s timeout, since a held request never ends.
        self.assertLess(self.held_seconds, 9, f"a page and one held state took {self.held_seconds:.1f} s")

    def test_what_a_rule_met_is_kept_when_a_step_fails(self):
        row = self.rows["broken-loading"]
        self.assertEqual((row["measured"], row["network"][0]["matched"]), (False, 1))
        self.assertIn("runtime|state broken-loading at 1440: step 1 (click #missing) failed", " ".join(self.keys))
        self.assertNotIn("any **/api/moorings* held matched no request", self.md)

    def test_a_request_made_after_the_steps_is_waited_for(self):
        self.assertEqual(self.rows["refresh-loading"]["network"][0]["matched"], 1)
        self.assertIn("state|refresh-loading|direction|radius|6", self.new("refresh-loading"))

    def test_rules_that_match_nothing(self):
        self.assertEqual(self.rows["wrong-method"]["network"], [{"rule": "POST **/api/moorings* held", "matched": 0}])
        self.assertIn("  - capture note (not a finding): POST **/api/moorings* held matched no request", self.md)
        guarded = self.rows["guarded"]
        self.assertEqual([r["matched"] for r in guarded["network"]], [0, 0, 0], "the page, its stylesheet and its script are never touched")
        self.assertEqual((guarded["measured"], guarded["new"], guarded["text_delta"]), (True, [], 0))

    def test_other_states_are_unaffected(self):
        self.assertEqual((self.rows["plain"]["new"], self.rows["plain"]["text_delta"]), ([], 0))

    def test_a_service_worker_does_not_answer_around_the_rules(self):
        ev = json.loads((self.root / "worker" / "evidence.json").read_text(encoding="utf-8"))
        loading = ev["states"][0]
        self.assertEqual(loading["network"][0]["matched"], 1, "with workers allowed, the worker answers and the rule never sees it")
        self.assertIn("state|loading|off-token|#e4ded2", loading["new"], "the skeleton shows")

    def test_bodies_are_written_nowhere(self):
        for f in self.root.rglob("*"):
            if f.is_file() and f.suffix != ".png" and f.name != "states.json":
                self.assertNotIn(SECRET, f.read_text(encoding="utf-8", errors="replace"), f)


if __name__ == "__main__":
    unittest.main()
