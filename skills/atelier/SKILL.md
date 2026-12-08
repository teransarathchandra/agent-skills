---
name: atelier
description: Use when you want an art-direction-first design workflow for a website, dashboard, web app, mobile app or product UI. Understands the product, commits to a Direction Brief checked against live reference sites, defines a design system in the project's own stack, builds, inspects the rendered result in a browser, and runs an independent critique loop. Invoke with /atelier.
license: MIT
compatibility: Python 3.9+ with Playwright for Python (and Chromium) for scripts/atelier.py, which captures and measures; other browser tools can run scripts/measure.js instead. Web access for reference captures and the direction board's fonts.
argument-hint: "<what to design or improve> [path or URL]"
disable-model-invocation: true
metadata:
  author: teransarathchandra
  version: "0.14.0"
---

# Atelier

Work the way a strong design team works: understand the product, decide what it should look and feel like and why, build that decision in the project's own code, then look at what actually rendered and judge it with fresh eyes.

Four convictions run through everything below.

- **Judgment over rules.** Nothing here is banned. Every familiar pattern (a centred hero, cards, Inter, a gradient) is either justified by this product's direction or it is a default nobody chose. The failure is the unconsidered default, and the accumulation of them.
- **Direction before code.** No markup, tokens or component work in the product until a Direction Brief exists and, when a person is present, they have picked it. Throwaway first-view sketches in `review/directions/`, made to choose from, are the one exception.
- **The person's bar, not the skill's.** What the person asked for, and the sites they hold up as the bar, outrank this skill's own taste. The patterns it calls defaults are questions to ask of a design, never a house style to impose on someone who asked for the opposite.
- **Evidence over self-assessment.** A design is judged from rendered screenshots and from measurements of the rendered page, not from the code or from memory of writing it. Compiling is not quality. Never describe a screenshot you did not capture, and never guess a number the tools can measure.

Words like "premium", "modern" or "animated" decide nothing as a concept, but when the person says them they are requirements: the brief says what each will look like here, and the build is judged on whether it delivered them. The aim is an interface that could only belong to this product, that the person would choose over the sites they admire, made with the care of an exceptional team. A logistics console and a boutique hotel should not share a skeleton, a type pairing or a palette family.

## Workflow

### 1. Inspect

Read before proposing anything: the request, README, routes, components, styles, tokens, Tailwind or theme config, fonts, assets, and any `PRODUCT.md`, `DESIGN.md`, brand guide or screenshots. If the app runs, run it and look. When refining an existing product with several routes, survey a handful of them first (`atelier.py survey`, [references/survey.md](references/survey.md)) to see the language the product actually has, then run `atelier.py infer` on the survey: it writes the contract the product already keeps, the outliers it left out, and what that contract flags today ([references/contract.md](references/contract.md#inferring-the-contract-a-product-keeps)). Load [references/product.md](references/product.md) to establish what the product is, who uses it, the surface type, and what must be preserved.

Write the person's own words down as **the asks**: every quality and feature they named, verbatim, each with what it will look like on this product ([references/product.md](references/product.md#the-asks)). For any new surface or redesign with a person present, if they named no examples, ask for two to four sites, apps or tools of the same kind they wish theirs felt like: their **taste anchors** set the bar the build is judged against (product.md, "Taste anchors").

Ask the user only what would materially change the design and cannot be found (when unattended, assume instead; see below). State everything else as an assumption they can correct. A recommended answer never drops an ask, or a staple every anchor shares, without naming what is lost; recommend the version that keeps it safely (a CV without the phone number, not no CV).

If `review/STATE.md` exists, an earlier run was interrupted: resume from it ([references/evidence.md](references/evidence.md#resuming-a-run)) instead of starting over. Keep it current at the end of every step.

### 2. Direction

Load [references/direction.md](references/direction.md). Write the Direction Brief: concept, references translated into principles, personality and its avoid-list, a signature idea only if it strengthens the product, rationale.

Before building, capture every taste anchor the person named, then any references of your own, at least two sites in all, into `review/references/` with `atelier.py capture` (required; see direction.md), so each is both a screenshot and a measured anatomy. An anchor that is a native app, or a tool behind a login, is saved as the person's or the store's screenshots instead, and a mobile app's anchors may all be screenshots: `capture` reads web pages only ([references/mobile.md](references/mobile.md)). They are the bar the critique holds the build against, and the person's anchors outrank your picks. Nothing the person asked for, and nothing every anchor shares, goes on a direction's avoid list unless the person agrees to drop it. Do not start step 5 without them unless no browser or web access exists, and then say so in the report.

Write the directions to `review/directions.json` with each one's measurable stances (faces, palette, accent budget, type sizes, button styles, spacing base, radii, shadows, motion, avoid and embrace lists, and dark-theme colours when the product has one; [references/contract.md](references/contract.md)), and mark the chosen one `"picked": true`. That entry is the direction contract: from step 6 on, every capture checks the build against it.

- **Person present:** present three genuinely different directions (different concepts, not three palettes on one layout), one of them in the language of the person's anchors executed better than any of them, and every one delivering every ask. Render them as a direction board with contrast pre-checks (evidence.md) and, when the product already has pages, tried on them with `atelier.py tryon` (the real page in each direction, with what each would break there; [references/tryon.md](references/tryon.md)), recommend one, and wait for their pick. When the asks are about motion, 3D, imagery or atmosphere, a board of type and swatches cannot show what is being chosen: build each direction's first view as a throwaway sketch and capture it beside the anchors (direction.md, "First-view sketches"). Recommend the direction that best delivers the asks and holds up beside the anchors, not the cleverest concept.
- **Unattended:** see [Unattended runs](#unattended-runs). When the product has pages, read `tryon` before choosing.
- **Refining an established product:** follow product.md's brand rules; the brief articulates the existing identity. Start the contract from `infer`'s measured one, never adopt it unreviewed: decide each outlier, rename the colour roles, and add the avoid and embrace lists.
- **Refining with a person present:** the three directions keep the existing concept and brand and differ only in how they execute it (emphasis, layout, density). Never offer a replacement identity unless a redesign was requested.

Write the brief to `review/BRIEF.md`. If the user keeps the cross-project ledger, check the chosen palette and faces against it (evidence.md); a close match must be justified by the product's world or changed.

A global taste preference from the user's own instructions applies where it fits the product. It never turns a dashboard or a developer tool into a luxury site.

### 3. System

Define the design language in the project's own mechanism (CSS custom properties, Tailwind theme, existing token files). Extend a mature system; never replace it silently. Load as needed:

| Decision | Reference |
|---|---|
| Type families, scale, numerals, measure | [references/typography.md](references/typography.md) |
| Palette, semantic tokens, surfaces, contrast, dark mode | [references/color.md](references/color.md) |
| Grid, spacing rhythm, density, responsive composition | [references/composition.md](references/composition.md) |
| Component language, states, focus, shape, depth | [references/components.md](references/components.md) |
| Motion, feedback, timing, reduced motion | [references/interaction.md](references/interaction.md) |
| Photography, illustration, diagrams, placeholders, licensing | [references/imagery.md](references/imagery.md) |
| Dashboards, tables, charts, operational tools | [references/data-products.md](references/data-products.md) |
| Native and cross-platform mobile apps: platform conventions, tokens per stack, device evidence | [references/mobile.md](references/mobile.md) |
| Framework, component libraries, install policy, default-theme tells | [references/stack.md](references/stack.md) |
| Capture, measurement, references, colour vision, direction board, sheets, ledger, resuming | [references/evidence.md](references/evidence.md) |
| The direction contract: fields, checks, writing one | [references/contract.md](references/contract.md) |
| Several routes, dark themes, signed-in pages | [references/survey.md](references/survey.md) |

### 4. Compose

Decide page structure from the content and the user's task: what they see first, how they scan, where they act, what follows. Choose each section's form for what it carries. A familiar template structure is fine when it genuinely fits; say why. Write the intended order down (first, second, third, and the primary action); step 6 checks it. Before building, scan [references/patterns.md](references/patterns.md) for the defaults this plan is drifting into.

### 5. Implement

Build in the existing framework and conventions. Preserve business logic, routes, data flow and working behaviour. Use mature libraries for hard behaviour (pickers, comboboxes, dialogs, toasts, tables) and restyle them to the brief; dependency rules and the install policy are in stack.md. Real content only: no invented testimonials, metrics, customer logos or capabilities. Sample content (example rows, a placeholder quote) is fine when it is marked as sample on the page. Accessibility is never traded for decoration.

### 6. Render

Run the result, then capture and measure it with `python <skill>/scripts/atelier.py capture <url> --out review/passN`, adding `--direction review/directions.json` when the contract exists, `--references review/references/*/evidence.json` when reference captures do, and `--accepted review/accepted.json` once a finding has been accepted (details and flags in [references/evidence.md](references/evidence.md); add `--vision` when status or chart colours carry meaning). It captures 1440, 1024 and 390 wide (adjust with `--widths` when the product targets other sizes), full page after motion settles, plus reduced motion and the states you name (open menu, dialog, hover, focus, empty, error, loading; each measured too, reporting only what it adds). One action is `--state "390:menu=click:button.menu"`; a state that needs several (fill a field and submit to show the error, open a menu and then its submenu, press a shortcut and wait for the dialog) goes in a `--states review/states.json` file of steps ([references/states.md](references/states.md)). Loading, empty and error states come from the same file: a state can hold, fail or answer the page's API requests, or go offline (states.md, "Loading, empty and error states"), so every data surface gets them even when the local server always has data. Type test values only, and on a signed-in app only against a test account. The capture writes `evidence.md`: computed contrast (each failure with a passing fix), focus, overflow, clipped text, target sizes, names, token adherence, colour-vision collisions, runtime errors, pattern questions, the build's conformance to its direction contract at every width, and its anatomy beside the references'. Pass the primary action the Compose step chose with `--primary SELECTOR`; each width also gets a squint view (the first view blurred) for the reviewer to judge hierarchy, and flex or grid layouts that show content in a different order than it is read are reported (`focus-order`, `reading-order`). Add `--pseudo-locale` for any surface that will be translated, and `--adapt` on every surface before the final pass: it recaptures with WCAG text spacing, the browser's text size doubled and light and dark contrast themes, and reports what each reader setting breaks (evidence.md, "User adaptations"). When the product has a dark theme, capture it too (`--scheme dark`, plus the hook its theme switch needs; survey.md). Open every capture and confirm it shows what its name says.

Thresholds: at least 4.5:1 for body and essential UI text, placeholders included; at least 3:1 for large text, icons, input borders, chart marks and focus indicators (details in color.md). A reviewer cannot measure contrast from a screenshot, so the contrast ratios come from evidence.md. Without Python Playwright, capture with the gstack `/browse` skill or `playwright-cli` and run `scripts/measure.js` through it (evidence.md, "Other browser tools"). If no browser works, say so plainly and mark visual review as not done.

### 7. Critique and improve

Load [references/critique.md](references/critique.md). Hand the captures, `evidence.md`, a sheet of the build beside its references, and the Direction Brief to a fresh, read-only reviewer subagent (the `atelier-reviewer` agent type when available) that has not seen the build conversation. Run at least two review-and-fix passes whenever capture works, recapturing each with `--compare` against the previous pass, then a final verification review of the end state, as critique.md defines. Fix each value where evidence.md's "Set by" says it is decided (the rule, the file and line, or the token it names), never with an override on top. Measured findings are fixed, or recorded in `review/accepted.json` with the reason they stay ([references/ci.md](references/ci.md)); an accessibility finding cannot be accepted. Never make changes just to fill a pass or to silence a pattern question. Zero measured findings is hygiene, not done: the loop goes on while an ask is missing from the captures or the build loses clearly beside the person's anchors. A `direction` finding means the build left its own direction: fix the build, or, when the build is right, amend the contract and log why; never loosen the contract only to clear findings. Keep the change log.

### 8. Record and report

When the work touched more than one route, or a shared component or token, run `atelier.py survey` over the product's main routes and resolve its findings across routes (survey.md). Load [references/design-md.md](references/design-md.md) and write or update the project's DESIGN.md (or the `DESIGN.atelier.md` side file when DESIGN.md forbids edits) so the next page inherits this language, including where the direction contract, accepted.json and any gate baseline are kept so the next run can check against them. When the project has CI, offer the gate: `atelier.py check` fails a build on a new measured finding (ci.md). If the user keeps the ledger, record the final pass in it. Write the run's record with `atelier.py dossier review` (evidence.md, "The run dossier") and give its path first in the report. Then report:

- the direction and why;
- each ask, and whether and where it was delivered (or why not), and how the build compares with the person's anchors side by side;
- what was built or changed;
- what the critique found and what changed in each pass, with the measured findings resolved, any accepted (with their reasons) and any that remain;
- the capture and evidence file paths;
- what was not verified, and remaining limitations.

## Existing project memory

- `PRODUCT.md` (from Impeccable or a team) is product truth. Read it; do not overwrite it.
- `DESIGN.md` may belong to another tool or a team. Read it first. When its decisions bind, how to handle conflicts, how to edit it, and the `DESIGN.atelier.md` side file for a DESIGN.md that forbids edits are all defined in [references/design-md.md](references/design-md.md).

## Unattended runs

A run is unattended when it is non-interactive (print/`-p` mode, a batch, a scheduled job) or there is no tool or person to answer a question. Unattended, this section overrides any instruction (including the user's own) to wait for a pick or an answer:

- Develop the three directions internally, one of them in the language of the anchors (or, with none, of the genre the person's words describe), each delivering every ask. Choose the one that best delivers the asks and would hold up beside those sites, not the cleverest concept; state the choice and why in one paragraph, and proceed. Still write `review/directions.json` with the choice marked `"picked": true`; the board can be skipped, the contract cannot.
- Where you would ask, make the most reasonable assumption and list it in the report. With no taste anchors named, choose references in the genre the person's words describe, not in this skill's taste, and say so.

## Scope

- A single component or small fix inside an established surface inherits that surface. Skip the three-direction step; articulate the existing direction in two lines and work inside it.
- New surfaces, new products and requested redesigns get the full workflow, whatever the kind: a site, a dashboard, a work tool or a mobile app. The asks and the anchors apply to all of them.
- Native and cross-platform mobile apps follow [references/mobile.md](references/mobile.md): the platform's conventions are staples, and the evidence of steps 6 and 7 comes from a simulator or device and the platform's own audits, because `capture` reads web pages only.
- Other design skills may be installed. Atelier does not depend on them. If the user names one, defer to it for that step.
