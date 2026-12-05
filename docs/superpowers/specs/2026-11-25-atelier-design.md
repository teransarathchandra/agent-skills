# ATELIER — Design

> Historical record. The skill now lives at [skills/atelier/](../../../skills/atelier/) and the validation results are in [docs/atelier/VALIDATION.md](../../atelier/VALIDATION.md). Paths below are where the work was done.

Date: 2026-11-25 · Status: approved 2026-11-25

## Intent and why

Claude Code's UI output converges on a recognisable generic look. Existing skills (Impeccable, Hallmark, Unslop, Taste, Anti-AI-Slop) fight that with bans, dealt themes and lint scripts. None of them teaches *when a familiar pattern is right*, none has a real dashboard method, and several impose a house style. ATELIER is a judgment layer: it makes Claude understand the product, commit to an art direction, build in the project's own stack, look at the rendered result, and critique it independently. It must produce visibly different identities for different products.

## Goals

- One user-invoked skill, `/atelier`, reusable across unrelated projects.
- Workflow: Inspect → Direction → System → Compose → Implement → Render → Critique (≥2 passes when tools permit) → Report.
- Direction Brief with: concept, 2–3 references translated into principles, personality (+ avoid list), signature idea (only when it strengthens), rationale.
- Contextual anti-pattern knowledge base: each entry has looks-like / why generic / when problematic / alternatives / when justified.
- Dedicated data-product (dashboard) method.
- Evidence rules: never claim a screenshot that was not captured; compilation is not quality.
- Continuity via DESIGN.md.

## Non-goals

- No lint/detector scripts, no theme library, no image generation pipeline.
- No modification of Impeccable, gstack or any other installed skill.
- No installs (Node 24, Chromium, browse.exe, playwright-cli, Python Playwright already present).

## Anti-goals (failure even if it "works")

- A universal aesthetic, absolute bans on fonts/colours/patterns, or a forced signature gimmick.
- Marketing-page logic applied to tools and dashboards.
- Invented testimonials, metrics, logos or capabilities.
- Accessibility traded for decoration.
- Bloat: rules duplicated across files, references nobody needs to load.

## Constraints

- Windows, no admin. Install location `~/.claude/skills/atelier/` (user scope).
- Invocation: `disable-model-invocation: true` (decided D1) so it never competes with Impeccable's auto-trigger.
- User CLAUDE.md applies at runtime when present: 3 directions then wait for pick (interactive), screenshot check of contrast and nav overlap, `/browse` preferred for browsing. The skill itself stays style-neutral; the user's "premium" taste is not baked in.
- Licences: original prose only; no text copied from the studied repos (Unslop is CC BY 4.0, others MIT/Apache).
- Shared DESIGN.md: read first; if one exists, only create/edit a `## Atelier direction` section and never rewrite outside it. If none exists, create it with ATELIER's template.
- Honour an existing PRODUCT.md (Impeccable) as product truth.

## Approaches considered

1. **Extend Impeccable** — cheapest overlap, but its absolute bans and comp/script machinery contradict the brief, and edits would be lost on upgrade. Rejected.
2. **Several specialised skills** — trigger conflicts and fragmented judgment. Rejected.
3. **One central skill + progressive-disclosure references (chosen)** — coherent core in SKILL.md; specialist depth loaded only when the task needs it; uses existing browser tools instead of shipping its own.

## Decided how

Structure:
```
atelier/
  SKILL.md            ≤ ~150 lines: principles, workflow, load table, evidence rules
  references/
    product.md        product understanding, surface types
    direction.md      Direction Brief, reference translation, signature, 3-direction format
    typography.md
    color.md
    composition.md
    components.md     component language + all states + focus
    interaction.md    motion & feedback, reduced motion
    data-products.md  dashboards, tables, chart choice, KPI restraint
    imagery.md        asset direction, licensing, honest placeholders
    patterns.md       contextual anti-pattern KB (5 fields/entry)
    critique.md       independent reviewer brief, rubric, 2-pass loop, change log
    design-md.md      DESIGN.md section template + continuity rules
```
- SKILL.md must stand alone: if no reference loads, the core principles and workflow still hold.
- Each reference ≤ ~250 lines; no rule stated in two places.
- Browser capture order: `/browse` → playwright-cli → Python Playwright. Viewports 1440 / 1024 / 390 (adjust when the product needs). If none work, say so in the report.
- Critique runs in a fresh read-only subagent given screenshots + Direction Brief + critique.md, not the build transcript. Without subagents: same-context review, disclosed in the report.
- Non-interactive / headless runs: pick the strongest of the 3 directions, state the pick and why, proceed.
- Refinement of an existing product preserves brand and DESIGN.md decisions; full redesign only when asked.

Anti-pattern KB minimum (the 16 named in the user's original brief, Phase 4): overused gradient backgrounds; generic purple/blue accents; default font combinations; oversized centred heroes; repetitive three-column cards; excessive rounded cards; unnecessary glassmorphism; decorative glow; generic SaaS illustrations; inconsistent typography; excessive whitespace; excessive density; repetitive dashboard KPI cards; unnecessary animations; artificial marketing copy; fake testimonials/logos/metrics.

Validation (decided D2): in `~/atelier-validation/`:
- Each scenario runs as a top-level headless session, `claude -p "/atelier <scenario brief>"` with cwd = its scenario folder (`a-hospitality/`, `b-dashboard/`, `c-saas/`). This exercises the real slash command (subagents cannot invoke a `disable-model-invocation` skill) and lets the critique step spawn its own reviewer subagent, so independence is actually tested. Runs use `--permission-mode acceptEdits` with Bash allowlisted to browser/capture tools only (user-approved).
- Scenarios: A premium hospitality site, B enterprise analytics dashboard, C contemporary SaaS app. Plain static HTML/CSS/JS, no frameworks or new deps. Fictional products, labelled as such.
- Each produces: Direction Brief, screenshots at 3 viewports per pass, critique records for 2 passes, a DESIGN.md.
- A separate read-only reviewer compares all three side by side. "Same layout skeleton" = same section order + same grid structure + same nav pattern; "same identity" = same type pairing or palette family. Any match fails.
- On failure: fix the skill text (not the outputs), rerun only the failed scenario(s), once. Still failing → stop and report to the user. (Builder's call.)
- Report what was tested and what could not be.

Research depth (decided D3): no further studio research before building; principles come from established literature (Müller-Brockmann, Bringhurst, Tufte, Rams, Vignelli, Carbon/GOV.UK-style systems).

## Left to the builder

- Exact wording and ordering inside each reference; which anti-patterns make the KB (must cover the 16 named in the brief across typography, colour, gradients, effects, layout, repetition, cards, icons, imagery, copy, nav, dashboards, animation, responsive).
- Scenario briefs' specific fictional product details (must be labelled fictional; no fake proof).
- Image sourcing for scenario A (verified free-licence URLs or documented placeholders).
