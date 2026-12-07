# The direction contract

A Direction Brief says what the design should be; the contract says it in a form the rendered page can be checked against. It is not a second design system: it holds the brief's *stances* (which faces, which colours and how scarce the accent is, how many sizes, which corners, whether there is depth or motion, which familiar patterns are rejected or chosen), and the code keeps its own tokens. A build that drifts from its own direction (a face that never loaded, a stray rounded card, a second blue) becomes a measured finding instead of something a reviewer may or may not notice.

## Contents

- Where it lives
- Fields
- What is checked
- Colour schemes
- Across routes
- Inferring the contract a product keeps
- Writing a good contract
- Limits

## Where it lives

The contract is the picked entry of `review/directions.json`, the same file the direction board renders. While choosing, the file holds the three directions; once one is chosen (by the person, or by you when unattended), add `"picked": true` to it. Nothing is copied: the board, the capture and the reviewer read one record.

```bash
python <skill>/scripts/atelier.py capture <url> --out review/pass1 --direction review/directions.json
```

`report` takes `--direction` too. The file is validated before the browser starts; a bad value, or a key that looks like a misspelt field (`acent`, `colors`), stops the run with every problem listed, so a typo can never silently switch a check off. Other keys (a direction's `risks` or `layout` notes) are kept and ignored, with a note.

## Fields

`name`, `ground` and `ink` are required. Everything else is optional; leave out what the brief does not decide.

| Field | Example | Meaning |
|---|---|---|
| `display`, `body`, `mono` | `"Fraunces"` | Font families. Display and body must be used on the page; mono may be unused. Loader renames match the plain name (next/font's `__Fraunces_1a2b3c`, Fontsource's `Fraunces Variable`) |
| `extra_faces` | `["Material Symbols"]` | Other families allowed to render (icon fonts, a brand face in the logo) |
| `ground`, `ink`, `muted`, `accent`, `on_accent` | `"#f4f1ea"` | Role colours, hex (the board needs real values) |
| `colours` | `{"ok": "--status-ok", "rule": "#d8d2c4"}` | Other colours the direction allows, hex or a `:root` custom property name, so status and chart colours are not duplicated from the code. A translucent token counts as it renders over the ground |
| `accent_budget` | `0.05` | Most of the first viewport the accent may paint, as a share (fills, not accent text) |
| `type_sizes_max` | `5` | Most distinct font sizes on the page |
| `spacing_base` | `8` | Vertical gaps between stacked blocks should be multiples of this |
| `controls_max` | `3` | Most distinct button styles (fill, text colour, corners, border, size, weight, height) on a page, and across a product in a survey |
| `radii` | `[0, 4, "pill"]` | Allowed rounded corners in px, plus `"pill"`. Every corner of a box is checked. Square corners are always allowed |
| `shadows` | `"none"` | `none`, `subtle` (no blur over 24px, offset over 16px or coloured glow) or `any`. Covers `box-shadow`, `filter: drop-shadow()` and `text-shadow` |
| `motion` | `"feedback"` | `none` (no CSS animation), `feedback` (at most three animated elements: spinners, progress) or `expressive` |
| `schemes` | `{"dark": {"ground": "#15171a", "ink": "#e8e4da"}}` | Colour overrides per scheme (`light`, `dark`); see [Colour schemes](#colour-schemes) |
| `avoid` | `["equal-cards", "glass"]` | Pattern ids the brief rejects |
| `embrace` | `["tracked-labels"]` | Pattern ids the brief chose; their pattern questions are struck |
| `picked` | `true` | Marks the chosen direction in a list |

The board's own fields (`concept`, `sketch`, `sample`, `action`, `recommended`) and `references` and `notes` are allowed and ignored by the checks.

Pattern ids, and the patterns.md entry each stands for: `gradient` (overused gradient backgrounds), `violet-accent` (generic purple or blue accent), `warm-paper` (warm paper with one earthy accent), `tracked-labels` (tracked uppercase micro-labels), `default-fonts` (default font combinations), `centred-hero` (oversized centred hero), `equal-cards` (repetitive three-column cards), `nested-cards` (excessive rounded cards), `glass` (unnecessary glassmorphism), `glow` (decorative glow), `animation` (unnecessary animations). The full entry name works too.

## What is checked

evidence.md gains a "Direction conformance" table (declared, rendered, result) and a `direction` finding for each aspect that is off. The table is the widest width; findings come from every width ([evidence.md](evidence.md#what-each-check-means-and-its-limits)), and a line under the table names aspects off only at a narrower one.

| Aspect | Off when | Confidence |
|---|---|---|
| Faces | a declared display or body face is unused; a declared face is used but never loaded (the visitor sees a fallback); any other family sets text | measured |
| Ground | the page's ground differs from the declared ground (dE over 0.03) | measured |
| Palette | a rendered text, fill or border colour is neither a declared colour nor a mix of two declared colours (tints, hairlines and alpha fills are mixes); the heaviest eight are listed | measured |
| Colour token | a `colours` entry names a custom property that is not on `:root` | uncertain |
| Accent budget | accent fills more of the first viewport than the budget | measured |
| Type sizes | more distinct sizes than allowed | measured |
| Button styles | more distinct button styles than `controls_max` | measured |
| Spacing | over 20% of at least five vertical gaps are off the base | uncertain |
| Radii | a rounded corner not in the list, on any of a box's four corners | measured |
| Shadows | any box, drop or text shadow under `none`; a heavy or coloured one under `subtle`; one finding per kind | measured |
| Motion | any animation under `none` (measured); more than three under `feedback` (uncertain) | as stated |
| Avoid | a pattern the brief rejects shows on the page | uncertain, as pattern signals are |
| Scheme | captured in a scheme the contract overrides, the page still shows the shared ground: one finding, and the colours are not checked (instead of every light colour reported as off) | measured |

Declared colours that merge under simulated colour-vision deficiency get a "check" row (evidence.md, "Colour vision").

A `direction` finding is handled like any other: measured ones are fixed or explained in the report, uncertain ones are confirmed in the capture first. Sometimes the build is right and the contract is wrong (the brief allowed one radius, and a second one earns its place). Then change the contract and say why in the change log, rather than leaving a finding to be ignored. Never loosen a contract only to clear findings.

## Colour schemes

A product with a dark theme declares it once, as colour overrides on the same direction:

```json
"schemes": {"dark": {"ground": "#15171a", "ink": "#e8e4da", "muted": "#9a9d96", "accent": "#e07a4f", "colours": {"rule": "#2a2d31"}}}
```

Only colours can change per scheme: the role colours and `colours` (merged with the shared ones). Faces, budgets, radii and stances are the direction itself, so a dark theme that needs another face or more sizes is a different direction. A key that cannot change per scheme stops the run, with a suggestion when it looks like a typo.

`capture --scheme dark` checks the page against the dark colours; `survey` covers the light scheme and every declared scheme by default. Dark themes switched by a class or a stored setting need a hook (survey.md, "Themes"); without one, the tool reports that the theme did not render rather than a palette of off-colour findings.

## Across routes

On one page a budget can hold while the product breaks it: four pages with four sizes each can still use eleven sizes in all. `survey` checks `type_sizes_max` and `controls_max` on the union of routes (survey.md). Write those budgets for the product, not for the busiest page.

## Inferring the contract a product keeps

An established product already has a contract: the values it repeats. `infer` measures it from captures instead of asking you to write it from memory.

```bash
python <skill>/scripts/atelier.py survey <url> --out review/survey --discover --widths 1440,390
python <skill>/scripts/atelier.py infer review/survey --out review/inferred
```

It reads a survey folder, capture folders or evidence.json files (no browser), and writes three files to `--out`:

- `directions.json`: the contract, valid and marked picked. Its `notes` say it was inferred; `infer` never overwrites a directions.json it did not write, so point `--out` at its own folder.
- `inferred.md`: each field with its basis, the **outliers** (values used without repeating), and **what this contract flags today**: every route and width checked against it, exactly as `capture --direction` will check the page. States are not read: a menu or dialog captured later with `--states` can add findings of its own.
- `tokens.tokens.json`: the same system as Design Tokens (DTCG 2025.10: colours, faces, radii, the sizes kept at the widest width, the spacing base), for Style Dictionary or a design tool. The base scheme only; other schemes' colours are in directions.json.

A value is part of the system when the product repeats it: on two or more routes, or more than once on one (two elements, at least 1% of a route's paint or text, 2% of its characters for a face). The largest size on a route and the face that sets it are its display, and kept. Everything else is an outlier. How each field is decided:

| Field | Inferred as |
|---|---|
| `ground`, `ink`, `accent` | The page ground, commonest text colour and heaviest chromatic colour on most routes |
| `on_accent`, `muted` | Text set on the accent; a neutral text colour that reads on the ground (3:1 or more) |
| `colours` | Every other kept colour that is not a mix of two declared ones, named `text-1`, `fill-1`, `border-1`; by its custom property when every route defines one with that value on `:root` |
| `display`, `body`, `mono` | Faces on every route; any other kept face is in `extra_faces` |
| `type_sizes_max`, `controls_max` | The most kept sizes or button styles at one width |
| `radii` | Kept rounded corners at any width; `[0]` when none repeats, so square corners stay checked |
| `shadows`, `motion` | `none` with no shadow; `any` when heavy or coloured shadows repeat, otherwise `subtle`. Motion by the most animated elements on a route |
| `spacing_base` | The largest of 8, 6 and 4 that holds 80% of stacked gaps; none when no base does |
| `accent_budget` | The most accent any route's first viewport paints, rounded up to the next percent |
| `schemes` | Colour overrides from captures in another scheme (survey `--schemes light,dark`) |

`avoid` and `embrace` are never inferred: rejecting a pattern is a judgment. Before adopting the contract, review it with the product's owner: decide each outlier (fix it, or add it to the contract and say why), rename the colour roles, add the avoid and embrace lists, and copy the entry into `review/directions.json`. An as-built contract also enshrines the product's mistakes, so contrast and the other hygiene checks still apply. The outliers a budget absorbs (a stray size on a route under the size budget) are not flagged by the contract; inferred.md names them.

## Writing a good contract

- Write only stances the brief actually takes. A contract that pins everything is a token file; one that pins nothing checks nothing.
- The avoid list is where the brief's avoid list becomes measurable: carry over every rejected pattern that has an id.
- Embrace a pattern only when the brief chose it for a reason it states (warm paper for a paper-records product, tracked labels for a specimen sheet).
- Budgets come from the concept: "one rust stamp per page" is an accent budget of a few percent; "colour everywhere" has none.
- Before building, run `atelier.py contrast` on the role pairs and `atelier.py vision` on status and chart colours (evidence.md).

## Limits

- Accent share counts painted fills in the first viewport; accent text and SVG fills are not counted. A fill nested in another counts once, and is taken out of the fill it covers; overlapping siblings (an absolutely positioned badge over a banner) can still overlap.
- Spacing reads gaps between stacked siblings, not padding or horizontal gaps.
- Faces are read from each element's first declared family, and "loaded" means the page's `document.fonts` loaded it. A face installed on the capturing machine but not served as a web font is reported as a fallback, because visitors will not have it; system faces (Georgia, Verdana, system-ui) are exempt.
- The accent budget, spacing rhythm, avoid list and unused faces are measured at the widest captured width only. Faces, palette, radii, shadows, motion and the type-size and button-style budgets are checked at every width, so a radius that only a mobile media query applies is a finding at 390. Budgets are counted per width, never across widths: fluid type renders other sizes at each width.
- A button style is a signature of its rendered fill, text colour, corners, border, font size and weight, and height (rounded to 4px). Hover and focus styles are not part of it; a disabled button is not counted.
