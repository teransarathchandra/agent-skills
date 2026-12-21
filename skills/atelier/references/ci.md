# Accepted findings and the CI gate

How to record a measured finding that stays on purpose, and how to keep the direction once the run ends: `atelier.py check` fails a build when a new measured finding appears. Captures and evidence.md are described in [evidence.md](evidence.md).

## Contents

- Accepted findings
- What cannot be accepted
- The gate
- Starting on an existing product: the baseline
- In GitHub Actions
- Limits

## Accepted findings

A measured finding is a fact: fix it, or record why it stays. The record is `review/accepted.json`:

```json
[
  {"key": "direction|radius|12", "reason": "The rebrand moves cards to 12px; the contract changes with it.", "until": "2027-03-01"},
  {"key": "state|loading|off-token|#e4ded2", "reason": "Skeleton grey, until the tokens package ships it.", "by": "design lead"}
]
```

- `key` is the finding's key, copied from evidence.json. Exact keys only: a pattern would accept findings no one has seen.
- `reason` says why it stays, in a sentence. "Fine" or "intended" is not a reason.
- `until` (optional, YYYY-MM-DD) ends the decision. After that date the finding is open again. Use it for anything temporary.
- `by` (optional) names who decided, by role or name.

An uncertain finding can be accepted too, once a person has checked it in the capture and judged it fine (an ellipsis that is meant to be there); the reason says so.

Pass it to `capture` or `report` with `--accepted review/accepted.json`. A broken file (an unknown field, a duplicate key, a missing reason, a bad date) stops the capture before the browser starts, listing every problem. evidence.json keeps every finding, so keys work as before; `--compare` leaves accepted findings out of resolved, new and persisting, because they are decided. evidence.md lists accepted findings under "Accepted" with their reasons, not in Findings, and names:

- acceptances past their date (the finding is open again);
- stale acceptances, whose finding is gone (remove them);
- refused acceptances (below).

The dossier reads `review/accepted.json` and shows the same; without that file, it shows the decisions each capture recorded. An acceptance is called stale only when no capture of the last pass, scheme variants included, has its finding.

An accepted `direction` finding usually means the contract is wrong: the 12px radius is the new radius. Amend the contract (add it to `radii`) and log why, rather than accepting the same finding on every page.

## What cannot be accepted

Accessibility is never traded for decoration, so an acceptance of an accessibility finding is refused, and the finding stays open. These are judged by the finding's check, so a state's finding and a pseudo-locale finding count too:

| Check | Basis |
|---|---|
| contrast, placeholder-contrast | WCAG 1.4.3 |
| target-size | WCAG 2.5.8 |
| name | WCAG 4.1.2 |
| focus | WCAG 2.4.7 |
| headings (no h1, skipped levels) | Best practice: no WCAG criterion requires them, but screen-reader users navigate by them |
| lang | WCAG 3.1.1 |
| overflow (sideways scrolling) | WCAG 1.4.10 |
| reduced-motion | WCAG 2.3.3 (AAA) |
| image: missing alt | WCAG 1.1.1 |
| text-spacing | WCAG 1.4.12 |
| text-size | Best practice: the reader's text size (WCAG 1.4.4 is met by zoom) |
| forced-colours | Best practice: contrast themes |
| focus-order | WCAG 2.4.3: links, buttons or fields seen in a different order than Tab reaches them |

`reading-order` (moved content, a screen reader's order) and `primary-action` are judgments and design facts: they can be accepted with the reason the order or placement is right for this product.

`focus-order` is new in 0.12 and measured, so a gate that passed on 0.11 can fail on it after an upgrade without any change to the product. Fix the layout (keep the source order and lay it out with the grid instead of `order` or a reversed direction), or, while that is planned, put it in the baseline with `--write-baseline` so it stays visible as known.

`capture` and `report` still write their evidence, then exit 2, as `check` does: the decisions file is wrong, so fix it before reading the gate. When an accessibility finding is a measurement limit rather than a failure (for example, text the tool measured against the wrong background), say so in the report, and put it in the baseline (below), where it stays visible as known, not decided.

## The gate

```bash
python <skill>/scripts/atelier.py check review/pass3/evidence.json [--accepted review/accepted.json] \
  [--baseline design/atelier-baseline.json] [--runtime] [--format github]
```

| Exit | Meaning |
|---|---|
| 0 | No open measured finding outside the baseline |
| 1 | At least one; each is printed as `FAIL <check>: <what> (<where>)` |
| 2 | Broken input: no such evidence file, a malformed one, a broken accepted.json or baseline, an unwritable `--write-baseline` path, or an accepted accessibility finding |

- Only measured findings fail. Uncertain findings need a person and never fail.
- Runtime findings (console errors, failed requests) fail only with `--runtime`. Their text can carry ids and timestamps a page prints, so they are opt-in. Same-site failed requests are named by path, so the same failure on another port or host has the same key.
- Without `--accepted`, `check` uses the acceptances the capture recorded. With it, the file decides, against today's date.
- `check` also prints how many findings are accepted, which acceptances have expired or are stale, and how many baseline findings are resolved.

## Starting on an existing product: the baseline

A product that already has findings cannot turn a gate on that fails every build. Record today's open measured findings as known debt, commit the file, and gate on what is new:

```bash
python <skill>/scripts/atelier.py check review/pass1/evidence.json --write-baseline design/atelier-baseline.json
```

The baseline holds each finding's key, check and description, nothing else. A baseline finding stays open in evidence.md; it only does not fail the build. When `check` prints "N baseline finding(s) resolved; rewrite the baseline to ratchet", write it again so the fixed finding cannot come back unnoticed. A finding is either decided (accepted.json, with a reason) or known debt (the baseline); never put a decision in the baseline to avoid writing its reason.

## In GitHub Actions

Commit the contract, accepted.json and the baseline where the repository keeps design files (DESIGN.md records where; [design-md.md](design-md.md)). Copy `scripts/atelier.py` and `scripts/measure.js` into the repository side by side (they need only Python and Playwright), or install the skill on the runner. Then:

```yaml
jobs:
  design-gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install playwright && python -m playwright install --with-deps chromium
      - run: npm ci && npm run build
      - run: |
          npm run start &
          for i in $(seq 60); do curl -sf http://localhost:3000/ >/dev/null && break; sleep 1; done
      - run: >
          python tools/atelier/atelier.py capture http://localhost:3000/ --out atelier --widths 1440,390
          --direction design/direction.json --accepted design/accepted.json --states design/states.json
      - run: python tools/atelier/atelier.py check atelier/evidence.json --baseline design/atelier-baseline.json --format github
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: atelier
          path: atelier
```

`--format github` prints each failing finding as an error annotation on the run. When the finding was traced to a file that exists in the checkout ([evidence.md](evidence.md#where-a-value-comes-from)), the annotation carries its `file` and `line`, so it lands on that line in the pull request's diff. That needs a server that names source files: a dev server, or a build with CSS source maps on. A production build (`npm run build && npm run start` above) serves minified CSS from build paths, so its annotations name the rule in their message and carry no file. GitHub shows at most 10 error annotations per step, so it prints the first 10 and writes the failing findings to the step summary (the first 200; the summary has a size limit). Finding text quotes the page, and a runner reads workflow commands from any line a step prints, so page text never starts a line: `--format github` escapes it as the Actions toolkit does (`%`, carriage returns and newlines; also `:` and `,` in properties), and the plain format prints each finding on one line. Serve the app with seeded data, so the page captured is the same on every run. For several routes, run one capture and one check per route.

## Limits

- Keys name what was measured and where: a colour pair, a radius, a selector. A finding keyed by a selector gets a new key when the markup around it changes; the gate then reports it as new and the baseline's copy as resolved. Rewrite the baseline when that is the only change.
- The gate checks what a capture renders: the widths, schemes and states it was given. A route or state no one captures is not checked.
- `survey` results are not gated yet; gate each route's capture instead.
