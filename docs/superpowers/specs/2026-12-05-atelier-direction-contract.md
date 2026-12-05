# Atelier 0.3: the direction as a contract

Status: accepted, 2026-12-05. Builds on [0.2, measured evidence](2026-12-05-atelier-measured-evidence.md).

## Problem

0.2 made atelier measure the rendered page, but almost everything it measures is hygiene: contrast, focus, overflow, names. The decisions that make a design *this product's design* (the faces, the palette and how scarce the accent is, the shape language, the motion stance, the patterns the brief rejected) are still checked only by a model reading screenshots against prose. Three gaps follow:

1. **The brief cannot be checked.** "Accent scarce, sharp corners, no shadows, avoid equal card rows" is written in `BRIEF.md` and then judged by eye. A build can drift from its own direction (a fallback face, a stray rounded card, a second blue) and nothing measures it. Pattern questions say "strike it if the brief chose it", which is a manual step every run repeats.
2. **References are pictures.** The comparative review ("what makes the build look less finished than the references?") is the top-ranked review question, but the reviewer has only pixels. It cannot see that the references use five type sizes and the build uses eleven.
3. **Findings say what is wrong, not what is right.** A contrast failure names the ratio; the builder then guesses a new colour and recaptures. Colour-vision collisions between status colours are not checked at all.

## Landscape (research summary, 2026-12-05)

- **Impeccable** `detect` is a deterministic rule set (AI-slop tells plus hygiene: contrast, targets, line length, "flat hierarchy", "monotonous spacing"). Patterns and heuristics; no declared intent.
- **gstack design-review** audits a live site and fixes it with before/after screenshots; its judgements are mostly model-visual.
- **Hallmark** `audit` flags "design-system drift" against a project `design.md` by reading source with a model; `study` extracts a reference's "DNA" (reads `:root` custom properties in URL mode, marks rhythm "not observable"). The nearest thing to a direction check, but source-level and model-judged, not measured on the rendered page.
- **Newer rule-based checkers** (ai-design-check, ui-craft `tokens_lint`) snap spacing and radii to a configured scale. They check a token scale, not an art direction.
- **Project Wallace / CSS Stats** report sprawl from CSS source, not from rendered pages.
- **Polypane, DevTools** simulate colour-vision deficiency for viewing. Chromium's CDP `Emulation.setEmulatedVisionDeficiency` works headless through Playwright but is applied at paint time: `getComputedStyle` is unchanged, so a measured check must simulate the colours itself (Machado et al. 2009 matrices).
- **Computational aesthetics.** Visual complexity and colourfulness (Reinecke et al., CHI 2013) explain about half the variance in first-impression appeal; complexity matters most. Alignment and balance metrics (Ngo et al.) were fitted to 2003-era screens and are unvalidated on responsive pages. UMSI importance maps predict real fixations on web pages poorly (arXiv 2407.02439).
- **Nearest passing colour**: no tool found doing it in an agent loop, but it is simple; table stakes, not a moat.

Conclusion: checking a rendered page against its *own declared direction*, and measuring references with the same instrument as the build, are open. Hierarchy and alignment scores are not trustworthy enough to report.

## Candidates considered

| Idea | Decision | Why |
|---|---|---|
| **Direction contract**: the picked direction in `directions.json` gains measurable stances (faces, palette roles and extra colours, accent budget, type-size budget, spacing base, radii, shadow and motion stance, avoid and embrace lists); `capture`/`report --direction` verify the render against it | **Build (centrepiece)** | Turns art direction into evidence. Reuses the board's file, so there is one decision record. Measured "declared X, rendered Y" rows; avoid-list patterns become findings and embraced patterns are struck automatically |
| **Reference anatomy benchmark**: capture references with the same tool; `--references` puts the build's anatomy beside theirs | **Build** | Gives the top review question numbers. Reports ranges and where the build sits outside them; never a score |
| **Anatomy inventory** (type sizes and step ratio, faces, painted colours, accent share, text density and element count in the first viewport, spacing gaps and scale fit, radii, shadows, button variants, line length) | **Build, as inventory** | Complexity and density are the best-supported signals. Inventory, not verdicts; verdicts come only from the contract the team wrote |
| **Nearest passing colour** for each contrast failure, the `contrast` command and the board, plus a passing token when one exists | **Build** | Cheap; removes a guess-and-recapture loop |
| **Colour-vision collisions**: simulated protan/deutan/tritan distance between used chromatic colours (`vision` command, uncertain findings) and `--vision` captures | **Build** | Measured on colours, not eyeballed; screenshots show the whole page for the reviewer |
| First-viewport salience ranking / "first read" check | Reject | Rough salience models predict fixations poorly on web pages; a confident-looking rank would mislead |
| Alignment-axis and balance metrics | Reject | Unvalidated on modern responsive pages |
| Cross-route sprawl survey | Defer | Useful for multi-screen products; the anatomy data it needs now exists, so it is a later, cheap step |
| Single-file HTML run dossier | Defer | Packaging; no measured value of its own |
| Numeric design score | Reject (again) | Self-graded numbers invite score-chasing |

## Design

- **One record.** The contract is the picked entry of `review/directions.json`, the file `board` already renders, marked `"picked": true` (a file holding one object also works). The four role colours stay hex (the board and ledger need them); extra colours may name a `:root` custom property (`"--status-ok"`) so they are never duplicated from the code. Unknown keys are errors, so a typo cannot silently disable a check. The schema is in `references/contract.md`.
- **Checks** are one evidence check, `direction`, keyed per rule so `--compare` tracks them across passes. Facts with an exact measurement are `measured`; spacing and motion counts, which can include incidental values, are `uncertain`. Colours are accepted when they match a declared colour or lie on the mix between two declared colours (tints, hairlines and hover fills made with alpha), so a disciplined palette does not drown in findings.
- **Pattern lists** use short ids (`violet-accent`, `equal-cards`, …) mapped to the patterns.md entries the tool already emits.
- **References**: `capture <reference-url> --out review/references/<name> --widths 1440 --tabs 0 --no-reduced-motion` gives a screenshot and an `evidence.json`; `--references review/references/*/evidence.json` on the build's capture adds the comparison table.
- **No new dependencies.** measure.js stays ES5 with no imports; atelier.py stays stdlib plus lazily imported Playwright.

### Limits stated up front

- Accent share counts painted fills in the first viewport, not accent text, and nested same-colour fills are counted once.
- Spacing gaps are vertical gaps between stacked siblings; padding is not measured.
- Colour-vision simulation approximates dichromacy at full severity; anomalous trichromacy is milder.
- The anatomy of a reference is measured from its public page as rendered for a headless browser on that day.
