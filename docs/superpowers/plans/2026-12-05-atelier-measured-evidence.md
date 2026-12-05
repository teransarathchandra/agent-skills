# Atelier 0.2 measured evidence: plan

Spec: [2026-12-05-atelier-measured-evidence.md](../specs/2026-12-05-atelier-measured-evidence.md). Worked in a separate worktree on `feat/atelier-measured-evidence`.

## How the scope was decided

1. Read the whole skill, its tests and `docs/atelier/VALIDATION.md`, which lists the failures found so far.
2. A research pass covered Impeccable, gstack design-review, Anthropic frontend-design, Stitch DESIGN.md, Chromatic and token-drift tools.
3. A three-person critique reviewed the draft spec: a product strategist, an accessibility and QA engineer, and a UX designer. Their changes are adopted:
   - **Accessibility and QA engineer:** every finding carries a confidence level; disabled controls, inline links and sr-only text are exempt, and the target check applies the spacing exception; there is a clean control fixture.
   - **Product strategist:** the ledger is opt-in and only asks questions; the board does not score similarity; output is capped.
   - **Both:** clipped-text detection, a pseudo-locale pass, and a diff between passes were added.

## Tasks

| # | Task | Check |
|---|---|---|
| 1 | `scripts/measure.js`: in-page facts (contrast through composited backgrounds, focus probe helpers, overflow, clipping, targets, names, images, headings, tokens, palette and type inventory, pattern signals, pseudo-locale) | Fixture pages, by eye and by test |
| 2 | `scripts/atelier.py`: analysis (pure, unit-tested), `capture`, `report`, `ledger`, `board`, `sheet` | `tests/test_atelier_tools.py` |
| 3 | Fixtures: `defects.html` (each defect planted on purpose) and `clean.html` (false-positive traps, must report nothing) | End-to-end tests |
| 4 | `references/evidence.md`, SKILL.md steps 1, 2, 6, 7 and 8, critique.md, direction.md, color.md, design-md.md, reviewer agent | `tests/test_atelier_skill.py`, `scripts/validate_skills.py` |
| 5 | README, CHANGELOG, VALIDATION round 4 | Read-through |
| 6 | One scoped headless `/atelier` run with this branch's skill in a scratch project | VALIDATION.md round 4 |
