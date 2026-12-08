# Try-on

Load when choosing among directions for a product that already has pages: see each direction on the product itself before anything is built.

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
