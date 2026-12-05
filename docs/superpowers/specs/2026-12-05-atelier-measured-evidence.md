# Atelier 0.2: measured evidence

Status: accepted, 2026-12-05; amended the same day after the specialist critique, the QA review and the headless run (see "Amendments"). Builds on the [0.1 design](2026-11-25-atelier-design.md) and the gaps its [validation](../../atelier/VALIDATION.md) recorded.

## Problem

Atelier's third conviction is "evidence over self-assessment", but in 0.1 the only evidence is screenshots judged by a model. Validation showed where that breaks:

1. **Contrast is unmeasured.** The reviewer cannot read ratios from a PNG; each run wrote its own ad-hoc snippet, or skipped it.
2. **House style across projects.** Two unrelated builds converged on the same "warm paper, near-black ink, rust accent" family. Prose warnings in color.md and patterns.md reduce this but cannot see across projects.
3. **Drift is unreportable.** design-md.md says "report drift", but nothing measures rendered values against tokens.
4. **Direction picks are text.** Three directions arrive as hex codes and font names; the person picks without seeing them.
5. **Long runs get interrupted** (5-hour limits) and resume without knowing which step finished.

## Landscape (research summary, 2026-12-05)

- Impeccable ships a deterministic 62-rule detector (`detect <url>`), waivers, and an edit hook. It detects slop; it does not measure token adherence or remember other projects.
- gstack design-review scores ten categories and an "AI slop" score, with a `cream-palette` rule: the same drift we saw, hard-coded.
- Anthropic's frontend-design is prose-only.
- Chromatic/Storybook run axe-core per node against a baseline; token-drift tools read `getComputedStyle` and report off-scale values with the nearest token.
- No rigorous public evidence on "AI-look" detection; perceptual-hash fingerprints measure layout, not house style.

## Candidates considered

| Idea | Decision | Why |
|---|---|---|
| In-page measurement script (contrast with composited backgrounds, focus visibility, overflow, tap targets, names, images, type and palette inventory, token adherence, console errors) | **Build (tier 1)** | Closes gaps 1 and 3; feeds the reviewer facts it cannot get from pixels. Tool-agnostic JS so `/browse` and `playwright-cli` can run it too. |
| Pattern signals mapped to patterns.md entries | **Build (tier 1), as questions** | Cheap and reliable for a dozen signals. Emitted as "did the brief choose this?", never as violations, to keep "judgment over rules". |
| One capture command (viewports, settle, scroll-to-trigger reveals, viewport-only 390, reduced-motion, focus probe, states) | **Build (tier 1)** | Every validation run hand-wrote this; standardises captures and names. |
| Cross-project ledger of design fingerprints, checked at direction time and after build | **Build (tier 2), opt-in** | The only mechanism that can see house style across projects. Local, user-level, opt-in (`--init`), `ATELIER_LEDGER=off`, excludes the current project, and its output is a question, never a block. |
| Direction board: the three directions rendered as specimens, with contrast pre-checks, captured to one image | **Build (tier 3)** | Turns the pick into a visual comparison and catches failing palettes before any build. No similarity score on the board. |
| Comparison sheets (build vs references, pass N vs N+1) | **Build (tier 3)** | The comparative review is the highest-ranked review question; one image makes it concrete. |
| Resumable run state (`review/STATE.md`) | **Build (doc only)** | Interrupted runs are common; costs only instructions. |
| Numeric design score | Reject | Self-graded numbers are not comparable across runs; would invite score-chasing. |
| Perceptual-hash / embedding similarity | Reject | Measures layout, not palette and type, and needs dependencies. |
| Pixel-diff regression gate | Reject | Suits stable component libraries, not exploration. |
| Porting a 60-rule slop detector | Reject | Maintenance with little gain; Impeccable already does it and atelier defers to it if named. |
| Edit hook that runs the detector on every UI edit | Reject for now | Skills cannot install hooks without the user; atelier promises to install nothing. |
| Machine-readable token front matter in DESIGN.md | Reject | Tokens already live in the project's CSS/Tailwind; reading `:root` custom properties avoids a second source of truth. |

## Design

- `skills/atelier/scripts/measure.js`: defines `atelierMeasure()` in the page and returns JSON. No dependencies.
- `skills/atelier/scripts/atelier.py`: Python 3.9+, stdlib, with Playwright imported lazily. Subcommands `capture`, `report` (evidence.md from measure.js output saved by another browser tool), `contrast` (planned token pairs), `ledger check|add`, `board`, `sheet`. Pure analysis (colour maths, WCAG ratios, OKLCH, clustering, fingerprints, similarity, Markdown rendering) is importable and unit-tested without a browser.
- `references/evidence.md`: what each measurement means, its limits, and how to act on it. SKILL.md links it at steps 2, 6, 7 and 8.
- The reviewer agent keeps `Read, Glob, Grep`; it reads `evidence.md` and the sheets.

### Limits stated up front

- Text over images or gradients is reported as unmeasurable, never guessed.
- Background is resolved through DOM ancestors; text absolutely positioned over a sibling image may be mismeasured and is listed when detectable.
- Cross-origin stylesheets cannot be read for reduced-motion rules or tokens.
- Similarity is about palette and type, not layout.

## Amendments

- From the specialist critique:
  - every finding carries a confidence level (measured, uncertain or not measured);
  - output is capped;
  - disabled, sr-only and inline-link cases are exempt;
  - the ledger is opt-in, and the board carries no similarity score;
  - clipped-text detection, a `--pseudo-locale` pass and `--compare` diffs are added.
- From the QA review and a real-site run:
  - opacity is composited along the ancestor path;
  - ratios are truncated rather than rounded;
  - a set of false positives is removed (listed in VALIDATION round 4);
  - capture works with CSP, SVG documents and navigation.
- From the headless run:
  - `contrast`, because the run hand-wrote a contrast script;
  - `capture` keeps `review/STATE.md`'s latest-capture line current.

## Tests

- Unit tests for every pure function.
- An end-to-end test (skipped without Playwright/Chromium) on a fixture page with planted defects (oklch low-contrast pair, text over a gradient, overflow at 390, a sub-24px target, an image without alt, an off-token colour, a missing focus indicator) asserting each is found, and a clean control fixture asserting none are.
- Ledger tests redirect `ATELIER_LEDGER` to a temporary directory.
