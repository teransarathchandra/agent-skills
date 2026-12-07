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
- Try-on
- Comparison sheets
- Cross-project ledger
- Drift from DESIGN.md
- States
- User adaptations
- Where a value comes from
- Accepted findings and the CI gate
- The run dossier
- Resuming a run
- Other browser tools

## Capture and measure

```bash
python <skill>/scripts/atelier.py capture <url-or-html-file> --out review/pass1 \
  --state "390:menu=click:button[aria-controls=nav]" --state "1440:cta=hover:a.primary" \
  [--states review/states.json] [--pseudo-locale] [--adapt] [--compare review/pass0/evidence.json] \
  [--direction review/directions.json] [--references review/references/*/evidence.json] [--vision] \
  [--scheme dark [--dark-class dark]] [--storage-state auth.json] [--accepted review/accepted.json]
```

For each width (default 1440, 1024, 390) it loads the page, waits for fonts and network, scrolls through to trigger reveals, waits for motion to settle, and captures the full page; at 480 and below also the viewport alone (for sticky bars). Then it measures, tabs through the page at the widest width, runs each state (`--state` clicks, hovers or focuses one selector at a width; `--states` runs several steps; each from a fresh load in its own browser context, so no earlier state's click, focus, cookie or stored setting leaks into it), and captures a reduced-motion pass. Output in the `--out` folder: `1440.png`, `1024.png`, `390.png`, `390-viewport.png`, `390-menu.png`, `1440-reduced-motion.png`, `evidence.json`, `evidence.md`.

- Each state is measured as well as captured ([states.md](states.md)). States that need more than one action (fill and submit a form, open a submenu, press a shortcut), and loading, empty and error states, go in a `--states` file ([states.md](states.md#states-with-steps)).
- `--pseudo-locale` recaptures the widest and narrowest widths with every visible string (placeholders and button values included) accented and about 40% longer (short labels more), the way translated UI grows. Only layout that newly breaks is reported. Use it on any surface that will be translated, and on any tool with dense labels.
- `--adapt` recaptures the widest and narrowest widths the way readers set their own browsers: WCAG text spacing, the browser's text size doubled, and light and dark contrast themes. Only what each setting breaks is reported ([User adaptations](#user-adaptations)).
- `--compare` takes the previous pass's `evidence.json` and adds "resolved, new, persisting" at the top. This is the before/after record for critique.md's pass loop.
- `--direction` checks the page against the picked direction ([contract.md](contract.md)): a "Direction conformance" table and `direction` findings.
- `--references` puts the build's anatomy beside each reference's ([Measuring the references](#measuring-the-references)). Without it, evidence.md lists the build's own anatomy.
- Each radius, shadow and colour finding is traced to the rule that set it: the "Set by" column ([Where a value comes from](#where-a-value-comes-from)). `--no-trace` turns it off.
- `--accepted` reads the findings left on purpose, each with its reason, and lists them under "Accepted" instead of in Findings ([ci.md](ci.md)).
- `--vision` adds first-viewport captures under simulated deuteranopia, protanopia, tritanopia and achromatopsia (`1440-vision-deuteranopia.png`, …) for data products and anything with status or chart colours.
- `--scheme light|dark` emulates `prefers-color-scheme`, and the direction's overrides for that scheme apply ([contract.md](contract.md#colour-schemes)). When the app switches theme with a class or a stored setting, add `--dark-class`, `--dark-storage` or `--dark-script` ([survey.md](survey.md#themes)).
- `--storage-state` captures a page behind a sign-in ([survey.md](survey.md#signed-in-pages)). A capture that was redirected says where it landed (scheme, host and path; never the query, which can carry a token).
- For several routes of one product, use `survey` ([survey.md](survey.md)).
- A dev server must already be running; the tool does not start one.

## Reading evidence.md

Every finding has a confidence:

- **measured**: computed from the rendered page against a fixed threshold. Treat it as fact. Fix it, or record why it stays in `review/accepted.json` ([ci.md](ci.md)); accessibility findings cannot be accepted.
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
| text-spacing | With WCAG 1.4.12's spacing applied (line height 1.5, letters 0.12em, words 0.16em, paragraphs 2em): text newly cut off by a box that hides overflow, text newly overlapping other text, the page newly scrolling sideways; text whose style attribute holds its line, letter, word or paragraph spacing with !important | `--adapt` only. Text a layered or inline !important keeps from the test spacing is counted as not tested. Scroll containers, fixed or sticky elements and text hidden behind an opaque layer are not judged. Widest and narrowest widths |
| text-size | The same, with the browser's text size doubled (16 to 32px, the reader's own setting); and, uncertain, the share of text that kept its size because it is set in px | `--adapt` only. Zoom still works, so a px size meets WCAG 1.4.4; it ignores the reader's setting |
| forced-colours | In light and dark contrast themes (forced colours): a button or field whose only boundary was a fill or shadow and now has none; an SVG icon that keeps its own colour at under 3:1 on the theme's background | `--adapt` only. Text links are not judged: the theme colours them as links. Inline SVG only (an aria-hidden one outside a control is decoration); icon fonts and images are not. Chromium's two emulated palettes, not every Windows theme: an icon's ratio holds against that canvas only |
| tryon-fit | In a try-on only, never in evidence.md: text a direction's faces newly cut off or overlap, and the page newly scrolling sideways, compared by element with the same page in its own faces | `tryon` only, and never gated: it is a simulation. Measured with a fallback when the face is not available, and then said |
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

## Try-on

When the product already has pages, show the directions on the product itself, not only as specimens:

```bash
python <skill>/scripts/atelier.py tryon <url> --directions review/directions.json --out review/tryon
```

For each direction and width (default 1440 and 390) it loads the page as it is today, paints the direction onto it and writes `review/tryon/index.html`: the page as built beside it in every direction, first view each, opening to the whole page. `tryon.md` holds the same as text, and `tryon.json` the numbers. Open the board and look at it before you write about it.

How a direction is painted:

- **Colours by role.** The product's roles (ground, ink, muted, accent, text on the accent) come from `infer` run on the page, or on several captures or a survey with `--from`. A colour within 0.03 (OKLab) of a role becomes the direction's role, keeping its small offset (a card a little lighter than the ground stays a little raised, also on a dark ground). A mix of two roles (a hairline, a tint, a hover) becomes the same mix of the direction's two, by the definition the palette check uses. A grey, or a grey tinted like the product's ink, keeps its step on the ladder from ground to ink, past either end: a heading darker than the body ink on white becomes brighter than the ink on black. Anything else (a status green, a brand mark's colour) stays as it is, and so does the text and icons on it: a pair the direction does not own stays a pair. Roles the direction leaves open are derived and said (a muted at the product's position between ground and ink, the ink in place of an absent accent, the most legible text on the accent).
- **Faces by family.** The family setting the most text becomes `body`, the one setting the most headings `display`; when one family sets both, headings and text of 24px or more take the display face. Monospace families become `mono` when the direction has one. Icon fonts and other families stay. Each face is checked for whether it renders or falls back; Google Fonts are fetched for faces that are not system fonts unless `--offline`.
- **Corners and shadows.** Each corner moves to the nearest allowed radius (a pill or circle to the largest when `pill` is not allowed); `shadows: none` removes box, text and drop shadows.
- Colours inside gradients, shadows, `::before`, `::after`, `::placeholder` and open shadow roots are painted too. Inline `!important` styles and one constructed stylesheet do it, with transitions off, so nothing is caught halfway.

Under each direction the board says what the direction would do to this page, measured on the painted page:

- **Contrast:** text groups that fail in the direction but pass as built, with ratio and element. Failures the page already has (text over a picture, judged on the colour behind it) are counted, not blamed on the direction.
- **Faces:** whether each renders. **Fit:** text the new faces cut off or overlap, and sideways scrolling (`tryon-fit`).
- **Repainted:** the share of text and filled area the direction repainted, and the share of the first view that is imagery (pictures, video, canvas, background images), with the largest pieces named. A direction over a page that is mostly photograph changes less than it seems.
- **Kept:** the heaviest colours no role owns, and the notes on what was derived.

What it is not: a try-on keeps the product's layout, spacing, type sizes, content and pictures, so it shows a direction's colour, type and shape, not its composition. Hover, focus and other states are not painted. Frames and closed shadow roots keep their colours. It writes `tryon.json`, never `evidence.json`: no part of it can reach `check`, `--compare`, `accepted.json` or the ledger. It is evidence for choosing a direction, never about what gets built.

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

Menus, dialogs, hover, focus, validation errors, and loading, empty and error states are measured as well as captured; what each reports and how to write the states file is in [states.md](states.md).

## User adaptations

Readers change their browsers: more space between letters and lines (people with dyslexia or low vision), a larger default text size, a contrast theme (Windows "Contrast themes", forced colours). The page must still work. `capture --adapt` (all three) or `--adapt spacing text contrast` (any of them) loads the widest and narrowest widths again and, on that page:

1. measures text that is cut off or overlapping, and each text element's size;
2. applies the setting: WCAG 1.4.12's test values as a constructed stylesheet, which a content security policy cannot refuse; the browser's default text size at 32px instead of 16 (the DevTools protocol's `Page.setFontSizes`, the same setting a reader changes); forced colours, light and then dark;
3. measures again and captures `1440-text-spacing.png`, `1440-text-size.png`, `1440-contrast-light.png`, `1440-contrast-dark.png`;
4. removes the setting and measures once more. A finding must be there with the setting and gone both before and after it, so content that moves on its own is never blamed on the reader; anything left out is counted in the summary.

evidence.md lists the findings with the rest and a "User adaptations" table per setting and width. They are accessibility findings: they cannot be accepted (ci.md). A `text-size` share of px text is uncertain and never fails the gate; set type in rem (typography.md). For a lost boundary, a transparent border or outline becomes visible in a contrast theme; for an icon, draw it with `currentColor` or give it a system colour under `@media (forced-colors: active)`.

## Where a value comes from

For a corner radius, a shadow (box, text or drop), and a colour finding (contrast, off-token, off-palette text, fill or border), capture asks the browser which declaration won on the measured element, at that width or in that state. evidence.md's "Set by" column then names:

- the rule's selector, its file and line, and the declaration (`.card` in src/card.scss:8: `border-radius: 12px`);
- for a `var()`, where each custom property is defined and its value (`--radius-lg = 16px, from :root in src/tokens.css:5`): the fix is usually the token;
- the style attribute, `!important`, an inherited colour ("inherited from 2 levels up"), the browser's default, or a stylesheet a script built (CSS-in-JS), when that is where it comes from;
- for `currentColor`, where the text colour it repeats is decided. `inherit` (a reset's `a { color: inherit }`, or `border-radius: inherit`) is never named as the source: the ancestor that decides the value is;
- a different rule at a narrower width, after the widest one's ("; at 390: …"), when a media query sets the same value there.

Lines are the original source's when the stylesheet has a source map (Sass, PostCSS, CSS modules; for Vite set `css.devSourcemap: true`), read only from a `data:` URI or the site being captured (never an address the page names elsewhere), and refused past 5 MB. Without a map, the line is in the served CSS (in a minified file, with its column); Vite's injected styles still name their file. A utility class (`.rounded-xl`) is named as the selector: change the element's classes, not the generated sheet. Paths are relative to the folder capture ran in, or a path on the site; never absolute.

Every trace is checked: the declaration found must reproduce the rendered value on that element. If it does not (an animation or a script holds the value), the finding says "not traced" and why. At most 40 elements are traced per width or state. A rule found by tracing is the place to fix; an override added on top is a second rule to maintain, and `!important` or a style attribute in "Set by" is usually the problem itself.

## Accepted findings and the CI gate

Recording a measured finding that stays, what cannot be accepted, and `atelier.py check`, which fails a build on a new measured finding: [ci.md](ci.md).

## The run dossier

```bash
python <skill>/scripts/atelier.py dossier review   # writes review/dossier.html
```

One HTML page for whoever reads the run, especially after an unattended one. It contains:

- the picked direction's stances and the brief;
- every pass in numeric order, with resolved, new and persisting findings, and what was resolved since the first pass. A scheme capture such as `pass2-dark` is shown as a variant of `pass2`, never diffed as the next pass;
- the measured findings still open in the last pass, and those accepted in `accepted.json` with their reasons;
- direction conformance, first pass against last;
- the last pass's states, each survey, the references, the captures and sheets, and the run state;
- a "Not in this run" list naming what is missing (no brief, no contract, no references, fewer than two passes).

It reads only known paths (`BRIEF.md`, `STATE.md`, `directions.json`, `accepted.json`, `pass*/evidence.json`, `survey*/survey.json`, `references/*/evidence.json`, `*.png` sheets), so a session file kept in `review/` by mistake never reaches it. All text is escaped. It has no scripts or remote resources and links captures by relative path, so it opens offline and still works when `review/` is zipped. Nothing in it is a score.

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

When Python Playwright is not available but `/browse`, `playwright-cli` or a Playwright MCP can run JavaScript: capture as usual, then at each width evaluate the contents of `scripts/measure.js` followed by `atelierMeasure()`, save each result as `measure-<width>.json`, and run `python <skill>/scripts/atelier.py report review/pass1/measure-*.json --out review/pass1` (with `--direction` and `--references` as for capture). This gives the same evidence.md without the keyboard probe, pseudo-locale, adaptation and vision passes; say so in the report. If no tool can run JavaScript, contrast is "not measured", as critique.md describes.
