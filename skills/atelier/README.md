# Atelier

An art-direction-first design workflow for Claude Code. It makes Claude understand the product, commit to a written Direction Brief, build in the project's own stack, inspect the rendered result in a browser, and run an independent critique loop before reporting.

This README is for people. Claude reads `SKILL.md` and loads `references/` as needed.

## Install

Install the `teran-skills` plugin from this repository (see the [main README](../../README.md#install-only-the-skills)); the command is then `/teran-skills:atelier`. Or copy this folder to `~/.claude/skills/atelier/` (all projects) or `<project>/.claude/skills/atelier/` (one project) and use `/atelier`. For the read-only critique reviewer, also copy [`agents/atelier-reviewer.md`](../../agents/atelier-reviewer.md) to `~/.claude/agents/` (or `<project>/.claude/agents/`). Without it, the critique uses a general-purpose subagent told to edit nothing. The skill installs nothing itself; restart Claude Code if the command does not appear. The capture and measurement tools need Python 3.9+ with Playwright (`pip install playwright && python -m playwright install chromium`); without them Atelier captures with another browser tool and says what it could not measure.

## Use

```
/atelier Design the homepage for this hotel
/atelier Redesign src/pages/pricing.tsx
/atelier Build the shipments dashboard described in docs/ops.md
/atelier Refine the settings screen
```

The skill only runs when you type `/atelier` (`disable-model-invocation: true`). It never starts on its own, so it does not compete with other design skills. Because of this, subagents cannot invoke it; for automation use `claude -p "/atelier …"`. In Git Bash, prefix that with `MSYS_NO_PATHCONV=1`, otherwise Git Bash rewrites `/atelier` into a file path and the skill never loads.

## What happens

1. **Inspect** the product, code, assets, PRODUCT.md and DESIGN.md.
2. **Direction**: a brief with concept, references (as principles, each reference site captured and measured), personality and avoid list, signature, rationale. Interactive sessions show the three directions on a rendered board (each in its own faces and colours, with contrast pre-checks), and, when the product already has pages, **tried on the product itself**: each direction's colours, faces, corners and shadows painted onto the live page, with what each would break there. Then they wait for your pick. Unattended runs pick and explain. The picked direction's stances become a **direction contract** in `review/directions.json`: faces, palette, accent budget, type sizes, spacing base, corner radii, button styles, shadow and motion stance, the patterns it avoids or embraces, and the colours of a dark theme.
3. **System**: tokens and type, colour, grid, components and motion in the project's own mechanism.
4. **Compose** the page structure from content and task.
5. **Implement** in the existing framework, with no invented proof.
6. **Render and measure** at 1440, 1024 and 390 with `scripts/atelier.py capture`, which writes `evidence.md` (see below), including where the build left its own direction and how its anatomy compares with the references'.
7. **Critique**: a fresh read-only reviewer subagent, given the captures, `evidence.md` and a sheet of the build beside its references, at least two fix passes (each compared with the last), then a verification review. The plugin ships an `atelier-reviewer` agent limited to Read, Glob and Grep; a hand-copied skill falls back to a general-purpose subagent told to edit nothing.
8. **Record** a `## Atelier direction` section in DESIGN.md (or in a `DESIGN.atelier.md` side file when DESIGN.md forbids edits) and report what was verified.

## Measured evidence

`scripts/atelier.py` (Python, standard library plus Playwright) and `scripts/measure.js` (no dependencies):

| Command | What you get |
|---|---|
| `capture <url> --out review/pass1` | Captures at each width, named states, reduced motion; `evidence.md` with computed contrast, focus, overflow, clipped text, target size, names, images, headings, token adherence, runtime errors, each marked measured or uncertain, plus pattern questions for the brief |
| `capture … --pseudo-locale` | The page again with every string accented and about 40% longer: what breaks when it is translated |
| `capture … --adapt` | The page as readers set their own browsers: WCAG text spacing, the browser's text size doubled, light and dark contrast themes. What each setting newly breaks (text cut off or overlapping, sideways scrolling, px text that ignores the reader, buttons that lose their edge, icons the theme cannot see), checked again with the setting removed so moving content is never blamed |
| `capture … --compare review/pass0/evidence.json` | Resolved, new and persisting findings since the last pass |
| `capture … --direction review/directions.json` | The page checked against the picked direction contract at every width: a conformance table (declared, rendered, result) and a finding for each aspect the build left, including a radius or shadow only the mobile layout renders |
| `capture … --references review/references/*/evidence.json` | The build's anatomy (type sizes, colours, accent share, density, button styles, radii, gaps, line length) beside each reference site's, measured with the same tool |
| `capture … --vision` | First-viewport captures under simulated deuteranopia, protanopia, tritanopia and achromatopsia |
| `capture … --scheme dark [--dark-class dark]` | The page in its dark theme, checked against the contract's dark colours; class- and storage-switched themes included |
| `capture … --state "390:menu=click:button.menu"` | The page with a menu, dialog, hover or focus state open, measured: only what the state adds (contrast, budgets, radii, shadows) is reported |
| `capture … --states review/states.json` | States that take several steps (fill and submit a form, open a submenu, press a shortcut, wait for a result), measured the same way; client-side routes are measured too, and typed values are never written down |
| `network` rules in the states file | Loading, empty and error states: hold, fail or answer the page's API requests, or go offline, and measure what the product shows |
| `dossier review` | One offline HTML record of the run: direction, brief, every pass with what it fixed, what is still open, conformance first against last, states, surveys, references and captures |
| `survey <url> --routes /pricing /settings [--discover]` | Several routes of one product: type-size and button-style budgets across routes, findings seen on many routes, an inventory of one-offs, sign-in walls (`--storage-state` to survey signed in) |
| `infer review/survey --out review/inferred` | The contract an existing product already keeps, measured from a survey or captures: its system values with the basis of each, the outliers it uses without repeating, what that contract flags on every route and width today, and the system as Design Tokens (DTCG 2025.10). No browser needed |
| `contrast FG BG [FG BG …]` | Ratios for planned token pairs, before anything is built, with the nearest passing colour for any that fail |
| `vision ok=#30a46c danger=#e5484d …` | Planned status or chart colours that merge under simulated colour-vision deficiency |
| `board directions.json` | The three directions rendered as specimens with contrast pre-checks |
| `tryon <url> --directions directions.json` | Each direction painted onto the product's own page before anything is built: a board of the real page in every direction, with the contrast failures, cut text and untouched imagery each would bring |
| `sheet a.png b.png` | Captures side by side: build against references, or pass against pass |
| `ledger check` / `ledger add` | Opt-in, local record of palettes and faces across your projects, to catch a house style |
| `capture … --no-trace` | Skip tracing each radius, shadow and colour finding to the rule, file and line that set it (on by default) |
| `check evidence.json` | A gate for CI: exit 1 on a measured finding that is not accepted and not in the baseline, 2 on broken input; `--format github` annotates the run |
| `report measure-*.json` | evidence.md from `measure.js` output saved by another browser tool |

The ledger is off until you start it (`ledger add --init`, or say yes when Atelier offers). It stores, in `~/.claude/atelier/ledger.jsonl`, only a project label, the date, three colours, two font names and whether the ground is dark. `ATELIER_LEDGER=off` turns it off; `ATELIER_LEDGER=<path>` moves it.

## Files

| File | Loaded when |
|---|---|
| `SKILL.md` | Always (on `/atelier`) |
| `references/product.md` | Inspect: product, surface type, brand preservation |
| `references/direction.md` | Direction Brief and the three-direction format |
| `references/typography.md`, `color.md`, `composition.md`, `components.md`, `interaction.md`, `imagery.md` | System and compose decisions |
| `references/data-products.md` | Dashboards, tables, charts, tools |
| `references/mobile.md` | Native and cross-platform mobile apps: platform conventions, tokens per stack, device evidence |
| `references/stack.md` | Platform features, frameworks, headless/component libraries, install policy, default-theme tells |
| `references/patterns.md` | Before building and during critique: familiar patterns, in context |
| `references/contract.md` | Writing the direction contract, inferring one from an existing product, and reading its checks |
| `references/survey.md` | Surveying several routes, themes and signed-in pages |
| `references/states.md` | Menus, forms, and loading, empty and error states: the states file |
| `references/ci.md` | Accepting a measured finding with its reason, and the CI gate |
| `references/critique.md` | Capture protocol, reviewer brief, rubric, pass loop |
| `references/evidence.md` | The tools: capture and measurement, what each check means and its limits, board, sheets, ledger, resuming |
| `references/tryon.md` | Choosing among directions for a product that has pages: each painted onto the real page |
| `scripts/atelier.py`, `scripts/measure.js` | Capture, measurement, board, sheets, ledger |
| `references/design-md.md` | Writing and inheriting DESIGN.md |

## Working alongside other design skills

- **Impeccable** auto-triggers on general UI work and has its own detector, comp pipeline and finish reviewer. Use it when you want that machinery; use `/atelier` when you want the art-direction workflow. Both read `PRODUCT.md` and `DESIGN.md`. Atelier edits only its own `## Atelier direction` section of DESIGN.md.
- **gstack** `design-review` / `design-consultation` / `plan-design-review` can run before or after Atelier; they also use DESIGN.md. If you name one during an Atelier run, Atelier defers to it for that step.
- **dataviz** (built-in) is loaded by `data-products.md` for chart mechanics.

## Limitations

- A skill cannot guarantee taste; it forces decisions and checks them against evidence.
- The critique is still a model judging model output. A fresh reviewer reduces anchoring on the build but does not remove model bias.
- Real photography and licensed fonts must come from you or free-licence sources. Missing assets become labelled placeholders.
- Visual review needs a working browser tool. Without one, the report says so and the review is code-only.
- Measurement covers what the DOM can prove. Contrast over photographs and gradients, layout quality and taste stay with the reviewer, and evidence.md lists what was not measured.

- A full run is long: the validation runs cost several dollars each, and some hit the 5-hour usage limit and had to be resumed.

How it was tested, with screenshots: [docs/atelier/VALIDATION.md](../../docs/atelier/VALIDATION.md).
