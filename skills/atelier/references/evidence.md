# Measured evidence

A screenshot shows what rendered; it cannot say whether a grey passes 4.5:1, whether focus is visible, or whether a colour came from the system. The bundled tools measure those facts from the live page so that the builder and the reviewer argue about taste, not about numbers.

The tools live in this skill's `scripts/` folder. Call them through `python` (an install may strip the executable bit). They need Python 3.9+ and Playwright for Python (`pip install playwright && python -m playwright install chromium`). Without it, see [Other browser tools](#other-browser-tools).

## Contents

- Capture and measure
- Reading evidence.md
- What each check means, and its limits
- Pattern questions
- Planned colours
- Colour vision
- Measuring the references
- Direction board
- Comparison sheets
- Cross-project ledger
- Drift from DESIGN.md
- States
- The run dossier
- Resuming a run
- Other browser tools

## Capture and measure

```bash
python <skill>/scripts/atelier.py capture <url-or-html-file> --out review/pass1 \
  --state "390:menu=click:button[aria-controls=nav]" --state "1440:cta=hover:a.primary" \
  [--states review/states.json] [--pseudo-locale] [--compare review/pass0/evidence.json] \
  [--direction review/directions.json] [--references review/references/*/evidence.json] [--vision] \
  [--scheme dark [--dark-class dark]] [--storage-state auth.json]
```

For each width (default 1440, 1024, 390) it loads the page, waits for fonts and network, scrolls through to trigger reveals, waits for motion to settle, and captures the full page; at 480 and below also the viewport alone (for sticky bars). Then it measures, tabs through the page at the widest width, runs each state (`--state` clicks, hovers or focuses one selector at a width; `--states` runs several steps; each from a fresh load in its own browser context, so no earlier state's click, focus, cookie or stored setting leaks into it), and captures a reduced-motion pass. Output in the `--out` folder: `1440.png`, `1024.png`, `390.png`, `390-viewport.png`, `390-menu.png`, `1440-reduced-motion.png`, `evidence.json`, `evidence.md`.

- Each state is measured as well as captured ([States](#states)). States that need more than one action (fill and submit a form, open a submenu, press a shortcut) go in a `--states` file ([States with steps](#states-with-steps)).
- `--pseudo-locale` recaptures the widest and narrowest widths with every visible string (placeholders and button values included) accented and about 40% longer (short labels more), the way translated UI grows. Only layout that newly breaks is reported. Use it on any surface that will be translated, and on any tool with dense labels.
- `--compare` takes the previous pass's `evidence.json` and adds "resolved, new, persisting" at the top. This is the before/after record for critique.md's pass loop.
- `--direction` checks the page against the picked direction ([contract.md](contract.md)): a "Direction conformance" table and `direction` findings.
- `--references` puts the build's anatomy beside each reference's ([Measuring the references](#measuring-the-references)). Without it, evidence.md lists the build's own anatomy.
- `--vision` adds first-viewport captures under simulated deuteranopia, protanopia, tritanopia and achromatopsia (`1440-vision-deuteranopia.png`, …) for data products and anything with status or chart colours.
- `--scheme light|dark` emulates `prefers-color-scheme`, and the direction's overrides for that scheme apply ([contract.md](contract.md#colour-schemes)). When the app switches theme with a class or a stored setting, add `--dark-class`, `--dark-storage` or `--dark-script` ([survey.md](survey.md#themes)).
- `--storage-state` captures a page behind a sign-in ([survey.md](survey.md#signed-in-pages)). A capture that was redirected says where it landed (scheme, host and path; never the query, which can carry a token).
- For several routes of one product, use `survey` ([survey.md](survey.md)).
- A dev server must already be running; the tool does not start one.

## Reading evidence.md

Every finding has a confidence:

- **measured**: computed from the rendered page against a fixed threshold. Treat it as fact. Fix it, or state in the report why it stays.
- **uncertain**: a heuristic that is usually right. Open the named capture and confirm before acting.
- **unmeasurable** (the "Not measured" list): the tool could not compute it, for example text over a photograph or a gradient. Judge it from the capture and say so; never invent a ratio.

Accessibility findings that are measured are never traded for decoration (SKILL.md step 5). The palette, type and first-viewport sections are inventory, not findings: a page with nine type sizes may be right.

## What each check means, and its limits

| Check | Measures | Limit |
|---|---|---|
| contrast | Every visible text colour against the background composited through its ancestors, alpha and opacity included; 4.5:1, or 3:1 for large text (color.md). Each failure names a fix: the nearest passing colour (same hue and chroma, lightness moved) and a passing token of the same hue when one exists | Background found through DOM ancestors only. Text positioned over a sibling image is reported as if on the colour behind it; the capture decides |
| placeholder-contrast | Placeholder colour on the field, with the same fix | |
| direction | The page against the picked direction: faces, ground, palette and its mixes, accent budget, type sizes, spacing base, radii, shadows, motion, avoid list ([contract.md](contract.md)) | Only with `--direction`. The table is the widest width; findings come from every width, except the accent budget, spacing, avoid list and unused faces (widest only). Type-size and button-style budgets are counted at each width on its own |
| survey | Across routes ([survey.md](survey.md)): the direction's type-size and button-style budgets on the union of routes, a theme that did not render, most routes landing on one page (a sign-in), a route that answered an HTTP error or did not load | Only in `survey.md`. Widest width, first colour scheme that rendered |
| colour-vision | Two chromatic colours the page uses (fills, text, borders) that are clearly different with typical vision but nearly the same (dE under 0.04) under simulated protanopia, deuteranopia or tritanopia. Uncertain: it matters only if the two colours tell things apart | Full-severity dichromacy (Machado 2009); milder anomalous vision differs less |
| overflow | The page scrolls sideways, and the outermost elements that cause it | |
| clipped-text | Text cut off or ellipsised by its box, and whether a title or tooltip carries the full text | Intentional truncation in tables is fine when the full value is reachable |
| target-size | Controls under 24x24 px (WCAG 2.5.8) that a 24 px square on their centre would overlap with another target. Inline links in sentences are exempt | |
| name | Controls with no accessible name; fields labelled only by a placeholder | Approximates the accessible-name algorithm |
| image | Missing `alt`, broken images, raster images shown over 1.5x their natural size | |
| focus | Tabbing: focus on an element that is off screen (measured); no style change on focus (uncertain: the indicator may sit on a child); outline under 3:1 | Probes the first 20 stops |
| headings, lang | No h1, skipped levels, no `lang` | |
| off-token | Rendered colours more than a just-noticeable difference (OKLab ΔE 0.02) from every colour custom property on `:root`; browser-default colours are named as such | Skipped, and says so, when the page has no colour tokens (Tailwind 3, inline styles) |
| reduced-motion | Animations with no `prefers-reduced-motion` rule in readable stylesheets | Cross-origin stylesheets cannot be read (their custom properties are still read from the computed style, for off-token) |
| hidden-after-load, overlay, measure | Text still invisible after scroll and settle (a broken reveal); a fixed element covering a quarter of the viewport (cookie banner, sticky bar); lines over 90 characters | Heuristics; all uncertain |
| runtime | Console errors, page errors, HTTP 4xx and 5xx | A failed request is listed by scheme, host and path: its query can carry a token or what a form sent |

## Pattern questions

The last section of evidence.md names entries from [patterns.md](patterns.md) that the page shows, with the measured evidence: large gradients, a violet or electric-blue accent, warm paper with an earthy accent, tracked uppercase labels, only default faces, a centred hero with no product or image, rows of equal cards, nested rounded cards, backdrop blur, coloured glows, many CSS animations. Each is a question: strike it when the brief chose it, otherwise it is a finding. Never change a design only to make a question disappear.

## Planned colours

Check token pairs while choosing them, before building: `python <skill>/scripts/atelier.py contrast "#141714" "#ff7a29" "#6b726b" "#ffffff"` prints each pair's ratio, whether it passes for text (4.5:1) or only for large text and UI (3:1), and for a failing pair the nearest colour that passes. Do not write a contrast script of your own.

## Colour vision

Status, chart and category colours must stay apart for people with colour-vision deficiency, and colour alone must never carry meaning (data-products.md). Check planned colours before building:

```bash
python <skill>/scripts/atelier.py vision ok=#30a46c warn=#f5a524 danger=#e5484d info=#0090ff
```

It prints each pair that merges under simulated protanopia, deuteranopia or tritanopia, and pairs that are close even with typical vision. A merging pair needs a second cue (icon, shape, label, position) or a lightness difference. After building, evidence.md's `colour-vision` rows check the colours the page actually uses, and `capture --vision` gives the reviewer screenshots under each simulation.

## Measuring the references

Capture each reference site with the same tool, so it is measured with the same instrument as the build:

```bash
python <skill>/scripts/atelier.py capture https://reference.example --out review/references/<name> --widths 1440 --tabs 0 --no-reduced-motion
```

`review/references/<name>/1440.png` is the reference capture for the sheet (use `--crop 900` for its first viewport), and its `evidence.json` holds its anatomy. Its findings are about someone else's site: ignore them. Then capture the build with `--references review/references/*/evidence.json`. evidence.md's "Against the references" table puts the two side by side: type sizes and the step between them, font families, painted colours and how many are chromatic, accent share and text coverage of the first viewport, how much it holds, button styles, corner radii, shadows, vertical gaps and their grid, line length, page height.

It is an inventory, not a score. A note marks where the build sits outside the references' range ("11 type sizes, references 5-6"), which is a question for the reviewer's comparative review, never a defect by itself. Visual complexity is the best-supported of these signals; none of them says whether a page is good.

## Direction board

When a person will pick among three directions, render them before asking:

```bash
python <skill>/scripts/atelier.py board review/directions.json --out review/directions
```

`directions.json` is a list of objects: `name`, `concept`, `display` and `body` (font family names), `ground`, `ink`, `muted`, `accent` (hex), optional `sketch` (a small text layout sketch), `sample` (a line of real product copy), `action` (the primary action's label) and `recommended: true` on one. Add each direction's stances (accent budget, type sizes, radii, shadows, motion, avoid list; [contract.md](contract.md)) now: the board shows them under the palette, and once one direction is marked `"picked": true` the same file is the contract the build is checked against. The board shows each direction in its own faces and colours, with the palette and a contrast pre-check (ink, muted and accent on ground; text on accent). Fonts come from Google Fonts unless `--offline`; any face that did not load is marked on the board, so a fallback is never mistaken for the choice.

Fix any FAIL before presenting, or present it with the fix named. Open `board.png`, check it, and show it alongside the written directions. Unattended runs can skip the board.

## Comparison sheets

```bash
python <skill>/scripts/atelier.py sheet review/pass2/1440.png review/references/site-a/1440.png \
  --labels "Build,Reference A" --crop 900 --out review/pass2/vs-references.png
```

Puts captures side by side in one image. `--crop 900` compares first viewports. Make one sheet of the build against its references for each review, and one of the previous pass against this pass when a fix was visual.

## Cross-project ledger

The model drifts toward the same palette and faces across unrelated projects (validation caught two products in one family). The ledger is an optional, local file of each project's palette and faces that only this tool reads: `~/.claude/atelier/ledger.jsonl`, or the path in `ATELIER_LEDGER`; `ATELIER_LEDGER=off` disables it. Each entry holds the date, the project label you pass, the ground, ink and accent colours, the font names, whether the ground is dark, and whether it came from a plan or a build. Nothing else is stored.

- It is opt-in. With a person present, offer it once ("Keep a local record of palettes and faces across projects, so I can tell when I am repeating myself?"). Start it with `ledger add --init`. Unattended runs never create it.
- At step 2, when the ledger exists, check each planned direction: `ledger check --project <label> --ground … --ink … --accent … --display … --body …`.
- At step 8, record the built page: `ledger add --project <label> --evidence review/passN/evidence.json`.
- `CLOSE` (0.7 or more) lists what matches. It is a question, never a block: either the product's world supplies that palette or face (say how in the brief), or move it toward what the world offers. The current project is excluded, so a refinement is never flagged for matching itself.

## Drift from DESIGN.md

When refining a page whose direction is recorded, capture it before changing anything (`--out review/pass0`). Off-token colours and the type inventory show where the code has drifted from the recorded system; when DESIGN.md names a direction contract, add `--direction` with it and the conformance table shows the drift aspect by aspect. Report the drift (design-md.md); fix it only when asked.

## States

Each `--state` (an open menu, a dialog, hover, focus, an error) is measured with the same checks as its page and the direction contract. evidence.md lists only what the state adds to the page at that width, in a "States" section and in the findings as `state|<name>|…`, so `--compare` tracks a state across passes like anything else:

- the type-size and button-style budgets count page and state together, so the third button style inside a dialog is the page's third;
- overlays, first-viewport shares (the accent budget), motion, the spacing rhythm and unused faces describe the page at rest and are not checked in a state;
- a page control that the open state covers is not counted against the state's target sizes; a small close button inside it is;
- a click that navigates to another page is noted with its path and not measured: capture that page on its own;
- a name used at two widths (`390:menu` and `1440:menu`) is kept for both, as `menu-390` and `menu-1440`;
- "nothing new measured" comes with how many more visible text elements the state showed than the page. For a click that changed nothing, it asks you to check the capture rather than calling the state clean.

Write states for every surface that opens or changes in place: menus, dialogs, popovers, validation errors, empty and loading states. Measuring reads the page without scrolling, blurring or moving the pointer, so a menu that closes on scroll stays open while it is measured.

### States with steps

A state that needs more than one action goes in a JSON file, passed with `--states review/states.json` (alongside any `--state` flags):

```json
[
  {"name": "signup-error", "width": 390, "steps": [
    {"fill": "#email", "text": "not-an-email"},
    {"click": "button[type=submit]"},
    {"wait": "[role=alert]"}]},
  {"name": "rates-submenu", "width": 1440, "steps": [{"click": "#more"}, {"click": "#rates"}]},
  {"name": "search", "width": 1440, "steps": [
    {"press": "Control+k"}, {"wait": "[role=dialog]", "timeout": 3000}, {"fill": "[role=dialog] input", "text": "harbour"}]}
]
```

Each step is one object with one verb, whose value is a selector (Playwright syntax, so `text=Rates` and `>>` work):

| Verb | Does | Also takes |
|---|---|---|
| `click`, `hover`, `focus`, `check` | Acts on the first match | |
| `fill` | Types into a field | `text` (required) |
| `select` | Chooses an option of a `<select>` | `value` (required) |
| `press` | Presses a key such as `Escape`, `Enter` or `Control+k` | `on`: a selector to press it in; without it the key goes to the page |
| `wait` | Waits until the selector is visible | `timeout` in milliseconds, 100 to 30000 (default 5000) |

- The whole file is checked before the browser starts, and every problem is listed at once.
- A state ends after its last step: when that step is a `wait`, it is measured as soon as the wait is met, otherwise after a short pause.
- A step that fails (a selector that matches nothing, a wait that times out) is reported with its number, verb and selector, and the state is not measured.
- A state whose steps load another page is noted, as with `--state`. One whose steps load the same address again (a server-rendered form showing its errors; the query is ignored) is measured and labelled "the page loaded again". One that changes the URL without loading a page (a client-side route: `pushState` or a hash) is measured and labelled "client route /path". This reaches routes that live only in an app's memory. Its findings are what the route adds to the page the steps started from; to audit the route as a page of its own, capture it by URL or with `survey`.
- What is typed or chosen is never written down: evidence records "fill #email (12 characters)". Where the page shows the value back ("No account for …") and a finding quotes that text, or a console line repeats it (as typed or percent-encoded in an address), it is removed, for values of four characters or more. A word typed in one state is removed from all finding text, so type distinctive values. Screenshots do show it, so type test values, never a real password.
- On a signed-in app (`--storage-state`), a submit can create records. Use a test account on a local or staging server; capture prints a note whenever states run while signed in. Steps are always written by you, never discovered.
- A `--state` flag is a one-step state and gives the same evidence as the same step in a file.

## The run dossier

```bash
python <skill>/scripts/atelier.py dossier review   # writes review/dossier.html
```

One HTML page for whoever reads the run, especially after an unattended one. It contains:

- the picked direction's stances and the brief;
- every pass in numeric order, with resolved, new and persisting findings, and what was resolved since the first pass. A scheme capture such as `pass2-dark` is shown as a variant of `pass2`, never diffed as the next pass;
- the measured findings still open in the last pass;
- direction conformance, first pass against last;
- the last pass's states, each survey, the references, the captures and sheets, and the run state;
- a "Not in this run" list naming what is missing (no brief, no contract, no references, fewer than two passes).

It reads only known paths (`BRIEF.md`, `STATE.md`, `directions.json`, `pass*/evidence.json`, `survey*/survey.json`, `references/*/evidence.json`, `*.png` sheets), so a session file kept in `review/` by mistake never reaches it. All text is escaped. It has no scripts or remote resources and links captures by relative path, so it opens offline and still works when `review/` is zipped. Nothing in it is a score.

## Resuming a run

Long runs get interrupted. Keep `review/STATE.md` current at the end of each step (`capture` updates its "Latest capture" line itself, but the step and "Next" are yours to write):

```markdown
Step: 7 (critique), pass 2 of 2, review received, fixes not started
Direction: review/BRIEF.md (chosen: 2, "Night shift")
Latest capture: review/pass2/evidence.md
Server: npm run dev on port 5173
Next: fix pass-2 findings 1-3, recapture to review/pass3 with --compare review/pass2/evidence.json
```

On `/atelier` with an existing `review/STATE.md`, read it and the files it names, confirm the state matches the code, and continue from "Next" instead of starting over. Write the Direction Brief to `review/BRIEF.md` so a resumed run and a fresh reviewer read the same brief.

## Other browser tools

When Python Playwright is not available but `/browse`, `playwright-cli` or a Playwright MCP can run JavaScript: capture as usual, then at each width evaluate the contents of `scripts/measure.js` followed by `atelierMeasure()`, save each result as `measure-<width>.json`, and run `python <skill>/scripts/atelier.py report review/pass1/measure-*.json --out review/pass1` (with `--direction` and `--references` as for capture). This gives the same evidence.md without the keyboard probe, pseudo-locale and vision passes; say so in the report. If no tool can run JavaScript, contrast is "not measured", as critique.md describes.
