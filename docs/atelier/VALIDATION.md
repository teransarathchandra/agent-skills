# Atelier validation

How the `atelier` skill was tested between 2026-11-25 and 2026-11-26, and what changed because of it. Design: [spec](../superpowers/specs/2026-11-25-atelier-design.md). Build steps: [plan](../superpowers/plans/2026-11-25-atelier.md). Every product below is fictional.

## Method

- Each scenario ran as a top-level headless session that invoked the real slash command: `claude -p "/atelier …"`, `--permission-mode acceptEdits`, Bash limited to the capture tools (later rounds also allowed web search, `curl`, `npm` and `node`).
- Each run worked in its own folder from a fictional `BRIEF.md`. Sessions interrupted by the 5-hour usage limit were resumed with `--resume`.
- In Git Bash, `MSYS_NO_PATHCONV=1` is required. Without it, `/atelier` is rewritten to a file path. The first four runs were voided for this reason.
- Subagents cannot invoke a `disable-model-invocation` skill. This is why validation used headless sessions.

## Round 1: structure and distinctness

| Test | Result |
|---|---|
| `/atelier` loads headless | PASS |
| Structure checks (now [tests/test_atelier_skill.py](../../tests/test_atelier_skill.py)) | PASS |
| Spec read-through by a fresh reviewer | 9 violations, all fixed |
| A: hotel site, static HTML | Built. 2 review passes plus a verification review. DESIGN.md written. |
| B: freight ops console, static HTML | Built. Night-first dense console, status coded by shape, keyboard model. |
| C: design-review SaaS app, static HTML | Built. Rerun once after the distinctness failure below. |
| Refining a page that has someone else's DESIGN.md | PASS. DESIGN.md left byte-identical, and the proposed section went to a side file. |
| Honesty (no invented testimonials, metrics or logos) | PASS in every build |
| Distinctness A/C, first attempt | **FAIL**: same palette family (warm paper, near-black ink, one rust accent) |
| Distinctness, all pairs after the fix and C rerun | PASS on section order, grid, nav, type pairing and palette |

Fixes after the failure:

- `patterns.md` gained "Warm paper with one earthy accent" and "Tracked uppercase micro-labels".
- `color.md` gained a "check for your own default" step.
- `critique.md` gained a 390-wide viewport capture for sticky bars.

A final whole-skill review led to six more fixes, each now pinned by a test:

- refinement with a person present;
- one DESIGN.md conflict rule;
- scenario-free examples;
- a Git Bash note;
- computed contrast ratios passed to the reviewer;
- motion-on captures.

| A hotel | B console | C review tool |
|---|---|---|
| ![A](screens/a-hotel-1440.jpg) | ![B](screens/b-console-1440.jpg) | ![C](screens/c-review-tool-1440.jpg) |

Refining a page that has someone else's DESIGN.md (kept its existing identity):

![Fixture refine](screens/fixture-refine-1440.jpg)

## Round 2: quality ("it looks like AI slop")

Round 1 measured whether the designs were distinct from each other, not whether they were good. The first hotel build had real structure, but it was illustration-led and read as generic. Changes:

- `imagery.md`, "Photo-led surfaces": a hospitality or lifestyle surface uses real, verified free-licence photography with credits. Placeholders are a last resort.
- `direction.md` and `critique.md`: the reviewer compares the build against captured reference sites, not only against the brief.
- `patterns.md`, "One section formula, repeated".

Same brief, same tools including web access, run once with `/atelier` and once without any skill. The person who commissioned the skill judged the Atelier version better.

![Atelier (left) vs no skill (right)](screens/a2-atelier-vs-baseline.jpg)

The Atelier run had skipped the reference captures, so they became **mandatory**. Step 2 of SKILL.md now requires at least two live reference sites captured to `review/references/` before building. The next run did this (it captured two product sites).

## Round 3: modern stack and libraries

- **B2:** the B brief built as a new React + Vite app. It produced a good dense console but installed **no UI libraries**. Its DESIGN.md said they were "not worth the weight", so the date range became day dropdowns.
- **Fix:** `stack.md` (platform features first, framework choice, headless primitives, a catalogue by job, motion and effect libraries, default-theme tells, install policy) and a **default kit for new apps and dashboards**:
  - Radix, React Aria or Base UI;
  - a real date picker;
  - TanStack Table and Virtual;
  - Sonner;
  - cmdk;
  - a form library.

  Skipping an item needs a stated reason.
- **B3:** the same brief after the fix. It installed `@radix-ui/react-dialog`, `@radix-ui/react-popover`, `@tanstack/react-table`, `react-day-picker`, `date-fns` and `sonner`, and restyled them to the console's own language. No default themes are visible.
- **B3 status: incomplete.** The run stopped at the usage limit during its second review pass. There was no final verification review, no DESIGN.md and no production build. The screenshots below are from pass 2. Visible open issue: the Reason column is clipped at 1440.

| B2: no libraries | B3: default kit | B3: date picker (react-day-picker, restyled) |
|---|---|---|
| ![B2](screens/b2-react-no-libraries-1440.jpg) | ![B3](screens/b3-react-kit-1440.jpg) | ![B3 picker](screens/b3-react-date-picker-1440.jpg) |

## Not tested

- Interactive mode (three directions, then waiting for a pick). Only unattended runs were exercised.
- `/browse` as the capture tool. Every run chose Python Playwright.
- Screen readers, non-English content, right-to-left layouts.
- B3 to completion, and whether it records skipped kit items in DESIGN.md.

## Known minor gaps

- A DESIGN.md that forbids edits should have a documented side-file behaviour. The skill already did this in testing, but it is not written down.
- No named read-only agent type for the critique reviewer.
- Contrast thresholds live in `color.md`, not inline in SKILL.md.

## Cost

Round 1 cost about $34 in API-equivalent usage. Rounds 2 and 3 cost about $5–10 per run. Full runs regularly hit the 5-hour usage limit and were resumed.

## Image credits

The hotel comparison image contains photographs from Wikimedia Commons, shown as illustrative stock. These photographs remain under their licences:

- Harbour: Carroll Pierce, CC BY-SA 2.0.
- Harbour stores: Colin Smith, CC BY-SA 2.0.
- Ropery: Nilfanion, CC BY-SA 4.0.
- Oysters: Nikodem Nijaki, CC BY-SA 3.0.
- Ferry: Mike Pennington, CC BY-SA 2.0.

None shows the fictional hotel.
