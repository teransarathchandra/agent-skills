# Atelier

An art-direction-first design workflow for Claude Code. It makes Claude understand the product, commit to a written Direction Brief, build in the project's own stack, inspect the rendered result in a browser, and run an independent critique loop before reporting.

This README is for people. Claude reads `SKILL.md` and loads `references/` as needed.

## Install

Install the `teran-skills` plugin from this repository (see the [main README](../../README.md#install-only-the-skills)); the command is then `/teran-skills:atelier`. Or copy this folder to `~/.claude/skills/atelier/` (all projects) or `<project>/.claude/skills/atelier/` (one project) and use `/atelier`. For the read-only critique reviewer, also copy [`agents/atelier-reviewer.md`](../../agents/atelier-reviewer.md) to `~/.claude/agents/` (or `<project>/.claude/agents/`). Without it, the critique uses a general-purpose subagent told to edit nothing. The skill installs nothing itself; restart Claude Code if the command does not appear.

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
2. **Direction**: a brief with concept, references (as principles), personality and avoid list, signature, rationale. Interactive sessions present three directions and wait for your pick. Unattended runs pick and explain.
3. **System**: tokens and type, colour, grid, components and motion in the project's own mechanism.
4. **Compose** the page structure from content and task.
5. **Implement** in the existing framework, with no invented proof.
6. **Render** at 1440, 1024 and 390 via `/browse`, `playwright-cli` or Python Playwright.
7. **Critique**: a fresh read-only reviewer subagent, at least two fix passes, then a verification review. The plugin ships an `atelier-reviewer` agent limited to Read, Glob and Grep; a hand-copied skill falls back to a general-purpose subagent told to edit nothing.
8. **Record** a `## Atelier direction` section in DESIGN.md (or in a `DESIGN.atelier.md` side file when DESIGN.md forbids edits) and report what was verified.

## Files

| File | Loaded when |
|---|---|
| `SKILL.md` | Always (on `/atelier`) |
| `references/product.md` | Inspect: product, surface type, brand preservation |
| `references/direction.md` | Direction Brief and the three-direction format |
| `references/typography.md`, `color.md`, `composition.md`, `components.md`, `interaction.md`, `imagery.md` | System and compose decisions |
| `references/data-products.md` | Dashboards, tables, charts, tools |
| `references/stack.md` | Platform features, frameworks, headless/component libraries, install policy, default-theme tells |
| `references/patterns.md` | Before building and during critique: familiar patterns, in context |
| `references/critique.md` | Capture protocol, reviewer brief, rubric, pass loop |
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

- A full run is long: the validation runs cost several dollars each, and some hit the 5-hour usage limit and had to be resumed.

How it was tested, with screenshots: [docs/atelier/VALIDATION.md](../../docs/atelier/VALIDATION.md).
