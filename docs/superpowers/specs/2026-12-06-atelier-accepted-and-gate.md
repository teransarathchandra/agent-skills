# Atelier 0.8: decisions that last, and a gate that keeps them

Date: 2026-12-06. Builds on 0.7 (`2026-12-06-atelier-network-states.md`).

## Problem

1. **A finding left on purpose is only prose.** evidence.md says of a measured finding: "Fix it, or state in the report why it stays." Nothing records that decision. Every later pass reports the finding as open again, `--compare` calls it persisting, the dossier lists it under "still open", and the next reviewer raises it again. Over a run that means noise; across runs it means the reason is lost.
2. **The direction stops being checked when the run ends.** 0.3 made the direction a contract and 0.4 to 0.7 made it measurable across routes, schemes, widths and states. But nothing keeps it: the next feature can bring back the 12px radius, the third button style or the 2.5:1 hint text, and no one sees it until the next atelier run.

## Landscape

| Tool | Lasting decisions | Gate | Gap |
|---|---|---|---|
| Lighthouse CI | Assertions per audit (off, warn, error) in a config | `lhci assert` fails a build on budgets and audits | Page quality and performance, not a design direction; no per-finding reasons |
| axe-core in CI (jest-axe, @axe-core/playwright) | Rules can be disabled or elements excluded | Fails a test on violations | Accessibility only |
| Visual regression (Chromatic, Percy) | A reviewer accepts a changed baseline image | Fails on pixel changes | A consistently wrong style passes; no measurement of what changed |

Sources: github.com/GoogleChrome/lighthouse-ci (docs/configuration.md, assertions); github.com/dequelabs/axe-core-npm; chromatic.com/docs.

None records why a specific measured design finding is accepted, refuses to accept accessibility failures, or gates on a product's own design direction.

## Decisions

| Candidate | Decision | Why |
|---|---|---|
| `review/accepted.json`: `[{key, reason, until?}]`, passed with `--accepted` | **Built** | The decision and its reason, next to the run; exact keys, so a decision covers one finding, never tomorrow's |
| Accepted findings move to an "Accepted" section of evidence.md with their reasons; `findings` in evidence.json is unchanged | **Built** | Keys and `--compare` keep working; the reason travels with the evidence |
| Accessibility findings cannot be accepted | **Built** | SKILL.md: accessibility is never traded for decoration. Classified by the finding's check (state and pseudo-locale findings included): contrast and placeholder contrast (WCAG 1.4.3), target size (2.5.8), names (4.1.2), focus (2.4.7), lang (3.1.1), reflow overflow (1.4.10), reduced motion (2.3.3, AAA), missing alt (1.1.1), and heading structure (best practice: axe-core tags heading order and a missing h1 as best practice, not a WCAG failure). An acceptance of one is refused and named |
| `until` dates; an expired acceptance reopens its finding | **Built** | "Until the rebrand ships" is a common, honest reason; it must not become permanent by default |
| Stale acceptances (key no longer found) listed | **Built** | So the file does not accumulate dead decisions |
| Acceptance by pattern or glob | **Rejected** | A pattern accepts findings no one has seen |
| `atelier.py check evidence.json`: exit 0 clean, 1 failing, 2 broken input | **Built** | CI must tell "the design regressed" from "the config is broken" |
| Only measured, open findings fail; uncertain never; runtime only with `--runtime` | **Built** | Uncertain findings need a person; console text can carry ids and timestamps, which would make a gate flaky |
| A baseline of known findings (`check --write-baseline`), so a gate can start on an existing product | **Built** | Known debt stays open in evidence.md but does not fail the build; new findings do. A slim file of keys and descriptions, not a whole evidence.json |
| "N baseline findings resolved; rewrite the baseline to ratchet" | **Built** | The baseline only shrinks when someone chooses to |
| `--format github`: error annotations, escaped, capped at 10, the rest in the step summary | **Built** | Finding text quotes page content, so a page could otherwise inject workflow commands. Escaping follows the Actions toolkit: `%`, CR and LF in messages; also `:` and `,` in properties. GitHub shows at most 10 error annotations per step |
| Same-site failed requests keyed by path | **Built** | Two captures of the same page on different ports gave different runtime keys (`HTTP 404: http://127.0.0.1:8751/missing.html`); every other key held across ports, and react.dev gave the same 25 keys on two captures |
| Gating `survey.json`; JUnit output; this repository's own CI | Deferred | One gate first; the survey has its own findings shape |

## Acceptance

- [x] An accepted direction finding is listed under "Accepted" with its reason and is not counted as open; `--compare` keys are unchanged.
- [x] An acceptance of a contrast finding, of a state's contrast finding, of a pseudo-locale overflow and of a missing alt is refused and named; the findings stay open (unit tests on findings shaped as capture writes them).
- [x] An expired acceptance reopens its finding; a stale one is listed.
- [x] An `accepted.json` with a missing reason, an unknown field, a duplicate key and a bad date lists all four.
- [x] `check` exits 0 when every measured finding is accepted or in the baseline, 1 for a new measured finding (naming only it), 2 for a missing file or a broken `accepted.json`, and 2 when an accessibility finding is accepted.
- [x] Uncertain findings never fail; runtime findings fail only with `--runtime`.
- [x] `--format github` escapes `%`, newlines and `:`/`,` in properties, caps error annotations at 10, and writes the rest to the step summary.
- [x] Two captures on different ports give the same keys, failed requests included.
- [x] The dossier shows accepted findings with their reasons, and they are not "still open".
- [x] Each mechanism fails a test when removed.
- [x] A real site: capture, write a baseline, capture again, `check` exits 0.
