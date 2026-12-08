# Atelier 0.12: the directions on the product itself, and the order a page is read in

Date: 2026-12-08. Builds on 0.10 (`infer`, whose colour roles try-on starts from) and 0.11 (`atelierAdaptProbe`, which try-on reuses to see what a new face cuts off).

## Problem

Atelier measures the build against its direction at every step after the direction is picked. The pick itself, the most consequential decision in the workflow, is still made from abstractions: three specimens on a board, a palette as swatches, two font names. For a product that already exists (most refinements, every redesign), those specimens cannot answer what the person choosing is really asking: what would *our* pages look like, and what would this break? A palette that passes its pre-checks as swatches can fail on the product's own syntax-highlighted code, leave its nav unreadable over a photograph, or meet a wider face that cuts a fixed-width label. Today nobody finds out until step 6, after the build.

The second gap is on the other side of the build. Step 4 decides "what they see first, how they scan, where they act", and nothing checks it. Two parts of that are facts the page can prove: whether the primary action is shown, in the first view and uncovered at every width; and whether a flex or grid layout shows content in a different order than keyboard and screen-reader users meet it (WCAG 1.3.2, 2.4.3). The rest, what the eye meets first, is judgment, and the reviewer had no capture made for it.

## Landscape

| Tool | What it does | Gap |
|---|---|---|
| ThemeWand, Chromatics, PaletteLive, Custom Themes (Chrome extensions) | Edit or swap a live page's colours by hand, per site | One colour at a time; nothing maps by role, derives tints, or says what the new palette breaks |
| Tokens Studio themes in Figma (docs.tokens.studio/figma/export/themes) | Switch a token set across a Figma file | Previews the design file, not the shipped product; a Pro licence |
| shadcn/ui Style Grab | Extracts tokens from a live page | The opposite direction: reads a page, never paints one |
| v0, Lovable and similar generators | Regenerate a UI in a new style | A new page, not the product's own; no evidence of what changed or broke |
| Attention Insight, EyeQuant (attentioninsight.com/technology; eyequant.com/accuracy) | Predicted attention heat maps from a screenshot, trained on eye tracking | Closed; image only, so never tied to the intended order or to code. EyeQuant's "90%" is relative to a ceiling (AUC 0.82 of 0.9); Attention Insight's own pages give 92.5% and 94–96% |
| UEyes (CHI 2023, userinterfaces.aalto.fi/ueyeschi23); Buscher et al. CHI 2009; Zheng et al. ECCV 2018 | Open UI saliency data; DOM features that predict attention; task-driven saliency | Research. Free-viewing saliency is not the task-driven viewing a product page gets |
| Lighthouse "visual order follows DOM" (developer.chrome.com/docs/lighthouse/accessibility/visual-order-follows-dom); WCAG technique C27; Edge Source Order Viewer; Roselli's bookmarklet (webaim.org/blog/flexbox-and-the-screen-reader-experience) | Name the reading-order problem, overlay the source order | All manual. Automated tools check tab order, not reading order |

## Decisions

| Candidate | Decision | Why |
|---|---|---|
| `tryon`: every direction painted onto the live page by computed style, the board of the real page in each, and a pre-flight per direction | **Built** | Nothing found maps a live page by colour role. Computed styles work whatever the stack (Tailwind, CSS-in-JS, tokens or none) |
| Source roles from `infer`, plus `on_accent` and a muted text the one page carries under infer's share threshold | **Built** | One role detector, not two. Left out, a button's white label stayed white on a pale accent and read as the direction's contrast failure |
| A colour is a role (moved with it, keeping its OKLab offset, lightness turned over when the direction inverts the page), a mix of two roles (the same mix of the direction's two; `mix_position`, shared with the palette check), or a grey on the ladder from ground to ink, extended past both ends | **Built** | Without the ladder, Stripe's navy headings (darker than its slate body ink) stayed navy on a dark ground at 1.03:1. Greys tinted like the product's ink count (hue within 30°, chroma up to the ink's + 0.02), so a slate system moves and a richer navy panel stays |
| A colour no role owns stays, and so does text and icons on it | **Built** | GOV.UK's green "Start now" button: its white label was mapped as ground, dark on green at 3.35:1. A pair the direction does not own stays a pair |
| Read every element's styles before painting any | **Built** | Painting in document order let children inherit the new face and ink, which then read as unknown colours; the fixture's h1 stayed in the body face until this |
| Faces by family role (most text: body; most headings: display; one family for both: 24px and up take the display face); monospace only when the direction has `mono`; other families (icon fonts) kept | **Built** | Swapping by family keeps icon fonts and logos intact |
| Whether each face renders (canvas width against two generics), and `atelierAdaptProbe` before and after the paint (`tryon-fit`) | **Built** | `document.fonts.check` says yes for a face it has never heard of. A fallback shown as the direction would make the board a fiction |
| A failure is the direction's unless the pair that failed as built, at the same element, becomes this pair under the plan | **Built** | Stripe's hero text is measured on white because the colour behind it is a canvas; those failures are the page's. Matching by selector alone (the first version) let one card failing as built hide a new failure on the others, as 0.11 found: selectors are labels. A colour with alpha is measured composited, which the plan has no key for: it goes through the same remap and matches within its tolerance (found in review) |
| A page that paints no background gets the direction's ground on its root | **Built** | Found in review: the browser's white canvas is no element's colour, so a dark direction was shown on white, and Stripe's header read as unreadable nav on white |
| One failed load in one direction or width is a row on the board | **Built** | The project's rule: a run that failed is a row, not the end of the run. The page as built failing still stops the run, with its reason: there is nothing to paint |
| Imagery as a share of the first view, a 32 × 32 grid of points, with the largest pieces named | **Built** | Summed areas reported 100% on Stripe; the grid reports 76%, named as the hero wave picture |
| Writes `tryon.json`, never `evidence.json`; transitions off while painting; first view and full page per width | **Built** | A simulation must not reach `check`, `--compare`, accepted.json or the ledger |
| Layout, spacing and type sizes in try-on | Not built | A direction's composition is step 4's; restyling layout would be a generator, and no longer the product |
| Hover and focus states, frames, closed shadow roots, pictures | Not built | Painted once, at rest; said on the board |
| `focus-order` and `reading-order`: children of a flex or grid container that can reorder, seen in a different order than they are read | **Built** | Only containers with a reversed direction, `order`, explicit grid placement or dense packing: elsewhere the DOM order is the visual order by construction |
| The order seen read by recursive XY-cut (rows by horizontal gaps, then columns) | **Built** | Reading in rows flagged MDN's two-column footer (intro and socials on the left, links on the right) |
| `focus-order` (measured, WCAG 2.4.3, cannot be accepted) only when the children holding a Tab stop (focusable, not disabled, not `tabindex="-1"`, not inert) change their own order; otherwise `reading-order` (uncertain, may be accepted) | **Built** | MDN's news card: its date sits beside its source and is read after the title, but its two links keep their order. Tab is not wrong there; the meaning question is a judgment |
| `capture --primary SELECTOR`: missing or hidden, below the first view, covered at its centre (measured); look-alike controls in the first view (uncertain) | **Built** | The facts in "where they act". A call to action left in a closed mobile menu, or under a cookie banner at one width, is common and invisible at 1440 |
| The squint view: the first view blurred by 8px at each width, for the reviewer | **Built** | The designer's own test. Mass, contrast and placement are all that survive, which is the hierarchy question |
| A prominence score ranking what the eye meets first | Not built | Hand-weighted, with no eye-tracking data to validate it, it would be a model stated as a measurement. The squint view puts the same question to the reviewer with no number to over-trust |
| Image-based saliency (UMSI on UEyes) | Not built | A model dependency in a dependency-free skill, trained on free viewing |

## Acceptance

- [x] Try-on fixture: roles, a mix (hairline), a grey past the ink, a gradient, a `::before`, an open shadow root, a pill and a 12px card corner, a box shadow, two faces split from one family, and an icon-font family each read back as the direction says; a green status label keeps its pair. The scan names the picture and counts the shadow root.
- [x] A face wider than the product's cuts a fixed-width label at 390 (`tryon-fit`); a direction keeping the face cuts nothing.
- [x] A try-on writes no `evidence.json`. A bad directions file, or an unknown `--only` name, stops before the browser starts. The board escapes direction names.
- [x] Order fixture: a reversed nav of links (`focus-order`) and a card's title moved with `order` (`reading-order`) are found at every width. Near misses stay clean: grid placement that keeps the source order, `order` on an empty decoration, one child, an aria-hidden row, a plain row, absolutely positioned children, a child nudged by relative position, and a two-column grid. A news card whose date moves but whose links keep their order is `reading-order`, not `focus-order`, and so is a toolbar whose disabled button moves while its links keep their order.
- [x] `--primary`: covered by a fixed banner at 1024, below the first view at 390, a look-alike at 1440 and 1024 (not at 390, where the look-alike is below the first view too). Without the flag there is no primary check; `--no-squint` writes no squint view.
- [x] `focus-order` cannot be accepted; `reading-order` and `primary-action` can.
- [x] Every rule fails a test when removed (mutation pass, try-on and order).
- [x] Real sites: GOV.UK, Stripe, react.dev and MDN, with the cost measured.
